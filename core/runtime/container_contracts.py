"""Pure AST runtime configuration and startup recovery contracts (Phase 11.5)."""

from __future__ import annotations

from datetime import datetime
import os
from pathlib import Path
import sys
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from core.contracts.identifiers import EventId, SnakeId, ensure_not_secret, validate_aware_datetime
from engines.provider_manager import ConnectionHealthReport, ConnectionPersistencePort


def default_workspace_root() -> Path:
    """Return the external production workspace root outside REPO_ROOT and OS temp dirs."""
    override = os.getenv("AI_VILLAGE_WORKSPACE_ROOT")
    if override and override.strip():
        return Path(override.strip()).expanduser()
    if sys.platform == "win32":
        local_app_data = os.getenv("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(local_app_data) / "AI-Village" / "workspaces"
    return Path.home() / ".local" / "share" / "ai-village" / "workspaces"


class ApplicationConfig(BaseModel):
    """Explicit runtime configuration passed to ``build_application_container``."""

    model_config = ConfigDict(extra="forbid")

    db_path: Path
    workspace_root: Path
    output_root: Path
    managed_temp_root: Path
    runtime_dir: Path
    agents_dir: Path | None = None
    default_provider_id: SnakeId = "antigravity"
    default_connection_id: SnakeId = "default_antigravity"
    default_model_id: str | None = Field(default=None, min_length=1, max_length=128)
    default_lease_ttl_seconds: int = Field(default=300, ge=5, le=86400)
    default_step_timeout_seconds: float = Field(default=600.0, gt=0.0, le=3600.0)
    enable_startup_recovery: bool = True
    auto_migrate: bool = True
    register_default_tools: bool = True
    seed_r1_specialists: bool = True
    environment: Literal["production", "test", "development"] = "production"

    @field_validator("default_model_id")
    @classmethod
    def _validate_model_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return ensure_not_secret(value, "default_model_id")


class StartupRecoveryReport(BaseModel):
    """Structured startup recovery summary across all 7 persistence/runtime recovery targets."""

    model_config = ConfigDict(extra="forbid")

    started_at: datetime
    schema_version: int = Field(ge=1)
    hydrated_connections_count: int = Field(default=0, ge=0)
    recovered_task_ids: list[str] = Field(default_factory=list)
    recovered_run_ids: list[str] = Field(default_factory=list)
    expired_lease_ids: list[str] = Field(default_factory=list)
    stale_sessions_closed: list[str] = Field(default_factory=list)
    released_reservation_ids: list[str] = Field(default_factory=list)
    pending_handoff_ids: list[str] = Field(default_factory=list)
    reconciled_handoff_ids: list[str] = Field(default_factory=list)
    incomplete_cleanup_task_ids: list[str] = Field(default_factory=list)
    open_interrupt_ids: list[str] = Field(default_factory=list)
    audit_event_id: EventId | None = None
    notes: list[str] = Field(default_factory=list)

    @field_validator("started_at")
    @classmethod
    def _validate_started_at(cls, value: datetime) -> datetime:
        return validate_aware_datetime(value, "started_at")


__all__ = [
    "ApplicationConfig",
    "ConnectionHealthReport",
    "ConnectionPersistencePort",
    "StartupRecoveryReport",
    "default_workspace_root",
]
