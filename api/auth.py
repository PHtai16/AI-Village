"""Phase 12 / P12.03 Local API authentication, fail-closed policy enforcement, and exception mapping."""

from __future__ import annotations

from datetime import datetime, timezone
import hmac
import logging
import os
import re
from typing import Any, Callable, TypeVar

from fastapi import HTTPException, Request
from starlette.requests import HTTPConnection

from core.agents.registry import AgentRegistryError
from core.departments._common import DepartmentBehaviorError, DepartmentGovernanceError
from core.governance.approvals import ApprovalError
from core.governance.evaluator import compute_request_fingerprint
from core.governance.manager import GovernanceAuditError, PermissionDeniedError
from core.governance.models import (
    ApprovalPolicyContext,
    PolicyRequest,
    TrustedAuthContext,
)
from core.orchestration.meeting_models import CollaborationError
from core.runtime.application_services import ApplicationCommandService, ApplicationReadService
from core.tasks.transitions import TransitionError
from engines.antigravity.diagnostics import redact_secrets
from storage.artifacts import VaultApprovalRequiredError, VaultError
from storage.repositories.errors import (
    DuplicateEntityError,
    EntityNotFoundError,
    RepositoryError,
    SecretViolationError,
    StaleStateError,
)

logger = logging.getLogger(__name__)
T = TypeVar("T")

_UNSET = object()
_LOOPBACK_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "::1", "localhost", "testclient"})
_SENSITIVE_QUERY_KEYS: frozenset[str] = frozenset(
    {
        "api_key",
        "apikey",
        "key",
        "token",
        "access_token",
        "secret",
        "password",
        "credential",
        "credential_ref",
        "raw_key",
    }
)
_FORBIDDEN_RESPONSE_KEYS: frozenset[str] = frozenset(
    {
        "credential_ref",
        "api_key",
        "raw_key",
        "secret",
        "password",
        "tools_allowed",
        "fs_read",
        "fs_write",
        "allowed_tools",
    }
)
_RAW_SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"AIza[0-9A-Za-z\-_]{35}"),
    re.compile(r"ghp_[0-9A-Za-z]{36}"),
    re.compile(r"sk-[0-9A-Za-z]{20,}"),
    re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----"),
)


class LocalPolicyAuthResolver:
    """Fail-closed boundary auth resolver for local loopback or explicit Bearer/Header API token."""

    def __init__(
        self,
        *,
        api_token: str | None | object = _UNSET,
        actor_id: str = "operator.local",
        allowed_actions: list[str] | None = None,
        allow_loopback_without_token: bool = True,
    ) -> None:
        if api_token is _UNSET:
            env_tok = os.getenv("AI_VILLAGE_API_TOKEN", "").strip()
            self._api_token: str | None = env_tok or None
        else:
            self._api_token = str(api_token).strip() if api_token else None
        self._actor_id = actor_id
        self._allowed_actions = list(allowed_actions) if allowed_actions is not None else ["*"]
        self._allow_loopback = allow_loopback_without_token

    def __call__(self, request: HTTPConnection) -> TrustedAuthContext:
        """Authenticate HTTP/WebSocket request without trusting client-claimed privilege headers."""
        for qk in request.query_params.keys():
            if qk.lower() in _SENSITIVE_QUERY_KEYS:
                raise HTTPException(
                    status_code=400,
                    detail={
                        "error_code": "SENSITIVE_QUERY_PARAM",
                        "message": f"Sensitive parameter '{qk}' must never be transmitted in URL query string.",
                    },
                )

        header_token = request.headers.get("x-ai-village-token")
        auth_header = request.headers.get("authorization", "")
        bearer_token: str | None = None
        if auth_header.lower().startswith("bearer "):
            bearer_token = auth_header[7:].strip()
        presented = header_token or bearer_token

        if self._api_token is not None:
            if not presented or not hmac.compare_digest(presented, self._api_token):
                raise HTTPException(
                    status_code=401,
                    detail={
                        "error_code": "UNAUTHORIZED",
                        "message": "Valid API token required.",
                    },
                )
        elif not self._allow_loopback:
            raise HTTPException(
                status_code=401,
                detail={"error_code": "UNAUTHORIZED", "message": "API token policy requires authentication."},
            )
        else:
            client_host = request.client.host if request.client is not None else ""
            if client_host not in _LOOPBACK_HOSTS:
                raise HTTPException(
                    status_code=403,
                    detail={
                        "error_code": "LOOPBACK_REQUIRED",
                        "message": "Remote access without AI_VILLAGE_API_TOKEN is forbidden.",
                    },
                )

        # Never trust X-Actor-Kind / X-Allowed-Actions / X-Auth-Source headers from caller.
        return TrustedAuthContext(
            actor_id=self._actor_id,
            actor_kind="human_operator",
            auth_source="operator_session",
            authenticated=True,
            allowed_actions=list(self._allowed_actions),
            allowed_tools=["*"],
        )


def assert_no_leaked_secrets_in_payload(payload: Any, *, path: str = "root") -> None:
    """Recursively verify HTTP/SSE payloads contain zero credential_ref, raw keys, or raw tool grants."""
    if isinstance(payload, dict):
        for k, v in payload.items():
            key_str = str(k)
            if key_str in _FORBIDDEN_RESPONSE_KEYS:
                raise AssertionError(f"Forbidden key '{key_str}' leaked at {path}.{key_str}")
            assert_no_leaked_secrets_in_payload(v, path=f"{path}.{key_str}")
    elif isinstance(payload, (list, tuple)):
        for idx, item in enumerate(payload):
            assert_no_leaked_secrets_in_payload(item, path=f"{path}[{idx}]")
    elif isinstance(payload, str):
        for pat in _RAW_SECRET_PATTERNS:
            if pat.search(payload):
                raise AssertionError(f"Raw secret pattern leaked at {path}")


def map_domain_exception(exc: Exception) -> HTTPException:
    """Translate Core/Storage/Governance exceptions into deterministic HTTP status responses."""
    if isinstance(exc, HTTPException):
        return exc
    if isinstance(exc, PermissionDeniedError):
        return HTTPException(
            status_code=403,
            detail={
                "error_code": "PERMISSION_DENIED",
                "reason_code": exc.decision.reason_code,
                "message": redact_secrets(exc.decision.message),
            },
        )
    if isinstance(exc, VaultApprovalRequiredError):
        return HTTPException(
            status_code=409,
            detail={
                "error_code": "APPROVAL_REQUIRED",
                "action": exc.approval_action,
                "resource": exc.resource,
                "request_fingerprint": exc.request_fingerprint,
                "message": redact_secrets(exc.message),
            },
        )
    if isinstance(exc, VaultError):
        if exc.error_code in {"PERMISSION_DENIED", "ACCESS_DENIED"}:
            status = 403
        elif exc.error_code == "ARTIFACT_NOT_FOUND":
            status = 404
        elif exc.error_code == "ARTIFACT_UNAVAILABLE":
            status = 410
        elif exc.error_code in {"SHARED_REFERENCE_PROTECTED", "MUST_TRASH_BEFORE_PURGE", "ALREADY_TRASHED", "ALREADY_PURGED", "INVALID_RESTORE_STATE"}:
            status = 409
        else:
            status = 400
        return HTTPException(status_code=status, detail={"error_code": exc.error_code, "message": redact_secrets(exc.message)})
    if isinstance(exc, ApprovalError):
        status = 404 if exc.error_code == "APPROVAL_NOT_FOUND" else (403 if exc.error_code == "UNAUTHORIZED_APPROVER" else 409)
        return HTTPException(status_code=status, detail={"error_code": exc.error_code, "message": redact_secrets(exc.message)})
    if isinstance(exc, TransitionError):
        return HTTPException(status_code=409, detail={"error_code": exc.error_code, "message": redact_secrets(exc.message)})
    if isinstance(exc, (EntityNotFoundError, KeyError)):
        if isinstance(exc, KeyError) and len(exc.args) == 1 and isinstance(exc.args[0], str):
            raw_message = exc.args[0]
        else:
            raw_message = getattr(exc, "message", str(exc))
        return HTTPException(status_code=404, detail={"error_code": "NOT_FOUND", "message": redact_secrets(raw_message)})
    if isinstance(exc, (DuplicateEntityError, StaleStateError)):
        return HTTPException(status_code=409, detail={"error_code": exc.error_code, "message": redact_secrets(exc.message)})
    if isinstance(exc, SecretViolationError):
        return HTTPException(status_code=400, detail={"error_code": exc.error_code, "message": redact_secrets(exc.message)})
    if isinstance(exc, (DepartmentGovernanceError, GovernanceAuditError)):
        return HTTPException(status_code=403, detail={"error_code": "GOVERNANCE_DENIED", "message": redact_secrets(str(exc))})
    if isinstance(exc, (DepartmentBehaviorError, CollaborationError, AgentRegistryError, RepositoryError)):
        code = getattr(exc, "error_code", "DOMAIN_ERROR")
        msg = getattr(exc, "message", str(exc))
        status = 404 if "NOT_FOUND" in code else 409
        return HTTPException(status_code=status, detail={"error_code": code, "message": redact_secrets(msg)})
    if isinstance(exc, ValueError):
        return HTTPException(status_code=422, detail={"error_code": "VALIDATION_ERROR", "message": redact_secrets(str(exc))})
    return HTTPException(status_code=500, detail={"error_code": "INTERNAL_ERROR", "message": redact_secrets(str(exc))})


def execute_governed_action(
    container: Any,
    *,
    auth_context: TrustedAuthContext,
    action: str,
    resource: str,
    task_id: str | None = None,
    run_id: str | None = None,
    parameters: dict[str, Any] | None = None,
    risk_summary: str,
    approval_id: str | None = None,
    action_fn: Callable[[], T],
    timestamp: datetime | None = None,
) -> T:
    """Enforce PermissionManager + single-use ApprovalService gate cleanly around HTTP mutations."""
    ts = timestamp or datetime.now(timezone.utc)
    params = dict(parameters or {})
    decision = container.permission_manager.evaluate_and_audit(
        PolicyRequest(
            auth_context=auth_context,
            action=action,
            resource=resource,
            task_id=task_id,
            run_id=run_id,
            parameters=params,
            approval_id=approval_id,
            correlation_id=f"api-{action}-{resource}",
            timestamp=ts,
        )
    )
    if decision.decision in {"DENY", "ERROR"}:
        raise PermissionDeniedError(decision)

    if decision.decision == "APPROVAL_REQUIRED":
        fingerprint = compute_request_fingerprint(
            action=action,
            resource=resource,
            task_id=task_id,
            run_id=run_id,
            parameters=params,
        )
        if not approval_id:
            existing_pending = next(
                (
                    a
                    for a in container.store.approvals.list_approvals(status="PENDING", task_id=task_id)
                    if a.action == action
                    and a.target_resource == resource
                    and a.request_fingerprint == fingerprint
                ),
                None,
            )
            if existing_pending is None:
                gate_requester = TrustedAuthContext(
                    actor_id="core.governance_gate",
                    actor_kind="runtime_service",
                    auth_source="application_boundary",
                    authenticated=True,
                    allowed_actions=[action],
                    allowed_tools=[],
                )
                existing_pending = container.approval_service.create_approval_request(
                    requester=gate_requester,
                    action=action,
                    target_resource=resource,
                    task_id=task_id,
                    run_id=run_id,
                    request_fingerprint=fingerprint,
                    policy_snapshot=ApprovalPolicyContext(
                        matched_rule_ids=list(decision.matched_rule_ids),
                        rule_versions=dict(decision.rule_versions),
                        reason_code=decision.reason_code,
                    ),
                    risk_summary=f"{risk_summary} (requested by {auth_context.actor_id})",
                    requested_at=ts,
                    correlation_id=f"api-apr-{fingerprint[:12]}",
                )
            raise HTTPException(
                status_code=409,
                detail={
                    "error_code": "APPROVAL_REQUIRED",
                    "approval_id": existing_pending.approval_id,
                    "action": action,
                    "resource": resource,
                    "request_fingerprint": fingerprint,
                    "message": decision.message,
                },
            )
        _, result = container.approval_service.verify_and_consume(
            approval_id,
            expected_action=action,
            expected_resource=resource,
            expected_task_id=task_id,
            expected_run_id=run_id,
            expected_fingerprint=fingerprint,
            timestamp=ts,
            system_deny=decision.system_deny,
            action_fn=action_fn,
            correlation_id=f"api-consume-{approval_id}",
        )
        return result

    return action_fn()


def get_command_service(container: Any) -> ApplicationCommandService:
    """Return command service attached to ApplicationContainer."""
    return container.command_service


def get_read_service(container: Any) -> ApplicationReadService:
    """Return read service attached to ApplicationContainer."""
    return container.read_service
