"""HTTP adapters for Anthropic Claude and OpenAI-compatible providers plus live model discovery."""

from __future__ import annotations

from datetime import datetime, timezone
import ipaddress
import json
import logging
import re
import threading
import time
from typing import Any, Callable, Literal, Sequence
from urllib.parse import parse_qsl, urlparse

from pydantic import BaseModel, ConfigDict, Field
import requests

from engines.antigravity.diagnostics import redact_secrets
from engines.antigravity.skill_bridge import select_skills_for_step
from engines.catalog import OPENAI_COMPATIBLE_PROVIDER_SPECS, get_provider_catalog_entry
from engines.connections import CredentialResolver, EngineConnectionRef, EnvCredentialResolver
from engines.contract import (
    EngineAdapter,
    EngineCapabilities,
    EngineError,
    EngineErrorCode,
    EngineEvent,
    EnginePlatformKind,
    EngineRequest,
    EngineResult,
    EngineTelemetry,
    EngineToolCallProposal,
)
from engines.providers.gemini import build_skill_context_block

logger = logging.getLogger(__name__)

HttpCallable = Callable[..., Any]
_SENSITIVE_QUERY_KEYS: frozenset[str] = frozenset(
    {"key", "api_key", "apikey", "token", "access_token", "secret", "password"}
)
_LOCAL_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "localhost", "::1"})
_RETRY_AFTER_RE = re.compile(
    r"(?i)(?:retry[-_\s]?after[:=\s]+|try again in\s+)(\d+(?:\.\d+)?)\s*(?:s|sec|secs|seconds)?\b"
)


class DiscoveredModel(BaseModel):
    """Single model entry returned by a live provider discovery probe."""

    model_config = ConfigDict(extra="forbid")

    model_id: str = Field(min_length=1, max_length=160)
    display_name: str | None = None
    owned_by: str | None = None


class ModelDiscoveryResult(BaseModel):
    """Structured result of querying a provider API for live available models."""

    model_config = ConfigDict(extra="forbid")

    provider_id: str
    source: Literal["live_api", "unavailable"]
    models: list[DiscoveredModel] = Field(default_factory=list)
    detail: str
    endpoint_checked: str | None = None


def _scrub_secret(text: str | None, secret: str | None) -> str:
    """Remove an explicit resolved secret and known credential patterns from text."""
    if not text:
        return ""
    cleaned = text.replace(secret, "[REDACTED]") if secret else text
    return redact_secrets(cleaned)


def _extract_skill_context(
    request: EngineRequest,
    resolver: Callable[[str], str | None] | None,
) -> tuple[str, list[str]]:
    """Resolve optional approved skill markdown blocks requested in metadata (capped at 3 unpinned)."""
    if resolver is None or not isinstance(request.metadata, dict):
        return "", []
    raw_sk = request.metadata.get("requested_skills")
    if isinstance(raw_sk, str):
        sk_names = [s.strip() for s in raw_sk.split(",") if s.strip()]
    else:
        sk_names = [str(s).strip() for s in (raw_sk or ()) if str(s).strip()]
    raw_pins = request.metadata.get("pinned_skills")
    pinned = (
        [s.strip() for s in raw_pins.split(",") if s.strip()]
        if isinstance(raw_pins, str)
        else [str(s).strip() for s in (raw_pins or ()) if str(s).strip()]
    )
    if len(sk_names) > 3:
        sk_names = select_skills_for_step(
            sk_names,
            query_text=request.prompt,
            pinned_skills=pinned,
            max_skills=3,
        )
    pairs: list[tuple[str, str]] = []
    injected: list[str] = []
    for name in sk_names:
        try:
            md = resolver(name)
        except Exception:
            md = None
        if md:
            pairs.append((name, md))
            injected.append(name)
    return build_skill_context_block(pairs, max_chars=4000), injected


def _parse_retry_after(headers: Any, raw_body: str) -> float | None:
    """Extract Retry-After delay seconds when provided by an upstream API."""
    if isinstance(headers, dict):
        for key, val in headers.items():
            if str(key).lower() == "retry-after":
                try:
                    return max(0.0, float(val))
                except (TypeError, ValueError):
                    pass
    match = _RETRY_AFTER_RE.search(raw_body or "")
    if match:
        try:
            return max(0.0, float(match.group(1)))
        except ValueError:
            return None
    return None


def _classify_http_status(
    *,
    status_code: int,
    headers: Any,
    raw_body: str,
    secret: str | None,
    provider_id: str,
    connection_id: str | None,
) -> EngineError:
    """Map an upstream HTTP failure into a normalized secret-scrubbed EngineError."""
    scrubbed = _scrub_secret(raw_body, secret)[:400]
    retry_after = _parse_retry_after(headers, raw_body)
    code: EngineErrorCode = "PROVIDER_ERROR"
    retryable = False
    if status_code in (401, 403):
        code = "AUTH_ERROR"
    elif status_code == 429:
        lower = scrubbed.lower()
        code = "QUOTA_EXCEEDED" if "quota" in lower or "insufficient_quota" in lower else "RATE_LIMITED"
        retryable = True
    elif status_code in (400, 404, 422) and "model" in scrubbed.lower():
        code = "INVALID_MODEL"
    elif status_code in (408, 504):
        code = "TIMED_OUT"
        retryable = True
    elif status_code >= 500:
        code = "PROVIDER_ERROR"
        retryable = True
    return EngineError(
        error_code=code,
        error_source="provider",
        message=f"{provider_id} HTTP {status_code}: {scrubbed or 'upstream request failed'}",
        retryable=retryable,
        retry_after_seconds=retry_after,
        provider_id=provider_id,
        connection_id=connection_id,
        http_status=status_code,
        redacted_details=scrubbed,
    )


def _validate_endpoint_url(url: str, *, allow_local_http: bool) -> str:
    """Validate endpoint URL against SSRF, embedded credentials, and query-param secrets."""
    cleaned = url.strip().rstrip("/")
    parsed = urlparse(cleaned)
    if parsed.username or parsed.password:
        raise ValueError("Endpoint URL must never embed username or password credentials.")
    for q_key, _ in parse_qsl(parsed.query, keep_blank_values=True):
        if q_key.lower() in _SENSITIVE_QUERY_KEYS:
            raise ValueError(f"Endpoint URL must never embed secret query param '{q_key}'.")

    host = (parsed.hostname or "").lower()
    if not host or parsed.scheme not in {"http", "https"}:
        raise ValueError("Endpoint URL must be a valid URL with hostname.")

    if parsed.scheme == "http":
        if not (allow_local_http and host in _LOCAL_HOSTS):
            raise ValueError("Plain HTTP endpoints are restricted to local loopback hosts.")
    else:
        try:
            ip_obj = ipaddress.ip_address(host)
        except ValueError:
            ip_obj = None
        if ip_obj is not None and (ip_obj.is_link_local or ip_obj.is_unspecified):
            raise ValueError("Link-local or unspecified IP addresses are blocked for discovery.")
    return cleaned


def _resolve_openai_v1_url(base_url: str, suffix: str) -> str:
    """Append `/v1/...` or `/...` cleanly without duplicating `/v1`."""
    cleaned = base_url.rstrip("/")
    parsed = urlparse(cleaned)
    path = parsed.path.rstrip("/")
    if path.endswith("/v1") or "/v1/" in f"{path}/":
        return f"{cleaned}/{suffix.lstrip('/')}"
    return f"{cleaned}/v1/{suffix.lstrip('/')}"


def _int_or_none(value: Any) -> int | None:
    """Return int only if value is a genuine non-boolean integer."""
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return value
    return None


def _consume_sse_lines(
    response: Any,
    *,
    kind: Literal["openai", "anthropic"],
    request_id: str,
    provider_id: str,
    connection_id: str | None,
    events: list[EngineEvent],
    seq_start: int,
    on_event: Callable[[EngineEvent], None] | None,
    cancel_event: threading.Event | None,
) -> tuple[bool, str | None, dict[str, Any] | None, int]:
    """Consume SSE stream lines cleanly, checking cancel_event and emitting text_delta events."""
    chunks: list[str] = []
    usage: dict[str, Any] | None = None
    seq = seq_start
    line_iter = response.iter_lines(decode_unicode=True) if hasattr(response, "iter_lines") else iter(())
    for raw_line in line_iter:
        if cancel_event is not None and cancel_event.is_set():
            if hasattr(response, "close"):
                try:
                    response.close()
                except Exception:
                    pass
            return True, ("".join(chunks) if chunks else None), usage, seq
        line = raw_line.decode("utf-8", errors="replace") if isinstance(raw_line, bytes) else str(raw_line or "")
        stripped = line.strip()
        if not stripped or stripped.startswith(":") or stripped.startswith("event:"):
            continue
        data_str = stripped[5:].strip() if stripped.startswith("data:") else stripped
        if not data_str or data_str == "[DONE]":
            if data_str == "[DONE]":
                break
            continue
        try:
            frame = json.loads(data_str)
        except json.JSONDecodeError:
            continue
        if not isinstance(frame, dict):
            continue

        text_piece = ""
        if kind == "openai":
            choices = frame.get("choices")
            if isinstance(choices, list) and choices and isinstance(choices[0], dict):
                delta = choices[0].get("delta")
                if isinstance(delta, dict) and isinstance(delta.get("content"), str):
                    text_piece = delta["content"]
            if isinstance(frame.get("usage"), dict):
                usage = dict(frame["usage"])
        else:
            ev_kind = frame.get("type")
            if ev_kind == "content_block_delta":
                delta = frame.get("delta")
                if isinstance(delta, dict) and isinstance(delta.get("text"), str):
                    text_piece = delta["text"]
            elif ev_kind == "message_start" and isinstance(frame.get("message"), dict):
                msg_usage = frame["message"].get("usage")
                if isinstance(msg_usage, dict):
                    usage = {**(usage or {}), **msg_usage}
            elif ev_kind == "message_delta" and isinstance(frame.get("usage"), dict):
                usage = {**(usage or {}), **frame["usage"]}

        if text_piece:
            chunks.append(text_piece)
            seq += 1
            ev = EngineEvent(
                event_id=f"{request_id}-ev-{seq}",
                sequence_number=seq,
                timestamp=datetime.now(timezone.utc),
                event_type="text_delta",
                source="provider",
                provider_id=provider_id,
                connection_id=connection_id,
                status="IN_PROGRESS",
                text_delta=text_piece,
            )
            events.append(ev)
            if on_event:
                on_event(ev)

    return False, ("".join(chunks) if chunks else None), usage, seq


class _BaseHttpModelAdapter(EngineAdapter):
    """Shared validation, credential lookup, and blocked/failed result construction for Model APIs."""

    def __init__(
        self,
        *,
        provider_id: str,
        adapter_id: str,
        default_base_url: str,
        requires_api_key: bool = True,
        data_residency: Literal["local", "cloud"] = "cloud",
        default_headers: dict[str, str] | None = None,
        credential_resolver: CredentialResolver | None = None,
        http_post: HttpCallable | None = None,
        default_model_id: str | None = None,
        default_credential_ref: str | None = None,
        skill_markdown_resolver: Callable[[str], str | None] | None = None,
    ) -> None:
        self._provider_id = provider_id
        self._adapter_id = adapter_id
        self._default_base_url = default_base_url.rstrip("/")
        self._requires_api_key = requires_api_key
        self._data_residency: Literal["local", "cloud"] = data_residency
        self._default_headers = dict(default_headers or {})
        self._credential_resolver: CredentialResolver = credential_resolver or EnvCredentialResolver()
        self._http_post: HttpCallable = http_post or requests.post
        self._default_model_id = default_model_id
        self._default_credential_ref = default_credential_ref
        self._skill_markdown_resolver = skill_markdown_resolver

    @property
    def provider_id(self) -> str:
        """Return configured provider identifier."""
        return self._provider_id

    @property
    def adapter_id(self) -> str:
        """Return unique adapter identifier."""
        return self._adapter_id

    @property
    def platform_kind(self) -> EnginePlatformKind:
        """Return ``model_api``."""
        return "model_api"

    def get_capabilities(self, connection: EngineConnectionRef | None = None) -> EngineCapabilities:
        """Report honest Model API capabilities without claiming host tool execution."""
        _ = connection
        return EngineCapabilities(
            provider_id=self._provider_id,
            adapter_id=self._adapter_id,
            platform_kind="model_api",
            text_generation="SUPPORTED",
            structured_output="SUPPORTED",
            streaming="SUPPORTED",
            tool_calling_proposal="SUPPORTED",
            native_tool_execution="UNSUPPORTED",
            workspace_access="UNSUPPORTED",
            session_continuation="UNSUPPORTED",
            cancellation="SUPPORTED",
            usage_telemetry="SUPPORTED",
            model_discovery="SUPPORTED",
            requires_authentication=self._requires_api_key,
            data_residency=self._data_residency,
            evidence_notes={
                "native_tool_boundary": "Model API emits proposals only; Tool Runtime required for execution.",
            },
        )

    def _build_cancelled_result(
        self,
        request: EngineRequest,
        *,
        connection_id: str | None,
        model_id: str | None,
        started_at: datetime,
        t0: float,
        capabilities: EngineCapabilities,
        events: list[EngineEvent],
        reason: str,
    ) -> EngineResult:
        """Build a standardized CANCELLED EngineResult when cancel_event fires."""
        finished_at = datetime.now(timezone.utc)
        duration_ms = max(0, int((time.monotonic() - t0) * 1000))
        return EngineResult(
            request_id=request.request_id,
            provider_id=self._provider_id,
            adapter_id=self._adapter_id,
            connection_id=connection_id,
            model_id=model_id,
            platform_kind="model_api",
            status="CANCELLED",
            started_at=started_at,
            finished_at=finished_at,
            duration_ms=duration_ms,
            telemetry=EngineTelemetry(
                duration_ms=duration_ms,
                telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                telemetry_source="unavailable",
            ),
            events=events,
            error=EngineError(
                error_code="CANCELLED",
                error_source="cancellation",
                message=reason,
                retryable=False,
                provider_id=self._provider_id,
                connection_id=connection_id,
            ),
            capability_evidence=capabilities.to_evidence_map(),
        )

    def _prepare_execution(
        self,
        request: EngineRequest,
        connection: EngineConnectionRef | None,
    ) -> tuple[EngineResult | None, dict[str, Any]]:
        """Validate enabled state, capabilities, model ID, and credentials before HTTP I/O."""
        connection_id = connection.connection_id if connection else request.connection_id
        if connection is not None and not connection.enabled:
            return (
                self.build_blocked_result(
                    request,
                    EngineError(
                        error_code="CONNECTION_DISABLED",
                        error_source="credential",
                        message=f"Connection '{connection.connection_id}' is disabled.",
                        retryable=False,
                        provider_id=self._provider_id,
                        connection_id=connection.connection_id,
                    ),
                    connection_id=connection_id,
                ),
                {},
            )

        capabilities = self.get_capabilities(connection)
        cap_error = self.validate_request_capabilities(request, capabilities, connection_id=connection_id)
        if cap_error is not None:
            return (
                self.build_blocked_result(
                    request,
                    cap_error,
                    capabilities=capabilities,
                    connection_id=connection_id,
                ),
                {},
            )

        model_id = (
            (request.model_id or "").strip()
            or (connection.default_model_id.strip() if connection and connection.default_model_id else "")
            or (self._default_model_id or "").strip()
        )
        if not model_id:
            now = datetime.now(timezone.utc)
            return (
                EngineResult(
                    request_id=request.request_id,
                    provider_id=self._provider_id,
                    adapter_id=self._adapter_id,
                    connection_id=connection_id,
                    model_id=None,
                    platform_kind="model_api",
                    status="FAILED",
                    started_at=now,
                    finished_at=now,
                    duration_ms=0,
                    telemetry=EngineTelemetry(
                        duration_ms=0,
                        telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                        telemetry_source="unavailable",
                    ),
                    error=EngineError(
                        error_code="INVALID_MODEL",
                        error_source="validation",
                        message=f"{self._provider_id} requires an explicit model_id on request or connection.",
                        retryable=False,
                        provider_id=self._provider_id,
                        connection_id=connection_id,
                    ),
                    capability_evidence=capabilities.to_evidence_map(),
                ),
                {},
            )

        credential_ref = (
            connection.credential_ref
            if connection and connection.credential_ref
            else self._default_credential_ref
        )
        secret = self._credential_resolver.resolve_secret(credential_ref) if credential_ref else None
        if self._requires_api_key and secret is None:
            return (
                self.build_blocked_result(
                    request,
                    EngineError(
                        error_code="CREDENTIAL_UNAVAILABLE",
                        error_source="credential",
                        message=(
                            f"Credential reference '{credential_ref}' is not configured in backend environment."
                            if credential_ref
                            else f"No credential_ref configured for {self._provider_id} request."
                        ),
                        retryable=False,
                        provider_id=self._provider_id,
                        connection_id=connection_id,
                    ),
                    capabilities=capabilities,
                    connection_id=connection_id,
                    model_id=model_id,
                ),
                {},
            )

        base_url = (
            connection.endpoint_url.rstrip("/")
            if connection and connection.endpoint_url
            else self._default_base_url
        )
        skill_ctx, injected_skills = _extract_skill_context(request, self._skill_markdown_resolver)
        return None, {
            "connection_id": connection_id,
            "capabilities": capabilities,
            "model_id": model_id,
            "secret": secret,
            "base_url": base_url,
            "skill_ctx": skill_ctx,
            "injected_skills": injected_skills,
        }


class OpenAICompatibleAdapter(_BaseHttpModelAdapter):
    """Adapter for OpenAI-compatible `/chat/completions` endpoints (OpenAI, DeepSeek, xAI, Mistral, Groq, OpenRouter, Ollama)."""

    def execute(
        self,
        request: EngineRequest,
        *,
        connection: EngineConnectionRef | None = None,
        on_event: Callable[[EngineEvent], None] | None = None,
    ) -> EngineResult:
        """Execute a synchronous or streaming chat completion call against an OpenAI-compatible endpoint."""
        return self.execute_cancellable(request, connection=connection, on_event=on_event)

    def execute_cancellable(
        self,
        request: EngineRequest,
        *,
        connection: EngineConnectionRef | None = None,
        on_event: Callable[[EngineEvent], None] | None = None,
        cancel_event: threading.Event | None = None,
        on_cancel_controller: Callable[[Callable[[], bool]], None] | None = None,
    ) -> EngineResult:
        """Execute an OpenAI-compatible call supporting SSE streaming and cancel_event interruption."""
        _ = on_cancel_controller
        blocked, ctx = self._prepare_execution(request, connection)
        if blocked is not None:
            return blocked

        connection_id: str | None = ctx["connection_id"]
        capabilities: EngineCapabilities = ctx["capabilities"]
        model_id: str = ctx["model_id"]
        secret: str | None = ctx["secret"]
        base_url: str = ctx["base_url"]
        skill_ctx: str = ctx["skill_ctx"]
        injected_skills: list[str] = ctx["injected_skills"]

        allow_local = self._provider_id == "ollama"
        try:
            safe_base = _validate_endpoint_url(base_url, allow_local_http=allow_local)
        except ValueError as exc:
            return self.build_blocked_result(
                request,
                EngineError(
                    error_code="INVALID_RESPONSE",
                    error_source="validation",
                    message=str(exc),
                    retryable=False,
                    provider_id=self._provider_id,
                    connection_id=connection_id,
                ),
                capabilities=capabilities,
                connection_id=connection_id,
                model_id=model_id,
            )

        endpoint = _resolve_openai_v1_url(safe_base, "chat/completions")
        messages: list[dict[str, str]] = []
        sys_parts = [p for p in ((request.context or "").strip(), skill_ctx.strip()) if p]
        if sys_parts:
            messages.append({"role": "system", "content": "\n\n".join(sys_parts)})
        messages.append({"role": "user", "content": request.prompt})

        body: dict[str, Any] = {
            "model": model_id,
            "messages": messages,
        }
        is_streaming = bool(isinstance(request.metadata, dict) and request.metadata.get("stream") is True)
        if is_streaming:
            body["stream"] = True
        if request.execution_mode == "structured" or request.response_schema is not None:
            body["response_format"] = {"type": "json_object"}
        if request.tool_declarations:
            body["tools"] = [{"type": "function", "function": decl} for decl in request.tool_declarations]

        headers: dict[str, str] = {"Content-Type": "application/json", **self._default_headers}
        if secret:
            headers["Authorization"] = f"Bearer {secret}"

        started_at = datetime.now(timezone.utc)
        t0 = time.monotonic()
        events: list[EngineEvent] = []
        if cancel_event is not None and cancel_event.is_set():
            return self._build_cancelled_result(
                request,
                connection_id=connection_id,
                model_id=model_id,
                started_at=started_at,
                t0=t0,
                capabilities=capabilities,
                events=events,
                reason=f"{self._provider_id} request cancelled before HTTP dispatch.",
            )
        seq = 1
        start_ev = EngineEvent(
            event_id=f"{request.request_id}-ev-{seq}",
            sequence_number=seq,
            timestamp=started_at,
            event_type="execution_started",
            source="adapter",
            provider_id=self._provider_id,
            connection_id=connection_id,
            status="STARTED",
            redacted_payload={"model_id": model_id, "injected_skills": injected_skills},
        )
        events.append(start_ev)
        if on_event:
            on_event(start_ev)

        try:
            if is_streaming:
                response = self._http_post(
                    endpoint, headers=headers, json=body, timeout=request.timeout_seconds, stream=True
                )
            else:
                response = self._http_post(endpoint, headers=headers, json=body, timeout=request.timeout_seconds)
        except requests.Timeout as exc:
            duration_ms = max(0, int((time.monotonic() - t0) * 1000))
            finished_at = datetime.now(timezone.utc)
            return EngineResult(
                request_id=request.request_id,
                provider_id=self._provider_id,
                adapter_id=self._adapter_id,
                connection_id=connection_id,
                model_id=model_id,
                platform_kind="model_api",
                status="TIMED_OUT",
                started_at=started_at,
                finished_at=finished_at,
                duration_ms=duration_ms,
                telemetry=EngineTelemetry(
                    duration_ms=duration_ms,
                    telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                    telemetry_source="unavailable",
                ),
                events=events,
                error=EngineError(
                    error_code="TIMED_OUT",
                    error_source="network",
                    message=_scrub_secret(str(exc), secret) or f"{self._provider_id} request timed out.",
                    retryable=True,
                    provider_id=self._provider_id,
                    connection_id=connection_id,
                ),
                capability_evidence=capabilities.to_evidence_map(),
            )
        except requests.RequestException as exc:
            duration_ms = max(0, int((time.monotonic() - t0) * 1000))
            finished_at = datetime.now(timezone.utc)
            return EngineResult(
                request_id=request.request_id,
                provider_id=self._provider_id,
                adapter_id=self._adapter_id,
                connection_id=connection_id,
                model_id=model_id,
                platform_kind="model_api",
                status="FAILED",
                started_at=started_at,
                finished_at=finished_at,
                duration_ms=duration_ms,
                telemetry=EngineTelemetry(
                    duration_ms=duration_ms,
                    telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                    telemetry_source="unavailable",
                ),
                events=events,
                error=EngineError(
                    error_code="NETWORK_ERROR",
                    error_source="network",
                    message=_scrub_secret(str(exc), secret) or f"{self._provider_id} network error.",
                    retryable=True,
                    provider_id=self._provider_id,
                    connection_id=connection_id,
                ),
                capability_evidence=capabilities.to_evidence_map(),
            )

        duration_ms = max(0, int((time.monotonic() - t0) * 1000))
        finished_at = datetime.now(timezone.utc)
        status_code = int(getattr(response, "status_code", 0) or 0)
        raw_text = getattr(response, "text", "") or ""
        if status_code >= 400 or status_code == 0:
            err = _classify_http_status(
                status_code=status_code,
                headers=getattr(response, "headers", {}),
                raw_body=raw_text,
                secret=secret,
                provider_id=self._provider_id,
                connection_id=connection_id,
            )
            return EngineResult(
                request_id=request.request_id,
                provider_id=self._provider_id,
                adapter_id=self._adapter_id,
                connection_id=connection_id,
                model_id=model_id,
                platform_kind="model_api",
                status="FAILED",
                started_at=started_at,
                finished_at=finished_at,
                duration_ms=duration_ms,
                telemetry=EngineTelemetry(
                    duration_ms=duration_ms,
                    telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                    telemetry_source="unavailable",
                ),
                events=events,
                error=err,
                capability_evidence=capabilities.to_evidence_map(),
            )

        raw_usage: dict[str, Any] | None = None
        if is_streaming and hasattr(response, "iter_lines"):
            cancelled, response_text, raw_usage, seq = _consume_sse_lines(
                response,
                kind="openai",
                request_id=request.request_id,
                provider_id=self._provider_id,
                connection_id=connection_id,
                events=events,
                seq_start=seq,
                on_event=on_event,
                cancel_event=cancel_event,
            )
            if cancelled:
                return self._build_cancelled_result(
                    request,
                    connection_id=connection_id,
                    model_id=model_id,
                    started_at=started_at,
                    t0=t0,
                    capabilities=capabilities,
                    events=events,
                    reason=f"{self._provider_id} streaming cancelled by operator.",
                )
            proposals = []
            payload = {"usage": raw_usage} if raw_usage else {}
        else:
            try:
                payload = response.json()
                if not isinstance(payload, dict):
                    raise ValueError("Response payload must be a JSON object.")
                choices = payload.get("choices")
                if not isinstance(choices, list) or not choices:
                    raise ValueError("Response JSON omitted non-empty 'choices'.")
                message = choices[0].get("message") if isinstance(choices[0], dict) else None
                if not isinstance(message, dict):
                    raise ValueError("Response choice omitted 'message'.")
                content_val = message.get("content")
                response_text = content_val if isinstance(content_val, str) and content_val else None
                proposals = []
                for idx, tc in enumerate(message.get("tool_calls") or (), start=1):
                    if not isinstance(tc, dict):
                        continue
                    fn = tc.get("function") or {}
                    name = str(fn.get("name") or "").strip()
                    raw_args = fn.get("arguments")
                    parsed_args: dict[str, Any] = {}
                    if isinstance(raw_args, dict):
                        parsed_args = raw_args
                    elif isinstance(raw_args, str) and raw_args.strip():
                        try:
                            decoded = json.loads(raw_args)
                            if isinstance(decoded, dict):
                                parsed_args = decoded
                        except json.JSONDecodeError:
                            parsed_args = {"raw": raw_args}
                    if name:
                        proposals.append(
                            EngineToolCallProposal(
                                proposal_id=str(tc.get("id") or f"proposal-{idx}"),
                                tool_name=name,
                                arguments=parsed_args,
                                executed=False,
                                source="model_api_proposal",
                            )
                        )
            except Exception as exc:
                return EngineResult(
                    request_id=request.request_id,
                    provider_id=self._provider_id,
                    adapter_id=self._adapter_id,
                    connection_id=connection_id,
                    model_id=model_id,
                    platform_kind="model_api",
                    status="FAILED",
                    started_at=started_at,
                    finished_at=finished_at,
                    duration_ms=duration_ms,
                    telemetry=EngineTelemetry(
                        duration_ms=duration_ms,
                        telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                        telemetry_source="unavailable",
                    ),
                    events=events,
                    error=EngineError(
                        error_code="INVALID_RESPONSE",
                        error_source="provider",
                        message=_scrub_secret(str(exc), secret) or "Invalid OpenAI-compatible JSON payload.",
                        retryable=False,
                        provider_id=self._provider_id,
                        connection_id=connection_id,
                    ),
                    capability_evidence=capabilities.to_evidence_map(),
                )
            raw_usage = payload.get("usage") if isinstance(payload.get("usage"), dict) else None
        duration_ms = max(0, int((time.monotonic() - t0) * 1000))
        finished_at = datetime.now(timezone.utc)
        if raw_usage:
            in_tok = _int_or_none(raw_usage.get("prompt_tokens"))
            out_tok = _int_or_none(raw_usage.get("completion_tokens"))
            tot_tok = _int_or_none(raw_usage.get("total_tokens"))
            if tot_tok is None and in_tok is not None and out_tok is not None:
                tot_tok = in_tok + out_tok
            telemetry = EngineTelemetry(
                duration_ms=duration_ms,
                input_tokens=in_tok,
                output_tokens=out_tok,
                total_tokens=tot_tok,
                provider_reported_usage={
                    k: raw_usage[k]
                    for k in ("prompt_tokens", "completion_tokens", "total_tokens")
                    if _int_or_none(raw_usage.get(k)) is not None
                },
                estimated_cost_usd=None,
                actual_cost_usd=None,
                telemetry_status="VERIFIED_MEASURED",
                telemetry_source="provider_api",
            )
        else:
            telemetry = EngineTelemetry(
                duration_ms=duration_ms,
                telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                telemetry_source="unavailable",
            )

        seq += 1
        done_ev = EngineEvent(
            event_id=f"{request.request_id}-ev-{seq}",
            sequence_number=seq,
            timestamp=finished_at,
            event_type="execution_completed",
            source="provider",
            provider_id=self._provider_id,
            connection_id=connection_id,
            status="COMPLETED",
            text_delta=response_text,
            telemetry=telemetry,
        )
        events.append(done_ev)
        if on_event:
            on_event(done_ev)

        return EngineResult(
            request_id=request.request_id,
            provider_id=self._provider_id,
            adapter_id=self._adapter_id,
            connection_id=connection_id,
            model_id=model_id,
            platform_kind="model_api",
            status="SUCCEEDED",
            response_text=response_text,
            tool_call_proposals=proposals,
            started_at=started_at,
            finished_at=finished_at,
            duration_ms=duration_ms,
            telemetry=telemetry,
            events=events,
            capability_evidence=capabilities.to_evidence_map(),
        )


class AnthropicMessagesAdapter(_BaseHttpModelAdapter):
    """Adapter for Anthropic Claude Messages API (`/v1/messages`)."""

    ANTHROPIC_VERSION = "2023-06-01"

    def __init__(
        self,
        *,
        credential_resolver: CredentialResolver | None = None,
        http_post: HttpCallable | None = None,
        default_base_url: str = "https://api.anthropic.com",
        default_model_id: str | None = None,
        default_credential_ref: str | None = None,
        skill_markdown_resolver: Callable[[str], str | None] | None = None,
    ) -> None:
        super().__init__(
            provider_id="anthropic",
            adapter_id="anthropic_api",
            default_base_url=default_base_url,
            requires_api_key=True,
            data_residency="cloud",
            credential_resolver=credential_resolver,
            http_post=http_post,
            default_model_id=default_model_id,
            default_credential_ref=default_credential_ref,
            skill_markdown_resolver=skill_markdown_resolver,
        )

    def execute(
        self,
        request: EngineRequest,
        *,
        connection: EngineConnectionRef | None = None,
        on_event: Callable[[EngineEvent], None] | None = None,
    ) -> EngineResult:
        """Execute a request against Anthropic Messages API."""
        return self.execute_cancellable(request, connection=connection, on_event=on_event)

    def execute_cancellable(
        self,
        request: EngineRequest,
        *,
        connection: EngineConnectionRef | None = None,
        on_event: Callable[[EngineEvent], None] | None = None,
        cancel_event: threading.Event | None = None,
        on_cancel_controller: Callable[[Callable[[], bool]], None] | None = None,
    ) -> EngineResult:
        """Execute Anthropic Messages API supporting SSE streaming and cancel_event interruption."""
        _ = on_cancel_controller
        blocked, ctx = self._prepare_execution(request, connection)
        if blocked is not None:
            return blocked

        connection_id: str | None = ctx["connection_id"]
        capabilities: EngineCapabilities = ctx["capabilities"]
        model_id: str = ctx["model_id"]
        secret: str = ctx["secret"]
        base_url: str = ctx["base_url"]
        skill_ctx: str = ctx["skill_ctx"]
        injected_skills: list[str] = ctx["injected_skills"]

        try:
            safe_base = _validate_endpoint_url(base_url, allow_local_http=False)
        except ValueError as exc:
            return self.build_blocked_result(
                request,
                EngineError(
                    error_code="INVALID_RESPONSE",
                    error_source="validation",
                    message=str(exc),
                    retryable=False,
                    provider_id=self._provider_id,
                    connection_id=connection_id,
                ),
                capabilities=capabilities,
                connection_id=connection_id,
                model_id=model_id,
            )

        endpoint = _resolve_openai_v1_url(safe_base, "messages")
        body: dict[str, Any] = {
            "model": model_id,
            "max_tokens": 4096,
            "messages": [{"role": "user", "content": request.prompt}],
        }
        is_streaming = bool(isinstance(request.metadata, dict) and request.metadata.get("stream") is True)
        if is_streaming:
            body["stream"] = True
        sys_parts = [p for p in ((request.context or "").strip(), skill_ctx.strip()) if p]
        if sys_parts:
            body["system"] = "\n\n".join(sys_parts)
        if request.tool_declarations:
            body["tools"] = [
                {
                    "name": decl.get("name", f"tool_{idx}"),
                    "description": decl.get("description", ""),
                    "input_schema": decl.get("parameters", {"type": "object", "properties": {}}),
                }
                for idx, decl in enumerate(request.tool_declarations, start=1)
                if isinstance(decl, dict)
            ]

        headers = {
            "Content-Type": "application/json",
            "x-api-key": secret,
            "anthropic-version": self.ANTHROPIC_VERSION,
        }

        started_at = datetime.now(timezone.utc)
        t0 = time.monotonic()
        events: list[EngineEvent] = []
        if cancel_event is not None and cancel_event.is_set():
            return self._build_cancelled_result(
                request,
                connection_id=connection_id,
                model_id=model_id,
                started_at=started_at,
                t0=t0,
                capabilities=capabilities,
                events=events,
                reason="Anthropic request cancelled before HTTP dispatch.",
            )
        seq = 1
        start_ev = EngineEvent(
            event_id=f"{request.request_id}-ev-{seq}",
            sequence_number=seq,
            timestamp=started_at,
            event_type="execution_started",
            source="adapter",
            provider_id=self._provider_id,
            connection_id=connection_id,
            status="STARTED",
            redacted_payload={"model_id": model_id, "injected_skills": injected_skills},
        )
        events.append(start_ev)
        if on_event:
            on_event(start_ev)

        try:
            if is_streaming:
                response = self._http_post(
                    endpoint, headers=headers, json=body, timeout=request.timeout_seconds, stream=True
                )
            else:
                response = self._http_post(endpoint, headers=headers, json=body, timeout=request.timeout_seconds)
        except requests.Timeout as exc:
            duration_ms = max(0, int((time.monotonic() - t0) * 1000))
            finished_at = datetime.now(timezone.utc)
            return EngineResult(
                request_id=request.request_id,
                provider_id=self._provider_id,
                adapter_id=self._adapter_id,
                connection_id=connection_id,
                model_id=model_id,
                platform_kind="model_api",
                status="TIMED_OUT",
                started_at=started_at,
                finished_at=finished_at,
                duration_ms=duration_ms,
                telemetry=EngineTelemetry(
                    duration_ms=duration_ms,
                    telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                    telemetry_source="unavailable",
                ),
                events=events,
                error=EngineError(
                    error_code="TIMED_OUT",
                    error_source="network",
                    message=_scrub_secret(str(exc), secret) or "Anthropic request timed out.",
                    retryable=True,
                    provider_id=self._provider_id,
                    connection_id=connection_id,
                ),
                capability_evidence=capabilities.to_evidence_map(),
            )
        except requests.RequestException as exc:
            duration_ms = max(0, int((time.monotonic() - t0) * 1000))
            finished_at = datetime.now(timezone.utc)
            return EngineResult(
                request_id=request.request_id,
                provider_id=self._provider_id,
                adapter_id=self._adapter_id,
                connection_id=connection_id,
                model_id=model_id,
                platform_kind="model_api",
                status="FAILED",
                started_at=started_at,
                finished_at=finished_at,
                duration_ms=duration_ms,
                telemetry=EngineTelemetry(
                    duration_ms=duration_ms,
                    telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                    telemetry_source="unavailable",
                ),
                events=events,
                error=EngineError(
                    error_code="NETWORK_ERROR",
                    error_source="network",
                    message=_scrub_secret(str(exc), secret) or "Anthropic network error.",
                    retryable=True,
                    provider_id=self._provider_id,
                    connection_id=connection_id,
                ),
                capability_evidence=capabilities.to_evidence_map(),
            )

        duration_ms = max(0, int((time.monotonic() - t0) * 1000))
        finished_at = datetime.now(timezone.utc)
        status_code = int(getattr(response, "status_code", 0) or 0)
        raw_text = getattr(response, "text", "") or ""
        if status_code >= 400 or status_code == 0:
            return EngineResult(
                request_id=request.request_id,
                provider_id=self._provider_id,
                adapter_id=self._adapter_id,
                connection_id=connection_id,
                model_id=model_id,
                platform_kind="model_api",
                status="FAILED",
                started_at=started_at,
                finished_at=finished_at,
                duration_ms=duration_ms,
                telemetry=EngineTelemetry(
                    duration_ms=duration_ms,
                    telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                    telemetry_source="unavailable",
                ),
                events=events,
                error=_classify_http_status(
                    status_code=status_code,
                    headers=getattr(response, "headers", {}),
                    raw_body=raw_text,
                    secret=secret,
                    provider_id=self._provider_id,
                    connection_id=connection_id,
                ),
                capability_evidence=capabilities.to_evidence_map(),
            )

        raw_usage_anth: dict[str, Any] | None = None
        if is_streaming and hasattr(response, "iter_lines"):
            cancelled, response_text, raw_usage_anth, seq = _consume_sse_lines(
                response,
                kind="anthropic",
                request_id=request.request_id,
                provider_id=self._provider_id,
                connection_id=connection_id,
                events=events,
                seq_start=seq,
                on_event=on_event,
                cancel_event=cancel_event,
            )
            if cancelled:
                return self._build_cancelled_result(
                    request,
                    connection_id=connection_id,
                    model_id=model_id,
                    started_at=started_at,
                    t0=t0,
                    capabilities=capabilities,
                    events=events,
                    reason="Anthropic streaming cancelled by operator.",
                )
            proposals = []
            payload = {"usage": raw_usage_anth} if raw_usage_anth else {}
        else:
            try:
                payload = response.json()
                if not isinstance(payload, dict):
                    raise ValueError("Anthropic response JSON must be an object.")
                blocks = payload.get("content")
                if not isinstance(blocks, list):
                    raise ValueError("Anthropic response JSON omitted 'content' blocks.")
                text_chunks: list[str] = []
                proposals = []
                for idx, block in enumerate(blocks, start=1):
                    if not isinstance(block, dict):
                        continue
                    if block.get("type") == "text" and isinstance(block.get("text"), str):
                        text_chunks.append(block["text"])
                    elif block.get("type") == "tool_use":
                        name = str(block.get("name") or "").strip()
                        raw_input = block.get("input")
                        if name:
                            proposals.append(
                                EngineToolCallProposal(
                                    proposal_id=str(block.get("id") or f"proposal-{idx}"),
                                    tool_name=name,
                                    arguments=raw_input if isinstance(raw_input, dict) else {},
                                    executed=False,
                                    source="model_api_proposal",
                                )
                            )
                response_text = "".join(text_chunks) if text_chunks else None
            except Exception as exc:
                return EngineResult(
                    request_id=request.request_id,
                    provider_id=self._provider_id,
                    adapter_id=self._adapter_id,
                    connection_id=connection_id,
                    model_id=model_id,
                    platform_kind="model_api",
                    status="FAILED",
                    started_at=started_at,
                    finished_at=finished_at,
                    duration_ms=duration_ms,
                    telemetry=EngineTelemetry(
                        duration_ms=duration_ms,
                        telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                        telemetry_source="unavailable",
                    ),
                    events=events,
                    error=EngineError(
                        error_code="INVALID_RESPONSE",
                        error_source="provider",
                        message=_scrub_secret(str(exc), secret) or "Invalid Anthropic response JSON.",
                        retryable=False,
                        provider_id=self._provider_id,
                        connection_id=connection_id,
                    ),
                    capability_evidence=capabilities.to_evidence_map(),
                )
            raw_usage_anth = payload.get("usage") if isinstance(payload.get("usage"), dict) else None
        raw_usage = raw_usage_anth
        duration_ms = max(0, int((time.monotonic() - t0) * 1000))
        finished_at = datetime.now(timezone.utc)
        if raw_usage:
            in_tok = _int_or_none(raw_usage.get("input_tokens"))
            out_tok = _int_or_none(raw_usage.get("output_tokens"))
            tot_tok = (in_tok + out_tok) if (in_tok is not None and out_tok is not None) else None
            telemetry = EngineTelemetry(
                duration_ms=duration_ms,
                input_tokens=in_tok,
                output_tokens=out_tok,
                total_tokens=tot_tok,
                provider_reported_usage={
                    k: raw_usage[k]
                    for k in ("input_tokens", "output_tokens")
                    if _int_or_none(raw_usage.get(k)) is not None
                },
                estimated_cost_usd=None,
                actual_cost_usd=None,
                telemetry_status="VERIFIED_MEASURED",
                telemetry_source="provider_api",
            )
        else:
            telemetry = EngineTelemetry(
                duration_ms=duration_ms,
                telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                telemetry_source="unavailable",
            )

        seq += 1
        done_ev = EngineEvent(
            event_id=f"{request.request_id}-ev-{seq}",
            sequence_number=seq,
            timestamp=finished_at,
            event_type="execution_completed",
            source="provider",
            provider_id=self._provider_id,
            connection_id=connection_id,
            status="COMPLETED",
            text_delta=response_text,
            telemetry=telemetry,
        )
        events.append(done_ev)
        if on_event:
            on_event(done_ev)

        return EngineResult(
            request_id=request.request_id,
            provider_id=self._provider_id,
            adapter_id=self._adapter_id,
            connection_id=connection_id,
            model_id=model_id,
            platform_kind="model_api",
            status="SUCCEEDED",
            response_text=response_text,
            tool_call_proposals=proposals,
            started_at=started_at,
            finished_at=finished_at,
            duration_ms=duration_ms,
            telemetry=telemetry,
            events=events,
            capability_evidence=capabilities.to_evidence_map(),
        )


def build_default_http_adapters(
    *,
    credential_resolver: CredentialResolver,
    skill_markdown_resolver: Callable[[str], str | None] | None = None,
) -> list[EngineAdapter]:
    """Instantiate all built-in HTTP provider adapters defined in the catalog specs."""
    adapters: list[EngineAdapter] = [
        AnthropicMessagesAdapter(
            credential_resolver=credential_resolver,
            skill_markdown_resolver=skill_markdown_resolver,
        )
    ]
    for spec in OPENAI_COMPATIBLE_PROVIDER_SPECS:
        adapters.append(
            OpenAICompatibleAdapter(
                provider_id=spec.provider_id,
                adapter_id=spec.adapter_id,
                default_base_url=spec.default_base_url,
                requires_api_key=spec.requires_api_key,
                data_residency=spec.data_residency,
                default_headers=spec.default_headers,
                credential_resolver=credential_resolver,
                skill_markdown_resolver=skill_markdown_resolver,
            )
        )
    return adapters


def discover_provider_models(
    provider_id: str,
    *,
    endpoint_url: str | None = None,
    api_key: str | None = None,
    timeout_seconds: float = 10.0,
    http_get: HttpCallable | None = None,
) -> ModelDiscoveryResult:
    """Fetch live model IDs from a provider's `/models` (or Ollama `/api/tags`) endpoint safely."""
    normalized_id = provider_id.strip().lower()
    entry = get_provider_catalog_entry(normalized_id)
    if entry is None:
        return ModelDiscoveryResult(
            provider_id=normalized_id,
            source="unavailable",
            models=[],
            detail=f"Provider '{normalized_id}' không nằm trong catalog hỗ trợ.",
        )
    if not entry.supports_live_discovery or normalized_id == "antigravity":
        return ModelDiscoveryResult(
            provider_id=normalized_id,
            source="unavailable",
            models=[],
            detail="Antigravity CLI quản lý model tự động theo hồ sơ CLI cục bộ.",
        )

    cleaned_key = api_key.strip() if api_key and api_key.strip() else None
    if entry.requires_api_key and cleaned_key is None:
        return ModelDiscoveryResult(
            provider_id=normalized_id,
            source="unavailable",
            models=[],
            detail="Cần nhập API key (hoặc chọn kết nối đã lưu khóa) để tải danh sách model thật từ API.",
        )

    raw_base = (endpoint_url or entry.default_endpoint_url or "").strip()
    if not raw_base:
        return ModelDiscoveryResult(
            provider_id=normalized_id,
            source="unavailable",
            models=[],
            detail="Thiếu endpoint URL hợp lệ để truy vấn danh sách model.",
        )

    safe_base = _validate_endpoint_url(raw_base, allow_local_http=(normalized_id == "ollama"))
    headers: dict[str, str] = {"Accept": "application/json"}
    if normalized_id == "ollama":
        root_base = safe_base.removesuffix("/v1")
        target_url = f"{root_base}/api/tags"
    elif normalized_id == "google_gemini":
        root_base = safe_base.removesuffix("/v1beta").removesuffix("/v1")
        target_url = f"{root_base}/v1beta/models"
        assert cleaned_key is not None
        headers["x-goog-api-key"] = cleaned_key
    elif normalized_id == "anthropic":
        target_url = _resolve_openai_v1_url(safe_base, "models")
        assert cleaned_key is not None
        headers["x-api-key"] = cleaned_key
        headers["anthropic-version"] = AnthropicMessagesAdapter.ANTHROPIC_VERSION
    else:
        target_url = _resolve_openai_v1_url(safe_base, "models")
        if cleaned_key:
            headers["Authorization"] = f"Bearer {cleaned_key}"

    requester = http_get or requests.get
    try:
        resp = requester(target_url, headers=headers, timeout=timeout_seconds)
    except requests.RequestException as exc:
        return ModelDiscoveryResult(
            provider_id=normalized_id,
            source="unavailable",
            models=[],
            detail=f"Không thể kết nối tới {target_url}: {_scrub_secret(str(exc), cleaned_key)}",
            endpoint_checked=target_url,
        )

    status_code = int(getattr(resp, "status_code", 0) or 0)
    raw_text = getattr(resp, "text", "") or ""
    if status_code >= 400 or status_code == 0:
        return ModelDiscoveryResult(
            provider_id=normalized_id,
            source="unavailable",
            models=[],
            detail=f"API trả về HTTP {status_code}: {_scrub_secret(raw_text, cleaned_key)[:240]}",
            endpoint_checked=target_url,
        )

    try:
        data = resp.json()
        if not isinstance(data, dict):
            raise ValueError("Payload /models không phải JSON object.")
        discovered: list[DiscoveredModel] = []
        seen_ids: set[str] = set()
        if normalized_id == "ollama":
            for item in data.get("models") or ():
                if not isinstance(item, dict):
                    continue
                mid = str(item.get("name") or item.get("model") or "").strip()
                if mid and mid not in seen_ids:
                    seen_ids.add(mid)
                    discovered.append(DiscoveredModel(model_id=mid, display_name=mid, owned_by="ollama_local"))
        elif normalized_id == "google_gemini":
            for item in data.get("models") or ():
                if not isinstance(item, dict):
                    continue
                methods = item.get("supportedGenerationMethods")
                if isinstance(methods, list) and not (
                    "generateContent" in methods or "embedContent" in methods
                ):
                    continue
                mid = str(item.get("name") or "").strip().removeprefix("models/")
                if mid and mid not in seen_ids:
                    seen_ids.add(mid)
                    discovered.append(
                        DiscoveredModel(
                            model_id=mid,
                            display_name=str(item.get("displayName") or mid),
                            owned_by="google",
                        )
                    )
        else:
            for item in data.get("data") or ():
                if not isinstance(item, dict):
                    continue
                mid = str(item.get("id") or "").strip()
                if mid and mid not in seen_ids:
                    seen_ids.add(mid)
                    discovered.append(
                        DiscoveredModel(
                            model_id=mid,
                            display_name=str(item.get("display_name") or mid),
                            owned_by=(str(item.get("owned_by")) if item.get("owned_by") else None),
                        )
                    )
    except Exception as exc:
        return ModelDiscoveryResult(
            provider_id=normalized_id,
            source="unavailable",
            models=[],
            detail=f"Không đọc được danh sách model từ API: {_scrub_secret(str(exc), cleaned_key)}",
            endpoint_checked=target_url,
        )

    return ModelDiscoveryResult(
        provider_id=normalized_id,
        source="live_api",
        models=discovered,
        detail=f"Đã tải {len(discovered)} model thật từ API ({target_url}).",
        endpoint_checked=target_url,
    )
