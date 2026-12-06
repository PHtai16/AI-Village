"""Pure AST execution pipeline contracts, interrupt command DTOs, and owned handle."""

from __future__ import annotations

from datetime import datetime, timezone
import threading
from typing import Any, Callable, Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator

from core.contracts.identifiers import (
    AgentId,
    ArtifactId,
    CapabilityId,
    CleanupId,
    ConversationId,
    EvidenceId,
    IntakeId,
    InterruptId,
    IncidentId,
    LeaseId,
    ProcessHandoffId,
    ProjectId,
    RunId,
    SessionId,
    SnakeId,
    TaskId,
    ensure_not_secret,
    validate_aware_datetime,
    validate_safe_payload,
)
from core.contracts.run import RunStatus, RunTelemetryRef
from core.contracts.task import TaskPriority, TaskStatus
from core.governance.models import TrustedAuthContext
from core.optimization.cleanup_models import TempCleanupTarget
from core.orchestration.meeting_models import DeliveryId
from core.orchestration.planning_models import DataResidencyPolicy, PlanId, StepId
from core.orchestration.team_models import TeamProposalId
from core.tasks.lifecycle import HandleTerminationOutcome
from engines.antigravity.diagnostics import redact_secrets

InterruptActionKind = Literal["PAUSE", "CANCEL", "REPLAN", "REASSIGN", "BLOCK", "RESUME"]


class PipelineStepInput(BaseModel):
    """Optional caller-supplied step override when submitting structured multi-step workflows."""

    model_config = ConfigDict(extra="forbid")

    step_id: StepId
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=4000)
    depends_on: list[StepId] = Field(default_factory=list, max_length=50)
    required_capabilities: list[CapabilityId] = Field(min_length=1, max_length=16)
    expected_outputs: list[str] = Field(min_length=1, max_length=32)
    allowed_read_paths: list[str] = Field(default_factory=list, max_length=32)
    allowed_write_paths: list[str] = Field(default_factory=list, max_length=32)
    required_tools: list[str] = Field(default_factory=list, max_length=32)
    acceptance_criteria: list[str] = Field(min_length=1, max_length=20)
    proposed_agent_ids: list[AgentId] = Field(default_factory=list, max_length=10)
    estimated_cost_usd: float | None = Field(default=None, ge=0.0)
    estimated_tokens: int | None = Field(default=None, ge=0)
    requested_quota_units: int = Field(default=1, ge=0, le=100000)
    safe_retry: bool = True
    timeout_seconds: float | None = Field(default=None, gt=0.0, le=3600.0)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("metadata")
    @classmethod
    def _validate_metadata(cls, value: dict[str, Any]) -> dict[str, Any]:
        validate_safe_payload(value, "step.metadata")
        return value


class PipelineExecutionRequest(BaseModel):
    """Canonical 20-step execution pipeline input for ``ApplicationCoordinator``."""

    model_config = ConfigDict(extra="forbid")

    request_id: str = Field(default_factory=lambda: f"req_{uuid.uuid4().hex[:14]}")
    invocation_id: str | None = Field(default=None, min_length=1, max_length=80)
    conversation_id: ConversationId | None = None
    project_id: ProjectId | None = None
    task_id: TaskId | None = None
    prompt: str = Field(min_length=1, max_length=16000)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    priority: TaskPriority = "NORMAL"
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=128)
    idempotency_scope: str = Field(default="pipeline_execute", min_length=1, max_length=64)
    correlation_id: str | None = Field(default=None, min_length=1, max_length=80)
    auth_context: TrustedAuthContext
    verifier_auth_context: TrustedAuthContext | None = None
    provider_id: SnakeId = "antigravity"
    connection_id: SnakeId = "default_antigravity"
    model_id: str | None = Field(default=None, min_length=1, max_length=128)
    data_residency_policy: DataResidencyPolicy = "cloud_allowed"
    acceptance_criteria: list[str] = Field(default_factory=list, max_length=50)
    required_outputs: list[str] = Field(default_factory=list, max_length=32)
    input_references: list[str] = Field(default_factory=list, max_length=64)
    steps: list[PipelineStepInput] = Field(default_factory=list, max_length=64)
    min_capability_level: Literal["declared", "validated", "observed_in_execution"] = "declared"
    lease_ttl_seconds: int = Field(default=300, ge=1, le=86400)
    timeout_seconds: float = Field(default=600.0, gt=0.0, le=3600.0)
    estimated_cost_usd: float | None = Field(default=None, ge=0.0)
    estimated_tokens: int | None = Field(default=None, ge=0)
    requested_quota_units: int = Field(default=1, ge=0, le=100000)
    approval_id: str | None = Field(default=None, min_length=1, max_length=64)
    safe_retry: bool = True
    max_retries: int = Field(default=1, ge=0, le=5)
    require_qa_pass: bool = True
    qa_defect_findings: list[str] = Field(default_factory=list, max_length=32)
    qa_sandbox_passed: bool | None = True
    qa_verified_checks: list[str] = Field(default_factory=list, max_length=32)
    auto_reconcile_process_handoff: bool = True
    deliver_to_process_on_cleanup: bool = True
    auto_plan: bool = False
    orchestration_mode: Literal["auto", "fast", "team"] = "auto"
    auto_meeting: bool = True
    temp_targets: list[TempCleanupTarget] = Field(default_factory=list, max_length=256)
    preserve_paths: list[str] = Field(default_factory=list, max_length=256)
    timestamp: datetime | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("prompt", "idempotency_key", "correlation_id", "model_id", "approval_id")
    @classmethod
    def _validate_safe_strings(cls, value: str | None, info: object) -> str | None:
        if value is None:
            return None
        return ensure_not_secret(value, getattr(info, "field_name", "pipeline_field"))

    @field_validator("timestamp")
    @classmethod
    def _validate_ts(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        return validate_aware_datetime(value, "timestamp")

    @field_validator("metadata")
    @classmethod
    def _validate_metadata(cls, value: dict[str, Any]) -> dict[str, Any]:
        validate_safe_payload(value, "pipeline.metadata")
        return value


class PipelineStepSummary(BaseModel):
    """Fact-backed execution summary of one planned Worker step."""

    model_config = ConfigDict(extra="forbid")

    step_id: StepId
    agent_id: AgentId
    session_id: SessionId | None = None
    outcome_status: str
    artifact_ids: list[ArtifactId] = Field(default_factory=list)
    ledger_entry_id: str | None = None
    handoff_ids: list[str] = Field(default_factory=list)
    error_code: str | None = None
    safe_error_message: str | None = None


class PipelineExecutionResult(BaseModel):
    """Normalized outcome of running a Task through the 20-step coordinator pipeline."""

    model_config = ConfigDict(extra="forbid")

    task_id: TaskId
    run_id: RunId | None = None
    intake_id: IntakeId | None = None
    conversation_id: ConversationId | None = None
    plan_id: PlanId | None = None
    team_proposal_id: TeamProposalId | None = None
    lease_id: LeaseId | None = None
    fencing_token: int | None = None
    task_status: TaskStatus
    run_status: RunStatus | None = None
    qa_status: str = "UNVERIFIED"
    evidence_id: EvidenceId | None = None
    delivery_id: DeliveryId | None = None
    cleanup_id: CleanupId | None = None
    cleanup_status: str | None = None
    handoff_id: ProcessHandoffId | None = None
    handoff_status: str | None = None
    retrospective_id: str | None = None
    artifact_ids: list[ArtifactId] = Field(default_factory=list)
    step_results: list[PipelineStepSummary] = Field(default_factory=list)
    telemetry: RunTelemetryRef | None = None
    approval_id: str | None = None
    response_text: str | None = None
    error_code: str | None = None
    error_message: str | None = None
    correlation_id: str
    idempotent_replay: bool = False


class InterruptCommandRequest(BaseModel):
    """Runtime interrupt command dispatching into InterruptRoutingService and Coordinator."""

    model_config = ConfigDict(extra="forbid")

    action: InterruptActionKind
    task_id: TaskId
    run_id: RunId | None = None
    conversation_id: ConversationId | None = None
    reason: str = Field(min_length=3, max_length=1000)
    auth_context: TrustedAuthContext
    approval_id: str | None = Field(default=None, min_length=1, max_length=64)
    target_agent_id: AgentId | None = None
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=128)
    wait_for_exit: bool = True
    wait_timeout_seconds: float = Field(default=5.0, gt=0.0, le=60.0)
    timestamp: datetime

    @field_validator("reason", "approval_id", "idempotency_key")
    @classmethod
    def _validate_text(cls, value: str | None, info: object) -> str | None:
        if value is None:
            return None
        return ensure_not_secret(value, getattr(info, "field_name", "interrupt_cmd"))

    @field_validator("timestamp")
    @classmethod
    def _validate_ts(cls, value: datetime) -> datetime:
        return validate_aware_datetime(value, "timestamp")


class InterruptCommandResult(BaseModel):
    """Structured multi-stage interrupt outcome bound to persisted Task/Run/Cleanup state."""

    model_config = ConfigDict(extra="forbid")

    interrupt_id: InterruptId
    incident_id: IncidentId
    action: InterruptActionKind
    status: Literal["ACCEPTED", "APPLYING", "CONFIRMED", "DEDUPLICATED", "REJECTED"]
    task_id: TaskId
    run_id: RunId | None = None
    task_status: TaskStatus
    run_status: RunStatus | None = None
    cancel_confirmed: bool = False
    pause_kind: str | None = None
    resumable: bool = False
    lease_released: bool = False
    cleanup_id: CleanupId | None = None
    deduplicated: bool = False
    message: str

    @field_validator("message")
    @classmethod
    def _scrub_message(cls, value: str) -> str:
        return redact_secrets(value)[:1000]


class CoordinatorOwnedHandle:
    """Thread-safe ``OwnedExecutionHandle`` bridging Coordinator runs and OS cancel hooks."""

    def __init__(
        self,
        *,
        execution_id: str,
        owner_token: str,
        pid: int | None = None,
        cancel_callback: Callable[[], HandleTerminationOutcome | None] | None = None,
        cancel_event: threading.Event | None = None,
    ) -> None:
        """Initialize owned handle bound to a single Run owner token."""
        self._execution_id = execution_id
        self._owner_token = owner_token
        self._pid = pid
        self._cancel_callback = cancel_callback
        self._lock = threading.Lock()
        self._cancel_event = cancel_event or threading.Event()
        self._stopped_event = threading.Event()
        self._running = True

    @property
    def execution_id(self) -> str:
        """Return unique execution identifier."""
        return self._execution_id

    @property
    def owner_token(self) -> str:
        """Return ownership token binding this handle to one Run."""
        return self._owner_token

    @property
    def pid(self) -> int | None:
        """Return optional OS subprocess ID."""
        return self._pid

    @property
    def cancel_event(self) -> threading.Event:
        """Expose cancellation event observed by cooperative worker steps."""
        return self._cancel_event

    def bind_cancel_callback(
        self,
        callback: Callable[[], HandleTerminationOutcome | None],
    ) -> None:
        """Attach an active subprocess/adapter cancellation hook while step executes."""
        with self._lock:
            self._cancel_callback = callback

    def clear_cancel_callback(self) -> None:
        """Detach active subprocess/adapter cancellation hook after step completes."""
        with self._lock:
            self._cancel_callback = None

    def is_running(self) -> bool:
        """Return True while the owned execution has not finished or stopped."""
        with self._lock:
            return self._running

    def mark_finished(self) -> None:
        """Mark execution cleanly finished once worker loop exits normally."""
        with self._lock:
            self._running = False
            self._stopped_event.set()

    def request_cancel(
        self,
        *,
        owner_token: str,
        wait: bool = True,
        timeout_seconds: float = 5.0,
    ) -> HandleTerminationOutcome:
        """Stop owned execution cleanly when presented with matching ``owner_token``."""
        if owner_token != self._owner_token:
            return HandleTerminationOutcome(
                execution_id=self._execution_id,
                confirmed_stopped=False,
                already_terminal=False,
                terminal_status="STILL_RUNNING" if self.is_running() else "CANCELLED",
                mechanism="ownership_rejected",
                message="OWNERSHIP_REJECTED: handle owner_token mismatch.",
            )

        self._cancel_event.set()
        if self._cancel_callback is not None:
            cb_outcome = self._cancel_callback()
            if cb_outcome is not None:
                if cb_outcome.confirmed_stopped:
                    with self._lock:
                        self._running = False
                        self._stopped_event.set()
                    return cb_outcome
                if wait:
                    self._stopped_event.wait(timeout=max(0.05, timeout_seconds))
                if not self.is_running():
                    return HandleTerminationOutcome(
                        execution_id=self._execution_id,
                        confirmed_stopped=True,
                        already_terminal=cb_outcome.already_terminal,
                        terminal_status="CANCELLED",
                        mechanism=cb_outcome.mechanism,
                        message="Execution handle confirmed stopped after cancellation wait.",
                    )
                return cb_outcome

        with self._lock:
            self._running = False
            self._stopped_event.set()
        if wait:
            self._stopped_event.wait(timeout=max(0.05, timeout_seconds))
        return HandleTerminationOutcome(
            execution_id=self._execution_id,
            confirmed_stopped=True,
            already_terminal=False,
            terminal_status="CANCELLED",
            mechanism="handle_signal",
            message="Execution handle signaled and stopped cleanly.",
        )

    def wait_for_exit(self, *, timeout_seconds: float = 5.0) -> HandleTerminationOutcome:
        """Wait up to ``timeout_seconds`` for owned execution stop signal."""
        exited = self._stopped_event.wait(timeout=max(0.05, timeout_seconds))
        running_now = self.is_running()
        return HandleTerminationOutcome(
            execution_id=self._execution_id,
            confirmed_stopped=exited and not running_now,
            already_terminal=exited and not running_now,
            terminal_status="CANCELLED" if (exited and not running_now) else "STILL_RUNNING",
            mechanism="handle_signal",
            message="Execution handle exited." if exited else "Timed out waiting for handle exit.",
        )


__all__ = [
    "CoordinatorOwnedHandle",
    "InterruptActionKind",
    "InterruptCommandRequest",
    "InterruptCommandResult",
    "PipelineExecutionRequest",
    "PipelineExecutionResult",
    "PipelineStepInput",
    "PipelineStepSummary",
]
