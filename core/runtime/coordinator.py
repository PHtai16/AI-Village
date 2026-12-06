"""Phase 11.5 / 11.5-B & 11.5-E ApplicationCoordinator orchestrating the 20-step runtime pipeline."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import hashlib
import json
import logging
from pathlib import Path, PurePosixPath
import threading
from typing import Any, Callable
import uuid

from core.contracts.event import Event, sanitize_event_payload
from core.contracts.identifiers import (
    ensure_not_secret,
    new_event_id,
    new_evidence_id,
    scrub_secret_text,
    validate_aware_datetime,
    validate_safe_relative_path,
)
from core.contracts.run import Run, RunErrorRef, RunTelemetryRef
from core.contracts.task import Task, TaskStatus
from core.departments.interrupt_models import InterruptResolveRequest, InterruptSubmitRequest
from core.departments.interrupts import InterruptRoutingService
from core.departments.qa import QaDepartmentService, QaVerificationRequest
from core.departments.reception import ReceptionDepartmentService
from core.departments.reception_models import UserRequestIntake, UserRequestIntakeOutcome
from core.departments.resources import ResourcesDepartmentService
from core.departments.resources_models import (
    BudgetReservationRequest,
    RecordResourceUsageRequest,
)
from core.departments.vault import VaultDepartmentService, VaultSubmissionRequest
from core.events.journal import EventJournal
from core.governance.approvals import ApprovalService
from core.governance.evaluator import compute_request_fingerprint
from core.governance.manager import PermissionDeniedError, PermissionManager
from core.governance.models import ApprovalPolicyContext, PolicyRequest, TrustedAuthContext
from core.governance.workspace import validate_workspace_path
from core.optimization.cleanup import PostTaskCleanupService
from core.optimization.cleanup_models import CleanupConflictError, PostTaskCleanupRequest
from core.optimization.scheduler import ExecutionSchedulerService
from core.optimization.scheduler_models import (
    EnqueueTaskRequest,
    ExecutionReleaseRequest,
    ExecutionStartConfirmRequest,
    LeaseHeartbeatRequest,
    RegisterQuotaPolicyRequest,
)
from core.orchestration.delivery import CollaborationDeliveryService
from core.orchestration.handoff import WorkerHandoffService
from core.orchestration.handoff_models import (
    HandoffAcknowledgeRequest,
    HandoffCreateRequest,
    HandoffDeliveryRequest,
)
from core.orchestration.meeting_models import (
    MasterDecisionRequest,
    MasterDeliveryCompileRequest,
    MeetingComplexitySignal,
    MeetingOpenRequest,
    MeetingTurnRequest,
)
from core.orchestration.planning import (
    MasterPlanningService,
    extract_requested_output_paths,
    is_direct_conversational_query,
)
from core.orchestration.planning_models import (
    PlanApprovalRequiredError,
    PlanRoutingProposal,
    PlanStepSpec,
    PlanningError,
    StructuredUserBrief,
)
from core.orchestration.team_builder import DynamicTeamBuilderService
from core.orchestration.team_models import TeamBuildRequest
from core.orchestration.worker_session_models import WorkerExecutionRequest
from core.orchestration.worker_sessions import (
    PreparedWorkerStep,
    WorkerExecutionOutcome,
    WorkerSessionLifecycleService,
)
from core.runtime.container_contracts import ApplicationConfig
from core.runtime.error_policy import classify_runtime_error
from core.runtime.pipeline import (
    CoordinatorOwnedHandle,
    InterruptCommandRequest,
    InterruptCommandResult,
    PipelineExecutionRequest,
    PipelineExecutionResult,
    PipelineStepSummary,
)
from core.runtime.process_reconciler import ProcessLearningReconciler
from core.tasks.lifecycle import WorkflowLifecycleController
from core.tasks.transitions import (
    TERMINAL_RUN_STATUSES,
    TERMINAL_TASK_STATUSES,
    ActorTrustKind,
    ExecutionEvidence,
    QaVerificationEvidence,
    TransitionContext,
)
from engines.antigravity.diagnostics import redact_secrets
from engines.antigravity.skill_bridge import select_skills_for_step
from engines.pricing import estimate_cost_usd
from engines.provider_manager import ProviderManagementService

logger = logging.getLogger(__name__)


def _resolve_step_workspace_scope(task_id: str, step: PlanStepSpec) -> str:
    """Resolve safe relative workspace scope consistent with pinned write patterns."""
    candidates = list(step.allowed_write_paths) + list(step.expected_outputs)
    for raw in candidates:
        expanded = raw.replace("{task_id}", task_id).strip().lstrip("./").replace("\\", "/")
        if "*" in expanded:
            prefix = expanded.split("*", 1)[0].rstrip("/")
            return prefix if prefix else f"workspace/{task_id}/outputs"
        if expanded:
            return expanded
    return f"workspace/{task_id}/outputs"


def _assemble_compact_step_context(
    *,
    task_title: str | None,
    task_description: str | None,
    step_description: str | None,
    step_extra: str | None,
    handoff_summaries: list[str],
    retry_note: str | None,
    track: str = "standard",
) -> str | None:
    """Assemble a deduplicated, budget-capped step context preserving retry and handoff notes."""
    is_academic = track == "academic_research"
    total_cap = 7500 if is_academic else 4500
    brief_cap = 2200 if is_academic else 1200
    extra_cap = 2600 if is_academic else 1500

    title_s = (task_title or "").strip()
    desc_s = (task_description or "").strip()
    step_desc_s = (step_description or "").strip()

    head_parts: list[str] = []
    if desc_s and desc_s != step_desc_s:
        brief_text = f"TASK_TITLE: {title_s}\nTASK_BRIEF:\n{desc_s[:brief_cap]}".strip()
        head_parts.append(brief_text)
    elif title_s:
        head_parts.append(f"TASK_TITLE: {title_s}")
    if step_extra and str(step_extra).strip():
        head_parts.append(str(step_extra).strip()[:extra_cap])

    tail_parts = [str(item).strip() for item in handoff_summaries if str(item).strip()]
    if retry_note and str(retry_note).strip():
        tail_parts.append(str(retry_note).strip())

    tail_text = "\n\n".join(tail_parts)
    head_text = "\n\n".join(head_parts)
    if tail_text and head_text:
        head_budget = max(200, total_cap - len(tail_text) - 2)
        combined = f"{head_text[:head_budget]}\n\n{tail_text}".strip()
    else:
        combined = (head_text or tail_text).strip()
    return combined[:total_cap] if combined else None


def _to_transition_actor_kind(actor_kind: str) -> ActorTrustKind:
    """Map Governance ``ActorKind`` to State Machine ``ActorTrustKind``."""
    mapping: dict[str, ActorTrustKind] = {
        "human_operator": "operator",
        "master_agent": "orchestrator",
        "runtime_service": "core_runtime",
        "trusted_verifier": "qa_verifier",
        "worker_agent": "worker_agent",
    }
    return mapping.get(actor_kind, "core_runtime")


def _default_verifier_ctx(requester: TrustedAuthContext) -> TrustedAuthContext:
    """Build an independent verifier context guaranteed distinct from workers."""
    verifier_id = "qa.verifier" if requester.actor_id != "qa.verifier" else "qa.verifier_alt"
    return TrustedAuthContext(
        actor_id=verifier_id,
        actor_kind="trusted_verifier",
        auth_source="application_boundary",
        authenticated=True,
    )


class ApplicationCoordinator:
    """Executes the 20-step runtime pipeline and interrupt controls across all backend services."""

    def __init__(
        self,
        *,
        config: ApplicationConfig,
        task_repo: Any,
        run_repo: Any,
        metadata_repo: Any,
        plan_repo: Any,
        team_repo: Any,
        event_journal: EventJournal,
        workflow_service: Any,
        lifecycle_controller: WorkflowLifecycleController,
        permission_manager: PermissionManager,
        approval_service: ApprovalService,
        artifact_vault: Any,
        evidence_vault: Any,
        reception_service: ReceptionDepartmentService,
        interrupt_service: InterruptRoutingService,
        planning_service: MasterPlanningService,
        team_builder: DynamicTeamBuilderService,
        worker_sessions: WorkerSessionLifecycleService,
        handoff_service: WorkerHandoffService,
        collaboration_delivery: CollaborationDeliveryService,
        scheduler_service: ExecutionSchedulerService,
        resources_service: ResourcesDepartmentService,
        qa_service: QaDepartmentService,
        vault_service: VaultDepartmentService,
        cleanup_service: PostTaskCleanupService,
        process_reconciler: ProcessLearningReconciler | None = None,
        provider_manager: ProviderManagementService | None = None,
        meeting_coordinator: Any = None,
        deliverable_renderer: Callable[..., Any] | None = None,
        experience_capture_hook: Callable[..., Any] | None = None,
        skill_discovery_fn: Callable[..., list[str]] | None = None,
        runtime_id: str = "ai_village.unified_v1",
    ) -> None:
        """Bind Coordinator exclusively through injected ports and domain services."""
        self._config = config
        self._tasks = task_repo
        self._runs = run_repo
        self._metadata = metadata_repo
        self._plans = plan_repo
        self._teams = team_repo
        self._journal = event_journal
        self._workflow = workflow_service
        self._lifecycle = lifecycle_controller
        self._pm = permission_manager
        self._approvals = approval_service
        self._artifact_vault = artifact_vault
        self._evidence_vault = evidence_vault
        self._reception = reception_service
        self._interrupts = interrupt_service
        self._planning = planning_service
        self._team_builder = team_builder
        self._worker_sessions = worker_sessions
        self._handoffs = handoff_service
        self._delivery = collaboration_delivery
        self._scheduler = scheduler_service
        self._resources = resources_service
        self._qa = qa_service
        self._vault = vault_service
        self._cleanup = cleanup_service
        self._process_reconciler = process_reconciler
        self._providers = provider_manager
        self._meeting_coordinator = meeting_coordinator
        self._deliverable_renderer = deliverable_renderer
        self._experience_capture_hook = experience_capture_hook
        self._skill_discovery_fn = skill_discovery_fn
        self._runtime_id = runtime_id

        self._handle_lock = threading.Lock()
        self._active_handles: dict[str, dict[str, CoordinatorOwnedHandle]] = {}
        self._active_run_cancel_events: dict[str, threading.Event] = {}
        self._active_leases: dict[str, tuple[str, str, int]] = {}
        self._ts_lock = threading.Lock()
        self._last_ts: datetime | None = None

    def has_active_run(self, task_id: str) -> bool:
        """Return True when ``task_id`` currently holds an in-flight execution handle."""
        active_t = self._tasks.get_task(task_id)
        if active_t is None or not active_t.active_run_id:
            return False
        with self._handle_lock:
            run_map = self._active_handles.get(active_t.active_run_id, {})
            return any(not h.finished for h in run_map.values())

    def _next_ts(self, candidate: datetime | None = None, *, floor: datetime | None = None) -> datetime:
        """Return monotonically non-decreasing UTC-aware datetime safely past ``floor``."""
        base = candidate or datetime.now(timezone.utc)
        validate_aware_datetime(base, "timestamp")
        with self._ts_lock:
            ref = base
            if self._last_ts is not None and ref <= self._last_ts:
                ref = self._last_ts + timedelta(microseconds=1)
            if floor is not None and ref <= floor:
                ref = floor + timedelta(microseconds=1)
            self._last_ts = ref
            return ref

    def _emit_runtime_event(
        self,
        *,
        event_type: str,
        timestamp: datetime,
        task_id: str | None = None,
        run_id: str | None = None,
        actor_id: str = "core.master",
        correlation_id: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> Event:
        """Append sanitized runtime telemetry/pipeline Event to Journal."""
        ev = Event(
            event_id=new_event_id(),
            timestamp=timestamp,
            event_type=event_type,  # type: ignore[arg-type]
            source="core_runtime",
            task_id=task_id,
            run_id=run_id,
            actor_id=actor_id,
            correlation_id=correlation_id,
            redacted_payload=sanitize_event_payload(payload or {}),
        )
        self._journal.append(ev)
        return ev

    def submit_task(
        self,
        *,
        prompt: str,
        auth_context: TrustedAuthContext,
        title: str | None = None,
        conversation_id: str | None = None,
        project_id: str | None = None,
        priority: str = "NORMAL",
        acceptance_criteria: list[str] | None = None,
        input_references: list[str] | None = None,
        idempotency_key: str | None = None,
        idempotency_scope: str = "user_intake",
        correlation_id: str | None = None,
        timestamp: datetime | None = None,
        metadata: dict[str, str | int | float | bool | None] | None = None,
    ) -> UserRequestIntakeOutcome:
        """Execute Steps 1-3 intake & workspace validation without starting execution."""
        ts = self._next_ts(timestamp)
        clean_prompt = ensure_not_secret(prompt, "prompt")
        for rel in input_references or ():
            check = validate_workspace_path(self._config.workspace_root, rel, action="files.read")
            if not check.allowed:
                raise PermissionError(f"WORKSPACE_VIOLATION: {check.message}")

        self._config.workspace_root.mkdir(parents=True, exist_ok=True)
        intake = UserRequestIntake(
            conversation_id=conversation_id,
            project_id=project_id,
            source_channel="user",
            title=title or clean_prompt.splitlines()[0][:120],
            summary=clean_prompt,
            intent_mode="NEW_TASK",
            priority=priority,  # type: ignore[arg-type]
            acceptance_criteria=list(acceptance_criteria or []),
            idempotency_key=idempotency_key,
            idempotency_scope=idempotency_scope,
            correlation_id=correlation_id,
            claimed_actor_id=auth_context.actor_id,
            metadata=dict(metadata or {}),
            timestamp=ts,
        )
        return self._reception.receive_user_request(intake, auth_context=auth_context)

    def _ensure_scheduler_policy(
        self,
        *,
        provider_id: str,
        connection_id: str,
        model_id: str | None,
        auth_context: TrustedAuthContext,
        timestamp: datetime,
    ) -> None:
        """Ensure Connection has a Scheduler policy registered without overriding existing limits."""
        try:
            existing = self._scheduler._require_repo().get_policy(provider_id, connection_id)
        except Exception:
            existing = None
        if existing is not None:
            return
        self._scheduler.register_quota_policy(
            RegisterQuotaPolicyRequest(
                provider_id=provider_id,
                connection_id=connection_id,
                model_id=model_id,
                max_concurrency=4,
                timestamp=timestamp,
            ),
            auth_context=auth_context,
        )

    def _transition_task_to_waiting_approval(
        self,
        *,
        task_id: str,
        run_id: str | None,
        action: str,
        resource: str,
        risk_summary: str,
        request_fingerprint: str,
        auth_context: TrustedAuthContext,
        correlation_id: str,
        timestamp: datetime,
    ) -> str:
        """Create pending ApprovalRequest and move Task (and non-terminal Run) out of execution."""
        fp = (
            request_fingerprint
            if len(request_fingerprint) == 64 and all(ch in "0123456789abcdef" for ch in request_fingerprint.lower())
            else hashlib.sha256(request_fingerprint.encode("utf-8")).hexdigest()
        )
        approval = self._approvals.create_approval_request(
            requester=auth_context,
            action=action,
            target_resource=resource,
            task_id=task_id,
            run_id=run_id,
            request_fingerprint=fp,
            policy_snapshot=ApprovalPolicyContext(
                matched_rule_ids=["phase11_5_runtime_gate"],
                rule_versions={"phase11_5_runtime_gate": "1.0.0"},
                reason_code="APPROVAL_REQUIRED",
            ),
            risk_summary=risk_summary[:500],
            requested_at=timestamp,
            correlation_id=correlation_id,
        )
        if run_id is not None:
            stored_run = self._runs.get_stored_run(run_id)
            if stored_run is not None and stored_run.run.status not in TERMINAL_RUN_STATUSES:
                target_run = "WAITING_APPROVAL" if stored_run.run.status == "RUNNING" else "BLOCKED"
                self._workflow.apply_run_transition(
                    run_id,
                    target_run,
                    TransitionContext(
                        actor_id=auth_context.actor_id,
                        actor_kind=_to_transition_actor_kind(auth_context.actor_kind),
                        timestamp=self._next_ts(floor=stored_run.run.started_at or timestamp),
                        reason=f"Awaiting human approval '{approval.approval_id}'.",
                        correlation_id=correlation_id,
                        payload={"approval_id": approval.approval_id},
                    ),
                    expected_run_version=stored_run.version,
                )
        stored_task = self._tasks.get_stored_task(task_id)
        if stored_task is not None and stored_task.task.status not in TERMINAL_TASK_STATUSES:
            if stored_task.task.status == "QUEUED":
                pass
            else:
                self._workflow.apply_task_transition(
                    task_id,
                    "WAITING_APPROVAL",
                    TransitionContext(
                        actor_id=auth_context.actor_id,
                        actor_kind=_to_transition_actor_kind(auth_context.actor_kind),
                        timestamp=self._next_ts(floor=stored_task.task.updated_at or timestamp),
                        reason=f"Waiting human approval '{approval.approval_id}'.",
                        correlation_id=correlation_id,
                        payload={"approval_id": approval.approval_id},
                    ),
                    expected_task_version=stored_task.version,
                )
        return approval.approval_id

    def _safe_release_lease(
        self,
        *,
        lease_id: str | None,
        owner_token: str | None,
        run_id: str | None,
        terminal_queue_status: str,
        reason: str,
        auth_context: TrustedAuthContext,
        timestamp: datetime,
    ) -> None:
        """Release Scheduler lease best-effort without masking primary errors."""
        if not lease_id or not owner_token:
            return
        try:
            self._scheduler.release_execution(
                ExecutionReleaseRequest(
                    lease_id=lease_id,
                    owner_token=owner_token,
                    terminal_queue_status=terminal_queue_status,  # type: ignore[arg-type]
                    reason=reason[:500],
                    timestamp=timestamp,
                ),
                auth_context=auth_context,
            )
        except Exception as exc:
            logger.debug("Lease '%s' already released or skipped (%s).", lease_id, exc)
        if run_id is not None:
            with self._handle_lock:
                self._active_leases.pop(run_id, None)

    def _ensure_post_terminal_cleanup(
        self,
        *,
        task_id: str,
        run_id: str | None,
        temp_targets: list[str],
        preserve_paths: list[str],
        deliver_to_process: bool,
        note: str,
        auth_context: TrustedAuthContext,
        timestamp: datetime,
    ) -> tuple[str, str, Any | None]:
        """Run or reuse idempotent post-terminal cleanup cleanly under concurrent cancellation."""
        existing_cleanup = next(
            (
                rec
                for rec in self._cleanup.list_cleanups_for_task(
                    task_id, auth_context=auth_context, timestamp=timestamp
                )
                if rec.run_id == run_id
            ),
            None,
        )
        if existing_cleanup is not None:
            handoff_obj = (
                self._cleanup.get_handoff_for_task(
                    task_id,
                    run_id=run_id,
                    auth_context=auth_context,
                    timestamp=self._next_ts(floor=timestamp),
                )
                if existing_cleanup.handoff_id is not None
                else None
            )
            return existing_cleanup.cleanup_id, existing_cleanup.cleanup_status, handoff_obj
        try:
            cleanup_out = self._cleanup.cleanup_and_handoff(
                PostTaskCleanupRequest(
                    task_id=task_id,
                    run_id=run_id,
                    temp_targets=temp_targets,
                    preserve_paths=preserve_paths,
                    force_partial_on_failed_run=True,
                    deliver_to_process=deliver_to_process,
                    idempotency_key=f"cleanup:{task_id}:{run_id or 'none'}",
                    note=note,
                    timestamp=timestamp,
                ),
                auth_context=auth_context,
            )
            return cleanup_out.cleanup.cleanup_id, cleanup_out.cleanup.cleanup_status, cleanup_out.handoff
        except CleanupConflictError:
            raced = next(
                (
                    rec
                    for rec in self._cleanup.list_cleanups_for_task(
                        task_id, auth_context=auth_context, timestamp=self._next_ts(floor=timestamp)
                    )
                    if rec.run_id == run_id
                ),
                None,
            )
            if raced is None:
                raise
            handoff_obj = (
                self._cleanup.get_handoff_for_task(
                    task_id,
                    run_id=run_id,
                    auth_context=auth_context,
                    timestamp=self._next_ts(floor=timestamp),
                )
                if raced.handoff_id is not None
                else None
            )
            return raced.cleanup_id, raced.cleanup_status, handoff_obj

    def _step_intake_and_prepare(
        self,
        request: PipelineExecutionRequest,
        corr_id: str,
    ) -> tuple[Task, str | None, str | None, PipelineExecutionResult | None]:
        """Run Steps 1-3 intake, workspace input checks, and idempotent replay detection."""
        ts = self._next_ts(request.timestamp)
        for rel in request.input_references:
            check = validate_workspace_path(self._config.workspace_root, rel, action="files.read")
            if not check.allowed:
                self._emit_runtime_event(
                    event_type="runtime.error",
                    timestamp=ts,
                    task_id=request.task_id,
                    actor_id=request.auth_context.actor_id,
                    correlation_id=corr_id,
                    payload={"error_code": "WORKSPACE_VIOLATION", "path": rel},
                )
                raise PermissionError(f"WORKSPACE_VIOLATION: {check.message}")

        if request.task_id is not None:
            existing = self._tasks.get_task(request.task_id)
            if existing is None:
                raise ValueError(f"Task '{request.task_id}' does not exist.")
            if existing.status in TERMINAL_TASK_STATUSES:
                runs = self._runs.list_runs_for_task(existing.task_id)
                latest_run = runs[-1] if runs else None
                return (
                    existing,
                    None,
                    request.conversation_id,
                    PipelineExecutionResult(
                        task_id=existing.task_id,
                        run_id=latest_run.run_id if latest_run else None,
                        task_status=existing.status,
                        run_status=latest_run.status if latest_run else None,
                        artifact_ids=list(existing.artifact_ids),
                        telemetry=latest_run.telemetry if latest_run else None,
                        correlation_id=corr_id,
                        idempotent_replay=True,
                    ),
                )
            return existing, None, request.conversation_id, None

        outcome = self.submit_task(
            prompt=request.prompt,
            auth_context=request.auth_context,
            title=request.title,
            conversation_id=request.conversation_id,
            project_id=request.project_id,
            priority=request.priority,
            acceptance_criteria=request.acceptance_criteria,
            input_references=request.input_references,
            idempotency_key=request.idempotency_key,
            idempotency_scope=request.idempotency_scope,
            correlation_id=corr_id,
            timestamp=ts,
        )
        assert outcome.created_task is not None
        task = self._tasks.get_task(outcome.created_task.task_id) or outcome.created_task
        if outcome.idempotent_replay and task.status in TERMINAL_TASK_STATUSES:
            runs = self._runs.list_runs_for_task(task.task_id)
            latest_run = runs[-1] if runs else None
            return (
                task,
                outcome.intake_id,
                outcome.conversation_id,
                PipelineExecutionResult(
                    task_id=task.task_id,
                    run_id=latest_run.run_id if latest_run else None,
                    intake_id=outcome.intake_id,
                    conversation_id=outcome.conversation_id,
                    task_status=task.status,
                    run_status=latest_run.status if latest_run else None,
                    artifact_ids=list(task.artifact_ids),
                    telemetry=latest_run.telemetry if latest_run else None,
                    correlation_id=corr_id,
                    idempotent_replay=True,
                ),
            )
        return task, outcome.intake_id, outcome.conversation_id, None

    def _step_plan_and_assign_team(
        self,
        *,
        task: Task,
        request: PipelineExecutionRequest,
        corr_id: str,
    ) -> tuple[Any | None, Any | None, list[Any], PipelineExecutionResult | None]:
        """Execute Steps 4-5 (MasterPlanningService + DynamicTeamBuilderService)."""
        existing_plan = self._plans.get_active_plan_for_task(task.task_id)
        existing_team = self._teams.get_active_proposal_for_task(task.task_id)
        if (
            existing_plan is not None
            and existing_plan.status == "APPLIED"
            and existing_team is not None
            and existing_team.status == "ASSIGNED"
            and task.status in {"ASSIGNED", "RUNNING"}
        ):
            checklist = self._metadata.list_checklist_items(task.task_id)
            return existing_plan, existing_team, checklist, None

        plan_ts = self._next_ts(floor=task.created_at)
        step_specs: list[PlanStepSpec] | None = None
        if request.steps:
            step_specs = [
                PlanStepSpec(
                    step_id=s.step_id,
                    order=idx,
                    title=s.title,
                    description=s.description.replace("{task_id}", task.task_id),
                    depends_on=s.depends_on,
                    required_capabilities=s.required_capabilities,
                    expected_outputs=[item.replace("{task_id}", task.task_id) for item in s.expected_outputs],
                    allowed_read_paths=[item.replace("{task_id}", task.task_id) for item in s.allowed_read_paths],
                    allowed_write_paths=[item.replace("{task_id}", task.task_id) for item in s.allowed_write_paths],
                    required_tools=s.required_tools,
                    acceptance_criteria=s.acceptance_criteria,
                    proposed_agent_ids=s.proposed_agent_ids,
                )
                for idx, s in enumerate(request.steps)
            ]

        req_outputs = [item.replace("{task_id}", task.task_id) for item in request.required_outputs]
        requested_exports = (
            []
            if (request.steps or request.required_outputs)
            else extract_requested_output_paths(request.prompt, task.task_id)
        )
        if not req_outputs and not step_specs:
            base_out = f"workspace/{task.task_id}/outputs/result.md"
            req_outputs = [base_out, *requested_exports][:8] if requested_exports else [base_out]
        criteria = list(request.acceptance_criteria or task.acceptance_criteria)
        if not criteria:
            criteria = ["Deliverable matches request and passes independent QA verification."]

        brief = StructuredUserBrief(
            task_id=task.task_id,
            title=task.title,
            objective=request.prompt,
            requested_by=request.auth_context.actor_id,
            required_outputs=req_outputs,
            input_references=list(request.input_references),
            acceptance_criteria=criteria,
            preferred_engine_id=request.provider_id,
            preferred_provider_id=request.provider_id,
            preferred_connection_id=request.connection_id,
            preferred_model_id=request.model_id,
            data_residency_policy=request.data_residency_policy,
            priority=request.priority,
        )
        routing = PlanRoutingProposal(
            engine_id=request.provider_id,
            provider_id=request.provider_id,
            connection_id=request.connection_id,
            model_id=request.model_id,
            data_residency_policy=request.data_residency_policy,
            routing_reason="Selected via runtime execution request routing.",
        )

        try:
            plan_out = None
            use_fast_direct = (not step_specs) and (
                request.orchestration_mode == "fast"
                or (
                    request.orchestration_mode == "auto"
                    and request.auto_plan
                    and is_direct_conversational_query(request.prompt)
                )
            )
            if use_fast_direct:
                answer_path = f"workspace/{task.task_id}/outputs/answer.md"
                direct_outputs = [answer_path, *requested_exports][:8]
                extra_format_note = (
                    " Khi xuất tệp văn phòng, trình bày bằng Markdown rõ tiêu đề và bảng biểu chuẩn."
                    if requested_exports
                    else ""
                )
                direct_step = PlanStepSpec(
                    step_id="step_01_direct_answer",
                    order=0,
                    title="Trả lời trực tiếp yêu cầu",
                    description=(
                        "Trả lời trực tiếp, rõ ràng, tự nhiên và ngắn gọn bằng tiếng Việt cho câu hỏi hoặc yêu cầu sau "
                        f"(đi thẳng vào trọng tâm, không lập kế hoạch rườm rà): {request.prompt}{extra_format_note}"
                    ),
                    depends_on=[],
                    required_capabilities=["workspace_artifact_authoring"],
                    input_formats=["text"],
                    output_formats=["workspace_file_artifact"],
                    expected_inputs=list(brief.input_references),
                    expected_outputs=direct_outputs,
                    allowed_read_paths=list(brief.input_references),
                    allowed_write_paths=direct_outputs,
                    required_tools=[],
                    acceptance_criteria=["Câu trả lời trực tiếp, đúng trọng tâm câu hỏi của người dùng."],
                    proposed_agent_ids=[],
                )
                plan_out = self._planning.create_plan(
                    brief=brief.model_copy(update={"required_outputs": direct_outputs}),
                    auth_context=request.auth_context,
                    timestamp=plan_ts,
                    steps=[direct_step],
                    routing_proposal=routing,
                    planning_source="operator_supplied",
                    approval_id=request.approval_id,
                    correlation_id=corr_id,
                )
            elif not step_specs and (request.auto_plan or request.orchestration_mode == "team"):
                try:
                    eng_plan = self._planning.create_plan_with_engine(
                        brief=brief,
                        auth_context=request.auth_context,
                        timestamp=plan_ts,
                        workspace_path=self._config.workspace_root,
                        require_explicit_outputs=False,
                        timeout_seconds=max(request.timeout_seconds, 120.0),
                        approval_id=request.approval_id,
                        correlation_id=corr_id,
                    )
                    if eng_plan.outcome_status == "PLAN_READY" and eng_plan.stored_plan is not None:
                        plan_out = eng_plan
                    else:
                        logger.warning(
                            "Engine auto-plan returned %s for task '%s' (%s); falling back to deterministic planner.",
                            eng_plan.outcome_status,
                            task.task_id,
                            eng_plan.error_detail or eng_plan.governance_reason or "unavailable",
                        )
                except PlanApprovalRequiredError:
                    raise
                except (PlanningError, ValueError, RuntimeError, OSError) as exc:
                    logger.warning(
                        "Engine auto-plan raised %s for task '%s'; falling back to deterministic planner.",
                        exc,
                        task.task_id,
                    )

            if plan_out is None:
                fallback_steps = step_specs
                fallback_brief = brief
                if not step_specs and requested_exports:
                    combined_outputs = [f"workspace/{task.task_id}/outputs/result.md", *requested_exports][:8]
                    fallback_steps = [
                        PlanStepSpec(
                            step_id="step_01_deliver",
                            order=0,
                            title=f"Thực hiện và xuất tệp ({len(requested_exports)} định dạng)",
                            description=(
                                f"{brief.objective}\n\n"
                                "Trình bày cấu trúc Markdown sạch với tiêu đề rõ ràng và bảng biểu để hệ thống đóng gói đúng định dạng tệp."
                            )[:4000],
                            depends_on=[],
                            required_capabilities=["workspace_artifact_authoring"],
                            expected_inputs=list(brief.input_references),
                            expected_outputs=combined_outputs,
                            allowed_read_paths=list(brief.input_references),
                            allowed_write_paths=combined_outputs,
                            required_tools=[],
                            acceptance_criteria=criteria,
                        )
                    ]
                    fallback_brief = brief.model_copy(update={"required_outputs": combined_outputs})
                plan_out = self._planning.create_plan(
                    brief=fallback_brief,
                    auth_context=request.auth_context,
                    timestamp=plan_ts,
                    steps=fallback_steps,
                    routing_proposal=routing,
                    planning_source="operator_supplied" if fallback_steps else "deterministic_planner",
                    approval_id=request.approval_id,
                    correlation_id=corr_id,
                )
        except PlanApprovalRequiredError as exc:
            return (
                None,
                None,
                [],
                PipelineExecutionResult(
                    task_id=task.task_id,
                    task_status=task.status,
                    approval_id=exc.approval_request_id,
                    error_code=exc.error_code,
                    error_message=exc.message,
                    correlation_id=corr_id,
                ),
            )

        if plan_out.stored_plan is None or plan_out.outcome_status != "PLAN_READY":
            return (
                None,
                None,
                [],
                PipelineExecutionResult(
                    task_id=task.task_id,
                    task_status=task.status,
                    error_code=plan_out.outcome_status,
                    error_message=plan_out.error_detail or plan_out.governance_reason or "Plan could not be created.",
                    correlation_id=corr_id,
                ),
            )

        applied_plan, checklist = self._planning.apply_plan_to_task(
            plan_out.stored_plan.plan_id,
            expected_plan_record_version=plan_out.stored_plan.record_version,
            auth_context=request.auth_context,
            timestamp=self._next_ts(floor=plan_ts),
            approval_id=request.approval_id,
            correlation_id=corr_id,
        )

        team_ts = self._next_ts(floor=applied_plan.updated_at)
        proposal = self._team_builder.build_team_proposal(
            TeamBuildRequest(
                task_id=task.task_id,
                plan_id=applied_plan.plan_id,
                min_capability_level=request.min_capability_level,
                allowed_providers=[request.provider_id],
                required_data_residency=request.data_residency_policy,
            ),
            auth_context=request.auth_context,
            timestamp=team_ts,
            correlation_id=corr_id,
        )
        if proposal.status != "READY_FOR_ASSIGNMENT":
            stored_t = self._tasks.get_stored_task(task.task_id)
            assert stored_t is not None
            self._workflow.apply_task_transition(
                task.task_id,
                "BLOCKED",
                TransitionContext(
                    actor_id=request.auth_context.actor_id,
                    actor_kind=_to_transition_actor_kind(request.auth_context.actor_kind),
                    timestamp=self._next_ts(floor=team_ts),
                    reason=f"Team proposal '{proposal.proposal_id}' blocked ({proposal.status}).",
                    correlation_id=corr_id,
                ),
                expected_task_version=stored_t.version,
            )
            return (
                applied_plan,
                proposal,
                checklist,
                PipelineExecutionResult(
                    task_id=task.task_id,
                    plan_id=applied_plan.plan_id,
                    team_proposal_id=proposal.proposal_id,
                    task_status="BLOCKED",
                    error_code="TEAM_NOT_READY",
                    error_message=f"No eligible active worker satisfies plan capabilities ({proposal.status}).",
                    correlation_id=corr_id,
                ),
            )

        assign_res = self._team_builder.apply_team_assignment(
            proposal.proposal_id,
            expected_proposal_record_version=proposal.record_version,
            auth_context=request.auth_context,
            timestamp=self._next_ts(floor=team_ts),
            approval_id=request.approval_id,
            correlation_id=corr_id,
        )
        return applied_plan, assign_res.stored_proposal, assign_res.checklist_items, None

    def _record_step_usage_immediately(
        self,
        *,
        task: Task,
        run: Run,
        step_id: str,
        agent_id: str,
        session_id: str | None,
        request: PipelineExecutionRequest,
        outcome: Any,
        attempt: int,
        timestamp: datetime,
    ) -> str | None:
        """Persist immediate Step 11 usage record keeping None untouched when provider lacks metrics."""
        eng = outcome.engine_result if outcome is not None else None
        tel = eng.telemetry if eng is not None else None

        in_tok = tel.input_tokens if tel is not None else None
        out_tok = tel.output_tokens if tel is not None else None
        tot_tok = tel.total_tokens if tel is not None else None
        think_tok = tel.thinking_tokens if tel is not None else None
        cached_tok = tel.cached_tokens if tel is not None else None
        actual_cost = tel.actual_cost_usd if tel is not None else None
        est_cost = tel.estimated_cost_usd if tel is not None else None
        dur_ms = tel.duration_ms if tel is not None else (eng.duration_ms if eng is not None else None)
        prov_dur_ms = (
            int(round(tel.provider_duration_seconds * 1000))
            if tel is not None and tel.provider_duration_seconds is not None
            else None
        )

        if tel is not None and tel.telemetry_status == "VERIFIED_MEASURED" and tot_tok is not None:
            tok_status = "VERIFIED_MEASURED"
        elif tel is not None and tel.telemetry_status == "ESTIMATED_PENDING_AUDIT" and tot_tok is not None:
            tok_status = "ESTIMATED"
        else:
            tok_status = "UNAVAILABLE_FROM_PROVIDER"

        pricing_table_ref: str | None = None
        is_estimated = False
        estimate_label: str | None = None
        if actual_cost is not None:
            cost_source = "PROVIDER_BILLED"
        elif est_cost is not None:
            cost_source = "ESTIMATED_LOCAL_PRICING_TABLE"
            pricing_table_ref = "provider_telemetry_estimate"
            is_estimated = True
            estimate_label = "Provider telemetry estimated cost."
        else:
            est_res = estimate_cost_usd(
                getattr(eng, "provider_id", None) or request.provider_id,
                getattr(eng, "model_id", None) or request.model_id,
                in_tok,
                out_tok,
            )
            cost_source = est_res.cost_source
            actual_cost = est_res.actual_cost_usd
            est_cost = est_res.estimated_cost_usd
            pricing_table_ref = est_res.pricing_table_ref
            is_estimated = est_res.is_estimated
            estimate_label = est_res.estimate_label

        if dur_ms is None:
            dur_src = "UNAVAILABLE"
        elif tel is not None and tel.telemetry_source in {"provider_cli", "provider_api"}:
            dur_src = "PROVIDER_MEASURED"
        else:
            dur_src = "ADAPTER_MEASURED"

        usage_out = self._resources.record_usage(
            RecordResourceUsageRequest(
                task_id=task.task_id,
                run_id=run.run_id,
                project_id=task.project_id,
                agent_id=agent_id,
                session_id=session_id,
                provider_id=request.provider_id,
                connection_id=request.connection_id,
                model_id=request.model_id,
                duration_ms=dur_ms,
                provider_duration_ms=prov_dur_ms,
                duration_source=dur_src,  # type: ignore[arg-type]
                input_tokens=in_tok,
                output_tokens=out_tok,
                thinking_tokens=think_tok,
                cached_tokens=cached_tok,
                total_tokens=tot_tok,
                token_usage_status=tok_status,  # type: ignore[arg-type]
                actual_cost_usd=actual_cost,
                estimated_cost_usd=est_cost,
                cost_source=cost_source,  # type: ignore[arg-type]
                pricing_table_ref=pricing_table_ref,
                is_estimated=is_estimated,
                estimate_label=estimate_label,
                quota_units_used=request.requested_quota_units,
                idempotency_key=f"usage:{run.run_id}:{step_id}:att{attempt}",
                note=f"Immediate invocation telemetry for step '{step_id}' attempt={attempt}.",
                timestamp=timestamp,
            ),
            auth_context=request.auth_context,
        )
        return usage_out.entry.ledger_entry_id

    @staticmethod
    def _extract_denied_actions_count(eng: Any) -> int:
        """Read headless denied-action count from EngineResult metadata or events."""
        if eng is None:
            return 0
        meta = getattr(eng, "metadata", None)
        count = 0
        if isinstance(meta, dict):
            raw_meta = meta.get("denied_actions_count")
            if isinstance(raw_meta, int) and raw_meta > 0:
                count = raw_meta
        for ev in getattr(eng, "events", ()) or ():
            payload = getattr(ev, "redacted_payload", None) or {}
            raw = payload.get("denied_actions_count")
            if isinstance(raw, int) and raw > count:
                count = raw
            elif (
                getattr(ev, "event_type", "") == "tool_execution_observed"
                and getattr(ev, "status", "") == "FAILED"
                and "denied" in str(payload).lower()
            ):
                count += 1
        return count

    def _has_step_deliverable_content(self, *, task: Task, step: PlanStepSpec, outcome: Any) -> bool:
        """Return True when step produced non-empty response text, structured output, or a disk file."""
        if list(getattr(outcome, "output_artifact_ids", ()) or ()):
            return True
        eng = getattr(outcome, "engine_result", None)
        if eng is not None:
            if isinstance(eng.response_text, str) and eng.response_text.strip():
                return True
            if eng.structured_output is not None:
                return True
        task_base_dir = self._config.workspace_root / "workspace" / task.task_id
        outputs_dir = task_base_dir / "outputs"
        for out_rel in step.expected_outputs[:4]:
            clean_rel = validate_safe_relative_path(
                out_rel.replace("{task_id}", task.task_id),
                "expected_outputs",
            )
            disk_candidate = self._config.workspace_root / clean_rel
            candidates = (
                disk_candidate,
                outputs_dir / Path(clean_rel).name,
                outputs_dir / clean_rel,
                task_base_dir / clean_rel,
                task_base_dir / Path(clean_rel).name,
            )
            if any(cand.is_file() and cand.stat().st_size > 0 for cand in candidates):
                return True
        return False

    def _archive_step_deliverables(
        self,
        *,
        task: Task,
        run: Run,
        step: PlanStepSpec,
        agent_id: str,
        outcome: Any,
        request: PipelineExecutionRequest,
        timestamp: datetime,
    ) -> list[str]:
        """Archive step output bytes into Vault (UNVERIFIED pending independent QA)."""
        eng = outcome.engine_result
        existing_ids = list(outcome.output_artifact_ids)
        if existing_ids:
            return existing_ids

        archived_ids: list[str] = []
        raw_payload = ""
        if eng is not None:
            if eng.response_text:
                raw_payload = eng.response_text
            elif eng.structured_output is not None:
                raw_payload = json.dumps(eng.structured_output, sort_keys=True, indent=2)
        if not raw_payload:
            raw_payload = f"Completed step {step.step_id} for task {task.task_id}."

        task_ws = (self._config.workspace_root / task.task_id).resolve()
        task_ws.mkdir(parents=True, exist_ok=True)
        for out_rel in step.expected_outputs[:8]:
            clean_rel = validate_safe_relative_path(
                out_rel.replace("{task_id}", task.task_id),
                "expected_outputs",
            )
            disk_candidate = self._config.workspace_root / clean_rel
            task_base_dir = self._config.workspace_root / "workspace" / task.task_id
            outputs_dir = task_base_dir / "outputs"
            fallback_candidates = [
                disk_candidate,
                outputs_dir / Path(clean_rel).name,
                outputs_dir / clean_rel,
                task_base_dir / clean_rel,
                task_base_dir / Path(clean_rel).name,
            ]
            resolved_candidate = next(
                (cand for cand in fallback_candidates if cand.is_file() and cand.stat().st_size > 0),
                None,
            )
            disk_bytes = resolved_candidate.read_bytes() if resolved_candidate is not None else None
            resolved_content_type: str | None = None
            if self._deliverable_renderer is not None:
                rendered = self._deliverable_renderer(
                    clean_rel,
                    raw_payload,
                    title=task.title,
                    existing_bytes=disk_bytes,
                )
                content_bytes = rendered.content_bytes
                resolved_content_type = rendered.content_type
                if rendered.rendered_from_text or resolved_candidate != disk_candidate:
                    disk_candidate.parent.mkdir(parents=True, exist_ok=True)
                    disk_candidate.write_bytes(content_bytes)
            elif disk_bytes is not None:
                content_bytes = disk_bytes
                if resolved_candidate != disk_candidate:
                    disk_candidate.parent.mkdir(parents=True, exist_ok=True)
                    disk_candidate.write_bytes(content_bytes)
            else:
                target_file = self._config.workspace_root / clean_rel
                target_file.parent.mkdir(parents=True, exist_ok=True)
                content_bytes = raw_payload.encode("utf-8")
                target_file.write_bytes(content_bytes)

            logical_key = f"{task.task_id}/{step.step_id}/{Path(clean_rel).name}"
            worker_auth = TrustedAuthContext(
                actor_id=agent_id,
                actor_kind="worker_agent",
                auth_source="application_boundary",
                authenticated=True,
                assigned_task_ids=[task.task_id],
            )
            sub = self._vault.submit_document(
                VaultSubmissionRequest(
                    task_id=task.task_id,
                    run_id=run.run_id,
                    owner_agent_id=agent_id,
                    logical_key=logical_key[:160],
                    relative_path=clean_rel,
                    content_bytes=content_bytes,
                    content_type=resolved_content_type,
                    verification_status="UNVERIFIED",
                    access_scope="task",
                    tags=["pipeline", step.step_id],
                    timestamp=timestamp,
                ),
                auth_context=worker_auth,
            )
            archived_ids.append(sub.artifact.artifact_id)
        return archived_ids

    def _build_handoff_context_excerpt(
        self,
        *,
        dep_id: str,
        target_step_id: str,
        dep_artifacts: Sequence[str],
    ) -> str:
        """Build a secret-scrubbed handoff summary, compacting artifacts > 2000 chars into <= 1000 chars."""
        base = f"Step '{dep_id}' output handed off to '{target_step_id}'."
        metadata_repo = getattr(self._handoffs, "_metadata", None)
        if metadata_repo is None or not dep_artifacts:
            return base
        ws_root = self._config.workspace_root.resolve()
        collected: list[tuple[str, str, str]] = []
        total_raw_len = 0
        for art_id in dep_artifacts:
            try:
                art = metadata_repo.get_artifact(art_id)
                rel = str(getattr(art, "relative_path", "") or "").strip() if art is not None else ""
                if not rel or not rel.lower().endswith((".md", ".txt", ".json", ".yaml", ".yml", ".csv", ".py")):
                    continue
                cand = (ws_root / rel).resolve()
                if not cand.is_relative_to(ws_root) or not cand.is_file():
                    continue
                raw = cand.read_text(encoding="utf-8", errors="replace").strip()
                if not raw:
                    continue
                sha = str(
                    getattr(art, "content_sha256", None)
                    or getattr(art, "sha256", None)
                    or hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
                )[:16]
                collected.append((rel, sha, raw))
                total_raw_len += len(raw)
                if len(collected) >= 3:
                    break
            except Exception as exc:
                logger.debug("Upstream handoff excerpt skipped for artifact '%s': %s", art_id, exc)
        if not collected:
            return base
        if total_raw_len <= 2000:
            rel, sha, raw = collected[0]
            excerpt = scrub_secret_text(raw[:1600]).strip()
            return f"{base}\n\n[Upstream Deliverable Excerpt ({rel}, sha256:{sha})]\n{excerpt}"[:1950]

        paths_str = ", ".join(rel for rel, _, _ in collected)
        hashes_str = ", ".join(sha for _, sha, _ in collected)
        first_excerpt = " ".join(scrub_secret_text(collected[0][2][:600]).split())
        meta_tail = (
            f"Artifacts: {paths_str}\n"
            f"SHA-256: {hashes_str}\n"
            "Verify next: Read referenced artifacts and verify acceptance criteria."
        )
        head_line = f"{base}\nConclusion: "
        avail = max(80, 995 - len(head_line) - len(meta_tail) - 1)
        compact = f"{head_line}{first_excerpt[:avail]}\n{meta_tail}"
        return compact[:1000]

    def _run_step_handoffs(
        self,
        *,
        task: Task,
        run: Run,
        plan: Any,
        step: PlanStepSpec,
        target_agent_id: str,
        step_producers: dict[str, tuple[str, str, list[str]]],
        auth_context: TrustedAuthContext,
        corr_id: str,
        timestamp: datetime,
    ) -> tuple[list[Any], list[str]]:
        """Create, deliver, and acknowledge structured WorkerHandoffRecords for step dependencies."""
        packages: list[Any] = []
        handoff_ids: list[str] = []
        for dep_id in step.depends_on:
            if dep_id not in step_producers:
                continue
            handoff_repo = getattr(self._worker_sessions, "_handoffs", None)
            if handoff_repo is not None:
                existing_h = [
                    h
                    for h in handoff_repo.list_handoffs(
                        task_id=task.task_id,
                        run_id=run.run_id,
                        source_step_id=dep_id,
                        target_step_id=step.step_id,
                    )
                    if h.handoff.to_agent_id == target_agent_id and h.handoff.status == "ACKNOWLEDGED"
                ]
                if existing_h:
                    handoff_ids.append(existing_h[-1].handoff.handoff_id)
                    if existing_h[-1].handoff.context_package is not None:
                        packages.append(existing_h[-1].handoff.context_package)
                    continue
            from_agent, from_session, dep_artifacts = step_producers[dep_id]
            handoff_summary = self._build_handoff_context_excerpt(
                dep_id=dep_id,
                target_step_id=step.step_id,
                dep_artifacts=dep_artifacts,
            )
            ts1 = self._next_ts(floor=timestamp)
            created = self._handoffs.create_and_validate_handoff(
                HandoffCreateRequest(
                    task_id=task.task_id,
                    run_id=run.run_id,
                    plan_id=plan.plan_id,
                    team_proposal_id=self._teams.get_active_proposal_for_task(task.task_id).proposal_id,
                    source_step_id=dep_id,
                    target_step_id=step.step_id,
                    from_agent_id=from_agent,
                    to_agent_id=target_agent_id,
                    from_session_id=from_session,
                    actor_id=auth_context.actor_id,
                    actor_kind=_to_transition_actor_kind(auth_context.actor_kind),
                    auth_context=auth_context,
                    workspace_root=str(self._config.workspace_root),
                    target_workspace_scope=_resolve_step_workspace_scope(task.task_id, step),
                    artifact_ids=dep_artifacts,
                    input_context_summary=handoff_summary,
                    expected_next_action=f"Execute step '{step.step_id}' using verified dependency output.",
                    require_verified_artifacts=False,
                    allow_self_handoff=(from_agent == target_agent_id),
                    timestamp=ts1,
                    correlation_id=corr_id,
                )
            )
            ts2 = self._next_ts(floor=ts1)
            delivered = self._handoffs.deliver_handoff(
                HandoffDeliveryRequest(
                    handoff_id=created.handoff.handoff_id,
                    actor_id=auth_context.actor_id,
                    actor_kind=_to_transition_actor_kind(auth_context.actor_kind),
                    auth_context=auth_context,
                    workspace_root=str(self._config.workspace_root),
                    require_verified_artifacts=False,
                    timestamp=ts2,
                    correlation_id=corr_id,
                )
            )
            worker_auth = TrustedAuthContext(
                actor_id=target_agent_id,
                actor_kind="worker_agent",
                auth_source="application_boundary",
                authenticated=True,
                assigned_task_ids=[task.task_id],
            )
            ts3 = self._next_ts(floor=ts2)
            acked = self._handoffs.acknowledge_handoff(
                HandoffAcknowledgeRequest(
                    handoff_id=delivered.handoff.handoff_id,
                    actor_id=target_agent_id,
                    actor_kind="worker_agent",
                    auth_context=worker_auth,
                    note=f"Acknowledged handoff from step '{dep_id}'.",
                    timestamp=ts3,
                    correlation_id=corr_id,
                )
            )
            handoff_ids.append(acked.handoff.handoff_id)
            if acked.handoff.context_package is not None:
                packages.append(acked.handoff.context_package)
        return packages, handoff_ids

    def _maybe_run_auto_review_meeting(
        self,
        *,
        task: Task,
        run: Run,
        plan: Any,
        team_proposal: Any,
        step_order: list[str],
        step_agent_map: dict[str, str],
        step_producers: dict[str, tuple[str, str, list[str]]],
        produced_artifacts: list[tuple[str, str]],
        lease: Any,
        request: PipelineExecutionRequest,
        corr_id: str,
    ) -> Any:
        """Convene a 1-round Master synthesis meeting across multi-step/multi-agent deliverables."""
        if self._meeting_coordinator is None or not request.auto_meeting:
            return lease

        distinct_workers = list(dict.fromkeys(step_agent_map[sid] for sid in step_order if sid in step_agent_map))
        if len(step_order) < 2 and len(distinct_workers) < 2:
            return lease

        collab_repo = getattr(self._meeting_coordinator, "_collab", None) or getattr(
            self._meeting_coordinator, "_repo", None
        )
        if collab_repo is not None:
            existing_mtgs = collab_repo.list_meetings(task_id=task.task_id)
            if any(m.meeting.run_id == run.run_id for m in existing_mtgs):
                return lease

        try:
            lease = self._scheduler.renew_lease_heartbeat(
                LeaseHeartbeatRequest(
                    lease_id=lease.lease_id,
                    owner_token=lease.owner_token,
                    expected_fencing_token=lease.fencing_token,
                    extend_ttl_seconds=request.lease_ttl_seconds,
                    timestamp=self._next_ts(),
                ),
                auth_context=request.auth_context,
            )
        except Exception as exc:
            logger.debug("Pre-meeting lease heartbeat note for run '%s': %s", run.run_id, exc)

        master_auth = TrustedAuthContext(
            actor_id="core.master",
            actor_kind="master_agent",
            auth_source="application_boundary",
            authenticated=True,
            allowed_actions=[
                "meeting.convene",
                "meeting.participate",
                "meeting.decide",
            ],
            assigned_task_ids=[task.task_id],
        )

        opened_meeting_id: str | None = None
        cur_ts: datetime | None = None
        try:
            eval_ts = self._next_ts()
            necessity = self._meeting_coordinator.evaluate_meeting_necessity(
                signals=MeetingComplexitySignal(
                    task_id=task.task_id,
                    run_id=run.run_id,
                    step_count=len(step_order),
                    has_cross_step_conflict=(len(distinct_workers) >= 2),
                    involved_step_ids=list(step_order),
                    reason=f"Cross-step synthesis across {len(step_order)} step(s) and {len(distinct_workers)} agent(s).",
                ),
                team_proposal_id=team_proposal.proposal_id,
                actor_id="core.master",
                actor_kind="master_agent",
                auth_context=master_auth,
                timestamp=eval_ts,
                correlation_id=corr_id,
            )
            if not necessity.meeting_required:
                return lease

            participants = (["core.master"] + [aid for aid in distinct_workers if aid != "core.master"])[:24]
            participant_set = set(participants)
            desired_max_turns = max(6, min(64, len(step_order) + 2))
            open_ts = self._next_ts(floor=eval_ts)
            opened = self._meeting_coordinator.open_meeting(
                MeetingOpenRequest(
                    task_id=task.task_id,
                    run_id=run.run_id,
                    plan_id=plan.plan_id,
                    team_proposal_id=team_proposal.proposal_id,
                    agenda=f"Đồng bộ và chốt kết quả liên phòng ban cho {task.title}",
                    participant_agent_ids=participants,
                    involved_step_ids=list(step_order)[:64],
                    max_rounds=2,
                    max_turns=desired_max_turns,
                    auth_context=master_auth,
                    timestamp=open_ts,
                    correlation_id=corr_id,
                )
            )
            opened_meeting_id = opened.meeting.meeting_id
            cur_ts = open_ts

            submitted_turns = 0
            for sid in step_order:
                if submitted_turns >= desired_max_turns:
                    break
                producer = step_producers.get(sid)
                if producer is None:
                    continue
                worker_id, _sess_id, art_ids = producer
                if worker_id not in participant_set:
                    continue
                worker_auth = TrustedAuthContext(
                    actor_id=worker_id,
                    actor_kind="worker_agent",
                    auth_source="application_boundary",
                    authenticated=True,
                    allowed_actions=["meeting.participate"],
                    assigned_task_ids=[task.task_id],
                )
                cur_ts = self._next_ts(floor=cur_ts)
                art_label = ", ".join(art_ids) if art_ids else "no binary artifacts"
                try:
                    self._meeting_coordinator.submit_turn(
                        MeetingTurnRequest(
                            meeting_id=opened_meeting_id,
                            round_number=1,
                            speaker_id=worker_id,
                            turn_kind="PROPOSAL",
                            statement=f"Step '{sid}' completed cleanly; produced outputs: {art_label}.",
                            evidence_references=list(art_ids),
                            auth_context=worker_auth,
                            timestamp=cur_ts,
                            correlation_id=corr_id,
                        )
                    )
                    submitted_turns += 1
                except Exception as turn_exc:
                    logger.debug(
                        "Stopping extra auto-meeting turns for task '%s' before Master decision: %s",
                        task.task_id,
                        turn_exc,
                    )
                    break
        except Exception as exc:
            logger.warning("Auto-review meeting turn collection warning for task '%s': %s", task.task_id, exc)

        if opened_meeting_id is not None:
            try:
                all_art_ids = [aid for aid, _ in produced_artifacts]
                dec_ts = self._next_ts(floor=cur_ts)
                self._meeting_coordinator.record_master_decision(
                    MasterDecisionRequest(
                        meeting_id=opened_meeting_id,
                        task_id=task.task_id,
                        run_id=run.run_id,
                        chosen_option="Consolidate verified step deliverables for QA & Vault archival",
                        decision_summary=(
                            f"Merged {len(step_order)} step(s) across {len(distinct_workers)} agent(s); "
                            f"ready for independent QA gate."
                        ),
                        user_visible_rationale="All planned wave outputs are traceable to real session artifacts.",
                        evidence_references=all_art_ids[:32] or [f"run:{run.run_id}"],
                        action_items=[f"Verify {len(all_art_ids)} artifact(s) in QA before delivery"],
                        auth_context=master_auth,
                        timestamp=dec_ts,
                        correlation_id=corr_id,
                    )
                )
            except Exception as exc:
                logger.warning("Auto-review meeting decision closure warning for task '%s': %s", task.task_id, exc)

        try:
            lease = self._scheduler.renew_lease_heartbeat(
                LeaseHeartbeatRequest(
                    lease_id=lease.lease_id,
                    owner_token=lease.owner_token,
                    expected_fencing_token=lease.fencing_token,
                    extend_ttl_seconds=request.lease_ttl_seconds,
                    timestamp=self._next_ts(),
                ),
                auth_context=request.auth_context,
            )
        except Exception as exc:
            logger.debug("Post-meeting lease heartbeat note for run '%s': %s", run.run_id, exc)

        return lease

    def _close_open_meetings_for_run(
        self,
        *,
        task_id: str,
        run_id: str,
        target_task_status: str,
        corr_id: str,
        timestamp: datetime,
    ) -> None:
        """Fail-safe closure for any OPEN / NEEDS_MASTER_DECISION meeting linked to a terminal run."""
        if self._meeting_coordinator is None:
            return
        collab_repo = getattr(self._meeting_coordinator, "_collab", None) or getattr(
            self._meeting_coordinator, "_repo", None
        )
        if collab_repo is None or not hasattr(collab_repo, "list_meetings"):
            return
        try:
            open_meetings = [
                sm.meeting
                for sm in collab_repo.list_meetings(task_id=task_id)
                if sm.meeting.run_id == run_id and sm.meeting.status in {"OPEN", "NEEDS_MASTER_DECISION"}
            ]
        except Exception as exc:
            logger.debug("Listing open meetings failed during cleanup for run '%s': %s", run_id, exc)
            return
        if not open_meetings:
            return

        master_auth = TrustedAuthContext(
            actor_id="core.master",
            actor_kind="master_agent",
            auth_source="application_boundary",
            authenticated=True,
            allowed_actions=["meeting.decide"],
            assigned_task_ids=[task_id],
        )
        for mtg in open_meetings:
            try:
                self._meeting_coordinator.record_master_decision(
                    MasterDecisionRequest(
                        meeting_id=mtg.meeting_id,
                        task_id=task_id,
                        run_id=run_id,
                        chosen_option=f"Close meeting on terminal task status '{target_task_status}'",
                        decision_summary=f"Auto-closed open meeting after run '{run_id}' reached {target_task_status}.",
                        user_visible_rationale="Runtime terminalization ensured no agent remains seated in an open meeting.",
                        evidence_references=[f"run:{run_id}"],
                        action_items=[],
                        close_meeting=True,
                        auth_context=master_auth,
                        timestamp=self._next_ts(floor=timestamp),
                        correlation_id=corr_id,
                    )
                )
            except Exception as exc:
                logger.warning("Fail-safe meeting close warning for meeting '%s': %s", mtg.meeting_id, exc)

    def _resolve_task_intake_inbox(self, task_id: str, *, timestamp: datetime) -> None:
        """Close open NEW_TASK_INTAKE inbox rows once a task reaches terminal state."""
        if self._reception is None or not hasattr(self._reception, "resolve_task_inbox_items"):
            return
        try:
            self._reception.resolve_task_inbox_items(
                task_id,
                item_kinds=("NEW_TASK_INTAKE",),
                updated_at=timestamp,
            )
        except Exception as exc:
            logger.debug("Resolving intake inbox items skipped for task '%s': %s", task_id, exc)

    def _finalize_and_cleanup(
        self,
        *,
        task_id: str,
        run_id: str,
        lease_id: str | None,
        owner_token: str | None,
        target_task_status: str,
        target_run_status: str,
        qa_evidence: QaVerificationEvidence | None,
        checklist_items: list[Any],
        error_code: str | None,
        error_message: str | None,
        retryable: bool,
        auth_context: TrustedAuthContext,
        request: PipelineExecutionRequest,
        corr_id: str,
        skills_invoked: Sequence[str] = (),
        timestamp: datetime,
    ) -> tuple[TaskStatus, str | None, str | None, str | None, str | None, str | None, str | None]:
        """Execute Steps 18-20 atomically: terminalize BEFORE cleanup, release lease, cleanup, reconcile."""
        ts = self._next_ts(floor=timestamp)
        stored_run = self._runs.get_stored_run(run_id)
        stored_task = self._tasks.get_stored_task(task_id)
        assert stored_task is not None and stored_run is not None

        if stored_run.run.status not in TERMINAL_RUN_STATUSES or stored_task.task.status not in TERMINAL_TASK_STATUSES:
            err_ref = (
                RunErrorRef(
                    error_code=error_code or "RUNTIME_FAILURE",
                    stage="execution_pipeline",
                    message=redact_secrets(error_message or "Pipeline execution failed.")[:2000],
                    retryable=retryable,
                )
                if target_run_status in {"FAILED", "TIMED_OUT"}
                else None
            )
            exec_ev = ExecutionEvidence(
                source="core_runtime",
                run_id=run_id,
                reason=error_message or f"Pipeline reached {target_run_status}.",
                error_reference=err_ref,
                confirmed_cancelled=(target_run_status == "CANCELLED"),
                cancellation_source="core_runtime" if target_run_status == "CANCELLED" else None,
            )
            ctx = TransitionContext(
                actor_id=auth_context.actor_id,
                actor_kind=_to_transition_actor_kind(auth_context.actor_kind),
                timestamp=ts,
                reason=error_message or f"Terminalizing run='{run_id}' status={target_run_status}.",
                execution_evidence=exec_ev,
                qa_evidence=qa_evidence,
                checklist_items=checklist_items if target_task_status == "COMPLETED" else None,
                artifacts=(
                    self._metadata.list_artifacts(task_id=task_id, run_id=run_id)
                    if target_task_status == "COMPLETED"
                    else None
                ),
                correlation_id=corr_id,
            )

            if target_run_status == "SUCCEEDED" and target_task_status == "COMPLETED":
                if stored_run.run.status != "SUCCEEDED":
                    self._workflow.apply_paired_transition(
                        "complete_run_only",
                        task_id,
                        run_id,
                        ctx,
                        expected_task_version=stored_task.version,
                        expected_run_version=stored_run.version,
                    )
                refreshed_t = self._tasks.get_stored_task(task_id)
                refreshed_r = self._runs.get_stored_run(run_id)
                assert refreshed_t is not None and refreshed_r is not None
                comp_ctx = TransitionContext(
                    actor_id=qa_evidence.verifier_actor_id if qa_evidence else "qa.verifier",
                    actor_kind="qa_verifier",
                    timestamp=self._next_ts(floor=ts),
                    reason="Independent QA verified all deliverables; marking Task COMPLETED.",
                    run=refreshed_r.run,
                    qa_evidence=qa_evidence,
                    checklist_items=checklist_items,
                    artifacts=self._metadata.list_artifacts(task_id=task_id, run_id=run_id),
                    correlation_id=corr_id,
                )
                self._workflow.apply_task_transition(
                    task_id,
                    "COMPLETED",
                    comp_ctx,
                    expected_task_version=refreshed_t.version,
                )
            elif stored_run.run.status == "PENDING":
                pending_run_target = "CANCELLED" if target_run_status == "CANCELLED" else "FAILED"
                pending_task_target: TaskStatus = (
                    "CANCELLED"
                    if target_run_status == "CANCELLED"
                    else (target_task_status if target_task_status in {"BLOCKED", "FAILED"} else "FAILED")
                )
                self._workflow.apply_run_transition(
                    run_id,
                    pending_run_target,
                    ctx,
                    expected_run_version=stored_run.version,
                )
                self._workflow.apply_task_transition(
                    task_id,
                    pending_task_target,
                    TransitionContext(
                        actor_id=auth_context.actor_id,
                        actor_kind=_to_transition_actor_kind(auth_context.actor_kind),
                        timestamp=self._next_ts(floor=ts),
                        reason=error_message or f"Task {pending_task_target.lower()} before run start.",
                        execution_evidence=exec_ev,
                        correlation_id=corr_id,
                    ),
                    expected_task_version=stored_task.version,
                )
            elif target_run_status == "TIMED_OUT":
                self._workflow.apply_paired_transition(
                    "timeout",
                    task_id,
                    run_id,
                    ctx,
                    expected_task_version=stored_task.version,
                    expected_run_version=stored_run.version,
                    target_task_status=target_task_status if target_task_status in {"FAILED", "BLOCKED"} else "FAILED",
                )
            elif target_run_status == "CANCELLED":
                self._workflow.apply_paired_transition(
                    "cancel",
                    task_id,
                    run_id,
                    ctx,
                    expected_task_version=stored_task.version,
                    expected_run_version=stored_run.version,
                )
            else:
                self._workflow.apply_paired_transition(
                    "fail",
                    task_id,
                    run_id,
                    ctx,
                    expected_task_version=stored_task.version,
                    expected_run_version=stored_run.version,
                    target_task_status=target_task_status if target_task_status in {"FAILED", "BLOCKED"} else "FAILED",
                )

        # Close any lingering OPEN / NEEDS_MASTER_DECISION meetings and resolve intake inbox items
        if target_task_status in TERMINAL_TASK_STATUSES:
            self._close_open_meetings_for_run(
                task_id=task_id,
                run_id=run_id,
                target_task_status=target_task_status,
                corr_id=corr_id,
                timestamp=ts,
            )
            self._resolve_task_intake_inbox(task_id, timestamp=ts)

        # Release budget reservations (non-succeeded or leftover remainder) & Scheduler lease
        if target_run_status != "SUCCEEDED":
            try:
                self._resources.release_execution_budget(
                    task_id=task_id,
                    run_id=run_id,
                    target_status="RELEASED",
                    auth_context=auth_context,
                    timestamp=self._next_ts(floor=ts),
                )
            except Exception as exc:
                logger.debug("Budget release note for run '%s': %s", run_id, exc)

        queue_term = "COMPLETED" if target_run_status == "SUCCEEDED" else ("CANCELLED" if target_run_status == "CANCELLED" else "FAILED")
        self._safe_release_lease(
            lease_id=lease_id,
            owner_token=owner_token,
            run_id=run_id,
            terminal_queue_status=queue_term,
            reason=f"Run '{run_id}' reached '{target_run_status}'.",
            auth_context=auth_context,
            timestamp=self._next_ts(floor=ts),
        )

        # Step 19: Post-terminal safe cleanup strictly AFTER terminalization
        cleanup_ts = self._next_ts(floor=ts)
        cleanup_id, cleanup_status, handoff_obj = self._ensure_post_terminal_cleanup(
            task_id=task_id,
            run_id=run_id,
            temp_targets=request.temp_targets,
            preserve_paths=request.preserve_paths,
            deliver_to_process=request.deliver_to_process_on_cleanup,
            note=f"Post-terminal cleanup for run '{run_id}' ({target_run_status}).",
            auth_context=auth_context,
            timestamp=cleanup_ts,
        )

        handoff_id = handoff_obj.handoff_id if handoff_obj is not None else None
        handoff_status = handoff_obj.handoff_status if handoff_obj is not None else None
        retro_id = handoff_obj.retrospective_id if handoff_obj is not None else None
        # Step 20: Process learning handoff reconciler
        if (
            request.auto_reconcile_process_handoff
            and self._process_reconciler is not None
            and handoff_obj is not None
            and handoff_obj.handoff_status == "PENDING_PROCESS_LINK"
        ):
            rec_item = self._process_reconciler.reconcile_handoff(
                handoff_obj.handoff_id,
                auth_context=auth_context,
                timestamp=self._next_ts(floor=cleanup_ts),
            )
            if rec_item.retrospective_id is not None:
                retro_id = rec_item.retrospective_id
                handoff_status = "DELIVERED_TO_PROCESS"

        latest_t = self._tasks.get_task(task_id)
        latest_r = self._runs.get_run(run_id)
        if self._experience_capture_hook is not None and latest_t is not None:
            try:
                raw_ev_mode = (
                    str(request.metadata.get("execution_evidence_mode") or "").strip()
                    if isinstance(request.metadata, dict)
                    else ""
                )
                hook_kwargs: dict[str, Any] = {}
                if raw_ev_mode in {"single_turn_synthesis", "tool_grounded"}:
                    hook_kwargs["execution_evidence_mode"] = raw_ev_mode
                self._experience_capture_hook(
                    task_id=task_id,
                    run_id=run_id,
                    task_title=latest_t.title or task_id,
                    task_description=latest_t.description or "",
                    task_status=latest_t.status,
                    provider_id=request.provider_id,
                    model_id=request.model_id,
                    qa_status=qa_evidence.verification_status if qa_evidence is not None else "UNKNOWN",
                    retrospective_id=retro_id,
                    capability_tags=(
                        [str(request.metadata["capability_id"])]
                        if isinstance(request.metadata, dict) and request.metadata.get("capability_id")
                        else ()
                    ),
                    skills_invoked=list(skills_invoked),
                    campaign_id=(
                        str(request.metadata["campaign_id"])
                        if isinstance(request.metadata, dict) and request.metadata.get("campaign_id")
                        else None
                    ),
                    campaign_task_id=(
                        str(request.metadata["campaign_task_id"])
                        if isinstance(request.metadata, dict) and request.metadata.get("campaign_task_id")
                        else None
                    ),
                    error_code=error_code,
                    error_message=error_message,
                    auth_context=auth_context,
                    timestamp=self._next_ts(floor=cleanup_ts),
                    **hook_kwargs,
                )
            except Exception as exc:
                logger.warning("Non-fatal experience capture error for task '%s': %s", task_id, exc)
        return (
            latest_t.status if latest_t else target_task_status,  # type: ignore[return-value]
            latest_r.status if latest_r else target_run_status,
            cleanup_id,
            cleanup_status,
            handoff_id,
            handoff_status,
            retro_id,
        )

    def execute_pipeline(self, request: PipelineExecutionRequest) -> PipelineExecutionResult:
        """Execute the full 20-step pipeline from intake through cleanup and process handoff."""
        corr_id = request.correlation_id or f"corr-{request.request_id}"
        self._emit_runtime_event(
            event_type="runtime.pipeline_step_recorded",
            timestamp=self._next_ts(request.timestamp),
            task_id=request.task_id,
            actor_id=request.auth_context.actor_id,
            correlation_id=corr_id,
            payload={"step": "pipeline_started", "trace_id": corr_id},
        )

        # Steps 1-3: Intake & workspace checks
        task, intake_id, conv_id, early_result = self._step_intake_and_prepare(request, corr_id)
        if early_result is not None:
            return early_result

        # Steps 4-5: Master plan & dynamic team assignment
        applied_plan, team_proposal, checklist_items, plan_early = self._step_plan_and_assign_team(
            task=task,
            request=request,
            corr_id=corr_id,
        )
        if plan_early is not None:
            return plan_early.model_copy(
                update={"intake_id": intake_id, "conversation_id": conv_id}
            )
        assert applied_plan is not None and team_proposal is not None

        task = self._tasks.get_task(task.task_id) or task
        step_order = applied_plan.plan.topological_order()
        step_by_id = {s.step_id: s for s in applied_plan.plan.steps}
        step_input_by_id = {s.step_id: s for s in request.steps}
        step_agent_map = {
            entry.step_id: entry.assigned_agent_id
            for entry in team_proposal.proposal.step_assignments
            if entry.assigned_agent_id is not None
        }
        primary_worker = step_agent_map[step_order[0]]

        # Steps 6-7: Scheduler admission, PENDING Run, Lease acquisition (or resume active RUNNING Run)
        sched_ts = self._next_ts(floor=task.updated_at or task.created_at)
        self._ensure_scheduler_policy(
            provider_id=request.provider_id,
            connection_id=request.connection_id,
            model_id=request.model_id,
            auth_context=request.auth_context,
            timestamp=sched_ts,
        )
        resuming_run = False
        existing_active_run = (
            self._runs.get_run(task.active_run_id)
            if task.status == "RUNNING" and task.active_run_id is not None
            else None
        )
        if existing_active_run is not None and existing_active_run.status == "RUNNING":
            resuming_run = True
            pending_run = existing_active_run
            inv_id = existing_active_run.invocation_id or request.invocation_id or f"inv-{uuid.uuid4().hex[:12]}"
            existing_lease = self._scheduler._require_repo().get_latest_lease_for_task(
                task.task_id, run_id=pending_run.run_id
            )
            if existing_lease is not None and existing_lease.state in {"RESERVED", "ACTIVE"}:
                ok_lease, _ = self._scheduler.validate_lease_fencing(
                    lease_id=existing_lease.lease_id,
                    now=sched_ts,
                    task_id=task.task_id,
                    run_id=pending_run.run_id,
                    owner_token=existing_lease.owner_token,
                    expected_fencing_token=existing_lease.fencing_token,
                )
                lease = existing_lease if ok_lease else None
            else:
                lease = None
            if lease is None:
                try:
                    self._scheduler.enqueue_task(
                        EnqueueTaskRequest(
                            task_id=task.task_id,
                            run_id=pending_run.run_id,
                            provider_id=request.provider_id,
                            connection_id=request.connection_id,
                            model_id=request.model_id,
                            priority=request.priority,
                            requested_quota_units=request.requested_quota_units,
                            assigned_worker_id=primary_worker,
                            idempotency_key=f"queue:{task.task_id}:{pending_run.run_id}:resume",
                            timestamp=self._next_ts(floor=sched_ts),
                        ),
                        auth_context=request.auth_context,
                    )
                except Exception as exc:
                    logger.debug("Resume enqueue note for run '%s': %s", pending_run.run_id, exc)
                reserve_res = self._scheduler.reserve_next_execution(
                    worker_id=primary_worker,
                    now=self._next_ts(floor=sched_ts),
                    auth_context=request.auth_context,
                    lease_ttl_seconds=request.lease_ttl_seconds,
                    connection_filter=request.connection_id,
                    task_filter=task.task_id,
                    run_filter=pending_run.run_id,
                )
                if reserve_res.lease is None:
                    return PipelineExecutionResult(
                        task_id=task.task_id,
                        run_id=pending_run.run_id,
                        intake_id=intake_id,
                        conversation_id=conv_id,
                        plan_id=applied_plan.plan_id,
                        team_proposal_id=team_proposal.proposal_id,
                        task_status="BLOCKED",
                        run_status=pending_run.status,
                        error_code=reserve_res.decision.reason_code,
                        error_message=reserve_res.decision.reason,
                        correlation_id=corr_id,
                    )
                lease = self._scheduler.confirm_execution_started(
                    ExecutionStartConfirmRequest(
                        lease_id=reserve_res.lease.lease_id,
                        owner_token=reserve_res.lease.owner_token,
                        run_id=pending_run.run_id,
                        expected_record_version=reserve_res.lease.record_version,
                        timestamp=self._next_ts(floor=sched_ts),
                    ),
                    auth_context=request.auth_context,
                )
        else:
            inv_id = request.invocation_id or f"inv-{uuid.uuid4().hex[:12]}"
            pending_run = self._workflow.create_run(
                Run(
                    task_id=task.task_id,
                    runtime_id=self._runtime_id,
                    invocation_id=inv_id,
                    correlation_id=corr_id,
                    status="PENDING",
                    provider_id=request.provider_id,
                    connection_id=request.connection_id,
                    model_id=request.model_id,
                )
            ).run

            self._scheduler.enqueue_task(
                EnqueueTaskRequest(
                    task_id=task.task_id,
                    run_id=pending_run.run_id,
                    provider_id=request.provider_id,
                    connection_id=request.connection_id,
                    model_id=request.model_id,
                    priority=request.priority,
                    requested_quota_units=request.requested_quota_units,
                    assigned_worker_id=primary_worker,
                    idempotency_key=f"queue:{task.task_id}:{pending_run.run_id}",
                    timestamp=self._next_ts(floor=sched_ts),
                ),
                auth_context=request.auth_context,
            )
            reserve_res = self._scheduler.reserve_next_execution(
                worker_id=primary_worker,
                now=self._next_ts(floor=sched_ts),
                auth_context=request.auth_context,
                lease_ttl_seconds=request.lease_ttl_seconds,
                connection_filter=request.connection_id,
                task_filter=task.task_id,
                run_filter=pending_run.run_id,
            )
            if reserve_res.lease is None:
                stored_t = self._tasks.get_stored_task(task.task_id)
                if stored_t is not None and stored_t.task.status == "ASSIGNED":
                    self._workflow.apply_task_transition(
                        task.task_id,
                        "BLOCKED",
                        TransitionContext(
                            actor_id=request.auth_context.actor_id,
                            actor_kind=_to_transition_actor_kind(request.auth_context.actor_kind),
                            timestamp=self._next_ts(floor=sched_ts),
                            reason=reserve_res.decision.reason,
                            correlation_id=corr_id,
                        ),
                        expected_task_version=stored_t.version,
                    )
                return PipelineExecutionResult(
                    task_id=task.task_id,
                    run_id=pending_run.run_id,
                    intake_id=intake_id,
                    conversation_id=conv_id,
                    plan_id=applied_plan.plan_id,
                    team_proposal_id=team_proposal.proposal_id,
                    task_status="BLOCKED",
                    run_status=pending_run.status,
                    error_code=reserve_res.decision.reason_code,
                    error_message=reserve_res.decision.reason,
                    correlation_id=corr_id,
                )

            lease = reserve_res.lease
        with self._handle_lock:
            self._active_leases[pending_run.run_id] = (lease.lease_id, lease.owner_token, lease.fencing_token)

        # Step 8: Atomic Resource Budget Pre-Check & Reservation BEFORE Step 10/11
        step_costs: list[float] = []
        step_tokens: list[int] = []
        for sid in step_order:
            cfg = step_input_by_id.get(sid)
            c_val = cfg.estimated_cost_usd if cfg is not None and cfg.estimated_cost_usd is not None else request.estimated_cost_usd
            t_val = cfg.estimated_tokens if cfg is not None and cfg.estimated_tokens is not None else request.estimated_tokens
            if c_val is not None:
                step_costs.append(c_val)
            if t_val is not None:
                step_tokens.append(t_val)
        total_est_cost = sum(step_costs) if step_costs else None
        total_est_tokens = sum(step_tokens) if step_tokens else None

        budget_out = self._resources.reserve_execution_budget(
            BudgetReservationRequest(
                task_id=task.task_id,
                run_id=pending_run.run_id,
                project_id=task.project_id,
                step_id=step_order[0],
                provider_id=request.provider_id,
                connection_id=request.connection_id,
                model_id=request.model_id,
                estimated_cost_usd=total_est_cost,
                estimated_tokens=total_est_tokens,
                quota_units_reserved=request.requested_quota_units,
                approval_id=request.approval_id,
                idempotency_key=f"budget-res:{pending_run.run_id}",
                timestamp=self._next_ts(floor=sched_ts),
            ),
            auth_context=request.auth_context,
        )
        if not budget_out.allowed:
            self._safe_release_lease(
                lease_id=lease.lease_id,
                owner_token=lease.owner_token,
                run_id=pending_run.run_id,
                terminal_queue_status="FAILED",
                reason=budget_out.reason,
                auth_context=request.auth_context,
                timestamp=self._next_ts(floor=sched_ts),
            )
            if budget_out.decision == "APPROVAL_REQUIRED":
                apr_id = self._transition_task_to_waiting_approval(
                    task_id=task.task_id,
                    run_id=pending_run.run_id,
                    action="task.transition",
                    resource=f"resources:budget:{task.task_id}",
                    risk_summary=budget_out.reason,
                    request_fingerprint=f"budget:{task.task_id}:{pending_run.run_id}",
                    auth_context=request.auth_context,
                    correlation_id=corr_id,
                    timestamp=self._next_ts(floor=sched_ts),
                )
                return PipelineExecutionResult(
                    task_id=task.task_id,
                    run_id=pending_run.run_id,
                    intake_id=intake_id,
                    conversation_id=conv_id,
                    plan_id=applied_plan.plan_id,
                    team_proposal_id=team_proposal.proposal_id,
                    lease_id=lease.lease_id,
                    fencing_token=lease.fencing_token,
                    task_status="WAITING_APPROVAL",
                    run_status="BLOCKED",
                    approval_id=apr_id,
                    error_code=budget_out.reason_code,
                    error_message=budget_out.reason,
                    correlation_id=corr_id,
                )

            stored_r = self._runs.get_stored_run(pending_run.run_id)
            stored_t = self._tasks.get_stored_task(task.task_id)
            if stored_r and stored_t:
                fail_ctx = TransitionContext(
                    actor_id=request.auth_context.actor_id,
                    actor_kind=_to_transition_actor_kind(request.auth_context.actor_kind),
                    timestamp=self._next_ts(floor=sched_ts),
                    reason=budget_out.reason,
                    execution_evidence=ExecutionEvidence(
                        source="core_runtime",
                        run_id=pending_run.run_id,
                        reason=budget_out.reason,
                        error_reference=RunErrorRef(
                            error_code=budget_out.reason_code,
                            stage="resource_budget_precheck",
                            message=budget_out.reason,
                            retryable=False,
                        ),
                    ),
                    correlation_id=corr_id,
                )
                self._workflow.apply_paired_transition(
                    "fail",
                    task.task_id,
                    pending_run.run_id,
                    fail_ctx,
                    expected_task_version=stored_t.version,
                    expected_run_version=stored_r.version,
                    target_task_status="BLOCKED",
                )
            return PipelineExecutionResult(
                task_id=task.task_id,
                run_id=pending_run.run_id,
                intake_id=intake_id,
                conversation_id=conv_id,
                plan_id=applied_plan.plan_id,
                team_proposal_id=team_proposal.proposal_id,
                lease_id=lease.lease_id,
                fencing_token=lease.fencing_token,
                task_status="BLOCKED",
                run_status="FAILED",
                error_code=budget_out.reason_code,
                error_message=budget_out.reason,
                correlation_id=corr_id,
            )

        # Steps 10-13: 3-Phase Wave Execution -> Engine -> Immediate usage -> Handoff
        run_cancel_event = threading.Event()
        owned_handle = CoordinatorOwnedHandle(
            execution_id=f"exec-{pending_run.run_id}",
            owner_token=lease.owner_token,
            cancel_event=run_cancel_event,
        )
        with self._handle_lock:
            self._active_run_cancel_events[pending_run.run_id] = run_cancel_event
            self._active_handles[pending_run.run_id] = {"__run__": owned_handle}

        step_summaries: list[PipelineStepSummary] = []
        step_producers: dict[str, tuple[str, str, list[str]]] = {}
        completed_step_ids: set[str] = set()
        last_ledger_id: str | None = None
        last_response_text: str | None = None
        produced_artifacts: list[tuple[str, str]] = []
        observed_task_skills: list[str] = []
        run_started = resuming_run
        if resuming_run:
            existing_sessions = self._worker_sessions._worker_sessions.list_stored_sessions(
                task_id=task.task_id, run_id=pending_run.run_id
            )
            existing_arts = self._metadata.list_artifacts(task_id=task.task_id, run_id=pending_run.run_id)
            for art in existing_arts:
                produced_artifacts.append((art.artifact_id, art.owner_agent_id))
            for sess in existing_sessions:
                if sess.session.status == "CLOSED":
                    completed_step_ids.add(sess.binding.step_id)
                    step_art_ids = [
                        art.artifact_id
                        for art in existing_arts
                        if art.owner_agent_id == sess.binding.agent_id
                    ]
                    step_producers[sess.binding.step_id] = (
                        sess.binding.agent_id,
                        sess.session.session_id,
                        step_art_ids,
                    )
                    step_summaries.append(
                        PipelineStepSummary(
                            step_id=sess.binding.step_id,
                            agent_id=sess.binding.agent_id,
                            session_id=sess.session.session_id,
                            outcome_status="CLOSED",
                            artifact_ids=step_art_ids,
                        )
                    )
            if self._resources._ledger is not None:
                from core.departments.resources_models import ResourceLedgerQuery

                prior_entries = self._resources._ledger.list_ledger_entries(
                    ResourceLedgerQuery(task_id=task.task_id, run_id=pending_run.run_id)
                )
                if prior_entries:
                    last_ledger_id = prior_entries[-1].ledger_entry_id

        failure_code: str | None = None
        failure_msg: str | None = None
        target_task_status = "COMPLETED"
        target_run_status = "SUCCEEDED"
        failure_retryable = False

        wave_layers = applied_plan.plan.topological_layers()
        step_idx_by_id = {sid: pos for pos, sid in enumerate(step_order)}

        try:
            for layer_steps in wave_layers:
                if failure_code is not None:
                    break
                pending_wave = [s for s in layer_steps if s.step_id not in completed_step_ids]
                if not pending_wave:
                    continue

                attempt_map: dict[str, int] = {s.step_id: 0 for s in pending_wave}
                retry_notes_by_step: dict[str, str] = {}
                wave_queue = list(pending_wave)

                while wave_queue and failure_code is None:
                    if run_cancel_event.is_set() or owned_handle.cancel_event.is_set():
                        target_task_status = "CANCELLED"
                        target_run_status = "CANCELLED"
                        failure_code = "CANCEL_CONFIRMED"
                        failure_msg = "Execution cancelled between steps."
                        break

                    live_task = self._tasks.get_task(task.task_id)
                    if live_task is not None and live_task.status in {"BLOCKED", "CANCELLED", "WAITING_APPROVAL"}:
                        target_task_status = live_task.status
                        target_run_status = "CANCELLED" if live_task.status == "CANCELLED" else "FAILED"
                        failure_code = "INTERRUPTED_BY_OPERATOR"
                        failure_msg = f"Execution paused or stopped ({live_task.status})."
                        break

                    pass_ts = self._next_ts()
                    valid_lease, valid_code = self._scheduler.validate_lease_fencing(
                        lease_id=lease.lease_id,
                        now=pass_ts,
                        task_id=task.task_id,
                        run_id=pending_run.run_id,
                        owner_token=lease.owner_token,
                        expected_fencing_token=lease.fencing_token,
                    )
                    if not valid_lease:
                        target_task_status = "BLOCKED"
                        target_run_status = "FAILED"
                        failure_code = valid_code
                        failure_msg = (
                            f"Lease fencing validation failed before step '{wave_queue[0].step_id}': {valid_code}."
                        )
                        break

                    # Phase 1 (Main Thread): Preflight, Handoffs, Start transition, and Session Prep
                    prepared_batch: list[tuple[PlanStepSpec, str, list[str], WorkerExecutionRequest, PreparedWorkerStep | None, WorkerExecutionOutcome | None, CoordinatorOwnedHandle, int, datetime]] = []
                    for plan_step in wave_queue:
                        step_id = plan_step.step_id
                        idx = step_idx_by_id[step_id]
                        attempt = attempt_map[step_id]
                        step_cfg = step_input_by_id.get(step_id)
                        agent_id = step_agent_map[step_id]
                        if step_cfg is not None and step_cfg.timeout_seconds is not None:
                            step_timeout = step_cfg.timeout_seconds
                        elif "timeout_seconds" in request.model_fields_set:
                            step_timeout = request.timeout_seconds
                        else:
                            manifest_limit = self._worker_sessions.get_agent_timeout_limit(agent_id)
                            step_timeout = (
                                float(manifest_limit)
                                if manifest_limit is not None
                                else request.timeout_seconds
                            )
                        step_ts = self._next_ts()

                        handoff_pkgs, acked_handoff_ids = self._run_step_handoffs(
                            task=task,
                            run=pending_run,
                            plan=applied_plan,
                            step=plan_step,
                            target_agent_id=agent_id,
                            step_producers=step_producers,
                            auth_context=request.auth_context,
                            corr_id=corr_id,
                            timestamp=step_ts,
                        )

                        ws_scope = _resolve_step_workspace_scope(task.task_id, plan_step)
                        expanded_outputs = {
                            out.replace("{task_id}", task.task_id).strip().lstrip("./").replace("\\", "/")
                            for out in plan_step.expected_outputs
                        }
                        raw_scope_path = self._config.workspace_root / ws_scope
                        scope_dir = raw_scope_path.parent if ws_scope in expanded_outputs else raw_scope_path
                        scope_dir.mkdir(parents=True, exist_ok=True)
                        (self._config.workspace_root / "workspace" / task.task_id / "outputs").mkdir(
                            parents=True, exist_ok=True
                        )

                        idem_key = (
                            f"step:{pending_run.run_id}:{step_id}"
                            if attempt == 0
                            else f"step:{pending_run.run_id}:{step_id}:att{attempt}"
                        )
                        handoff_texts = [
                            str(getattr(pkg, "source_summary", None) if not isinstance(pkg, str) else pkg)
                            for pkg in handoff_pkgs
                            if (getattr(pkg, "source_summary", None) if not isinstance(pkg, str) else pkg)
                        ]
                        track_name = (
                            str(request.metadata.get("track") or "standard").strip()
                            if isinstance(request.metadata, dict)
                            else "standard"
                        )
                        combined_step_context = _assemble_compact_step_context(
                            task_title=task.title,
                            task_description=task.description,
                            step_description=plan_step.description,
                            step_extra=getattr(step_cfg, "additional_context", None) if step_cfg else None,
                            handoff_summaries=handoff_texts,
                            retry_note=retry_notes_by_step.get(step_id),
                            track=track_name,
                        )

                        pinned_skills: list[str] = []
                        if isinstance(request.metadata, dict):
                            for meta_key in ("requested_skills", "pinned_skills"):
                                raw_meta_skills = request.metadata.get(meta_key)
                                items = (
                                    [s.strip() for s in raw_meta_skills.split(",")]
                                    if isinstance(raw_meta_skills, str)
                                    else list(raw_meta_skills or ())
                                    if isinstance(raw_meta_skills, (list, tuple, set))
                                    else []
                                )
                                for sk in items:
                                    clean_sk = str(sk).strip()
                                    if clean_sk and clean_sk not in pinned_skills:
                                        pinned_skills.append(clean_sk)
                        discovered_skills: list[str] = []
                        if self._skill_discovery_fn is not None:
                            try:
                                auto_skills = self._skill_discovery_fn(
                                    prompt=f"{task.title or ''} {request.prompt} {plan_step.title}",
                                    agent_id=agent_id,
                                )
                                discovered_skills = [
                                    str(sk).strip() for sk in (auto_skills or ()) if str(sk).strip()
                                ]
                            except Exception as exc:
                                logger.debug("Skill discovery skipped for step '%s': %s", step_id, exc)
                        req_skills = select_skills_for_step(
                            discovered_skills,
                            query_text=f"{task.title or ''} {plan_step.title} {plan_step.description or ''}",
                            pinned_skills=pinned_skills,
                            max_skills=3,
                        )

                        worker_req = WorkerExecutionRequest(
                            task_id=task.task_id,
                            plan_id=applied_plan.plan_id,
                            team_proposal_id=team_proposal.proposal_id,
                            step_id=step_id,
                            agent_id=agent_id,
                            actor_id=request.auth_context.actor_id,
                            actor_kind=_to_transition_actor_kind(request.auth_context.actor_kind),
                            auth_context=request.auth_context,
                            workspace_root=str(self._config.workspace_root),
                            workspace_scope=ws_scope,
                            timestamp=step_ts,
                            run_id=pending_run.run_id,
                            provider_id=request.provider_id,
                            connection_id=request.connection_id,
                            model_id=request.model_id,
                            timeout_seconds=step_timeout,
                            idempotency_key=idem_key,
                            correlation_id=corr_id,
                            approval_id=request.approval_id if (idx == 0 and attempt == 0) else None,
                            handoff_ids=acked_handoff_ids,
                            require_acknowledged_handoffs=bool(acked_handoff_ids),
                            expected_artifacts=list(plan_step.expected_outputs),
                            requested_skills=req_skills,
                            additional_context=combined_step_context,
                            lease_id=lease.lease_id,
                            lease_owner_token=lease.owner_token,
                            lease_fencing_token=lease.fencing_token,
                            estimated_cost_usd=(step_cfg.estimated_cost_usd if step_cfg else request.estimated_cost_usd),
                            estimated_tokens=(step_cfg.estimated_tokens if step_cfg else request.estimated_tokens),
                            requested_quota_units=(
                                step_cfg.requested_quota_units if step_cfg else request.requested_quota_units
                            ),
                        )

                        preflight = self._worker_sessions.run_execution_preflight(worker_req)
                        if not preflight.allowed:
                            blocked_code = (
                                preflight.blocking_codes[0]
                                if preflight.blocking_codes
                                else "WORKER_PREFLIGHT_BLOCKED"
                            )
                            failed_msgs = [c.message for c in preflight.checks if not c.passed]
                            blocked_msg = "; ".join(failed_msgs) or f"Worker preflight blocked ({blocked_code})."
                            cls_err = classify_runtime_error(error_code=blocked_code, message=blocked_msg)
                            target_task_status = cls_err.target_task_status
                            target_run_status = cls_err.target_run_status
                            failure_code = cls_err.error_code
                            failure_msg = cls_err.safe_message
                            break

                        if not run_started:
                            stored_t = self._tasks.get_stored_task(task.task_id)
                            stored_r = self._runs.get_stored_run(pending_run.run_id)
                            assert stored_t is not None and stored_r is not None
                            start_ts = self._next_ts(floor=step_ts)
                            self._workflow.apply_paired_transition(
                                "start",
                                task.task_id,
                                pending_run.run_id,
                                TransitionContext(
                                    actor_id=request.auth_context.actor_id,
                                    actor_kind=_to_transition_actor_kind(request.auth_context.actor_kind),
                                    timestamp=start_ts,
                                    reason=f"Starting unified runtime run '{pending_run.run_id}'.",
                                    execution_evidence=ExecutionEvidence(
                                        source="core_runtime",
                                        run_id=pending_run.run_id,
                                        invocation_id=inv_id,
                                        reason="Preflight passed; starting Run execution.",
                                    ),
                                    correlation_id=corr_id,
                                ),
                                expected_task_version=stored_t.version,
                                expected_run_version=stored_r.version,
                            )
                            lease = self._scheduler.confirm_execution_started(
                                ExecutionStartConfirmRequest(
                                    lease_id=lease.lease_id,
                                    owner_token=lease.owner_token,
                                    run_id=pending_run.run_id,
                                    expected_record_version=lease.record_version,
                                    timestamp=self._next_ts(floor=start_ts),
                                ),
                                auth_context=request.auth_context,
                            )
                            run_started = True

                        att_ts = self._next_ts()
                        att_req = worker_req.model_copy(update={"timestamp": att_ts})
                        with self._handle_lock:
                            if run_cancel_event.is_set():
                                target_task_status = "CANCELLED"
                                target_run_status = "CANCELLED"
                                failure_code = "CANCEL_CONFIRMED"
                                failure_msg = "Execution cancelled before step attempt."
                                break
                            step_handle = CoordinatorOwnedHandle(
                                execution_id=f"exec-{pending_run.run_id}-s{idx}-a{attempt}",
                                owner_token=lease.owner_token,
                                cancel_event=run_cancel_event,
                            )
                            self._active_handles.setdefault(pending_run.run_id, {})[step_id] = step_handle

                        prepared_or_out = self._worker_sessions.prepare_worker_step(
                            att_req,
                            execution_handle=step_handle,
                            handoff_packages=handoff_pkgs,
                        )
                        if isinstance(prepared_or_out, WorkerExecutionOutcome):
                            prepared_batch.append(
                                (plan_step, agent_id, acked_handoff_ids, att_req, None, prepared_or_out, step_handle, attempt, att_ts)
                            )
                        else:
                            prepared_batch.append(
                                (plan_step, agent_id, acked_handoff_ids, att_req, prepared_or_out, None, step_handle, attempt, att_ts)
                            )

                    if failure_code is not None:
                        for _, _, _, _, _, _, sh, _, _ in prepared_batch:
                            sh.mark_finished()
                        break

                    # Phase 2: Execute EngineAdapters (bounded concurrency=2) with background lease heartbeat
                    exec_items = [(i, item[4]) for i, item in enumerate(prepared_batch) if item[4] is not None]
                    raw_exec_map: dict[int, Any] = {}
                    parallel_wave = len(exec_items) > 1
                    stop_hb = threading.Event()
                    lease_lock = threading.Lock()
                    current_lease = [lease]
                    hb_thread: threading.Thread | None = None
                    if exec_items and request.lease_ttl_seconds >= 30:
                        hb_interval = max(5.0, min(60.0, request.lease_ttl_seconds * 0.4))

                        def _heartbeat_loop() -> None:
                            while not stop_hb.wait(timeout=hb_interval):
                                with lease_lock:
                                    cur = current_lease[0]
                                try:
                                    renewed = self._scheduler.renew_lease_heartbeat(
                                        LeaseHeartbeatRequest(
                                            lease_id=cur.lease_id,
                                            owner_token=cur.owner_token,
                                            expected_fencing_token=cur.fencing_token,
                                            extend_ttl_seconds=request.lease_ttl_seconds,
                                            timestamp=self._next_ts(),
                                        ),
                                        auth_context=request.auth_context,
                                    )
                                    with lease_lock:
                                        current_lease[0] = renewed
                                except Exception as hb_exc:
                                    logger.debug("Wave background lease heartbeat stopped for run '%s': %s", pending_run.run_id, hb_exc)
                                    return

                        hb_thread = threading.Thread(
                            target=_heartbeat_loop,
                            name=f"aiv-hb-{pending_run.run_id[:8]}",
                            daemon=True,
                        )
                        hb_thread.start()

                    try:
                        if parallel_wave:
                            with ThreadPoolExecutor(max_workers=2, thread_name_prefix="aiv-wave") as wave_pool:
                                futures = {
                                    i: wave_pool.submit(
                                        self._worker_sessions.invoke_worker_engine,
                                        prep,
                                        buffer_events=True,
                                    )
                                    for i, prep in exec_items
                                }
                                for i, fut in futures.items():
                                    raw_exec_map[i] = fut.result()
                        elif exec_items:
                            i, prep = exec_items[0]
                            raw_exec_map[i] = self._worker_sessions.invoke_worker_engine(
                                prep,
                                buffer_events=False,
                            )
                    finally:
                        stop_hb.set()
                        if hb_thread is not None:
                            hb_thread.join(timeout=2.0)
                        with lease_lock:
                            lease = current_lease[0]
                        for _, _, _, _, _, _, sh, _, _ in prepared_batch:
                            sh.mark_finished()
                            with self._handle_lock:
                                run_map = self._active_handles.get(pending_run.run_id)
                                if run_map is not None:
                                    for sid_key in list(run_map.keys()):
                                        if run_map[sid_key] is sh:
                                            run_map.pop(sid_key, None)

                    # Phase 3 (Main Thread): Flush buffered events, finalize sessions, record usage, archive
                    next_queue: list[PlanStepSpec] = []
                    finalized_indices: set[int] = set()
                    try:
                        for batch_idx, (
                            plan_step,
                            agent_id,
                            acked_handoff_ids,
                            _att_req,
                            prep,
                            immediate_out,
                            _step_handle,
                            attempt,
                            att_ts,
                        ) in enumerate(prepared_batch):
                            step_id = plan_step.step_id
                            step_cfg = step_input_by_id.get(step_id)
                            step_safe_retry = step_cfg.safe_retry if step_cfg is not None else request.safe_retry
                            outcome = (
                                self._worker_sessions.finalize_worker_step(prep, raw_exec_map[batch_idx])
                                if prep is not None
                                else immediate_out
                            )
                            finalized_indices.add(batch_idx)
                            assert outcome is not None

                            usage_ts = self._next_ts(floor=att_ts)
                            ledger_id = self._record_step_usage_immediately(
                                task=task,
                                run=pending_run,
                                step_id=step_id,
                                agent_id=agent_id,
                                session_id=outcome.session_id,
                                request=request,
                                outcome=outcome,
                                attempt=attempt,
                                timestamp=usage_ts,
                            )
                            if ledger_id is not None:
                                last_ledger_id = ledger_id

                            step_skills: list[str] = list(_att_req.requested_skills or [])
                            eng_meta = (
                                outcome.engine_result.metadata
                                if outcome.engine_result is not None and isinstance(outcome.engine_result.metadata, dict)
                                else {}
                            )
                            for extra_k in ("projected_skills", "injected_skills"):
                                extra_vals = eng_meta.get(extra_k) or ()
                                if isinstance(extra_vals, (list, tuple, set)):
                                    for sk in extra_vals:
                                        clean_sk = str(sk).strip()
                                        if clean_sk and clean_sk not in step_skills:
                                            step_skills.append(clean_sk)
                            if step_skills:
                                step_skill_outcome = (
                                    "SUCCEEDED"
                                    if (
                                        outcome.status == "CLOSED"
                                        and outcome.engine_result is not None
                                        and outcome.engine_result.status == "SUCCEEDED"
                                    )
                                    else ("FAILED" if outcome.status in {"FAILED", "TERMINATED"} else "UNVERIFIED")
                                )
                                for sid in step_skills:
                                    if sid not in observed_task_skills:
                                        observed_task_skills.append(sid)
                                    self._emit_runtime_event(
                                        event_type="skill.usage_observed",
                                        timestamp=self._next_ts(floor=usage_ts),
                                        task_id=task.task_id,
                                        run_id=pending_run.run_id,
                                        actor_id=agent_id,
                                        correlation_id=corr_id,
                                        payload={
                                            "skill_id": sid,
                                            "agent_id": agent_id,
                                            "step_id": step_id,
                                            "outcome": step_skill_outcome,
                                            "participated": True,
                                            "notes": f"Skill '{sid}' projected/used during step '{step_id}'.",
                                        },
                                    )

                            still_valid, post_code = self._scheduler.validate_lease_fencing(
                                lease_id=lease.lease_id,
                                now=self._next_ts(floor=usage_ts),
                                task_id=task.task_id,
                                run_id=pending_run.run_id,
                                owner_token=lease.owner_token,
                                expected_fencing_token=lease.fencing_token,
                            )
                            if not still_valid:
                                target_task_status = "BLOCKED"
                                target_run_status = "FAILED"
                                failure_code = post_code
                                failure_msg = f"Lease invalidated during step '{step_id}': {post_code}."
                                break

                            try:
                                lease = self._scheduler.renew_lease_heartbeat(
                                    LeaseHeartbeatRequest(
                                        lease_id=lease.lease_id,
                                        owner_token=lease.owner_token,
                                        expected_fencing_token=lease.fencing_token,
                                        extend_ttl_seconds=request.lease_ttl_seconds,
                                        timestamp=self._next_ts(floor=usage_ts),
                                    ),
                                    auth_context=request.auth_context,
                                )
                            except Exception as exc:
                                logger.debug("Lease heartbeat skipped after step '%s': %s", step_id, exc)

                            suspicious_empty_code: str | None = None
                            suspicious_empty_msg: str | None = None
                            effective_max_retries = request.max_retries
                            if (
                                outcome.status == "CLOSED"
                                and outcome.engine_result
                                and outcome.engine_result.status == "SUCCEEDED"
                            ):
                                denied_actions = self._extract_denied_actions_count(outcome.engine_result)
                                has_deliverable = self._has_step_deliverable_content(
                                    task=task,
                                    step=plan_step,
                                    outcome=outcome,
                                )
                                tok_out = (
                                    outcome.engine_result.telemetry.output_tokens
                                    if outcome.engine_result.telemetry is not None
                                    else None
                                )
                                suspicious_empty = (not has_deliverable) and (
                                    denied_actions > 0
                                    or outcome.engine_result.provider_id == "antigravity"
                                    or bool(outcome.engine_result.observed_tool_names)
                                    or (isinstance(tok_out, int) and tok_out > 0)
                                )
                                if not suspicious_empty:
                                    art_ids = self._archive_step_deliverables(
                                        task=task,
                                        run=pending_run,
                                        step=plan_step,
                                        agent_id=agent_id,
                                        outcome=outcome,
                                        request=request,
                                        timestamp=self._next_ts(floor=usage_ts),
                                    )
                                    for aid in art_ids:
                                        produced_artifacts.append((aid, agent_id))
                                    if outcome.engine_result.response_text:
                                        last_response_text = outcome.engine_result.response_text
                                    assert outcome.session_id is not None
                                    step_producers[step_id] = (agent_id, outcome.session_id, art_ids)
                                    completed_step_ids.add(step_id)
                                    if art_ids:
                                        chk_order = step_idx_by_id.get(step_id)
                                        step_chk_ts = self._next_ts(floor=usage_ts)
                                        for item in self._metadata.list_checklist_items(task.task_id):
                                            matched = (
                                                (plan_step.checklist_item_id and item.checklist_item_id == plan_step.checklist_item_id)
                                                or (not plan_step.checklist_item_id and chk_order is not None and item.order == chk_order)
                                            )
                                            if matched and item.status != "COMPLETED":
                                                done_ts = (
                                                    self._next_ts(floor=max(step_chk_ts, item.created_at))
                                                    if item.created_at is not None
                                                    else step_chk_ts
                                                )
                                                self._metadata.save_checklist_item(
                                                    item.model_copy(
                                                        update={
                                                            "status": "COMPLETED",
                                                            "evidence_reference": art_ids[0],
                                                            "completed_at": done_ts,
                                                        }
                                                    )
                                                )
                                                checklist_items = self._metadata.list_checklist_items(task.task_id)
                                                break
                                    step_summaries.append(
                                        PipelineStepSummary(
                                            step_id=step_id,
                                            agent_id=agent_id,
                                            session_id=outcome.session_id,
                                            outcome_status=outcome.status,
                                            artifact_ids=art_ids,
                                            ledger_entry_id=ledger_id,
                                            handoff_ids=acked_handoff_ids,
                                        )
                                    )
                                    continue
                                suspicious_empty_code = (
                                    "PROVIDER_ACTION_DENIED" if denied_actions > 0 else "EMPTY_STEP_DELIVERABLE"
                                )
                                suspicious_empty_msg = (
                                    f"Worker step '{step_id}' aborted with empty output after {denied_actions} denied tool/shell action(s)."
                                    if denied_actions > 0
                                    else f"Worker step '{step_id}' returned no deliverable text or disk artifact."
                                )
                                effective_max_retries = max(1, request.max_retries)
                                retry_notes_by_step[step_id] = (
                                    "RETRY DIRECTIVE: Previous attempt aborted empty after calling a denied tool/shell command. "
                                    "Do NOT call ANY tools (no run_command, no shell, no edits). Output complete Vietnamese Markdown as plain text ONLY."
                                )

                            eng_err_code = suspicious_empty_code or outcome.error_code or (
                                outcome.engine_result.error.error_code
                                if outcome.engine_result and outcome.engine_result.error
                                else (f"ENGINE_{outcome.engine_result.status}" if outcome.engine_result else "ENGINE_FAILED")
                            )
                            eng_err_msg = suspicious_empty_msg or outcome.error_message or (
                                outcome.engine_result.error.message
                                if outcome.engine_result and outcome.engine_result.error
                                else f"Worker step '{step_id}' ended with '{outcome.status}'."
                            )
                            cls_res = classify_runtime_error(
                                error_code=eng_err_code,
                                message=eng_err_msg,
                                retry_count=attempt,
                                max_retries=effective_max_retries,
                                safe_retry=step_safe_retry,
                            )
                            step_summaries.append(
                                PipelineStepSummary(
                                    step_id=step_id,
                                    agent_id=agent_id,
                                    session_id=outcome.session_id,
                                    outcome_status=outcome.status,
                                    ledger_entry_id=ledger_id,
                                    handoff_ids=acked_handoff_ids,
                                    error_code=cls_res.error_code,
                                    safe_error_message=cls_res.safe_message,
                                )
                            )
                            if cls_res.retryable and attempt < effective_max_retries:
                                attempt_map[step_id] = attempt + 1
                                next_queue.append(plan_step)
                            else:
                                target_task_status = cls_res.target_task_status
                                target_run_status = cls_res.target_run_status
                                failure_code = cls_res.error_code
                                failure_msg = cls_res.safe_message
                                failure_retryable = False
                                break
                    finally:
                        for rem_idx, (_, _, _, _, rem_prep, _, _, _, _) in enumerate(prepared_batch):
                            if rem_prep is not None and rem_idx not in finalized_indices and rem_idx in raw_exec_map:
                                try:
                                    self._worker_sessions.finalize_worker_step(rem_prep, raw_exec_map[rem_idx])
                                except Exception as fin_exc:
                                    logger.debug("Cleanup finalize skipped for wave item %s: %s", rem_idx, fin_exc)

                    wave_queue = next_queue
        finally:
            owned_handle.mark_finished()
            with self._handle_lock:
                self._active_handles.pop(pending_run.run_id, None)
                self._active_run_cancel_events.pop(pending_run.run_id, None)

        # If interrupted concurrently into PAUSE/BLOCKED/CANCELLED, return without overwriting
        current_t = self._tasks.get_task(task.task_id)
        current_r = self._runs.get_run(pending_run.run_id)
        if current_t is not None and (
            (
                current_t.status == "BLOCKED"
                and (
                    failure_code == "INTERRUPTED_BY_OPERATOR"
                    or current_t.metadata.get("pause_kind") == "OPERATOR_HOLD"
                )
            )
            or current_t.status == "CANCELLED"
        ):
            if current_t.status == "CANCELLED":
                self._resolve_task_intake_inbox(task.task_id, timestamp=self._next_ts())
                self._close_open_meetings_for_run(
                    task_id=task.task_id,
                    run_id=pending_run.run_id,
                    target_task_status="CANCELLED",
                    corr_id=corr_id,
                    timestamp=self._next_ts(),
                )
            cleanups = self._cleanup.list_cleanups_for_task(
                task.task_id,
                auth_context=request.auth_context,
                timestamp=self._next_ts(),
            )
            return PipelineExecutionResult(
                task_id=task.task_id,
                run_id=pending_run.run_id,
                intake_id=intake_id,
                conversation_id=conv_id,
                plan_id=applied_plan.plan_id,
                team_proposal_id=team_proposal.proposal_id,
                lease_id=lease.lease_id,
                fencing_token=lease.fencing_token,
                task_status=current_t.status,
                run_status=current_r.status if current_r else None,
                cleanup_id=cleanups[-1].cleanup_id if cleanups else None,
                cleanup_status=cleanups[-1].cleanup_status if cleanups else None,
                artifact_ids=list(current_t.artifact_ids),
                step_results=step_summaries,
                telemetry=current_r.telemetry if current_r else None,
                error_code=failure_code or ("CANCEL_CONFIRMED" if current_t.status == "CANCELLED" else None),
                error_message=failure_msg,
                correlation_id=corr_id,
            )

        qa_status = "UNVERIFIED"
        primary_evidence_id: str | None = None
        qa_evidence: QaVerificationEvidence | None = None
        delivery_id: str | None = None

        if failure_code is None:
            lease = self._maybe_run_auto_review_meeting(
                task=task,
                run=pending_run,
                plan=applied_plan,
                team_proposal=team_proposal,
                step_order=step_order,
                step_agent_map=step_agent_map,
                step_producers=step_producers,
                produced_artifacts=produced_artifacts,
                lease=lease,
                request=request,
                corr_id=corr_id,
            )

            # Step 14: Independent QA Verification
            qa_ts = self._next_ts()
            verifier_ctx = request.verifier_auth_context or _default_verifier_ctx(request.auth_context)
            all_passed = True
            verified_checks = list(request.qa_verified_checks or ["sha256_integrity", "deliverable_non_empty"])

            for aid, producer_id in produced_artifacts:
                verdict = self._qa.verify_deliverables(
                    QaVerificationRequest(
                        task_id=task.task_id,
                        run_id=pending_run.run_id,
                        producer_agent_id=producer_id,
                        artifact_id=aid,
                        sandbox_passed=request.qa_sandbox_passed,
                        verified_checks=verified_checks,
                        defect_findings=list(request.qa_defect_findings),
                        summary=f"Independent QA verification of artifact '{aid}'.",
                        timestamp=self._next_ts(floor=qa_ts),
                    ),
                    auth_context=verifier_ctx,
                )
                primary_evidence_id = primary_evidence_id or verdict.evidence_id
                if verdict.verification_status != "VERIFIED_PASS":
                    all_passed = False
                    failure_code = "VERIFIED_FAIL"
                    failure_msg = "; ".join(verdict.defects) or f"Artifact '{aid}' failed QA verification."

            if not produced_artifacts and request.require_qa_pass:
                all_passed = False
                failure_code = "QA_MISSING_DELIVERABLES"
                failure_msg = "No deliverable artifacts produced for QA verification."

            if all_passed:
                qa_status = "VERIFIED_PASS"
                # Complete ChecklistItems before COMPLETED transition guard
                chk_ts = self._next_ts(floor=qa_ts)
                updated_checklist = []
                for item in self._metadata.list_checklist_items(task.task_id):
                    completed_item = item.model_copy(
                        update={
                            "status": "COMPLETED",
                            "evidence_reference": primary_evidence_id or item.evidence_reference,
                            "completed_at": chk_ts,
                        }
                    )
                    updated_checklist.append(self._metadata.save_checklist_item(completed_item))
                checklist_items = updated_checklist
                qa_evidence = QaVerificationEvidence(
                    evidence_id=primary_evidence_id or new_evidence_id(),
                    verifier_source="independent_qa",
                    verifier_actor_id=verifier_ctx.actor_id,
                    verification_status="VERIFIED_PASS",
                    verified_at=chk_ts,
                    artifact_ids=[aid for aid, _ in produced_artifacts],
                    summary="Independent QA passed across all deliverables.",
                )

                # Step 16: Compile MasterDeliverySummary
                delivery = self._delivery.compile_master_delivery(
                    MasterDeliveryCompileRequest(
                        task_id=task.task_id,
                        run_id=pending_run.run_id,
                        actor_id=request.auth_context.actor_id,
                        actor_kind=_to_transition_actor_kind(request.auth_context.actor_kind),
                        auth_context=request.auth_context,
                        workspace_root=str(self._config.workspace_root),
                        artifact_ids=[aid for aid, _ in produced_artifacts],
                        summary=f"Delivered {len(produced_artifacts)} QA-verified artifact(s) for task '{task.task_id}'.",
                        timestamp=self._next_ts(floor=chk_ts),
                        correlation_id=corr_id,
                    )
                )
                delivery_id = delivery.delivery_id
            else:
                qa_status = "VERIFIED_FAIL"
                target_task_status = "FAILED"
                target_run_status = "FAILED"

        # Step 17: Reconcile budget reservation against ledger
        if last_ledger_id is not None:
            try:
                self._resources.reconcile_execution_budget(
                    task_id=task.task_id,
                    run_id=pending_run.run_id,
                    ledger_entry_id=last_ledger_id,
                    auth_context=request.auth_context,
                    timestamp=self._next_ts(),
                )
            except Exception as exc:
                logger.debug("Budget reconciliation note for run '%s': %s", pending_run.run_id, exc)

        # Steps 18-20: Terminalize BEFORE cleanup -> release lease -> cleanup -> reconcile process handoff
        final_t_status, final_r_status, cleanup_id, cleanup_status, handoff_id, handoff_status, retro_id = (
            self._finalize_and_cleanup(
                task_id=task.task_id,
                run_id=pending_run.run_id,
                lease_id=lease.lease_id,
                owner_token=lease.owner_token,
                target_task_status=target_task_status,
                target_run_status=target_run_status,
                qa_evidence=qa_evidence,
                checklist_items=checklist_items,
                error_code=failure_code,
                error_message=failure_msg,
                retryable=failure_retryable,
                auth_context=request.auth_context,
                request=request,
                corr_id=corr_id,
                skills_invoked=observed_task_skills,
                timestamp=self._next_ts(),
            )
        )

        final_task = self._tasks.get_task(task.task_id)
        final_run = self._runs.get_run(pending_run.run_id)
        return PipelineExecutionResult(
            task_id=task.task_id,
            run_id=pending_run.run_id,
            intake_id=intake_id,
            conversation_id=conv_id,
            plan_id=applied_plan.plan_id,
            team_proposal_id=team_proposal.proposal_id,
            lease_id=lease.lease_id,
            fencing_token=lease.fencing_token,
            task_status=final_t_status,
            run_status=final_r_status,  # type: ignore[arg-type]
            qa_status=qa_status,
            evidence_id=primary_evidence_id,
            delivery_id=delivery_id,
            cleanup_id=cleanup_id,
            cleanup_status=cleanup_status,
            handoff_id=handoff_id,
            handoff_status=handoff_status,
            retrospective_id=retro_id,
            artifact_ids=list(final_task.artifact_ids) if final_task else [aid for aid, _ in produced_artifacts],
            step_results=step_summaries,
            telemetry=final_run.telemetry if final_run else None,
            response_text=last_response_text,
            error_code=failure_code,
            error_message=failure_msg,
            correlation_id=corr_id,
        )

    def request_interrupt(self, request: InterruptCommandRequest) -> InterruptCommandResult:
        """Route and enforce PAUSE/CANCEL/REPLAN/REASSIGN/BLOCK/RESUME cleanly against state machine."""
        ts = self._next_ts(request.timestamp)
        stored_task = self._tasks.get_stored_task(request.task_id)
        if stored_task is None:
            raise ValueError(f"Task '{request.task_id}' does not exist.")
        target_run_id = request.run_id or stored_task.task.active_run_id

        cat_map = {
            "PAUSE": "status_update",
            "CANCEL": "emergency_stop",
            "REPLAN": "clarification",
            "REASSIGN": "anomaly",
            "BLOCK": "resource_warning",
            "RESUME": "status_update",
        }
        src_map = {
            "human_operator": "user",
            "master_agent": "runtime",
            "runtime_service": "runtime",
            "worker_agent": "worker_report",
            "trusted_verifier": "qa_verifier",
        }

        intr_out = self._interrupts.submit_interrupt(
            InterruptSubmitRequest(
                source=src_map.get(request.auth_context.actor_kind, "runtime"),  # type: ignore[arg-type]
                event_category=cat_map[request.action],  # type: ignore[arg-type]
                summary=f"[{request.action}] {request.reason}",
                task_id=request.task_id,
                run_id=target_run_id,
                conversation_id=request.conversation_id,
                approval_id=request.approval_id,
                target_agent_id=request.target_agent_id,
                claimed_actor_id=request.auth_context.actor_id,
                dedup_scope=f"coord_intr:{request.action.lower()}",
                event_dedup_key=request.idempotency_key,
                timestamp=ts,
            ),
            auth_context=request.auth_context,
        )
        incident = intr_out.incident

        if intr_out.deduplicated:
            latest_t = self._tasks.get_task(request.task_id) or stored_task.task
            latest_r = self._runs.get_run(target_run_id) if target_run_id else None
            return InterruptCommandResult(
                interrupt_id=incident.interrupt_id,
                incident_id=incident.incident_id,
                action=request.action,
                status="DEDUPLICATED",
                task_id=latest_t.task_id,
                run_id=target_run_id,
                task_status=latest_t.status,
                run_status=latest_r.status if latest_r else None,
                pause_kind=str(latest_t.metadata.get("pause_kind")) if latest_t.metadata.get("pause_kind") else None,
                resumable=bool(latest_t.metadata.get("resumable", False)),
                deduplicated=True,
                message="Duplicate interrupt suppressed; returned existing state.",
            )

        if request.action == "PAUSE":
            return self._handle_pause_interrupt(
                incident=incident,
                task_id=request.task_id,
                run_id=target_run_id,
                request=request,
                timestamp=ts,
            )
        if request.action == "RESUME":
            return self._handle_resume_interrupt(
                incident=incident,
                task_id=request.task_id,
                run_id=target_run_id,
                request=request,
                timestamp=ts,
            )
        if request.action == "CANCEL":
            return self._handle_cancel_interrupt(
                incident=incident,
                task_id=request.task_id,
                run_id=target_run_id,
                request=request,
                timestamp=ts,
            )
        return self._handle_block_replan_reassign_interrupt(
            incident=incident,
            task_id=request.task_id,
            run_id=target_run_id,
            request=request,
            timestamp=ts,
        )

    def _handle_pause_interrupt(
        self,
        *,
        incident: Any,
        task_id: str,
        run_id: str | None,
        request: InterruptCommandRequest,
        timestamp: datetime,
    ) -> InterruptCommandResult:
        """Map PAUSE onto valid State Machine ``BLOCKED`` + ``OPERATOR_HOLD`` metadata."""
        stored_task = self._tasks.get_stored_task(task_id)
        assert stored_task is not None
        if stored_task.task.status in TERMINAL_TASK_STATUSES:
            return InterruptCommandResult(
                interrupt_id=incident.interrupt_id,
                incident_id=incident.incident_id,
                action="PAUSE",
                status="REJECTED",
                task_id=task_id,
                run_id=run_id,
                task_status=stored_task.task.status,
                message=f"Cannot PAUSE terminal Task '{task_id}' ({stored_task.task.status}).",
            )

        block_ts = self._next_ts(floor=timestamp)
        if run_id is not None:
            stored_run = self._runs.get_stored_run(run_id)
            if stored_run is not None and stored_run.run.status in {"PENDING", "RUNNING", "WAITING_INPUT", "WAITING_APPROVAL"}:
                run_out = self._workflow.apply_run_transition(
                    run_id,
                    "BLOCKED",
                    TransitionContext(
                        actor_id=request.auth_context.actor_id,
                        actor_kind=_to_transition_actor_kind(request.auth_context.actor_kind),
                        timestamp=block_ts,
                        reason=f"Operator PAUSE hold: {request.reason}",
                        payload={
                            "pause_kind": "OPERATOR_HOLD",
                            "interrupt_id": incident.interrupt_id,
                            "resumable": True,
                        },
                    ),
                    expected_run_version=stored_run.version,
                )
                if not run_out.accepted:
                    latest_r = self._runs.get_run(run_id)
                    return InterruptCommandResult(
                        interrupt_id=incident.interrupt_id,
                        incident_id=incident.incident_id,
                        action="PAUSE",
                        status="REJECTED",
                        task_id=task_id,
                        run_id=run_id,
                        task_status=stored_task.task.status,
                        run_status=latest_r.status if latest_r else None,
                        message=run_out.error_message or f"Failed to pause Run '{run_id}'.",
                    )

        if stored_task.task.status != "BLOCKED":
            task_out = self._workflow.apply_task_transition(
                task_id,
                "BLOCKED",
                TransitionContext(
                    actor_id=request.auth_context.actor_id,
                    actor_kind=_to_transition_actor_kind(request.auth_context.actor_kind),
                    timestamp=self._next_ts(floor=block_ts),
                    reason=f"Operator PAUSE hold: {request.reason}",
                    payload={
                        "pause_kind": "OPERATOR_HOLD",
                        "interrupt_id": incident.interrupt_id,
                        "resumable": True,
                    },
                ),
                expected_task_version=stored_task.version,
            )
            if not task_out.accepted:
                latest_t = self._tasks.get_task(task_id) or stored_task.task
                latest_r = self._runs.get_run(run_id) if run_id else None
                return InterruptCommandResult(
                    interrupt_id=incident.interrupt_id,
                    incident_id=incident.incident_id,
                    action="PAUSE",
                    status="REJECTED",
                    task_id=task_id,
                    run_id=run_id,
                    task_status=latest_t.status,
                    run_status=latest_r.status if latest_r else None,
                    message=task_out.error_message or f"Failed to pause Task '{task_id}'.",
                )

        refreshed = self._tasks.get_stored_task(task_id)
        assert refreshed is not None
        updated_meta = dict(refreshed.task.metadata)
        updated_meta.update(
            {
                "pause_kind": "OPERATOR_HOLD",
                "interrupt_id": incident.interrupt_id,
                "resumable": True,
            }
        )
        self._tasks.save_task_state(
            refreshed.task.model_copy(update={"metadata": updated_meta}),
            expected_version=refreshed.version,
        )
        latest_t = self._tasks.get_task(task_id) or refreshed.task
        latest_r = self._runs.get_run(run_id) if run_id else None
        return InterruptCommandResult(
            interrupt_id=incident.interrupt_id,
            incident_id=incident.incident_id,
            action="PAUSE",
            status="CONFIRMED",
            task_id=task_id,
            run_id=run_id,
            task_status=latest_t.status,
            run_status=latest_r.status if latest_r else None,
            pause_kind="OPERATOR_HOLD",
            resumable=True,
            message="Task paused into BLOCKED state with pause_kind=OPERATOR_HOLD.",
        )

    def _handle_resume_interrupt(
        self,
        *,
        incident: Any,
        task_id: str,
        run_id: str | None,
        request: InterruptCommandRequest,
        timestamp: datetime,
    ) -> InterruptCommandResult:
        """Resume a BLOCKED Task back to RUNNING/ASSIGNED/QUEUED and resolve the interrupt incident."""
        stored_task = self._tasks.get_stored_task(task_id)
        assert stored_task is not None
        if stored_task.task.status == "ASSIGNED" and stored_task.task.active_run_id is None:
            res_ts = self._next_ts(floor=timestamp)
            self._interrupts.resolve_interrupt(
                InterruptResolveRequest(
                    incident_id=incident.incident_id,
                    expected_record_version=incident.record_version,
                    outcome="APPROVED_PROCEED",
                    resolution_note=f"Re-armed ASSIGNED task: {request.reason}",
                    timestamp=self._next_ts(floor=res_ts),
                ),
                auth_context=request.auth_context,
            )
            return InterruptCommandResult(
                interrupt_id=incident.interrupt_id,
                incident_id=incident.incident_id,
                action="RESUME",
                status="CONFIRMED",
                task_id=task_id,
                run_id=None,
                task_status=stored_task.task.status,
                run_status=None,
                message=f"Task '{task_id}' re-armed from ASSIGNED for execution.",
            )
        if stored_task.task.status != "BLOCKED":
            return InterruptCommandResult(
                interrupt_id=incident.interrupt_id,
                incident_id=incident.incident_id,
                action="RESUME",
                status="REJECTED",
                task_id=task_id,
                run_id=run_id,
                task_status=stored_task.task.status,
                message=f"Task '{task_id}' is '{stored_task.task.status}', expected 'BLOCKED' to RESUME.",
            )

        res_ts = self._next_ts(floor=timestamp)
        ev = ExecutionEvidence(
            source="operator",
            run_id=run_id,
            reason=f"Operator resumed task: {request.reason}",
        )
        resumed_run: Run | None = None
        if run_id is not None:
            stored_run = self._runs.get_stored_run(run_id)
            if stored_run is not None:
                if stored_run.run.status == "BLOCKED":
                    run_out = self._workflow.apply_run_transition(
                        run_id,
                        "RUNNING",
                        TransitionContext(
                            actor_id=request.auth_context.actor_id,
                            actor_kind=_to_transition_actor_kind(request.auth_context.actor_kind),
                            timestamp=res_ts,
                            reason=f"Resumed Run: {request.reason}",
                            execution_evidence=ev,
                            payload={"pause_kind": "RESUMED", "interrupt_id": incident.interrupt_id},
                        ),
                        expected_run_version=stored_run.version,
                    )
                    if not run_out.accepted or run_out.run is None:
                        return InterruptCommandResult(
                            interrupt_id=incident.interrupt_id,
                            incident_id=incident.incident_id,
                            action="RESUME",
                            status="REJECTED",
                            task_id=task_id,
                            run_id=run_id,
                            task_status=stored_task.task.status,
                            run_status=stored_run.run.status,
                            message=run_out.error_message or f"Failed to resume Run '{run_id}'.",
                        )
                    resumed_run = run_out.run
                else:
                    resumed_run = stored_run.run

        if resumed_run is not None and resumed_run.status == "RUNNING" and resumed_run.started_at is not None:
            target_t: TaskStatus = "RUNNING"
        else:
            target_t = "ASSIGNED" if stored_task.task.assigned_agent_ids else "QUEUED"

        task_out = self._workflow.apply_task_transition(
            task_id,
            target_t,
            TransitionContext(
                actor_id=request.auth_context.actor_id,
                actor_kind=_to_transition_actor_kind(request.auth_context.actor_kind),
                timestamp=self._next_ts(floor=res_ts),
                reason=f"Resumed Task: {request.reason}",
                run=resumed_run if target_t == "RUNNING" else None,
                execution_evidence=ev,
                payload={"pause_kind": "RESUMED", "interrupt_id": incident.interrupt_id},
            ),
            expected_task_version=stored_task.version,
        )
        if not task_out.accepted:
            latest_t = self._tasks.get_task(task_id) or stored_task.task
            latest_r = self._runs.get_run(run_id) if run_id else None
            return InterruptCommandResult(
                interrupt_id=incident.interrupt_id,
                incident_id=incident.incident_id,
                action="RESUME",
                status="REJECTED",
                task_id=task_id,
                run_id=run_id,
                task_status=latest_t.status,
                run_status=latest_r.status if latest_r else None,
                message=task_out.error_message or f"Failed to resume Task '{task_id}' to '{target_t}'.",
            )

        refreshed = self._tasks.get_stored_task(task_id)
        assert refreshed is not None
        updated_meta = dict(refreshed.task.metadata)
        updated_meta.pop("pause_kind", None)
        updated_meta["resumable"] = False
        self._tasks.save_task_state(
            refreshed.task.model_copy(update={"metadata": updated_meta}),
            expected_version=refreshed.version,
        )
        self._interrupts.resolve_interrupt(
            InterruptResolveRequest(
                incident_id=incident.incident_id,
                expected_record_version=incident.record_version,
                outcome="APPROVED_PROCEED",
                resolution_note=f"Resumed cleanly: {request.reason}",
                timestamp=self._next_ts(floor=res_ts),
            ),
            auth_context=request.auth_context,
        )
        latest_t = self._tasks.get_task(task_id) or refreshed.task
        latest_r = self._runs.get_run(run_id) if run_id else None
        return InterruptCommandResult(
            interrupt_id=incident.interrupt_id,
            incident_id=incident.incident_id,
            action="RESUME",
            status="CONFIRMED",
            task_id=task_id,
            run_id=run_id,
            task_status=latest_t.status,
            run_status=latest_r.status if latest_r else None,
            message=f"Task resumed into '{latest_t.status}' state.",
        )

    def _handle_cancel_interrupt(
        self,
        *,
        incident: Any,
        task_id: str,
        run_id: str | None,
        request: InterruptCommandRequest,
        timestamp: datetime,
    ) -> InterruptCommandResult:
        """Stop owned handle, terminate active worker sessions, revoke lease, terminalize, and cleanup."""
        ts = self._next_ts(floor=timestamp)
        stored_task = self._tasks.get_stored_task(task_id)
        assert stored_task is not None
        cancel_confirmed = False
        lease_released = False

        if run_id is not None:
            with self._handle_lock:
                run_cancel_ev = self._active_run_cancel_events.get(run_id)
                handles_map = dict(self._active_handles.get(run_id) or {})
                lease_info = self._active_leases.get(run_id)
            if run_cancel_ev is not None:
                run_cancel_ev.set()
            handles_list = list(handles_map.values())
            if handles_list:
                primary_handle = handles_list[-1]
                cancel_res = self._lifecycle.request_cancel(
                    task_id,
                    run_id,
                    actor_id=request.auth_context.actor_id,
                    actor_kind=_to_transition_actor_kind(request.auth_context.actor_kind),
                    timestamp=ts,
                    reason=request.reason,
                    owner_token=primary_handle.owner_token,
                    wait=request.wait_for_exit,
                    wait_timeout=request.wait_timeout_seconds,
                )
                extra_ok = True
                for extra_handle in handles_list[:-1]:
                    extra_out = extra_handle.request_cancel(
                        owner_token=extra_handle.owner_token,
                        wait=request.wait_for_exit,
                        timeout_seconds=request.wait_timeout_seconds,
                    )
                    if not extra_out.confirmed_stopped:
                        extra_ok = False
                cancel_confirmed = bool(cancel_res.cancel_confirmed and extra_ok)
            else:
                cancel_confirmed = True

            # Terminate any open worker sessions cleanly
            for sess in self._worker_sessions._worker_sessions.list_stored_sessions(task_id=task_id, run_id=run_id):
                if sess.session.status not in {"CLOSED", "FAILED", "TERMINATED"}:
                    try:
                        self._worker_sessions.terminate_session(
                            sess.session.session_id,
                            actor_id=request.auth_context.actor_id,
                            actor_kind=_to_transition_actor_kind(request.auth_context.actor_kind),
                            auth_context=request.auth_context,
                            reason=request.reason,
                            timestamp=self._next_ts(floor=ts),
                            wait=request.wait_for_exit,
                            wait_timeout=request.wait_timeout_seconds,
                        )
                    except Exception as exc:
                        logger.debug("Session terminate note '%s': %s", sess.session.session_id, exc)

            # Ensure Run & Task reach CANCELLED if not already terminalized by lifecycle
            ref_r = self._runs.get_stored_run(run_id)
            ref_t = self._tasks.get_stored_task(task_id)
            if ref_r is not None and ref_t is not None and (
                ref_r.run.status not in TERMINAL_RUN_STATUSES or ref_t.task.status not in TERMINAL_TASK_STATUSES
            ):
                self._workflow.apply_paired_transition(
                    "cancel",
                    task_id,
                    run_id,
                    TransitionContext(
                        actor_id=request.auth_context.actor_id,
                        actor_kind=_to_transition_actor_kind(request.auth_context.actor_kind),
                        timestamp=self._next_ts(floor=ts),
                        reason=request.reason,
                        execution_evidence=ExecutionEvidence(
                            source="operator",
                            run_id=run_id,
                            reason=request.reason,
                            confirmed_cancelled=True,
                            cancellation_source="core_runtime",
                        ),
                    ),
                    expected_task_version=ref_t.version,
                    expected_run_version=ref_r.version,
                )

            if lease_info is not None:
                self._safe_release_lease(
                    lease_id=lease_info[0],
                    owner_token=lease_info[1],
                    run_id=run_id,
                    terminal_queue_status="CANCELLED",
                    reason=request.reason,
                    auth_context=request.auth_context,
                    timestamp=self._next_ts(floor=ts),
                )
                lease_released = True
        else:
            cancel_confirmed = True
            self._workflow.apply_task_transition(
                task_id,
                "CANCELLED",
                TransitionContext(
                    actor_id=request.auth_context.actor_id,
                    actor_kind=_to_transition_actor_kind(request.auth_context.actor_kind),
                    timestamp=ts,
                    reason=request.reason,
                    execution_evidence=ExecutionEvidence(
                        source="operator",
                        reason=request.reason,
                        confirmed_cancelled=True,
                        cancellation_source="operator_confirmed_idle",
                    ),
                ),
                expected_task_version=stored_task.version,
            )

        try:
            self._resources.release_execution_budget(
                task_id=task_id,
                run_id=run_id,
                target_status="RELEASED",
                auth_context=request.auth_context,
                timestamp=self._next_ts(floor=ts),
            )
        except Exception:
            pass

        cleanup_id, _, _ = self._ensure_post_terminal_cleanup(
            task_id=task_id,
            run_id=run_id,
            temp_targets=[],
            preserve_paths=[],
            deliver_to_process=False,
            note=f"Post-cancel safe cleanup: {request.reason}",
            auth_context=request.auth_context,
            timestamp=self._next_ts(floor=ts),
        )
        if self._experience_capture_hook is not None:
            try:
                cancelled_task = self._tasks.get_task(task_id)
                self._experience_capture_hook(
                    task_id=task_id,
                    run_id=run_id,
                    task_title=(cancelled_task.title if cancelled_task else task_id) or task_id,
                    task_description=(cancelled_task.description if cancelled_task else "") or "",
                    task_status=(cancelled_task.status if cancelled_task else "CANCELLED"),
                    qa_status="CANCELLED",
                    error_code="TASK_CANCELLED",
                    error_message=request.reason,
                    auth_context=request.auth_context,
                    timestamp=self._next_ts(floor=ts),
                )
            except Exception as exc:
                logger.warning("Non-fatal cancel experience capture error for task '%s': %s", task_id, exc)
        self._interrupts.resolve_interrupt(
            InterruptResolveRequest(
                incident_id=incident.incident_id,
                expected_record_version=incident.record_version,
                outcome="DENIED_STOPPED",
                resolution_note=f"Task cancelled and cleaned up: {request.reason}",
                timestamp=self._next_ts(floor=ts),
            ),
            auth_context=request.auth_context,
        )
        latest_t = self._tasks.get_task(task_id)
        latest_r = self._runs.get_run(run_id) if run_id else None
        if latest_t is not None and latest_t.status == "CANCELLED" and (latest_r is None or latest_r.status == "CANCELLED"):
            cancel_confirmed = True
        if latest_t is not None and latest_t.status == "CANCELLED":
            self._resolve_task_intake_inbox(task_id, timestamp=self._next_ts(floor=ts))
            if run_id is not None:
                self._close_open_meetings_for_run(
                    task_id=task_id,
                    run_id=run_id,
                    target_task_status="CANCELLED",
                    corr_id=getattr(request, "correlation_id", None) or f"corr-cancel-{task_id}",
                    timestamp=self._next_ts(floor=ts),
                )
        cancel_msg = (
            "Cancellation confirmed, lease released, and post-terminal cleanup recorded."
            if cancel_confirmed
            else "Cancellation signal sent; waiting for owned process termination."
        )
        return InterruptCommandResult(
            interrupt_id=incident.interrupt_id,
            incident_id=incident.incident_id,
            action="CANCEL",
            status="CONFIRMED" if cancel_confirmed else "APPLYING",
            task_id=task_id,
            run_id=run_id,
            task_status=latest_t.status if latest_t else "CANCELLED",
            run_status=latest_r.status if latest_r else None,
            cancel_confirmed=cancel_confirmed,
            lease_released=lease_released,
            cleanup_id=cleanup_id,
            message=cancel_msg,
        )

    def _handle_block_replan_reassign_interrupt(
        self,
        *,
        incident: Any,
        task_id: str,
        run_id: str | None,
        request: InterruptCommandRequest,
        timestamp: datetime,
    ) -> InterruptCommandResult:
        """Handle BLOCK, REPLAN, and REASSIGN safely under Governance without bypassing approval gates."""
        ts = self._next_ts(floor=timestamp)
        stored_task = self._tasks.get_stored_task(task_id)
        assert stored_task is not None

        if request.action in {"REPLAN", "REASSIGN"}:
            gov_action = "task.update_plan" if request.action == "REPLAN" else "agent.assign"
            self._pm.evaluate_and_audit(
                PolicyRequest(
                    auth_context=request.auth_context,
                    action=gov_action,
                    resource=f"task:{task_id}",
                    task_id=task_id,
                    run_id=run_id,
                    approval_id=request.approval_id,
                    timestamp=ts,
                    correlation_id=f"intr-{incident.interrupt_id}",
                )
            )

        if run_id is not None:
            stored_run = self._runs.get_stored_run(run_id)
            if stored_run is not None and stored_run.run.status in {"PENDING", "RUNNING", "WAITING_INPUT", "WAITING_APPROVAL"}:
                self._workflow.apply_run_transition(
                    run_id,
                    "BLOCKED",
                    TransitionContext(
                        actor_id=request.auth_context.actor_id,
                        actor_kind=_to_transition_actor_kind(request.auth_context.actor_kind),
                        timestamp=ts,
                        reason=f"[{request.action}] {request.reason}",
                        payload={"interrupt_action": request.action, "interrupt_id": incident.interrupt_id},
                    ),
                    expected_run_version=stored_run.version,
                )

        if stored_task.task.status not in TERMINAL_TASK_STATUSES and stored_task.task.status != "BLOCKED":
            self._workflow.apply_task_transition(
                task_id,
                "BLOCKED",
                TransitionContext(
                    actor_id=request.auth_context.actor_id,
                    actor_kind=_to_transition_actor_kind(request.auth_context.actor_kind),
                    timestamp=self._next_ts(floor=ts),
                    reason=f"[{request.action}] {request.reason}",
                    payload={"interrupt_action": request.action, "interrupt_id": incident.interrupt_id},
                ),
                expected_task_version=stored_task.version,
            )

        latest_t = self._tasks.get_task(task_id) or stored_task.task
        latest_r = self._runs.get_run(run_id) if run_id else None
        return InterruptCommandResult(
            interrupt_id=incident.interrupt_id,
            incident_id=incident.incident_id,
            action=request.action,
            status="CONFIRMED",
            task_id=task_id,
            run_id=run_id,
            task_status=latest_t.status,
            run_status=latest_r.status if latest_r else None,
            message=f"Task placed into BLOCKED pending {request.action}.",
        )

    def resolve_failed_task_incident(
        self,
        *,
        task_id: str,
        reason: str,
        auth_context: TrustedAuthContext,
        superseded_by_task_id: str | None = None,
        timestamp: datetime | None = None,
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        """Mark a FAILED task incident resolved via flat scalar metadata and audited EventJournal."""
        clean_reason = scrub_secret_text(reason.strip())
        if not clean_reason:
            raise ValueError("Resolution reason must not be empty.")
        ts = validate_aware_datetime(timestamp, "timestamp") if timestamp is not None else self._next_ts()
        corr = correlation_id or f"corr-resolve-incident-{task_id}"

        stored = self._tasks.get_stored_task(task_id)
        if stored is None:
            raise KeyError(f"Task '{task_id}' not found.")
        if stored.task.status != "FAILED":
            raise ValueError(
                f"Only FAILED tasks can have incidents resolved (current status: {stored.task.status})."
            )
        if superseded_by_task_id is not None:
            if superseded_by_task_id == task_id:
                raise ValueError("superseded_by_task_id cannot reference the task itself.")
            if self._tasks.get_task(superseded_by_task_id) is None:
                raise KeyError(f"Superseding task '{superseded_by_task_id}' not found.")

        policy_req = PolicyRequest(
            auth_context=auth_context,
            action="task.transition",
            resource=f"task:{task_id}:incident_resolution",
            task_id=task_id,
            parameters={
                "incident_resolution": "RESOLVED",
                "reason": clean_reason,
                "superseded_by_task_id": superseded_by_task_id,
            },
            timestamp=ts,
            correlation_id=corr,
        )

        def _persist_resolution() -> dict[str, Any]:
            latest = self._tasks.get_stored_task(task_id)
            if latest is None:
                raise KeyError(f"Task '{task_id}' not found.")
            if latest.task.status != "FAILED":
                raise ValueError(
                    f"Only FAILED tasks can have incidents resolved (current status: {latest.task.status})."
                )
            prev_resolved = bool(latest.task.metadata.get("incident_resolved", False))
            existing_sup = latest.task.metadata.get("incident_superseded_by_task_id")
            if prev_resolved and (superseded_by_task_id is None or existing_sup == superseded_by_task_id):
                return {
                    "task_id": task_id,
                    "status": latest.task.status,
                    "incident_resolved": True,
                    "resolution_reason": str(latest.task.metadata.get("incident_resolution_reason") or clean_reason),
                    "resolved_by": str(latest.task.metadata.get("incident_resolved_by") or auth_context.actor_id),
                    "resolved_at": str(latest.task.metadata.get("incident_resolved_at") or ts.isoformat()),
                    "superseded_by_task_id": existing_sup if isinstance(existing_sup, str) else None,
                    "audit_event_id": str(latest.task.metadata.get("incident_resolution_event_id") or ""),
                    "already_resolved": True,
                }

            ev = Event(
                event_id=new_event_id(),
                timestamp=ts,
                event_type="workflow.reconciliation_recorded",
                source="governance",
                task_id=task_id,
                actor_id=auth_context.actor_id,
                correlation_id=corr,
                redacted_payload={
                    "kind": "task_incident_resolved",
                    "task_id": task_id,
                    "reason": clean_reason,
                    "resolved_by": auth_context.actor_id,
                    "superseded_by_task_id": superseded_by_task_id,
                    "previous_incident_resolved": prev_resolved,
                },
            )
            self._journal.append(ev)

            next_meta: dict[str, str | int | float | bool | None] = dict(latest.task.metadata)
            next_meta["incident_resolved"] = True
            next_meta["incident_resolution_reason"] = clean_reason
            next_meta["incident_resolved_by"] = auth_context.actor_id
            next_meta["incident_resolved_at"] = ts.isoformat()
            next_meta["incident_resolution_event_id"] = ev.event_id
            if superseded_by_task_id is not None:
                next_meta["incident_superseded_by_task_id"] = superseded_by_task_id

            updated_task = latest.task.model_copy(
                update={
                    "metadata": next_meta,
                    "updated_at": ts,
                }
            )
            self._tasks.save_task_state(updated_task, expected_version=latest.version)
            sup_out = next_meta.get("incident_superseded_by_task_id")
            return {
                "task_id": task_id,
                "status": updated_task.status,
                "incident_resolved": True,
                "resolution_reason": clean_reason,
                "resolved_by": auth_context.actor_id,
                "resolved_at": str(next_meta["incident_resolved_at"]),
                "superseded_by_task_id": sup_out if isinstance(sup_out, str) else None,
                "audit_event_id": ev.event_id,
                "already_resolved": False,
            }

        _, outcome = self._pm.dispatch_protected_action(policy_req, _persist_resolution)
        return outcome


__all__ = ["ApplicationCoordinator"]
