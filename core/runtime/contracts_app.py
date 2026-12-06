"""Phase 11.5 / 11.5-K API-ready Pydantic v2 DTO contracts for all 11 Command & Query groups."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from core.contracts.artifact import ArtifactVerificationStatus
from core.contracts.identifiers import (
    AgentId,
    ArtifactId,
    CleanupId,
    ConversationId,
    IncidentId,
    IntakeId,
    InterruptId,
    LeaseId,
    ProcessHandoffId,
    ProjectId,
    RunId,
    SessionId,
    TaskId,
    ensure_not_secret,
    validate_aware_datetime,
)
from core.contracts.run import RunStatus, RunTelemetryRef
from core.contracts.task import TaskPriority, TaskStatus
from core.events.projections import TimelineEntry
from core.governance.models import TrustedAuthContext
from core.orchestration.planning_models import PlanId
from core.orchestration.team_models import TeamProposalId
from core.runtime.pipeline import InterruptActionKind
from engines.antigravity.diagnostics import redact_secrets


def _scrub(value: str | None) -> str | None:
    if value is None:
        return None
    return redact_secrets(value)


class SubmitTaskCommand(BaseModel):
    """Command input for Submit Task endpoint/facade."""

    model_config = ConfigDict(extra="forbid")

    prompt: str = Field(min_length=1, max_length=16000)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    conversation_id: ConversationId | None = None
    project_id: ProjectId | None = None
    priority: TaskPriority = "NORMAL"
    acceptance_criteria: list[str] = Field(default_factory=list, max_length=50)
    input_references: list[str] = Field(default_factory=list, max_length=64)
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=128)
    idempotency_scope: str = Field(default="user_intake", min_length=1, max_length=64)
    correlation_id: str | None = Field(default=None, min_length=1, max_length=80)
    execute_immediately: bool = False
    auto_plan: bool = False
    orchestration_mode: Literal["auto", "fast", "team"] = "auto"
    auth_context: TrustedAuthContext
    timestamp: datetime | None = None

    @field_validator("prompt", "idempotency_key", "correlation_id")
    @classmethod
    def _validate_safe_text(cls, value: str | None, info: object) -> str | None:
        if value is None:
            return None
        return ensure_not_secret(value, getattr(info, "field_name", "submit_field"))


class SubmitTaskResponse(BaseModel):
    """Structured Submit Task output DTO."""

    model_config = ConfigDict(extra="forbid")

    task_id: TaskId
    intake_id: IntakeId | None = None
    conversation_id: ConversationId | None = None
    status: TaskStatus
    run_id: RunId | None = None
    classification: str = "QUEUED"
    idempotent_replay: bool = False
    correlation_id: str


class GetTaskQuery(BaseModel):
    """Query parameters for retrieving one Task snapshot."""

    model_config = ConfigDict(extra="forbid")

    task_id: TaskId
    auth_context: TrustedAuthContext


class TaskDetailDTO(BaseModel):
    """Read model aggregating Task, active plan/team, exact checklist counts, and artifacts."""

    model_config = ConfigDict(extra="forbid")

    task_id: TaskId
    title: str
    description: str
    status: TaskStatus
    priority: TaskPriority
    project_id: ProjectId | None = None
    active_run_id: RunId | None = None
    plan_id: PlanId | None = None
    team_proposal_id: TeamProposalId | None = None
    assigned_agent_ids: list[AgentId] = Field(default_factory=list)
    checklist_completed_count: int = Field(ge=0)
    checklist_total_count: int = Field(ge=0)
    artifact_ids: list[ArtifactId] = Field(default_factory=list)
    metadata: dict[str, str | int | float | bool | None] = Field(default_factory=dict)
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @field_validator("title", "description")
    @classmethod
    def _scrub_text(cls, value: str) -> str:
        return redact_secrets(value)


class ListTasksQuery(BaseModel):
    """Filter and pagination parameters for List Tasks."""

    model_config = ConfigDict(extra="forbid")

    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    project_id: ProjectId | None = None
    conversation_id: ConversationId | None = None
    offset: int = Field(default=0, ge=0, le=100000)
    limit: int = Field(default=50, ge=1, le=500)
    auth_context: TrustedAuthContext


class TaskSummaryDTO(BaseModel):
    """Lightweight paginated Task summary item."""

    model_config = ConfigDict(extra="forbid")

    task_id: TaskId
    title: str
    status: TaskStatus
    priority: TaskPriority
    project_id: ProjectId | None = None
    active_run_id: RunId | None = None
    assigned_agent_ids: list[AgentId] = Field(default_factory=list)
    incident_resolved: bool = False
    created_at: datetime | None = None
    updated_at: datetime | None = None


class TaskListPageDTO(BaseModel):
    """Deterministic paginated Task listing DTO."""

    model_config = ConfigDict(extra="forbid")

    items: list[TaskSummaryDTO] = Field(default_factory=list)
    total: int = Field(ge=0)
    offset: int = Field(ge=0)
    limit: int = Field(ge=1)


class GetTaskTimelineQuery(BaseModel):
    """Query parameters for Task Activity Timeline."""

    model_config = ConfigDict(extra="forbid")

    task_id: TaskId
    after_sequence: int = Field(default=0, ge=0)
    limit: int = Field(default=200, ge=1, le=1000)
    auth_context: TrustedAuthContext


class TaskTimelineDTO(BaseModel):
    """Ordered secret-scrubbed Activity Timeline DTO."""

    model_config = ConfigDict(extra="forbid")

    task_id: TaskId
    entries: list[TimelineEntry] = Field(default_factory=list)
    total_entries: int = Field(ge=0)
    next_sequence_number: int | None = None


class GetRunQuery(BaseModel):
    """Query parameters for one Run snapshot."""

    model_config = ConfigDict(extra="forbid")

    run_id: RunId
    auth_context: TrustedAuthContext


class RunLeaseSummaryDTO(BaseModel):
    """Safe Scheduler lease summary omitting internal owner secrets."""

    model_config = ConfigDict(extra="forbid")

    lease_id: LeaseId
    state: str
    worker_id: str
    fencing_token: int = Field(ge=1)
    expires_at: datetime
    last_heartbeat_at: datetime | None = None


class RunDetailDTO(BaseModel):
    """Run state DTO separating technical timestamps, scrubbed error ref, and lease summary."""

    model_config = ConfigDict(extra="forbid")

    run_id: RunId
    task_id: TaskId
    status: RunStatus
    runtime_id: str
    correlation_id: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    error_code: str | None = None
    error_message: str | None = None
    error_retryable: bool | None = None
    lease: RunLeaseSummaryDTO | None = None
    telemetry: RunTelemetryRef | None = None

    @field_validator("error_message")
    @classmethod
    def _scrub_err(cls, value: str | None) -> str | None:
        return _scrub(value)


class ResolveTaskIncidentCommand(BaseModel):
    """Command input for marking a historical FAILED task incident resolved without deleting history."""

    model_config = ConfigDict(extra="forbid")

    task_id: TaskId
    reason: str = Field(min_length=1, max_length=500)
    superseded_by_task_id: TaskId | None = None
    auth_context: TrustedAuthContext
    timestamp: datetime | None = None
    correlation_id: str | None = None

    @field_validator("timestamp")
    @classmethod
    def _validate_optional_ts(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        return validate_aware_datetime(value, "timestamp")


class ResolveTaskIncidentResponse(BaseModel):
    """Outcome DTO returned after resolving an incident on a historical FAILED task."""

    model_config = ConfigDict(extra="forbid")

    task_id: TaskId
    status: TaskStatus
    incident_resolved: bool
    resolution_reason: str
    resolved_by: str
    resolved_at: str
    superseded_by_task_id: TaskId | None = None
    audit_event_id: str
    already_resolved: bool = False


class GetWorkerStatusQuery(BaseModel):
    """Query parameters for Get Worker Status separating Registry from live Session."""

    model_config = ConfigDict(extra="forbid")

    agent_id: AgentId
    task_id: TaskId | None = None
    auth_context: TrustedAuthContext


class WorkerStatusDTO(BaseModel):
    """Worker read model omitting credential_ref and raw internal tool/FS grants."""

    model_config = ConfigDict(extra="forbid")

    agent_id: AgentId
    name: str
    role: str
    department: str
    system_role: str
    registration_status: str
    active_revision: int = Field(ge=1)
    provider_id: str
    model_id: str | None = None
    runtime_session_id: SessionId | None = None
    runtime_session_status: str | None = None
    assigned_task_id: TaskId | None = None
    assigned_step_id: str | None = None
    reconciliation_required: bool = False


class RequestInterruptCommand(BaseModel):
    """Command input for Request Interrupt endpoint/facade."""

    model_config = ConfigDict(extra="forbid")

    action: InterruptActionKind
    task_id: TaskId
    run_id: RunId | None = None
    conversation_id: ConversationId | None = None
    reason: str = Field(min_length=3, max_length=1000)
    approval_id: str | None = None
    target_agent_id: AgentId | None = None
    idempotency_key: str | None = None
    auth_context: TrustedAuthContext
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def _validate_ts(cls, value: datetime) -> datetime:
        return validate_aware_datetime(value, "timestamp")


class RequestInterruptResponse(BaseModel):
    """Immediate/confirmed interrupt outcome DTO."""

    model_config = ConfigDict(extra="forbid")

    interrupt_id: InterruptId
    incident_id: IncidentId
    action: InterruptActionKind
    status: Literal["ACCEPTED", "APPLYING", "CONFIRMED", "DEDUPLICATED", "REJECTED"]
    task_id: TaskId
    run_id: RunId | None = None
    task_status: TaskStatus
    run_status: RunStatus | None = None
    pause_kind: str | None = None
    resumable: bool = False
    cancel_confirmed: bool = False
    deduplicated: bool = False
    message: str


class GetResourceUsageQuery(BaseModel):
    """Query parameters for Task Resource Usage."""

    model_config = ConfigDict(extra="forbid")

    task_id: TaskId
    auth_context: TrustedAuthContext
    timestamp: datetime | None = None


class ResourceLedgerItemDTO(BaseModel):
    """Safe single ledger entry summary preserving None telemetry."""

    model_config = ConfigDict(extra="forbid")

    ledger_entry_id: str
    run_id: RunId | None = None
    agent_id: AgentId | None = None
    provider_id: str
    duration_ms: int | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    estimated_cost_usd: float | None = None
    actual_cost_usd: float | None = None
    token_usage_status: str
    cost_source: str
    timestamp: datetime


class ResourceUsageDTO(BaseModel):
    """5-source truthful usage & reservation DTO keeping unavailable metrics strictly None."""

    model_config = ConfigDict(extra="forbid")

    task_id: TaskId
    project_id: ProjectId | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    thinking_tokens: int | None = None
    cached_tokens: int | None = None
    total_tokens: int | None = None
    estimated_cost_usd: float | None = None
    actual_cost_usd: float | None = None
    telemetry_status: str
    cost_source: str
    ledger_entry_count: int = Field(ge=0)
    active_reservations_count: int = Field(ge=0)
    reserved_cost_usd: float | None = None
    entries: list[ResourceLedgerItemDTO] = Field(default_factory=list)


class GetArtifactQuery(BaseModel):
    """Query parameters for Artifact metadata."""

    model_config = ConfigDict(extra="forbid")

    artifact_id: ArtifactId
    auth_context: TrustedAuthContext
    timestamp: datetime | None = None


class ArtifactDetailDTO(BaseModel):
    """Verified Vault Artifact DTO with SHA-256, SemVer, and verification status."""

    model_config = ConfigDict(extra="forbid")

    artifact_id: ArtifactId
    logical_key: str
    version: str
    version_number: int = Field(ge=1)
    task_id: TaskId
    run_id: RunId | None = None
    owner_agent_id: AgentId
    relative_path: str
    sha256: str
    size_bytes: int = Field(ge=0)
    content_type: str
    verification_status: ArtifactVerificationStatus
    evidence_reference: str | None = None
    lifecycle_status: str
    created_at: datetime


class GetQaResultQuery(BaseModel):
    """Query parameters for Task QA Results."""

    model_config = ConfigDict(extra="forbid")

    task_id: TaskId
    auth_context: TrustedAuthContext
    timestamp: datetime | None = None


class QaEvidenceItemDTO(BaseModel):
    """Safe QA evidence record summary."""

    model_config = ConfigDict(extra="forbid")

    evidence_id: str
    evidence_kind: str
    artifact_id: ArtifactId | None = None
    created_by: str
    verification_status: str | None = None
    summary: str
    created_at: datetime


class QaResultDTO(BaseModel):
    """Consolidated QA verification outcome DTO."""

    model_config = ConfigDict(extra="forbid")

    task_id: TaskId
    overall_verdict: Literal["VERIFIED_PASS", "VERIFIED_FAIL", "UNVERIFIED"]
    verified_artifact_ids: list[ArtifactId] = Field(default_factory=list)
    failed_artifact_ids: list[ArtifactId] = Field(default_factory=list)
    evidence_records: list[QaEvidenceItemDTO] = Field(default_factory=list)


class GetProcessHandoffStatusQuery(BaseModel):
    """Query parameters for Post-Task Cleanup & Process Handoff linkage."""

    model_config = ConfigDict(extra="forbid")

    task_id: TaskId
    auth_context: TrustedAuthContext


class ProcessHandoffItemDTO(BaseModel):
    """Single immutable handoff merged truthfully with retrospective/reconciliation link."""

    model_config = ConfigDict(extra="forbid")

    handoff_id: ProcessHandoffId
    cleanup_id: CleanupId
    run_id: RunId | None = None
    raw_handoff_status: str
    effective_status: Literal["DELIVERED_TO_PROCESS", "PENDING_PROCESS_LINK", "RECONCILIATION_FAILED"]
    retrospective_id: str | None = None
    reconciled_at: datetime | None = None
    created_at: datetime


class ProcessHandoffStatusDTO(BaseModel):
    """Consolidated Process Handoff DTO read directly from durable tables."""

    model_config = ConfigDict(extra="forbid")

    task_id: TaskId
    handoffs: list[ProcessHandoffItemDTO] = Field(default_factory=list)
    retrospective_id: str | None = None
    retrospective_status: Literal["DELIVERED_TO_PROCESS", "PENDING_PROCESS_LINK", "NONE"] = "NONE"


class ProjectSummaryDTO(BaseModel):
    """Organizational Project grouping summary."""

    model_config = ConfigDict(extra="forbid")

    project_id: ProjectId
    name: str | None = None
    description: str | None = None
    task_count: int = Field(default=0, ge=0)


class ChecklistItemDTO(BaseModel):
    """Single Task checklist step DTO without fabricated percentage."""

    model_config = ConfigDict(extra="forbid")

    checklist_item_id: str
    task_id: TaskId
    title: str
    description: str | None = None
    assigned_agent_id: AgentId | None = None
    department: str | None = None
    agent_skills: list[str] = Field(default_factory=list)
    status: str
    order_index: int = Field(ge=0)
    evidence_reference: str | None = None
    created_at: datetime | None = None
    completed_at: datetime | None = None


class TaskChecklistDTO(BaseModel):
    """Task checklist board DTO showing exact integer counts (no guessed %)."""

    model_config = ConfigDict(extra="forbid")

    task_id: TaskId
    completed_count: int = Field(ge=0)
    total_count: int = Field(ge=0)
    items: list[ChecklistItemDTO] = Field(default_factory=list)


class TaskTimingDTO(BaseModel):
    """Truthful Task execution timing computed solely from persisted timestamps and EventJournal."""

    model_config = ConfigDict(extra="forbid")

    task_id: TaskId
    status: TaskStatus
    created_at: datetime | None = None
    started_at: datetime | None = None
    updated_at: datetime | None = None
    finished_at: datetime | None = None
    elapsed_ms: int | None = None
    waiting_approval_ms: int = Field(default=0, ge=0)
    blocked_ms: int = Field(default=0, ge=0)
    is_running: bool = False
    is_terminal: bool = False


class NotificationItemDTO(BaseModel):
    """Read-only system/task notification item with read-state and deep-link."""

    model_config = ConfigDict(extra="forbid")

    notification_id: str
    task_id: TaskId | None = None
    run_id: RunId | None = None
    event_id: str
    severity: Literal["INFO", "WARNING", "ERROR", "CRITICAL"]
    notification_type: str
    read: bool = False
    read_at: datetime | None = None
    target_path: str
    created_at: datetime


class ActionInboxItemDTO(BaseModel):
    """Operator-decision item strictly separated from read-only notifications."""

    model_config = ConfigDict(extra="forbid")

    item_id: str
    kind: Literal["APPROVAL", "CLARIFICATION", "QA_FAILURE", "BLOCKED_TASK", "CONFIG_ISSUE"]
    title: str
    summary: str
    severity: Literal["INFO", "WARNING", "ERROR", "CRITICAL"]
    task_id: TaskId | None = None
    run_id: RunId | None = None
    target_id: str
    target_path: str
    required_action: str
    created_at: datetime

    @field_validator("title", "summary")
    @classmethod
    def _scrub_inbox(cls, value: str) -> str:
        return redact_secrets(value)


class ApprovalItemDTO(BaseModel):
    """Human Approval Gate item DTO without raw policy internals."""

    model_config = ConfigDict(extra="forbid")

    approval_id: str
    requester_id: str
    requester_kind: str
    action: str
    target_resource: str
    task_id: TaskId | None = None
    run_id: RunId | None = None
    risk_summary: str
    status: Literal["PENDING", "APPROVED", "REJECTED", "EXPIRED", "CONSUMED"]
    requested_at: datetime
    expires_at: datetime | None = None
    decided_at: datetime | None = None
    decided_by: str | None = None
    decision_reason: str | None = None
    consumed_at: datetime | None = None


class DepartmentSummaryDTO(BaseModel):
    """Department manifest summary without implying automatic tool grants."""

    model_config = ConfigDict(extra="forbid")

    department_id: str
    name: str
    description: str
    purpose: str
    status: str
    supported_capabilities: list[str] = Field(default_factory=list)
    agent_ids: list[AgentId] = Field(default_factory=list)


class AgentExplorerItemDTO(BaseModel):
    """Agent explorer DTO strictly separating static Registry from live runtime Session."""

    model_config = ConfigDict(extra="forbid")

    agent_id: AgentId
    name: str
    role: str
    department: str
    system_role: str
    description: str
    capabilities: list[str] = Field(default_factory=list)
    registration_status: str
    active_revision: int = Field(ge=1)
    provider_id: str
    model_id: str | None = None
    connection_id: str | None = None
    runtime_session_id: SessionId | None = None
    runtime_session_status: str | None = None
    assigned_task_id: TaskId | None = None
    reconciliation_required: bool = False


class MeetingTurnDTO(BaseModel):
    """Structured meeting turn DTO."""

    model_config = ConfigDict(extra="forbid")

    turn_id: str
    speaker_agent_id: AgentId
    kind: str
    round_number: int = Field(ge=1)
    content: str
    evidence_refs: list[str] = Field(default_factory=list)
    created_at: datetime

    @field_validator("content")
    @classmethod
    def _scrub_turn(cls, value: str) -> str:
        return redact_secrets(value)


class MeetingDecisionDTO(BaseModel):
    """Master decision recorded in a real meeting."""

    model_config = ConfigDict(extra="forbid")

    decision_id: str
    decided_by: AgentId
    summary: str
    rationale: str
    action_items: list[str] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)
    created_at: datetime


class MeetingConflictDTO(BaseModel):
    """Structured conflict record linked to a Task/Run."""

    model_config = ConfigDict(extra="forbid")

    conflict_id: str
    conflict_type: str
    status: str
    summary: str
    detected_at: datetime


class MeetingSummaryDTO(BaseModel):
    """Summary of one persisted Meeting."""

    model_config = ConfigDict(extra="forbid")

    meeting_id: str
    task_id: TaskId
    run_id: RunId | None = None
    topic: str
    status: str
    participant_ids: list[AgentId] = Field(default_factory=list)
    turn_count: int = Field(ge=0)
    decision_count: int = Field(ge=0)
    created_at: datetime
    updated_at: datetime | None = None


class MeetingDetailDTO(BaseModel):
    """Detailed real meeting transcript, objections, decisions, and conflicts."""

    model_config = ConfigDict(extra="forbid")

    meeting_id: str
    task_id: TaskId
    run_id: RunId | None = None
    topic: str
    agenda: list[str] = Field(default_factory=list)
    status: str
    participants: list[dict[str, object]] = Field(default_factory=list)
    turns: list[MeetingTurnDTO] = Field(default_factory=list)
    decisions: list[MeetingDecisionDTO] = Field(default_factory=list)
    conflicts: list[MeetingConflictDTO] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime | None = None


class SchedulerSnapshotDTO(BaseModel):
    """Scheduler queue, active leases, quota buckets, and scheduled tasks snapshot."""

    model_config = ConfigDict(extra="forbid")

    scheduler_active: bool = True
    buckets: list[dict[str, object]] = Field(default_factory=list)
    queue_entries: list[dict[str, object]] = Field(default_factory=list)
    active_leases: list[RunLeaseSummaryDTO] = Field(default_factory=list)
    schedules: list[dict[str, object]] = Field(default_factory=list)


class ResourceBreakdownItemDTO(BaseModel):
    """Truthful aggregated usage breakdown by provider/connection preserving None."""

    model_config = ConfigDict(extra="forbid")

    provider_id: str
    connection_id: str | None = None
    model_id: str | None = None
    entry_count: int = Field(ge=0)
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    estimated_cost_usd: float | None = None
    actual_cost_usd: float | None = None
    telemetry_status: str
    cost_source: str


class SystemResourceSummaryDTO(BaseModel):
    """System-wide truthful resource usage, breakdown, reservations, and alerts."""

    model_config = ConfigDict(extra="forbid")

    task_id: TaskId | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    thinking_tokens: int | None = None
    cached_tokens: int | None = None
    total_tokens: int | None = None
    estimated_cost_usd: float | None = None
    actual_cost_usd: float | None = None
    telemetry_status: str
    cost_source: str
    ledger_entry_count: int = Field(ge=0)
    active_reservations_count: int = Field(ge=0)
    reserved_cost_usd: float | None = None
    by_provider: list[ResourceBreakdownItemDTO] = Field(default_factory=list)
    alerts: list[dict[str, object]] = Field(default_factory=list)
    entries: list[ResourceLedgerItemDTO] = Field(default_factory=list)


class EngineStatusItemDTO(BaseModel):
    """Truthful Engine / Provider / Session health status without fake Online claims."""

    model_config = ConfigDict(extra="forbid")

    connection_id: str
    provider_id: str
    adapter_id: str | None = None
    status: Literal[
        "CONFIGURED_NOT_CHECKED",
        "VERIFIED_AVAILABLE",
        "DEGRADED",
        "DISCONNECTED",
        "UNAVAILABLE",
    ]
    enabled: bool
    active_sessions: int = Field(default=0, ge=0)
    cli_available: bool | None = None
    credential_status: str
    detail: str
    checked_at: datetime | None = None


class ProviderConnectionSafeDTO(BaseModel):
    """Browser-safe Engine Connection DTO strictly omitting credential_ref and raw keys."""

    model_config = ConfigDict(extra="forbid")

    connection_id: str
    provider_id: str
    adapter_id: str | None = None
    display_name: str | None = None
    endpoint_url: str | None = None
    default_model_id: str | None = None
    enabled_models: list[str] = Field(default_factory=list)
    enabled: bool
    priority: int = Field(ge=0)
    quota_scope_note: str
    credential_status: Literal["CONFIGURED", "MISSING", "NOT_REQUIRED", "UNAVAILABLE"]
    storage_kind: Literal["env_var", "memory_only", "not_required"] = "not_required"
    masked_identifier: str
    healthy: bool | None = None
    detail: str


class SkillSummaryDTO(BaseModel):
    """Skill Library entry DTO showing lifecycle state, version, and benchmark/review status."""

    model_config = ConfigDict(extra="forbid")

    skill_id: str
    name: str
    version: str
    category: str
    status: str
    is_active_pointer: bool = False
    description: str
    updated_at: datetime | None = None


class TrashItemDTO(BaseModel):
    """Trash & Restore item DTO exposing shared-task protection references."""

    model_config = ConfigDict(extra="forbid")

    artifact_id: ArtifactId
    logical_key: str
    version: str
    task_id: TaskId
    relative_path: str
    size_bytes: int = Field(ge=0)
    sha256: str
    trashed_at: datetime | None = None
    trashed_by: str | None = None
    trash_reason: str | None = None
    referencing_task_ids: list[TaskId] = Field(default_factory=list)
    shared_with_other_tasks: bool = False


class GlobalSearchHitDTO(BaseModel):
    """Permission-filtered global search result item with deep-link path."""

    model_config = ConfigDict(extra="forbid")

    entity_type: Literal["project", "task", "run", "agent", "artifact", "meeting", "skill"]
    entity_id: str
    title: str
    subtitle: str
    status: str | None = None
    target_path: str


class GlobalSearchResponseDTO(BaseModel):
    """Global search results container."""

    model_config = ConfigDict(extra="forbid")

    query: str
    total: int = Field(ge=0)
    hits: list[GlobalSearchHitDTO] = Field(default_factory=list)


class SystemSettingsDTO(BaseModel):
    """Persisted non-secret Mission Control settings & Governance policy snapshot."""

    model_config = ConfigDict(extra="forbid")

    default_provider_id: str
    default_connection_id: str
    default_model_id: str | None = None
    preferences: dict[str, object] = Field(default_factory=dict)
    governance_protected_actions: list[str] = Field(default_factory=list)


class MissionControlOverviewDTO(BaseModel):
    """Unified Mission Control Home read model aggregating all 7 priority sections."""

    model_config = ConfigDict(extra="forbid")

    active_tasks: int = Field(ge=0)
    queued_tasks: int = Field(ge=0)
    waiting_approval_tasks: int = Field(ge=0)
    blocked_tasks: int = Field(ge=0)
    failed_tasks: int = Field(ge=0)
    open_failed_tasks: int = Field(default=0, ge=0)
    resolved_failed_tasks: int = Field(default=0, ge=0)
    completed_tasks: int = Field(ge=0)
    total_tasks: int = Field(ge=0)
    active_agents_count: int = Field(ge=0)
    registered_agents_count: int = Field(ge=0)
    open_sessions_count: int = Field(ge=0)
    pending_approvals_count: int = Field(ge=0)
    action_inbox_count: int = Field(ge=0)
    unread_notifications_count: int = Field(ge=0)
    latest_sequence_number: int = Field(ge=0)
    recent_tasks: list[TaskSummaryDTO] = Field(default_factory=list)
    recent_deliveries: list[ArtifactDetailDTO] = Field(default_factory=list)
    recent_timeline: list[TimelineEntry] = Field(default_factory=list)
    resource_snapshot: SystemResourceSummaryDTO
    action_required_preview: list[ActionInboxItemDTO] = Field(default_factory=list)


class DeliverableItemDTO(BaseModel):
    """Single delivered artifact entry inside a task DeliverableBundle."""

    model_config = ConfigDict(extra="forbid")

    artifact_id: ArtifactId
    logical_key: str
    relative_path: str
    owner_agent_id: AgentId
    verification_status: str
    sha256: str
    byte_size: int = Field(ge=0)
    content_type: str | None = None
    download_url: str
    text_preview: str | None = None


class DeliverableBundleDTO(BaseModel):
    """Consolidated truthful bundle of outputs, meeting decision, and QA status for a Task."""

    model_config = ConfigDict(extra="forbid")

    task_id: TaskId
    task_title: str
    task_status: TaskStatus
    summary: str | None = None
    direct_answer: str | None = None
    meeting_decision_summary: str | None = None
    qa_status: str
    artifacts: list[DeliverableItemDTO] = Field(default_factory=list)
    generated_at: datetime


__all__ = [
    "ActionInboxItemDTO",
    "AgentExplorerItemDTO",
    "ApprovalItemDTO",
    "ArtifactDetailDTO",
    "ChecklistItemDTO",
    "DeliverableBundleDTO",
    "DeliverableItemDTO",
    "DepartmentSummaryDTO",
    "EngineStatusItemDTO",
    "GetArtifactQuery",
    "GetProcessHandoffStatusQuery",
    "GetQaResultQuery",
    "GetResourceUsageQuery",
    "GetRunQuery",
    "GetTaskQuery",
    "GetTaskTimelineQuery",
    "GetWorkerStatusQuery",
    "GlobalSearchHitDTO",
    "GlobalSearchResponseDTO",
    "ListTasksQuery",
    "MeetingConflictDTO",
    "MeetingDecisionDTO",
    "MeetingDetailDTO",
    "MeetingSummaryDTO",
    "MeetingTurnDTO",
    "MissionControlOverviewDTO",
    "NotificationItemDTO",
    "ProcessHandoffItemDTO",
    "ProcessHandoffStatusDTO",
    "ProjectSummaryDTO",
    "ProviderConnectionSafeDTO",
    "QaEvidenceItemDTO",
    "QaResultDTO",
    "RequestInterruptCommand",
    "RequestInterruptResponse",
    "ResolveTaskIncidentCommand",
    "ResolveTaskIncidentResponse",
    "ResourceBreakdownItemDTO",
    "ResourceLedgerItemDTO",
    "ResourceUsageDTO",
    "RunDetailDTO",
    "RunLeaseSummaryDTO",
    "SchedulerSnapshotDTO",
    "SkillSummaryDTO",
    "SubmitTaskCommand",
    "SubmitTaskResponse",
    "SystemResourceSummaryDTO",
    "SystemSettingsDTO",
    "TaskChecklistDTO",
    "TaskDetailDTO",
    "TaskListPageDTO",
    "TaskSummaryDTO",
    "TaskTimelineDTO",
    "TaskTimingDTO",
    "TrashItemDTO",
    "WorkerStatusDTO",
]
