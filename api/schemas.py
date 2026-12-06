"""Phase 12 / P12.01 & P12.03 Pydantic v2 HTTP Request & Response Schemas."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from core.contracts.identifiers import (
    AgentId,
    ArtifactId,
    ConversationId,
    ProjectId,
    RunId,
    ensure_not_secret,
)
from core.contracts.task import TaskPriority, TaskStatus
from core.runtime.pipeline import InterruptActionKind


class CreateProjectRequest(BaseModel):
    """HTTP payload to create or update an organizational Project grouping."""

    model_config = ConfigDict(extra="forbid")

    project_id: ProjectId | None = None
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)

    @field_validator("name", "description")
    @classmethod
    def _validate_safe_text(cls, value: str | None, info: object) -> str | None:
        if value is None:
            return None
        return ensure_not_secret(value, getattr(info, "field_name", "project_field"))


class SubmitTaskHttpRequest(BaseModel):
    """HTTP payload to submit a new Task from Mission Control or Chat."""

    model_config = ConfigDict(extra="forbid")

    prompt: str = Field(min_length=1, max_length=16000)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    conversation_id: ConversationId | None = None
    project_id: ProjectId | None = None
    priority: TaskPriority = "NORMAL"
    acceptance_criteria: list[str] = Field(default_factory=list, max_length=50)
    input_references: list[str] = Field(default_factory=list, max_length=64)
    skills: list[str] = Field(default_factory=list, max_length=12)
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=128)
    execute_mode: Literal["queue", "sync", "background"] = "background"
    auto_plan: bool = True
    orchestration_mode: Literal["auto", "fast", "team"] = "auto"

    @field_validator("prompt", "idempotency_key")
    @classmethod
    def _validate_safe_text(cls, value: str | None, info: object) -> str | None:
        if value is None:
            return None
        return ensure_not_secret(value, getattr(info, "field_name", "task_field"))


class ChatMessageHttpRequest(BaseModel):
    """HTTP payload for sending a user message in Master Chat."""

    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=16000)
    conversation_id: ConversationId | None = None
    project_id: ProjectId | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    priority: TaskPriority = "NORMAL"
    input_references: list[str] = Field(default_factory=list, max_length=64)
    skills: list[str] = Field(default_factory=list, max_length=12)
    execute_mode: Literal["queue", "sync", "background"] = "background"
    auto_plan: bool = True
    orchestration_mode: Literal["auto", "fast", "team"] = "auto"

    @field_validator("message")
    @classmethod
    def _validate_msg(cls, value: str) -> str:
        return ensure_not_secret(value, "message")


class TransitionTaskHttpRequest(BaseModel):
    """HTTP payload for guarded Kanban / Dashboard task state transition."""

    model_config = ConfigDict(extra="forbid")

    target_status: TaskStatus
    reason: str = Field(min_length=3, max_length=500)
    approval_id: str | None = None

    @field_validator("reason")
    @classmethod
    def _validate_reason(cls, value: str) -> str:
        return ensure_not_secret(value, "reason")


class ResolveTaskIncidentHttpRequest(BaseModel):
    """HTTP payload to mark a historical FAILED task incident resolved without deleting history."""

    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=1, max_length=500)
    superseded_by_task_id: str | None = Field(default=None, min_length=1, max_length=128)

    @field_validator("reason")
    @classmethod
    def _validate_reason(cls, value: str) -> str:
        return ensure_not_secret(value, "reason")


class InterruptTaskHttpRequest(BaseModel):
    """HTTP payload for Pause, Resume, Cancel, Replan, Reassign, or Block interrupt."""

    model_config = ConfigDict(extra="forbid")

    action: InterruptActionKind
    run_id: RunId | None = None
    conversation_id: ConversationId | None = None
    reason: str = Field(min_length=3, max_length=1000)
    approval_id: str | None = None
    target_agent_id: AgentId | None = None
    idempotency_key: str | None = None
    auto_execute: bool = True

    @field_validator("reason")
    @classmethod
    def _validate_reason(cls, value: str) -> str:
        return ensure_not_secret(value, "reason")


class DecideApprovalHttpRequest(BaseModel):
    """HTTP payload to approve or reject a PENDING ApprovalRequest."""

    model_config = ConfigDict(extra="forbid")

    decision: Literal["APPROVED", "REJECTED"]
    reason: str = Field(min_length=3, max_length=1000)
    auto_execute: bool = True

    @field_validator("reason")
    @classmethod
    def _validate_reason(cls, value: str) -> str:
        return ensure_not_secret(value, "reason")


class CreateConnectionHttpRequest(BaseModel):
    """HTTP payload for registering an Engine Connection via Provider Manager (never echoes raw secrets)."""

    model_config = ConfigDict(extra="forbid")

    provider_id: str = Field(min_length=2, max_length=64)
    connection_id: str = Field(min_length=2, max_length=64)
    adapter_id: str | None = None
    display_name: str | None = Field(default=None, max_length=120)
    project_ref: str | None = Field(default=None, max_length=128)
    account_ref: str | None = Field(default=None, max_length=128)
    endpoint_url: str | None = Field(default=None, max_length=512)
    default_model_id: str | None = Field(default=None, max_length=128)
    enabled_models: list[str] = Field(default_factory=list, max_length=100)
    enabled: bool = True
    priority: int = Field(default=100, ge=0, le=10000)
    quota_scope_note: Literal["unknown", "project_shared", "account_shared", "connection_scoped"] = "unknown"
    env_var_name: str | None = Field(default=None, max_length=64)
    api_key: str | None = Field(default=None, max_length=512)
    storage_mode: Literal["env_file", "memory_only"] = "env_file"
    approval_id: str | None = None


class UpdateConnectionHttpRequest(BaseModel):
    """HTTP payload for updating connection metadata, enabled state, or rotating key."""

    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, max_length=120)
    endpoint_url: str | None = Field(default=None, max_length=512)
    default_model_id: str | None = Field(default=None, max_length=128)
    enabled_models: list[str] | None = Field(default=None, max_length=100)
    enabled: bool | None = None
    priority: int | None = Field(default=None, ge=0, le=10000)
    quota_scope_note: Literal["unknown", "project_shared", "account_shared", "connection_scoped"] | None = None
    env_var_name: str | None = Field(default=None, max_length=64)
    api_key: str | None = Field(default=None, max_length=512)
    storage_mode: Literal["env_file", "memory_only"] = "env_file"
    approval_id: str | None = None


class DiscoverModelsHttpRequest(BaseModel):
    """HTTP payload requesting live model discovery against a provider's `/models` API."""

    model_config = ConfigDict(extra="forbid")

    provider_id: str = Field(min_length=1, max_length=64)
    connection_id: str | None = Field(default=None, max_length=64)
    endpoint_url: str | None = Field(default=None, max_length=512)
    env_var_name: str | None = Field(default=None, max_length=64)
    api_key: str | None = Field(default=None, max_length=512)


class CreateWorktreeHttpRequest(BaseModel):
    """HTTP payload creating an isolated Git worktree for governed self-healing or coding."""

    model_config = ConfigDict(extra="forbid")

    task_id: str = Field(min_length=1, max_length=64)
    step_id: str = Field(min_length=1, max_length=64)
    base_ref: str = Field(default="HEAD", min_length=1, max_length=128)
    require_clean: bool = False


class MergeWorktreeHttpRequest(BaseModel):
    """HTTP payload verifying and merging a governed self-healing worktree after approval."""

    model_config = ConfigDict(extra="forbid")

    commit_message: str = Field(min_length=5, max_length=200)
    pytest_targets: list[str] = Field(default_factory=list, max_length=20)
    run_ui_build: bool = False
    approval_id: str | None = None


class CompareArtifactsHttpRequest(BaseModel):
    """HTTP payload requesting deterministic comparison between two Artifact IDs."""

    model_config = ConfigDict(extra="forbid")

    left_artifact_id: ArtifactId
    right_artifact_id: ArtifactId


class TrashActionHttpRequest(BaseModel):
    """HTTP payload for soft-trash or permanent purge operations."""

    model_config = ConfigDict(extra="forbid")

    reason: str = Field(default="Operator action via Mission Control", min_length=3, max_length=500)
    approval_id: str | None = None


class BulkTrashHttpRequest(BaseModel):
    """HTTP payload for bulk soft-trash or permanent purge with explicit confirmation."""

    model_config = ConfigDict(extra="forbid")

    artifact_ids: list[ArtifactId] = Field(min_length=1, max_length=100)
    action: Literal["trash", "restore", "purge"] = "trash"
    reason: str = Field(default="Operator bulk action", min_length=3, max_length=500)
    confirm_permanent: bool = False
    approval_id: str | None = None


class UpdateSettingsHttpRequest(BaseModel):
    """HTTP payload for updating non-secret Mission Control settings under Governance."""

    model_config = ConfigDict(extra="forbid")

    updates: dict[str, Any] = Field(min_length=1, max_length=50)
    approval_id: str | None = None
