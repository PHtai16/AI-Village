"""Phase 11.5 / 11.5-J Provider & Engine Connection Management Service."""

from __future__ import annotations

import logging
import threading
import time
from typing import Any, Callable, Iterable, Literal, Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from engines.antigravity.diagnostics import redact_secrets
from engines.connections import (
    ConnectionRegistry,
    CredentialResolver,
    EngineConnectionRef,
    EnvCredentialResolver,
)
from engines.contract import CapabilityName, EngineAdapter, EngineEvent, EngineRequest, EngineResult
from engines.registry import EngineRegistry

logger = logging.getLogger(__name__)

TaskTier = Literal["fast_cheap", "balanced", "deep_reasoning"]
_FAILOVER_ERROR_CODES: frozenset[str] = frozenset({"QUOTA_EXCEEDED", "RATE_LIMITED"})
_FAST_CHEAP_HINTS: tuple[str, ...] = ("flash", "lite", "mini", "haiku", "nano", "8b", "3b", "free", "auto")
_DEEP_REASONING_HINTS: tuple[str, ...] = ("pro", "opus", "reason", "astra", "carbon", "large", "v4-pro")


class ConnectionHealthReport(BaseModel):
    """Truthful non-secret health inspection result for one configured Engine connection."""

    model_config = ConfigDict(extra="forbid")

    connection_id: str = Field(min_length=2, max_length=64)
    provider_id: str = Field(min_length=2, max_length=64)
    adapter_id: str | None = None
    enabled: bool
    adapter_registered: bool
    credential_status: Literal["CONFIGURED", "MISSING", "NOT_REQUIRED", "UNAVAILABLE"]
    cli_available: bool | None = None
    healthy: bool
    detail: str = Field(min_length=1, max_length=500)


@runtime_checkable
class ConnectionPersistencePort(Protocol):
    """Non-secret metadata repository port decoupling ``ProviderManagementService`` from SQLite."""

    def upsert_engine_connection(self, connection: EngineConnectionRef) -> EngineConnectionRef:
        """Persist non-secret EngineConnectionRef metadata."""

    def get_engine_connection(
        self,
        provider_id: str,
        connection_id: str,
    ) -> EngineConnectionRef | None:
        """Fetch persisted EngineConnectionRef by provider and connection ID."""

    def list_engine_connections(
        self,
        *,
        provider_id: str | None = None,
        enabled_only: bool = False,
    ) -> list[EngineConnectionRef]:
        """List persisted EngineConnectionRef records."""

    def set_connection_enabled(
        self,
        provider_id: str,
        connection_id: str,
        enabled: bool,
    ) -> EngineConnectionRef | None:
        """Toggle connection enabled flag cleanly."""


class ProviderManagementService:
    """Synchronizes persisted Engine connections, credential readiness, and capability health."""

    def __init__(
        self,
        *,
        engine_registry: EngineRegistry,
        credential_resolver: CredentialResolver | None = None,
        connection_store: ConnectionPersistencePort | None = None,
    ) -> None:
        """Bind provider manager to EngineRegistry, CredentialResolver, and SQLite port."""
        self._engines = engine_registry
        self._credentials: CredentialResolver = credential_resolver or EnvCredentialResolver()
        self._store = connection_store
        self._cooldown_lock = threading.RLock()
        self._cooldowns: dict[str, float] = {}

    def mark_connection_cooldown(
        self,
        connection_id: str,
        *,
        retry_after_seconds: float | None = None,
        default_seconds: float = 60.0,
    ) -> None:
        """Place ``connection_id`` into a bounded monotonic cooldown after 429 or quota exhaustion."""
        ttl = retry_after_seconds if (retry_after_seconds is not None and retry_after_seconds > 0) else default_seconds
        with self._cooldown_lock:
            self._cooldowns[connection_id] = time.monotonic() + float(ttl)

    def clear_cooldown(self, connection_id: str) -> None:
        """Clear any active cooldown deadline for ``connection_id``."""
        with self._cooldown_lock:
            self._cooldowns.pop(connection_id, None)

    def is_in_cooldown(self, connection_id: str) -> bool:
        """Return True if ``connection_id`` is currently within its cooldown window."""
        now = time.monotonic()
        with self._cooldown_lock:
            deadline = self._cooldowns.get(connection_id)
            if deadline is None:
                return False
            if now >= deadline:
                self._cooldowns.pop(connection_id, None)
                return False
            return True

    @staticmethod
    def is_failover_error_code(error_code: str | None) -> bool:
        """Return True when ``error_code`` indicates temporary rate limit or quota exhaustion."""
        return bool(error_code and error_code in _FAILOVER_ERROR_CODES)

    @staticmethod
    def _tier_rank(conn: EngineConnectionRef, task_tier: TaskTier | None) -> int:
        """Rank connection affinity (lower is better) for the requested complexity tier."""
        if task_tier is None:
            return 0
        model_l = " ".join([conn.default_model_id or "", *conn.enabled_models]).lower()
        if task_tier == "fast_cheap":
            return 0 if any(tok in model_l for tok in _FAST_CHEAP_HINTS) else 1
        if task_tier == "deep_reasoning":
            return 0 if any(tok in model_l for tok in _DEEP_REASONING_HINTS) else 1
        return 0

    @property
    def connections(self) -> ConnectionRegistry:
        """Return active ConnectionRegistry shared with EngineRegistry."""
        return self._engines.connections

    def hydrate_from_store(self) -> list[EngineConnectionRef]:
        """Load persisted non-secret connections from storage into ``ConnectionRegistry``."""
        if self._store is None:
            return self._engines.connections.list_connections()
        persisted = self._store.list_engine_connections()
        for conn in persisted:
            if self._engines.connections.get(conn.connection_id) is None:
                self._engines.connections.register(conn)
        logger.info("Hydrated %d connection definitions into ConnectionRegistry.", len(persisted))
        return persisted

    def register_and_persist_connection(self, connection: EngineConnectionRef) -> EngineConnectionRef:
        """Validate, register in memory, and persist non-secret ``EngineConnectionRef``."""
        saved = (
            self._store.upsert_engine_connection(connection)
            if self._store is not None
            else EngineConnectionRef.model_validate(connection.model_dump())
        )
        with self._engines.connections._lock:
            self._engines.connections._connections[saved.connection_id] = saved
        return saved

    def set_connection_enabled(
        self,
        provider_id: str,
        connection_id: str,
        enabled: bool,
    ) -> EngineConnectionRef | None:
        """Enable or disable a connection persistently and synchronize ``ConnectionRegistry``."""
        updated: EngineConnectionRef | None = None
        if self._store is not None:
            updated = self._store.set_connection_enabled(provider_id, connection_id, enabled)
        existing = self._engines.connections.get(connection_id)
        if updated is None and existing is not None and existing.provider_id == provider_id:
            updated = existing.model_copy(update={"enabled": enabled})
        if updated is not None:
            with self._engines.connections._lock:
                self._engines.connections._connections[updated.connection_id] = updated
        return updated

    def select_connection(
        self,
        *,
        provider_id: str | None = None,
        connection_id: str | None = None,
        required_capabilities: Iterable[CapabilityName] = (),
        task_tier: TaskTier | None = None,
        exclude_connection_ids: Iterable[str] = (),
        respect_cooldown: bool = True,
    ) -> EngineConnectionRef | None:
        """Select highest-priority enabled connection matching provider, capabilities, and tier."""
        excluded = set(exclude_connection_ids)
        if connection_id is not None:
            explicit = self._engines.connections.get(connection_id)
            if explicit is None or not explicit.enabled or connection_id in excluded:
                return None
            if respect_cooldown and self.is_in_cooldown(connection_id):
                return None
            if provider_id is not None and explicit.provider_id != provider_id:
                return None
            return explicit

        chain = self.select_failover_chain(
            provider_id=provider_id,
            task_tier=task_tier,
            required_capabilities=required_capabilities,
            exclude_connection_ids=excluded,
            respect_cooldown=respect_cooldown,
            max_failovers=0,
        )
        return chain[0] if chain else None

    def select_failover_chain(
        self,
        *,
        provider_id: str | None = None,
        task_tier: TaskTier | None = None,
        required_capabilities: Iterable[CapabilityName] = (),
        exclude_connection_ids: Iterable[str] = (),
        respect_cooldown: bool = True,
        max_failovers: int = 2,
        allow_tier_downgrade: bool = True,
    ) -> list[EngineConnectionRef]:
        """Return ordered candidate connections up to ``1 + max_failovers`` skipping cooldowns."""
        excluded = set(exclude_connection_ids)
        req_caps = list(required_capabilities)
        candidates = self._engines.connections.list_connections(
            provider_id=provider_id,
            enabled_only=True,
        )
        eligible: list[tuple[int, int, str, EngineConnectionRef]] = []
        for idx, conn in enumerate(candidates):
            if conn.connection_id in excluded:
                continue
            if respect_cooldown and self.is_in_cooldown(conn.connection_id):
                continue
            adapter = self._resolve_adapter_for_connection(conn)
            if adapter is None:
                continue
            if req_caps:
                caps = adapter.get_capabilities(conn)
                if not all(getattr(caps, cap, "UNSUPPORTED") == "SUPPORTED" for cap in req_caps):
                    continue
            tier_rank = self._tier_rank(conn, task_tier)
            if task_tier == "deep_reasoning" and not allow_tier_downgrade and tier_rank > 0:
                continue
            eligible.append((tier_rank, conn.priority, conn.connection_id, conn))

        eligible.sort(key=lambda row: (row[0], row[1], row[2]))
        limit = max(1, 1 + min(max(0, max_failovers), 2))
        return [row[3] for row in eligible[:limit]]

    def execute_with_failover(
        self,
        request: EngineRequest,
        *,
        task_tier: TaskTier | None = None,
        max_failovers: int = 2,
        allow_tier_downgrade: bool = True,
        has_written_files: bool = False,
        on_event: Callable[[EngineEvent], None] | None = None,
    ) -> tuple[EngineResult, list[dict[str, Any]]]:
        """Execute a request across eligible connections with cooldown + bounded failover (<= 2)."""
        transitions: list[dict[str, Any]] = []
        if request.connection_id is not None:
            explicit = self.select_connection(
                provider_id=request.provider_id,
                connection_id=request.connection_id,
                respect_cooldown=False,
            )
            chain = [explicit] if explicit is not None else []
        else:
            chain = self.select_failover_chain(
                provider_id=request.provider_id,
                task_tier=task_tier,
                required_capabilities=request.capabilities_required,
                max_failovers=max_failovers,
                allow_tier_downgrade=allow_tier_downgrade,
            )

        if not chain:
            raise ValueError("No enabled, adapter-backed EngineConnectionRef available for execution.")

        last_result: EngineResult | None = None
        for attempt_idx, conn in enumerate(chain):
            adapter = self._resolve_adapter_for_connection(conn)
            if adapter is None:
                continue
            req_for_conn = request.model_copy(
                update={
                    "provider_id": conn.provider_id,
                    "adapter_id": adapter.adapter_id,
                    "connection_id": conn.connection_id,
                    "model_id": request.model_id or conn.default_model_id,
                }
            )
            result = adapter.execute(req_for_conn, connection=conn, on_event=on_event)
            last_result = result
            if result.status == "SUCCEEDED":
                return result, transitions

            err_code = result.error.error_code if result.error else None
            if self.is_failover_error_code(err_code):
                self.mark_connection_cooldown(
                    conn.connection_id,
                    retry_after_seconds=result.error.retry_after_seconds if result.error else None,
                )
            if has_written_files or not self.is_failover_error_code(err_code):
                return result, transitions

            if attempt_idx + 1 < len(chain):
                nxt = chain[attempt_idx + 1]
                transitions.append(
                    {
                        "from_connection_id": conn.connection_id,
                        "to_connection_id": nxt.connection_id,
                        "to_provider_id": nxt.provider_id,
                        "error_code": err_code,
                        "attempt": attempt_idx + 1,
                    }
                )

        assert last_result is not None
        meta = dict(last_result.metadata or {})
        meta["reason_code"] = "QUOTA_EXHAUSTED"
        return last_result.model_copy(update={"metadata": meta}), transitions

    def _resolve_adapter_for_connection(self, conn: EngineConnectionRef) -> EngineAdapter | None:
        if conn.adapter_id is not None:
            return self._engines.get_adapter(conn.adapter_id)
        for desc in self._engines.list_adapters():
            if desc["provider_id"] == conn.provider_id:
                return self._engines.get_adapter(desc["adapter_id"])
        return None

    def check_connection_health(self, connection_id: str) -> ConnectionHealthReport | None:
        """Inspect adapter availability and credential configuration honestly without raw secret disclosure."""
        conn = self._engines.connections.get(connection_id)
        if conn is None:
            return None

        adapter = self._resolve_adapter_for_connection(conn)
        adapter_registered = adapter is not None
        adapter_id = adapter.adapter_id if adapter is not None else conn.adapter_id

        cli_available: bool | None = None
        cred_status: str = "UNAVAILABLE"
        healthy = False
        detail = ""

        if adapter is None:
            detail = f"No EngineAdapter registered for provider '{conn.provider_id}'."
            if conn.credential_ref is not None:
                cred_status = (
                    "CONFIGURED" if self._credentials.is_configured(conn.credential_ref) else "MISSING"
                )
        else:
            caps = adapter.get_capabilities(conn)
            if adapter.platform_kind == "agent_execution_platform":
                cli_available = caps.text_generation == "SUPPORTED"
            if conn.credential_ref is not None:
                cred_status = (
                    "CONFIGURED" if self._credentials.is_configured(conn.credential_ref) else "MISSING"
                )
            elif not caps.requires_authentication or adapter.platform_kind == "agent_execution_platform":
                cred_status = "NOT_REQUIRED"
            else:
                cred_status = "MISSING"

            cap_ok = caps.text_generation == "SUPPORTED"
            cred_ok = cred_status in {"CONFIGURED", "NOT_REQUIRED"}
            healthy = conn.enabled and adapter_registered and cap_ok and cred_ok
            if not conn.enabled:
                detail = f"Connection '{conn.connection_id}' is disabled by operator policy."
            elif not cap_ok:
                note = caps.evidence_notes.get("discovery") or "adapter capability unavailable"
                detail = redact_secrets(f"Adapter '{adapter.adapter_id}' unavailable: {note}")
            elif not cred_ok:
                detail = f"Credential handle for connection '{conn.connection_id}' is missing or placeholder."
            else:
                detail = f"Connection '{conn.connection_id}' ({adapter.adapter_id}) ready."

        return ConnectionHealthReport(
            connection_id=conn.connection_id,
            provider_id=conn.provider_id,
            adapter_id=adapter_id,
            enabled=conn.enabled,
            adapter_registered=adapter_registered,
            credential_status=cred_status,  # type: ignore[arg-type]
            cli_available=cli_available,
            healthy=healthy,
            detail=detail,
        )

    def list_connection_health(self) -> list[ConnectionHealthReport]:
        """Return safe health reports for every registered connection ordered by priority."""
        reports: list[ConnectionHealthReport] = []
        for conn in self._engines.connections.list_connections(enabled_only=False):
            rep = self.check_connection_health(conn.connection_id)
            if rep is not None:
                reports.append(rep)
        return reports
