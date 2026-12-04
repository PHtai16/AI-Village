"""Phase 11.5 / 11.5-J Provider & Engine Connection Management Service."""

from __future__ import annotations

import logging
from typing import Iterable, Literal, Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from engines.antigravity.diagnostics import redact_secrets
from engines.connections import (
    ConnectionRegistry,
    CredentialResolver,
    EngineConnectionRef,
    EnvCredentialResolver,
)
from engines.contract import CapabilityName, EngineAdapter
from engines.registry import EngineRegistry

logger = logging.getLogger(__name__)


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
    ) -> EngineConnectionRef | None:
        """Select highest-priority enabled connection matching provider & required capabilities."""
        if connection_id is not None:
            explicit = self._engines.connections.get(connection_id)
            if explicit is None or not explicit.enabled:
                return None
            if provider_id is not None and explicit.provider_id != provider_id:
                return None
            return explicit

        req_caps = list(required_capabilities)
        candidates = self._engines.connections.list_connections(
            provider_id=provider_id,
            enabled_only=True,
        )
        for conn in candidates:
            adapter = self._resolve_adapter_for_connection(conn)
            if adapter is None:
                continue
            if not req_caps:
                return conn
            caps = adapter.get_capabilities(conn)
            if all(getattr(caps, cap, "UNSUPPORTED") == "SUPPORTED" for cap in req_caps):
                return conn
        return None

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
