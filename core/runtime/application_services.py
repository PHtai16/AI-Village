"""Phase 11.5 / 11.5-K Clean Application Command & Read Facades ready for Phase 12 HTTP/SSE adapters."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import PurePosixPath
from typing import Any

from core.agents.registry import AgentRegistryService
from core.contracts.event import sanitize_event_payload
from core.departments.resources import ResourcesDepartmentService
from core.departments.resources_models import ResourceLedgerQuery
from core.events.journal import EventJournal
from core.events.projections import project_activity_timeline
from core.governance.manager import PermissionDeniedError, PermissionManager
from core.governance.models import PolicyRequest
from core.orchestration.worker_sessions import WorkerSessionLifecycleService
from core.runtime.contracts_app import (
    ActionInboxItemDTO,
    AgentExplorerItemDTO,
    ApprovalItemDTO,
    ArtifactDetailDTO,
    ChecklistItemDTO,
    DeliverableBundleDTO,
    DeliverableItemDTO,
    DepartmentSummaryDTO,
    EngineStatusItemDTO,
    GetArtifactQuery,
    GetProcessHandoffStatusQuery,
    GetQaResultQuery,
    GetResourceUsageQuery,
    GetRunQuery,
    GetTaskQuery,
    GetTaskTimelineQuery,
    GetWorkerStatusQuery,
    GlobalSearchHitDTO,
    GlobalSearchResponseDTO,
    ListTasksQuery,
    MeetingConflictDTO,
    MeetingDecisionDTO,
    MeetingDetailDTO,
    MeetingSummaryDTO,
    MeetingTurnDTO,
    MissionControlOverviewDTO,
    NotificationItemDTO,
    ProcessHandoffItemDTO,
    ProcessHandoffStatusDTO,
    ProjectSummaryDTO,
    ProviderConnectionSafeDTO,
    QaEvidenceItemDTO,
    QaResultDTO,
    RequestInterruptCommand,
    RequestInterruptResponse,
    ResolveTaskIncidentCommand,
    ResolveTaskIncidentResponse,
    ResourceBreakdownItemDTO,
    ResourceLedgerItemDTO,
    ResourceUsageDTO,
    RunDetailDTO,
    RunLeaseSummaryDTO,
    SchedulerSnapshotDTO,
    SkillSummaryDTO,
    SubmitTaskCommand,
    SubmitTaskResponse,
    SystemResourceSummaryDTO,
    SystemSettingsDTO,
    TaskChecklistDTO,
    TaskDetailDTO,
    TaskListPageDTO,
    TaskSummaryDTO,
    TaskTimelineDTO,
    TaskTimingDTO,
    TrashItemDTO,
    WorkerStatusDTO,
)
from core.runtime.coordinator import ApplicationCoordinator
from core.runtime.pipeline import InterruptCommandRequest, PipelineExecutionRequest
from core.tasks.transitions import TERMINAL_TASK_STATUSES
from engines.antigravity.diagnostics import redact_secrets


def _now(ts: datetime | None) -> datetime:
    return ts or datetime.now(timezone.utc)


class ApplicationCommandService:
    """Thin command facade exposing Submit Task and Request Interrupt for Phase 12 API routes."""

    def __init__(self, *, coordinator: ApplicationCoordinator) -> None:
        """Bind command facade directly to ``ApplicationCoordinator``."""
        self._coord = coordinator

    def submit_task(self, command: SubmitTaskCommand) -> SubmitTaskResponse:
        """Accept task intake and optionally trigger synchronous pipeline execution."""
        if command.execute_immediately:
            res = self._coord.execute_pipeline(
                PipelineExecutionRequest(
                    prompt=command.prompt,
                    title=command.title,
                    conversation_id=command.conversation_id,
                    project_id=command.project_id,
                    priority=command.priority,
                    acceptance_criteria=command.acceptance_criteria,
                    input_references=command.input_references,
                    idempotency_key=command.idempotency_key,
                    idempotency_scope=command.idempotency_scope,
                    correlation_id=command.correlation_id,
                    auto_plan=command.auto_plan,
                    orchestration_mode=command.orchestration_mode,
                    auth_context=command.auth_context,
                    timestamp=command.timestamp,
                )
            )
            return SubmitTaskResponse(
                task_id=res.task_id,
                intake_id=res.intake_id,
                conversation_id=res.conversation_id,
                status=res.task_status,
                run_id=res.run_id,
                classification="EXECUTED" if not res.idempotent_replay else "IDEMPOTENT_REPLAY",
                idempotent_replay=res.idempotent_replay,
                correlation_id=res.correlation_id,
            )

        out = self._coord.submit_task(
            prompt=command.prompt,
            title=command.title,
            conversation_id=command.conversation_id,
            project_id=command.project_id,
            priority=command.priority,
            acceptance_criteria=command.acceptance_criteria,
            input_references=command.input_references,
            idempotency_key=command.idempotency_key,
            idempotency_scope=command.idempotency_scope,
            correlation_id=command.correlation_id,
            auth_context=command.auth_context,
            timestamp=command.timestamp,
        )
        assert out.created_task is not None
        return SubmitTaskResponse(
            task_id=out.created_task.task_id,
            intake_id=out.intake_id,
            conversation_id=out.conversation_id,
            status=out.created_task.status,
            run_id=out.created_task.active_run_id,
            classification=out.classification,
            idempotent_replay=out.idempotent_replay,
            correlation_id=out.correlation_id,
        )

    def request_interrupt(self, command: RequestInterruptCommand) -> RequestInterruptResponse:
        """Route operator/system interrupt commands into runtime coordinator."""
        res = self._coord.request_interrupt(
            InterruptCommandRequest(
                action=command.action,
                task_id=command.task_id,
                run_id=command.run_id,
                conversation_id=command.conversation_id,
                reason=command.reason,
                auth_context=command.auth_context,
                approval_id=command.approval_id,
                target_agent_id=command.target_agent_id,
                idempotency_key=command.idempotency_key,
                timestamp=command.timestamp,
            )
        )
        return RequestInterruptResponse(
            interrupt_id=res.interrupt_id,
            incident_id=res.incident_id,
            action=res.action,
            status=res.status,
            task_id=res.task_id,
            run_id=res.run_id,
            task_status=res.task_status,
            run_status=res.run_status,
            pause_kind=res.pause_kind,
            resumable=res.resumable,
            cancel_confirmed=res.cancel_confirmed,
            deduplicated=res.deduplicated,
            message=res.message,
        )

    def resolve_task_incident(self, command: ResolveTaskIncidentCommand) -> ResolveTaskIncidentResponse:
        """Mark a historical FAILED task incident resolved via Coordinator without deleting history."""
        out = self._coord.resolve_failed_task_incident(
            task_id=command.task_id,
            reason=command.reason,
            superseded_by_task_id=command.superseded_by_task_id,
            auth_context=command.auth_context,
            timestamp=command.timestamp,
            correlation_id=command.correlation_id,
        )
        return ResolveTaskIncidentResponse(**out)


class ApplicationReadService:
    """Thin read-model query facade aggregating durable store projections without business logic."""

    def __init__(
        self,
        *,
        task_repo: Any,
        run_repo: Any,
        metadata_repo: Any,
        plan_repo: Any,
        team_repo: Any,
        reception_repo: Any,
        scheduler_repo: Any,
        resources_repo: Any,
        resources_service: ResourcesDepartmentService,
        cleanup_repo: Any,
        process_repo: Any,
        event_journal: EventJournal,
        agent_registry: AgentRegistryService,
        worker_sessions: WorkerSessionLifecycleService,
        artifact_vault: Any,
        evidence_vault: Any,
        permission_manager: PermissionManager,
        approval_repo: Any | None = None,
        collaboration_repo: Any | None = None,
        skills_repo: Any | None = None,
        skill_service: Any | None = None,
        provider_manager: Any | None = None,
        engine_registry: Any | None = None,
        department_manifests: dict[str, Any] | None = None,
        interrupt_repo: Any | None = None,
        default_provider_id: str = "antigravity",
        default_connection_id: str = "default_antigravity",
        default_model_id: str | None = None,
    ) -> None:
        """Bind Read Service strictly to pure persistence ports and query services."""
        self._tasks = task_repo
        self._runs = run_repo
        self._metadata = metadata_repo
        self._plans = plan_repo
        self._teams = team_repo
        self._reception = reception_repo
        self._scheduler_repo = scheduler_repo
        self._resources_repo = resources_repo
        self._resources = resources_service
        self._cleanup_repo = cleanup_repo
        self._process_repo = process_repo
        self._journal = event_journal
        self._agents = agent_registry
        self._worker_sessions = worker_sessions
        self._artifact_vault = artifact_vault
        self._evidence_vault = evidence_vault
        self._pm = permission_manager
        self._approval_repo = approval_repo
        self._collaboration_repo = collaboration_repo
        self._skills_repo = skills_repo
        self._skill_service = skill_service
        self._provider_manager = provider_manager
        self._engine_registry = engine_registry
        self._departments = dict(department_manifests or {})
        self._interrupt_repo = interrupt_repo
        self._default_provider_id = default_provider_id
        self._default_connection_id = default_connection_id
        self._default_model_id = default_model_id
        self._checked_engines: dict[str, tuple[Any, datetime]] = {}

    def _authorize_read(self, auth_context: Any, action: str, resource: str, *, task_id: str | None = None) -> None:
        req = PolicyRequest(
            auth_context=auth_context,
            action=action,
            resource=resource,
            task_id=task_id,
            timestamp=datetime.now(timezone.utc),
            correlation_id=f"read-{resource}",
        )
        decision = (
            self._pm.evaluate_read_and_audit_denials(req)
            if hasattr(self._pm, "evaluate_read_and_audit_denials")
            else self._pm.evaluate_and_audit(req)
        )
        if decision.decision != "ALLOW":
            raise PermissionDeniedError(decision)

    def get_task(self, query: GetTaskQuery) -> TaskDetailDTO:
        """Return Task detail snapshot with exact integer checklist counts and safe metadata."""
        self._authorize_read(query.auth_context, "task.read", f"task:{query.task_id}", task_id=query.task_id)
        task = self._tasks.get_task(query.task_id)
        if task is None:
            raise KeyError(f"Task '{query.task_id}' not found.")
        plan = self._plans.get_active_plan_for_task(task.task_id)
        team = self._teams.get_active_proposal_for_task(task.task_id)
        checklist = self._metadata.list_checklist_items(task.task_id)
        completed_cnt = sum(1 for item in checklist if item.status == "COMPLETED")
        return TaskDetailDTO(
            task_id=task.task_id,
            title=task.title,
            description=task.description,
            status=task.status,
            priority=task.priority,
            project_id=task.project_id,
            active_run_id=task.active_run_id,
            plan_id=plan.plan_id if plan else None,
            team_proposal_id=team.proposal_id if team else None,
            assigned_agent_ids=list(task.assigned_agent_ids),
            checklist_completed_count=completed_cnt,
            checklist_total_count=len(checklist),
            artifact_ids=list(task.artifact_ids),
            metadata=sanitize_event_payload(dict(task.metadata)),
            created_at=task.created_at,
            updated_at=task.updated_at,
        )

    def list_tasks(self, query: ListTasksQuery) -> TaskListPageDTO:
        """Filter and deterministically paginate persisted Tasks."""
        self._authorize_read(query.auth_context, "task.read", "tasks:list")
        tasks = self._tasks.list_tasks(status=query.status, project_id=query.project_id)
        if query.priority is not None:
            tasks = [t for t in tasks if t.priority == query.priority]
        if query.conversation_id is not None:
            conv = self._reception.get_conversation(query.conversation_id)
            allowed_ids = set(conv.linked_task_ids) if conv is not None else set()
            tasks = [t for t in tasks if t.task_id in allowed_ids]
        total = len(tasks)
        sliced = tasks[query.offset : query.offset + query.limit]
        items = [
            TaskSummaryDTO(
                task_id=t.task_id,
                title=t.title,
                status=t.status,
                priority=t.priority,
                project_id=t.project_id,
                active_run_id=t.active_run_id,
                assigned_agent_ids=list(t.assigned_agent_ids),
                incident_resolved=bool(t.metadata.get("incident_resolved", False)),
                created_at=t.created_at,
                updated_at=t.updated_at,
            )
            for t in sliced
        ]
        return TaskListPageDTO(items=items, total=total, offset=query.offset, limit=query.limit)

    def get_task_timeline(self, query: GetTaskTimelineQuery) -> TaskTimelineDTO:
        """Return ordered Activity Timeline entries fed strictly from EventJournal."""
        self._authorize_read(query.auth_context, "task.read", f"task:{query.task_id}:timeline", task_id=query.task_id)
        if self._tasks.get_task(query.task_id) is None:
            raise KeyError(f"Task '{query.task_id}' not found.")
        entries = self._journal.read_entries(
            task_id=query.task_id,
            after_sequence=query.after_sequence if query.after_sequence > 0 else None,
            limit=query.limit,
        )
        timeline = project_activity_timeline(entries)
        return TaskTimelineDTO(
            task_id=query.task_id,
            entries=timeline.entries,
            total_entries=timeline.total_returned,
            next_sequence_number=timeline.last_sequence,
        )

    def get_run(self, query: GetRunQuery) -> RunDetailDTO:
        """Return Run state with honest started_at/finished_at and safe lease summary."""
        run = self._runs.get_run(query.run_id)
        if run is None:
            raise KeyError(f"Run '{query.run_id}' not found.")
        self._authorize_read(query.auth_context, "task.read", f"run:{query.run_id}", task_id=run.task_id)
        lease = self._scheduler_repo.get_latest_lease_for_task(run.task_id, run_id=run.run_id)
        lease_dto = (
            RunLeaseSummaryDTO(
                lease_id=lease.lease_id,
                state=lease.state,
                worker_id=lease.worker_id,
                fencing_token=lease.fencing_token,
                expires_at=lease.expires_at,
                last_heartbeat_at=lease.last_heartbeat_at,
            )
            if lease is not None
            else None
        )
        return RunDetailDTO(
            run_id=run.run_id,
            task_id=run.task_id,
            status=run.status,
            runtime_id=run.runtime_id,
            correlation_id=run.correlation_id,
            started_at=run.started_at,
            finished_at=run.finished_at,
            error_code=run.error_reference.error_code if run.error_reference else None,
            error_message=run.error_reference.message if run.error_reference else None,
            error_retryable=run.error_reference.retryable if run.error_reference else None,
            lease=lease_dto,
            telemetry=run.telemetry,
        )

    def get_worker_status(self, query: GetWorkerStatusQuery) -> WorkerStatusDTO:
        """Return static Registry status cleanly separated from live Session state (no secrets/tools)."""
        self._authorize_read(query.auth_context, "agent.read", f"agent:{query.agent_id}", task_id=query.task_id)
        rec = self._agents.get_agent(query.agent_id)
        if rec is None:
            raise KeyError(f"Agent '{query.agent_id}' not found.")
        snap = self._worker_sessions.get_worker_runtime_state(query.agent_id, task_id=query.task_id)
        sessions = self._worker_sessions._worker_sessions.list_stored_sessions(
            task_id=query.task_id,
            agent_id=query.agent_id,
        )
        latest = sessions[-1] if sessions else None
        return WorkerStatusDTO(
            agent_id=rec.agent_id,
            name=rec.manifest.name,
            role=rec.manifest.role,
            department=rec.manifest.department,
            system_role=rec.manifest.system_role,
            registration_status=rec.registration_status,
            active_revision=rec.active_revision,
            provider_id=rec.manifest.engine.provider_id,
            model_id=rec.manifest.engine.model_id,
            runtime_session_id=snap.session_id,
            runtime_session_status=snap.session_status,
            assigned_task_id=snap.task_id if snap.is_assigned_to_task else None,
            assigned_step_id=latest.binding.step_id if latest is not None else None,
            reconciliation_required=snap.reconciliation_required,
        )

    def get_resource_usage(self, query: GetResourceUsageQuery) -> ResourceUsageDTO:
        """Aggregate 5-source Resource ledger + active reservations preserving None strictly."""
        ts = _now(query.timestamp)
        task = self._tasks.get_task(query.task_id)
        if task is None:
            raise KeyError(f"Task '{query.task_id}' not found.")
        summary = self._resources.get_task_resource_summary(
            query.task_id,
            auth_context=query.auth_context,
            timestamp=ts,
        )
        entries = self._resources_repo.list_ledger_entries(ResourceLedgerQuery(task_id=query.task_id))
        reservations = self._resources_repo.list_budget_reservations(task_id=query.task_id, status="ACTIVE")

        thinking_vals = [e.thinking_tokens for e in entries if e.thinking_tokens is not None]
        cached_vals = [e.cached_tokens for e in entries if e.cached_tokens is not None]
        reserved_costs = [r.estimated_cost_usd for r in reservations if r.estimated_cost_usd is not None]

        if not entries:
            tel_status = "UNAVAILABLE_FROM_PROVIDER"
            cost_src = "UNAVAILABLE_FROM_PROVIDER"
        else:
            tel_status = (
                "UNAVAILABLE_FROM_PROVIDER"
                if summary.has_unavailable_token_entries
                else ("ESTIMATED" if summary.has_estimated_entries else "VERIFIED_MEASURED")
            )
            cost_src = (
                "UNAVAILABLE_FROM_PROVIDER"
                if summary.has_unavailable_cost_entries
                else entries[-1].cost_source
            )

        item_dtos = [
            ResourceLedgerItemDTO(
                ledger_entry_id=e.ledger_entry_id,
                run_id=e.run_id,
                agent_id=e.agent_id,
                provider_id=e.provider_id,
                duration_ms=e.duration_ms,
                input_tokens=e.input_tokens,
                output_tokens=e.output_tokens,
                total_tokens=e.total_tokens,
                estimated_cost_usd=e.estimated_cost_usd,
                actual_cost_usd=e.actual_cost_usd,
                token_usage_status=e.token_usage_status,
                cost_source=e.cost_source,
                timestamp=e.recorded_at,
            )
            for e in entries
        ]

        return ResourceUsageDTO(
            task_id=query.task_id,
            project_id=task.project_id,
            input_tokens=summary.measured_input_tokens_total,
            output_tokens=summary.measured_output_tokens_total,
            thinking_tokens=sum(thinking_vals) if thinking_vals else None,
            cached_tokens=sum(cached_vals) if cached_vals else None,
            total_tokens=summary.measured_total_tokens_total,
            estimated_cost_usd=summary.estimated_cost_usd_total,
            actual_cost_usd=summary.actual_cost_usd_total,
            telemetry_status=tel_status,
            cost_source=cost_src,
            ledger_entry_count=summary.entry_count,
            active_reservations_count=len(reservations),
            reserved_cost_usd=sum(reserved_costs) if reserved_costs else None,
            entries=item_dtos,
        )

    def get_artifact(self, query: GetArtifactQuery) -> ArtifactDetailDTO:
        """Return Vault-verified Artifact metadata matching Gate E artifact download contracts."""
        entry = self._artifact_vault.get_artifact(
            query.artifact_id,
            auth_context=query.auth_context,
            timestamp=_now(query.timestamp),
        )
        return ArtifactDetailDTO(
            artifact_id=entry.artifact_id,
            logical_key=entry.logical_key,
            version=entry.version,
            version_number=entry.version_number,
            task_id=entry.task_id,
            run_id=entry.run_id,
            owner_agent_id=entry.owner_agent_id,
            relative_path=entry.relative_path,
            sha256=entry.blob_sha256,
            size_bytes=entry.size_bytes,
            content_type=entry.content_type,
            verification_status=entry.verification_status,
            evidence_reference=entry.evidence_reference,
            lifecycle_status=entry.lifecycle_status,
            created_at=entry.created_at,
        )

    def get_qa_result(self, query: GetQaResultQuery) -> QaResultDTO:
        """Assemble independent QA verification verdicts and evidence records for a Task."""
        ts = _now(query.timestamp)
        self._authorize_read(query.auth_context, "task.read", f"task:{query.task_id}:qa", task_id=query.task_id)
        artifacts = self._artifact_vault.list_artifacts(
            auth_context=query.auth_context,
            timestamp=ts,
            task_id=query.task_id,
        )
        evidence_records = self._evidence_vault.list_evidence(
            auth_context=query.auth_context,
            timestamp=ts,
            task_id=query.task_id,
        )
        verified_ids = [a.artifact_id for a in artifacts if a.verification_status == "VERIFIED_PASS"]
        failed_ids = [a.artifact_id for a in artifacts if a.verification_status == "VERIFIED_FAIL"]

        if failed_ids:
            verdict = "VERIFIED_FAIL"
        elif verified_ids and len(verified_ids) == len(artifacts):
            verdict = "VERIFIED_PASS"
        elif any(e.evidence_kind == "qa_log" and "VERIFIED_FAIL" in e.summary for e in evidence_records):
            verdict = "VERIFIED_FAIL"
        else:
            verdict = "UNVERIFIED"

        ev_dtos = [
            QaEvidenceItemDTO(
                evidence_id=ev.evidence_id,
                evidence_kind=ev.evidence_kind,
                artifact_id=ev.artifact_id,
                created_by=ev.recorded_by,
                verification_status=(
                    str(ev.redacted_payload.get("verification_status"))
                    if ev.redacted_payload.get("verification_status")
                    else None
                ),
                summary=ev.summary,
                created_at=ev.created_at,
            )
            for ev in evidence_records
        ]
        return QaResultDTO(
            task_id=query.task_id,
            overall_verdict=verdict,  # type: ignore[arg-type]
            verified_artifact_ids=verified_ids,
            failed_artifact_ids=failed_ids,
            evidence_records=ev_dtos,
        )

    def get_process_handoff_status(self, query: GetProcessHandoffStatusQuery) -> ProcessHandoffStatusDTO:
        """Inspect cleanup handoff + task_retrospectives + reconciliations cleanly without P1 coupling."""
        self._authorize_read(
            query.auth_context,
            "task.read",
            f"task:{query.task_id}:handoffs",
            task_id=query.task_id,
        )
        stored_retro = self._process_repo.get_by_task(query.task_id)
        retro_id = stored_retro.retrospective_id if stored_retro is not None else None
        raw_handoff = self._cleanup_repo.get_handoff_for_task(query.task_id)
        if raw_handoff is None:
            return ProcessHandoffStatusDTO(
                task_id=query.task_id,
                handoffs=[],
                retrospective_id=retro_id,
                retrospective_status="DELIVERED_TO_PROCESS" if retro_id else "NONE",
            )

        recon = self._cleanup_repo.get_handoff_reconciliation(raw_handoff.handoff_id)
        eff_retro = (
            raw_handoff.retrospective_id
            or (recon.retrospective_id if recon is not None else None)
            or retro_id
        )
        if raw_handoff.handoff_status == "DELIVERED_TO_PROCESS" or (recon is not None and recon.status == "RECONCILED"):
            eff_status = "DELIVERED_TO_PROCESS"
        elif recon is not None and recon.status == "FAILED":
            eff_status = "RECONCILIATION_FAILED"
        else:
            eff_status = "PENDING_PROCESS_LINK"

        item = ProcessHandoffItemDTO(
            handoff_id=raw_handoff.handoff_id,
            cleanup_id=raw_handoff.cleanup_id,
            run_id=raw_handoff.run_id,
            raw_handoff_status=raw_handoff.handoff_status,
            effective_status=eff_status,  # type: ignore[arg-type]
            retrospective_id=eff_retro,
            reconciled_at=recon.reconciled_at if recon is not None else None,
            created_at=raw_handoff.created_at,
        )
        return ProcessHandoffStatusDTO(
            task_id=query.task_id,
            handoffs=[item],
            retrospective_id=eff_retro,
            retrospective_status="DELIVERED_TO_PROCESS" if eff_status == "DELIVERED_TO_PROCESS" else "PENDING_PROCESS_LINK",
        )

    def _artifact_to_detail_dto(self, entry: Any) -> ArtifactDetailDTO:
        return ArtifactDetailDTO(
            artifact_id=entry.artifact_id,
            logical_key=entry.logical_key,
            version=entry.version,
            version_number=entry.version_number,
            task_id=entry.task_id,
            run_id=entry.run_id,
            owner_agent_id=entry.owner_agent_id,
            relative_path=entry.relative_path,
            sha256=entry.blob_sha256,
            size_bytes=entry.size_bytes,
            content_type=entry.content_type,
            verification_status=entry.verification_status,
            evidence_reference=entry.evidence_reference,
            lifecycle_status=entry.lifecycle_status,
            created_at=entry.created_at,
        )

    def list_projects(self, auth_context: Any) -> list[ProjectSummaryDTO]:
        """List persisted organizational Projects with task counts."""
        self._authorize_read(auth_context, "task.read", "projects:list")
        projects = self._metadata.list_projects() if hasattr(self._metadata, "list_projects") else []
        tasks = self._tasks.list_tasks()
        counts: dict[str, int] = {}
        for t in tasks:
            if t.project_id:
                counts[t.project_id] = counts.get(t.project_id, 0) + 1
        return [
            ProjectSummaryDTO(
                project_id=p.project_id,
                name=p.name,
                description=p.description,
                task_count=counts.get(p.project_id, 0),
            )
            for p in projects
        ]

    def get_task_checklist(self, task_id: str, auth_context: Any) -> TaskChecklistDTO:
        """Return ordered Task checklist items with exact integer completion counts."""
        self._authorize_read(auth_context, "task.read", f"task:{task_id}:checklist", task_id=task_id)
        if self._tasks.get_task(task_id) is None:
            raise KeyError(f"Task '{task_id}' not found.")
        items = self._metadata.list_checklist_items(task_id)
        agent_meta: dict[str, tuple[str, list[str]]] = {}
        try:
            for rec in self._agents.list_agents(include_disabled=True):
                agent_meta[rec.agent_id] = (rec.manifest.department, list(rec.manifest.capabilities.skills))
        except Exception:
            agent_meta = {}
        completed = sum(1 for item in items if item.status == "COMPLETED")
        return TaskChecklistDTO(
            task_id=task_id,
            completed_count=completed,
            total_count=len(items),
            items=[
                ChecklistItemDTO(
                    checklist_item_id=item.checklist_item_id,
                    task_id=item.task_id,
                    title=redact_secrets(item.title),
                    description=redact_secrets(item.description) if item.description else None,
                    assigned_agent_id=item.assigned_agent_id,
                    department=agent_meta.get(item.assigned_agent_id or "", (None, []))[0],
                    agent_skills=list(agent_meta.get(item.assigned_agent_id or "", (None, []))[1]),
                    status=item.status,
                    order_index=item.order,
                    evidence_reference=item.evidence_reference,
                    created_at=item.created_at,
                    completed_at=item.completed_at,
                )
                for item in items
            ],
        )

    def get_task_timing(self, task_id: str, auth_context: Any, *, now: datetime | None = None) -> TaskTimingDTO:
        """Compute Task timing strictly from persisted Run/Event timestamps without fake ETA."""
        self._authorize_read(auth_context, "task.read", f"task:{task_id}:timing", task_id=task_id)
        task = self._tasks.get_task(task_id)
        if task is None:
            raise KeyError(f"Task '{task_id}' not found.")
        runs = self._runs.list_runs_for_task(task_id)
        entries = self._journal.read_entries(task_id=task_id, limit=500)
        ref_now = _now(now)

        started_candidates = [r.started_at for r in runs if r.started_at is not None]
        if not started_candidates:
            for e in entries:
                if e.event.event_type == "task.transition" and e.event.redacted_payload.get("new_status") == "RUNNING":
                    started_candidates.append(e.event.timestamp)
                    break
        started_at = min(started_candidates) if started_candidates else None

        is_terminal = task.status in TERMINAL_TASK_STATUSES
        finished_candidates = [r.finished_at for r in runs if r.finished_at is not None]
        finished_at: datetime | None = None
        if is_terminal:
            finished_at = max(finished_candidates) if finished_candidates else (task.updated_at or (entries[-1].event.timestamp if entries else None))

        elapsed_ms: int | None = None
        if started_at is not None:
            end_ts = finished_at or ref_now
            elapsed_ms = max(0, int((end_ts - started_at).total_seconds() * 1000))

        waiting_approval_ms = 0
        blocked_ms = 0
        wait_start: datetime | None = None
        block_start: datetime | None = None
        for entry in entries:
            if entry.event.event_type != "task.transition":
                continue
            new_st = entry.event.redacted_payload.get("new_status")
            prev_st = entry.event.redacted_payload.get("previous_status")
            ts = entry.event.timestamp
            if prev_st == "WAITING_APPROVAL" and wait_start is not None:
                waiting_approval_ms += max(0, int((ts - wait_start).total_seconds() * 1000))
                wait_start = None
            if prev_st == "BLOCKED" and block_start is not None:
                blocked_ms += max(0, int((ts - block_start).total_seconds() * 1000))
                block_start = None
            if new_st == "WAITING_APPROVAL":
                wait_start = ts
            elif new_st == "BLOCKED":
                block_start = ts

        end_open = finished_at or ref_now
        if wait_start is not None and task.status == "WAITING_APPROVAL":
            waiting_approval_ms += max(0, int((end_open - wait_start).total_seconds() * 1000))
        if block_start is not None and task.status == "BLOCKED":
            blocked_ms += max(0, int((end_open - block_start).total_seconds() * 1000))

        return TaskTimingDTO(
            task_id=task.task_id,
            status=task.status,
            created_at=task.created_at,
            started_at=started_at,
            updated_at=task.updated_at,
            finished_at=finished_at,
            elapsed_ms=elapsed_ms,
            waiting_approval_ms=waiting_approval_ms,
            blocked_ms=blocked_ms,
            is_running=task.status == "RUNNING",
            is_terminal=is_terminal,
        )

    def list_global_timeline(
        self,
        auth_context: Any,
        *,
        task_id: str | None = None,
        run_id: str | None = None,
        actor_id: str | None = None,
        event_type: str | None = None,
        after_sequence: int = 0,
        limit: int = 100,
    ) -> TaskTimelineDTO:
        """Query global or filtered Activity Timeline directly from EventJournal."""
        self._authorize_read(auth_context, "task.read", f"timeline:{task_id or 'global'}", task_id=task_id)
        fetch_latest = after_sequence <= 0 and actor_id is None
        try:
            entries = self._journal.read_entries(
                task_id=task_id,
                run_id=run_id,
                event_type=event_type,  # type: ignore[arg-type]
                after_sequence=after_sequence if after_sequence > 0 else None,
                limit=None if actor_id else limit,
                latest=fetch_latest,
            )
        except TypeError:
            entries = self._journal.read_entries(
                task_id=task_id,
                run_id=run_id,
                event_type=event_type,  # type: ignore[arg-type]
                after_sequence=after_sequence if after_sequence > 0 else None,
                limit=None if (actor_id or after_sequence <= 0) else limit,
            )
            if after_sequence <= 0 and actor_id is None:
                entries = entries[-limit:]
        if actor_id is not None:
            matched = [entry for entry in entries if entry.event.actor_id == actor_id]
            entries = matched[-limit:] if after_sequence <= 0 else matched[:limit]
        timeline = project_activity_timeline(entries)
        return TaskTimelineDTO(
            task_id=task_id or "task_00000000",
            entries=timeline.entries,
            total_entries=timeline.total_returned,
            next_sequence_number=timeline.last_sequence,
        )

    def list_notifications(
        self,
        auth_context: Any,
        *,
        unread_only: bool = False,
        task_id: str | None = None,
    ) -> list[NotificationItemDTO]:
        """Return read-only Notifications enriched with read-state and deep-link paths."""
        self._authorize_read(auth_context, "task.read", "notifications:list", task_id=task_id)
        raw_items = self._metadata.list_notifications(task_id=task_id)
        read_map = (
            self._metadata.list_notification_read_map()
            if hasattr(self._metadata, "list_notification_read_map")
            else {}
        )
        result: list[NotificationItemDTO] = []
        for n in reversed(raw_items):
            read_info = read_map.get(n.notification_id)
            is_read = read_info is not None
            if unread_only and is_read:
                continue
            read_at_dt = datetime.fromisoformat(read_info[1]) if read_info is not None else None
            if n.notification_type == "APPROVAL_REQUIRED":
                target_path = f"#/approvals?task={n.task_id}" if n.task_id else "#/approvals"
            elif n.notification_type == "RESOURCE_WARNING":
                target_path = "#/resources"
            elif n.notification_type == "QA_RESULT" and n.task_id:
                target_path = f"#/vault?task={n.task_id}"
            elif n.task_id:
                target_path = f"#/tasks?task={n.task_id}"
            else:
                target_path = "#/home"
            result.append(
                NotificationItemDTO(
                    notification_id=n.notification_id,
                    task_id=n.task_id,
                    run_id=n.run_id,
                    event_id=n.event_id,
                    severity=n.severity,
                    notification_type=n.notification_type,
                    read=is_read,
                    read_at=read_at_dt,
                    target_path=target_path,
                    created_at=n.created_at,
                )
            )
        return result

    def list_approvals(
        self,
        auth_context: Any,
        *,
        status: str | None = None,
        task_id: str | None = None,
    ) -> list[ApprovalItemDTO]:
        """List Human Approval Gate requests safely without raw policy snapshots."""
        self._authorize_read(auth_context, "task.read", "approvals:list", task_id=task_id)
        if self._approval_repo is None:
            return []
        rows = self._approval_repo.list_approvals(status=status, task_id=task_id)
        return [
            ApprovalItemDTO(
                approval_id=a.approval_id,
                requester_id=a.requester_id,
                requester_kind=a.requester_kind,
                action=a.action,
                target_resource=a.target_resource,
                task_id=a.task_id,
                run_id=a.run_id,
                risk_summary=redact_secrets(a.risk_summary),
                status=a.status,
                requested_at=a.requested_at,
                expires_at=a.expires_at,
                decided_at=a.decided_at,
                decided_by=a.decided_by,
                decision_reason=redact_secrets(a.decision_reason) if a.decision_reason else None,
                consumed_at=a.consumed_at,
            )
            for a in rows
        ]

    def list_action_inbox(self, auth_context: Any) -> list[ActionInboxItemDTO]:
        """Aggregate operator-required Action Inbox items strictly separated from read-only notices."""
        self._authorize_read(auth_context, "task.read", "action_inbox:list")
        items: list[ActionInboxItemDTO] = []
        seen: set[tuple[str, str]] = set()
        now_ts = datetime.now(timezone.utc)

        if self._approval_repo is not None:
            for apr in self._approval_repo.list_approvals(status="PENDING"):
                key = ("APPROVAL", apr.approval_id)
                if key in seen:
                    continue
                seen.add(key)
                items.append(
                    ActionInboxItemDTO(
                        item_id=f"inbox_{apr.approval_id}",
                        kind="APPROVAL",
                        title=f"Phê duyệt: {apr.action}",
                        summary=apr.risk_summary,
                        severity="WARNING",
                        task_id=apr.task_id,
                        run_id=apr.run_id,
                        target_id=apr.approval_id,
                        target_path=f"#/approvals?approval={apr.approval_id}",
                        required_action="approve_or_reject",
                        created_at=apr.requested_at,
                    )
                )

        tasks = self._tasks.list_tasks()
        task_status_by_id = {t.task_id: t.status for t in tasks}

        if hasattr(self._reception, "list_action_inbox"):
            for rec in self._reception.list_action_inbox(include_closed=False):
                t_status = task_status_by_id.get(rec.task_id) if rec.task_id else None
                if t_status in {"COMPLETED", "FAILED", "CANCELLED"}:
                    continue
                if rec.item_kind == "NEW_TASK_INTAKE" and t_status is not None and t_status != "QUEUED":
                    continue
                kind: Any = "CONFIG_ISSUE" if "connection" in rec.item_kind.lower() else "CLARIFICATION"
                key = (kind, rec.inbox_item_id)
                if key in seen:
                    continue
                seen.add(key)
                sev: Any = "CRITICAL" if rec.priority == "CRITICAL" else ("WARNING" if rec.priority == "HIGH" else "INFO")
                items.append(
                    ActionInboxItemDTO(
                        item_id=rec.inbox_item_id,
                        kind=kind,
                        title=f"{rec.item_kind}: {rec.summary[:80]}",
                        summary=rec.summary,
                        severity=sev,
                        task_id=rec.task_id,
                        run_id=rec.run_id,
                        target_id=rec.approval_id or rec.task_id or rec.inbox_item_id,
                        target_path=f"#/chat?task={rec.task_id}" if rec.task_id else "#/approvals",
                        required_action=rec.item_kind,
                        created_at=rec.created_at,
                    )
                )

        approval_task_ids = {i.task_id for i in items if i.task_id is not None}
        for t in tasks:
            if t.status in {"BLOCKED", "WAITING_INPUT"} and t.task_id not in approval_task_ids:
                key = ("BLOCKED_TASK", t.task_id)
                if key not in seen:
                    seen.add(key)
                    items.append(
                        ActionInboxItemDTO(
                            item_id=f"inbox_blk_{t.task_id}",
                            kind="BLOCKED_TASK",
                            title=f"Task bị chặn: {t.title}",
                            summary=f"Nhiệm vụ đang ở trạng thái {t.status}, cần bổ sung thông tin hoặc xử lý ngắt.",
                            severity="WARNING",
                            task_id=t.task_id,
                            run_id=t.active_run_id,
                            target_id=t.task_id,
                            target_path=f"#/tasks?task={t.task_id}",
                            required_action="provide_input_or_replan",
                            created_at=t.updated_at or t.created_at or now_ts,
                        )
                    )
            elif t.status == "FAILED" and not bool(t.metadata.get("incident_resolved", False)):
                failed_arts = [
                    a
                    for a in self._artifact_vault.list_artifacts(
                        auth_context=auth_context,
                        timestamp=now_ts,
                        task_id=t.task_id,
                    )
                    if a.verification_status == "VERIFIED_FAIL"
                ]
                if failed_arts:
                    key = ("QA_FAILURE", t.task_id)
                    if key not in seen:
                        seen.add(key)
                        items.append(
                            ActionInboxItemDTO(
                                item_id=f"inbox_qa_{t.task_id}",
                                kind="QA_FAILURE",
                                title=f"QA từ chối: {t.title}",
                                summary=f"{len(failed_arts)} artifact chưa đạt kiểm chứng QA.",
                                severity="ERROR",
                                task_id=t.task_id,
                                run_id=t.active_run_id,
                                target_id=t.task_id,
                                target_path=f"#/vault?task={t.task_id}",
                                required_action="inspect_qa_failure",
                                created_at=t.updated_at or t.created_at or now_ts,
                            )
                        )

        return items

    def list_departments(self, auth_context: Any) -> list[DepartmentSummaryDTO]:
        """List declared functional departments and their registered agents."""
        self._authorize_read(auth_context, "agent.read", "departments:list")
        agents = self._agents.list_agents(include_disabled=True)
        dept_agents: dict[str, list[str]] = {}
        for rec in agents:
            dept_agents.setdefault(rec.manifest.department, []).append(rec.agent_id)
        out: list[DepartmentSummaryDTO] = []
        for dept_id in sorted(self._departments.keys()):
            dm = self._departments[dept_id]
            out.append(
                DepartmentSummaryDTO(
                    department_id=dm.department_id,
                    name=dm.name,
                    description=dm.description,
                    purpose=dm.purpose,
                    status=dm.status,
                    supported_capabilities=list(dm.supported_capabilities),
                    agent_ids=sorted(dept_agents.get(dm.department_id, [])),
                )
            )
        return out

    def list_agents_explorer(self, auth_context: Any) -> list[AgentExplorerItemDTO]:
        """List registered Agents paired truthfully with live Session state without tools/secrets."""
        self._authorize_read(auth_context, "agent.read", "agents:list")
        records = self._agents.list_agents(include_disabled=True)
        out: list[AgentExplorerItemDTO] = []
        for rec in records:
            snap = self._worker_sessions.get_worker_runtime_state(rec.agent_id)
            out.append(
                AgentExplorerItemDTO(
                    agent_id=rec.agent_id,
                    name=rec.manifest.name,
                    role=rec.manifest.role,
                    department=rec.manifest.department,
                    system_role=rec.manifest.system_role,
                    description=rec.manifest.description,
                    capabilities=list(rec.manifest.capabilities.skills),
                    registration_status=rec.registration_status,
                    active_revision=rec.active_revision,
                    provider_id=rec.manifest.engine.provider_id or self._default_provider_id,
                    model_id=rec.manifest.engine.model_id,
                    connection_id=rec.manifest.engine.connection_id,
                    runtime_session_id=snap.session_id,
                    runtime_session_status=snap.session_status,
                    assigned_task_id=snap.task_id if snap.is_assigned_to_task else None,
                    reconciliation_required=snap.reconciliation_required,
                )
            )
        return out

    def list_meetings(self, auth_context: Any, *, task_id: str | None = None) -> list[MeetingSummaryDTO]:
        """List persisted structured Meetings without inventing fake discussions."""
        self._authorize_read(auth_context, "task.read", f"meetings:list:{task_id or 'all'}", task_id=task_id)
        if self._collaboration_repo is None:
            return []
        stored_list = self._collaboration_repo.list_meetings(task_id=task_id)
        out: list[MeetingSummaryDTO] = []
        for sm in stored_list:
            m = sm.meeting
            decs = self._collaboration_repo.list_decisions(meeting_id=m.meeting_id)
            out.append(
                MeetingSummaryDTO(
                    meeting_id=m.meeting_id,
                    task_id=m.task_id,
                    run_id=m.run_id,
                    topic=redact_secrets(m.agenda),
                    status=m.status,
                    participant_ids=[p.agent_id for p in m.participants],
                    turn_count=len(m.turns),
                    decision_count=len(decs),
                    created_at=m.created_at,
                    updated_at=m.closed_at or m.created_at,
                )
            )
        return out

    def get_meeting_detail(self, meeting_id: str, auth_context: Any) -> MeetingDetailDTO:
        """Return full transcript, objections, conflicts, and Master decisions for one Meeting."""
        if self._collaboration_repo is None:
            raise KeyError(f"Meeting '{meeting_id}' not found.")
        stored = self._collaboration_repo.get_meeting(meeting_id)
        if stored is None:
            raise KeyError(f"Meeting '{meeting_id}' not found.")
        m = stored.meeting
        self._authorize_read(auth_context, "task.read", f"meeting:{meeting_id}", task_id=m.task_id)
        decisions = self._collaboration_repo.list_decisions(meeting_id=meeting_id)
        conflicts = self._collaboration_repo.list_conflicts(task_id=m.task_id, run_id=m.run_id)
        return MeetingDetailDTO(
            meeting_id=m.meeting_id,
            task_id=m.task_id,
            run_id=m.run_id,
            topic=redact_secrets(m.agenda),
            agenda=[redact_secrets(m.agenda)],
            status=m.status,
            participants=[p.model_dump(mode="json") for p in m.participants],
            turns=[
                MeetingTurnDTO(
                    turn_id=t.turn_id,
                    speaker_agent_id=t.speaker_id,
                    kind=t.turn_kind,
                    round_number=t.round_number,
                    content=t.statement,
                    evidence_refs=list(t.evidence_references),
                    created_at=t.timestamp,
                )
                for t in m.turns
            ],
            decisions=[
                MeetingDecisionDTO(
                    decision_id=d.decision_id,
                    decided_by=d.decided_by,
                    summary=redact_secrets(d.decision_summary),
                    rationale=redact_secrets(d.user_visible_rationale),
                    action_items=[redact_secrets(x) for x in d.action_items],
                    evidence_refs=list(d.evidence_references),
                    created_at=d.timestamp,
                )
                for d in decisions
            ],
            conflicts=[
                MeetingConflictDTO(
                    conflict_id=c.conflict.conflict_id,
                    conflict_type=c.conflict.conflict_type,
                    status=c.conflict.status,
                    summary=redact_secrets(
                        c.conflict.resolution_summary
                        or c.conflict.conflicting_path
                        or c.conflict.conflict_type
                    ),
                    detected_at=c.conflict.detected_at,
                )
                for c in conflicts
            ],
            created_at=m.created_at,
            updated_at=m.closed_at or m.created_at,
        )

    def get_scheduler_snapshot(self, auth_context: Any) -> SchedulerSnapshotDTO:
        """Return persisted Scheduler queue, active leases, quota buckets, and schedules."""
        self._authorize_read(auth_context, "task.read", "scheduler:snapshot")
        buckets = [b.model_dump(mode="json") for b in self._scheduler_repo.list_buckets()]
        queues = [q.model_dump(mode="json") for q in self._scheduler_repo.list_queue_entries(include_terminal=False)]
        leases = [
            RunLeaseSummaryDTO(
                lease_id=l.lease_id,
                state=l.state,
                worker_id=l.worker_id,
                fencing_token=l.fencing_token,
                expires_at=l.expires_at,
                last_heartbeat_at=l.last_heartbeat_at,
            )
            for l in self._scheduler_repo.list_active_leases()
        ]
        schedules = [s.model_dump(mode="json") for s in self._scheduler_repo.list_schedules()]
        return SchedulerSnapshotDTO(
            scheduler_active=True,
            buckets=buckets,
            queue_entries=queues,
            active_leases=leases,
            schedules=schedules,
        )

    def get_system_resource_usage(
        self,
        auth_context: Any,
        *,
        task_id: str | None = None,
        provider_id: str | None = None,
        connection_id: str | None = None,
    ) -> SystemResourceSummaryDTO:
        """Aggregate system or filtered Resource Ledger entries preserving None strictly."""
        self._authorize_read(auth_context, "task.read", f"resources:{task_id or 'system'}", task_id=task_id)
        entries = self._resources_repo.list_ledger_entries(
            ResourceLedgerQuery(task_id=task_id, provider_id=provider_id, connection_id=connection_id)
        )
        reservations = self._resources_repo.list_budget_reservations(task_id=task_id, status="ACTIVE")
        alerts = [a.model_dump(mode="json") for a in self._resources_repo.list_alerts(include_resolved=False)]

        def _sum_opt(values: list[int | None]) -> int | None:
            present = [v for v in values if v is not None]
            return sum(present) if present else None

        def _sum_cost(values: list[float | None]) -> float | None:
            present = [v for v in values if v is not None]
            return round(sum(present), 8) if present else None

        by_group: dict[tuple[str, str | None, str | None], list[Any]] = {}
        for e in entries:
            by_group.setdefault((e.provider_id, e.connection_id, e.model_id), []).append(e)

        breakdown: list[ResourceBreakdownItemDTO] = []
        for (pid, cid, mid), grp in sorted(by_group.items(), key=lambda kv: (kv[0][0], kv[0][1] or "", kv[0][2] or "")):
            grp_has_unavail_tok = any(x.token_usage_status == "UNAVAILABLE_FROM_PROVIDER" for x in grp)
            grp_has_est = any(x.token_usage_status == "ESTIMATED" for x in grp)
            grp_tel = "UNAVAILABLE_FROM_PROVIDER" if grp_has_unavail_tok else ("ESTIMATED" if grp_has_est else "VERIFIED_MEASURED")
            grp_has_unavail_cost = any(x.cost_source == "UNAVAILABLE_FROM_PROVIDER" for x in grp)
            grp_cost = "UNAVAILABLE_FROM_PROVIDER" if grp_has_unavail_cost else grp[-1].cost_source
            breakdown.append(
                ResourceBreakdownItemDTO(
                    provider_id=pid,
                    connection_id=cid,
                    model_id=mid,
                    entry_count=len(grp),
                    input_tokens=_sum_opt([x.input_tokens for x in grp]),
                    output_tokens=_sum_opt([x.output_tokens for x in grp]),
                    total_tokens=_sum_opt([x.total_tokens for x in grp]),
                    estimated_cost_usd=_sum_cost([x.estimated_cost_usd for x in grp]),
                    actual_cost_usd=_sum_cost([x.actual_cost_usd for x in grp]),
                    telemetry_status=grp_tel,
                    cost_source=grp_cost,
                )
            )

        if not entries:
            tel_status = "UNAVAILABLE_FROM_PROVIDER"
            cost_src = "UNAVAILABLE_FROM_PROVIDER"
        else:
            has_unavail_tok = any(x.token_usage_status == "UNAVAILABLE_FROM_PROVIDER" for x in entries)
            has_est = any(x.token_usage_status == "ESTIMATED" for x in entries)
            tel_status = "UNAVAILABLE_FROM_PROVIDER" if has_unavail_tok else ("ESTIMATED" if has_est else "VERIFIED_MEASURED")
            has_unavail_cost = any(x.cost_source == "UNAVAILABLE_FROM_PROVIDER" for x in entries)
            cost_src = "UNAVAILABLE_FROM_PROVIDER" if has_unavail_cost else entries[-1].cost_source

        reserved_costs = [r.estimated_cost_usd for r in reservations if r.estimated_cost_usd is not None]
        item_dtos = [
            ResourceLedgerItemDTO(
                ledger_entry_id=e.ledger_entry_id,
                run_id=e.run_id,
                agent_id=e.agent_id,
                provider_id=e.provider_id,
                duration_ms=e.duration_ms,
                input_tokens=e.input_tokens,
                output_tokens=e.output_tokens,
                total_tokens=e.total_tokens,
                estimated_cost_usd=e.estimated_cost_usd,
                actual_cost_usd=e.actual_cost_usd,
                token_usage_status=e.token_usage_status,
                cost_source=e.cost_source,
                timestamp=e.recorded_at,
            )
            for e in entries
        ]
        return SystemResourceSummaryDTO(
            task_id=task_id,
            input_tokens=_sum_opt([e.input_tokens for e in entries]),
            output_tokens=_sum_opt([e.output_tokens for e in entries]),
            thinking_tokens=_sum_opt([e.thinking_tokens for e in entries]),
            cached_tokens=_sum_opt([e.cached_tokens for e in entries]),
            total_tokens=_sum_opt([e.total_tokens for e in entries]),
            estimated_cost_usd=_sum_cost([e.estimated_cost_usd for e in entries]),
            actual_cost_usd=_sum_cost([e.actual_cost_usd for e in entries]),
            telemetry_status=tel_status,
            cost_source=cost_src,
            ledger_entry_count=len(entries),
            active_reservations_count=len(reservations),
            reserved_cost_usd=round(sum(reserved_costs), 8) if reserved_costs else None,
            by_provider=breakdown,
            alerts=alerts,
            entries=item_dtos,
        )

    def list_engine_statuses(self, auth_context: Any, *, run_health_check: bool = False) -> list[EngineStatusItemDTO]:
        """Return truthful Engine / Connection statuses without claiming Online before checking."""
        self._authorize_read(auth_context, "connection.read", "engines:status")
        if self._provider_manager is None:
            return []
        conns = self._provider_manager.connections.list_connections()
        sessions = self._worker_sessions._worker_sessions.list_stored_sessions()
        active_by_conn: dict[str, int] = {}
        for s in sessions:
            if s.session.status not in {"CLOSED", "FAILED", "TERMINATED"} and s.session.connection_id:
                active_by_conn[s.session.connection_id] = active_by_conn.get(s.session.connection_id, 0) + 1

        now_ts = datetime.now(timezone.utc)
        out: list[EngineStatusItemDTO] = []
        for conn in conns:
            cached = self._checked_engines.get(conn.connection_id)
            if run_health_check:
                report = self._provider_manager.check_connection_health(conn.connection_id)
                if report is not None:
                    self._checked_engines[conn.connection_id] = (report, now_ts)
                    cached = (report, now_ts)
            if cached is None:
                status: Any = "DISCONNECTED" if not conn.enabled else "CONFIGURED_NOT_CHECKED"
                detail = (
                    f"Connection '{conn.connection_id}' is disabled."
                    if not conn.enabled
                    else "Configured on disk; health probe has not been run yet."
                )
                resolved_adapter = conn.adapter_id
                if resolved_adapter is None:
                    adapter_obj = self._provider_manager._resolve_adapter_for_connection(conn)
                    if adapter_obj is not None:
                        resolved_adapter = adapter_obj.adapter_id
                out.append(
                    EngineStatusItemDTO(
                        connection_id=conn.connection_id,
                        provider_id=conn.provider_id,
                        adapter_id=resolved_adapter,
                        status=status,
                        enabled=conn.enabled,
                        active_sessions=active_by_conn.get(conn.connection_id, 0),
                        cli_available=None,
                        credential_status="UNAVAILABLE" if conn.credential_ref else "NOT_REQUIRED",
                        detail=detail,
                        checked_at=None,
                    )
                )
            else:
                report, checked_at = cached
                if not conn.enabled:
                    st: Any = "DISCONNECTED"
                elif report.healthy:
                    st = "VERIFIED_AVAILABLE"
                elif not report.adapter_registered:
                    st = "UNAVAILABLE"
                else:
                    st = "DEGRADED"
                out.append(
                    EngineStatusItemDTO(
                        connection_id=conn.connection_id,
                        provider_id=conn.provider_id,
                        adapter_id=report.adapter_id,
                        status=st,
                        enabled=conn.enabled,
                        active_sessions=active_by_conn.get(conn.connection_id, 0),
                        cli_available=report.cli_available,
                        credential_status=report.credential_status,
                        detail=redact_secrets(report.detail),
                        checked_at=checked_at,
                    )
                )
        return out

    def list_provider_connections_safe(self, auth_context: Any) -> list[ProviderConnectionSafeDTO]:
        """List Engine Connections strictly masking credential identifiers and omitting credential_ref."""
        self._authorize_read(auth_context, "connection.read", "providers:connections")
        if self._provider_manager is None:
            return []
        conns = self._provider_manager.connections.list_connections()
        out: list[ProviderConnectionSafeDTO] = []
        for conn in conns:
            report = self._provider_manager.check_connection_health(conn.connection_id)
            cred_status = report.credential_status if report is not None else "UNAVAILABLE"
            if conn.credential_ref is None:
                masked_id = "not required" if cred_status == "NOT_REQUIRED" else "not configured"
                storage_kind = "not_required"
            elif cred_status == "CONFIGURED":
                masked_id = "configured (masked)"
                storage_kind = "env_var" if conn.credential_ref.startswith("env:") else "memory_only"
            else:
                masked_id = "missing (masked)"
                storage_kind = "env_var" if conn.credential_ref.startswith("env:") else "memory_only"
            out.append(
                ProviderConnectionSafeDTO(
                    connection_id=conn.connection_id,
                    provider_id=conn.provider_id,
                    adapter_id=report.adapter_id if report else conn.adapter_id,
                    display_name=conn.display_name,
                    endpoint_url=conn.endpoint_url,
                    default_model_id=conn.default_model_id,
                    enabled_models=list(conn.enabled_models),
                    enabled=conn.enabled,
                    priority=conn.priority,
                    quota_scope_note=conn.quota_scope_note,
                    credential_status=cred_status,
                    storage_kind=storage_kind,
                    masked_identifier=masked_id,
                    healthy=report.healthy if report is not None else None,
                    detail=redact_secrets(report.detail) if report is not None else "Configured.",
                )
            )
        return out

    def list_skills(self, auth_context: Any) -> list[SkillSummaryDTO]:
        """List registered Skills and their active pointers without mutating lifecycle."""
        self._authorize_read(auth_context, "task.read", "skills:list")
        if self._skills_repo is None:
            return []
        pkgs = self._skills_repo.list_packages()
        active_map = {p.skill_id: p.active_version for p in self._skills_repo.list_active_pointers()}
        return [
            SkillSummaryDTO(
                skill_id=pkg.skill_id,
                name=pkg.frontmatter.name,
                version=pkg.version,
                category=pkg.frontmatter.category,
                status=pkg.lifecycle_status,
                is_active_pointer=(active_map.get(pkg.skill_id) == pkg.version),
                description=redact_secrets(pkg.frontmatter.description),
                updated_at=pkg.updated_at,
            )
            for pkg in pkgs
        ]

    def list_trash(self, auth_context: Any) -> list[TrashItemDTO]:
        """List TRASHED artifacts with cross-task reference metadata for safe restore/purge."""
        self._authorize_read(auth_context, "vault.read", "vault:trash:list")
        entries = self._artifact_vault.list_artifacts(
            auth_context=auth_context,
            timestamp=datetime.now(timezone.utc),
            include_trashed=True,
        )
        out: list[TrashItemDTO] = []
        for entry in entries:
            if entry.lifecycle_status != "TRASHED":
                continue
            other_refs = [t for t in entry.referencing_task_ids if t != entry.task_id]
            out.append(
                TrashItemDTO(
                    artifact_id=entry.artifact_id,
                    logical_key=entry.logical_key,
                    version=entry.version,
                    task_id=entry.task_id,
                    relative_path=entry.relative_path,
                    size_bytes=entry.size_bytes,
                    sha256=entry.blob_sha256,
                    trashed_at=entry.trashed_at,
                    trashed_by=entry.trashed_by,
                    trash_reason=redact_secrets(entry.trash_reason) if entry.trash_reason else None,
                    referencing_task_ids=list(entry.referencing_task_ids),
                    shared_with_other_tasks=bool(other_refs),
                )
            )
        return out

    def global_search(
        self,
        auth_context: Any,
        *,
        q: str = "",
        entity_type: str | None = None,
        limit: int = 50,
    ) -> GlobalSearchResponseDTO:
        """Permission-filtered metadata search across Projects, Tasks, Runs, Agents, Artifacts, Meetings, Skills."""
        self._authorize_read(auth_context, "task.read", "search:global")
        needle = redact_secrets(q).strip().lower()
        hits: list[GlobalSearchHitDTO] = []
        now_ts = datetime.now(timezone.utc)

        def _matches(*parts: str | None) -> bool:
            if not needle:
                return True
            return any(needle in (p or "").lower() for p in parts)

        actor_kind = getattr(auth_context, "actor_kind", "")
        allowed_actions = list(getattr(auth_context, "allowed_actions", []) or [])
        is_privileged = actor_kind in ("human_operator", "master_agent") or "*" in allowed_actions
        assigned_tasks = set(getattr(auth_context, "assigned_task_ids", []) or [])

        def _can_see_task(tid: str | None) -> bool:
            if is_privileged:
                return True
            return bool(tid and tid in assigned_tasks)

        if entity_type in (None, "project") and hasattr(self._metadata, "list_projects") and is_privileged:
            for p in self._metadata.list_projects():
                if _matches(p.project_id, p.name, p.description):
                    hits.append(
                        GlobalSearchHitDTO(
                            entity_type="project",
                            entity_id=p.project_id,
                            title=p.name or p.project_id,
                            subtitle=p.description or "Project",
                            status="ACTIVE",
                            target_path=f"#/tasks?project={p.project_id}",
                        )
                    )

        if entity_type in (None, "task"):
            for t in self._tasks.list_tasks():
                if _can_see_task(t.task_id) and _matches(t.task_id, t.title, t.description, t.status, t.project_id):
                    hits.append(
                        GlobalSearchHitDTO(
                            entity_type="task",
                            entity_id=t.task_id,
                            title=redact_secrets(t.title),
                            subtitle=f"{t.task_id} · {t.priority}",
                            status=t.status,
                            target_path=f"#/tasks?task={t.task_id}",
                        )
                    )

        if entity_type in (None, "run") and hasattr(self._runs, "list_runs"):
            for r in self._runs.list_runs(limit=100):
                if _can_see_task(r.task_id) and _matches(r.run_id, r.task_id, r.status, r.model_id, r.provider_id):
                    hits.append(
                        GlobalSearchHitDTO(
                            entity_type="run",
                            entity_id=r.run_id,
                            title=r.run_id,
                            subtitle=f"Task {r.task_id} · {r.provider_id or 'runtime'}",
                            status=r.status,
                            target_path=f"#/tasks?task={r.task_id}&run={r.run_id}",
                        )
                    )

        if entity_type in (None, "agent"):
            for rec in self._agents.list_agents(include_disabled=True):
                if _matches(rec.agent_id, rec.manifest.name, rec.manifest.role, rec.manifest.department):
                    hits.append(
                        GlobalSearchHitDTO(
                            entity_type="agent",
                            entity_id=rec.agent_id,
                            title=rec.manifest.name,
                            subtitle=f"{rec.manifest.department} · {rec.manifest.role}",
                            status=rec.registration_status,
                            target_path=f"#/agents?agent={rec.agent_id}",
                        )
                    )

        can_read_vault = is_privileged or ("vault.read" in allowed_actions)
        if entity_type in (None, "artifact") and (can_read_vault or entity_type == "artifact"):
            for a in self._artifact_vault.list_artifacts(auth_context=auth_context, timestamp=now_ts):
                if _can_see_task(a.task_id) and _matches(
                    a.artifact_id, a.logical_key, a.relative_path, a.task_id, a.verification_status
                ):
                    hits.append(
                        GlobalSearchHitDTO(
                            entity_type="artifact",
                            entity_id=a.artifact_id,
                            title=f"{a.logical_key} (v{a.version})",
                            subtitle=f"{a.relative_path} · {a.task_id}",
                            status=a.verification_status,
                            target_path=f"#/vault?artifact={a.artifact_id}",
                        )
                    )

        if entity_type in (None, "meeting") and self._collaboration_repo is not None:
            for sm in self._collaboration_repo.list_meetings():
                m = sm.meeting
                if _can_see_task(m.task_id) and _matches(m.meeting_id, m.agenda, m.task_id, m.status):
                    hits.append(
                        GlobalSearchHitDTO(
                            entity_type="meeting",
                            entity_id=m.meeting_id,
                            title=redact_secrets(m.agenda),
                            subtitle=f"{m.meeting_id} · {m.task_id}",
                            status=m.status,
                            target_path=f"#/meetings?meeting={m.meeting_id}",
                        )
                    )

        if entity_type in (None, "skill") and self._skills_repo is not None:
            for s in self._skills_repo.list_packages():
                if _matches(s.skill_id, s.frontmatter.name, s.frontmatter.category, s.lifecycle_status):
                    hits.append(
                        GlobalSearchHitDTO(
                            entity_type="skill",
                            entity_id=s.skill_id,
                            title=f"{s.frontmatter.name} ({s.version})",
                            subtitle=f"{s.frontmatter.category} · {s.skill_id}",
                            status=s.lifecycle_status,
                            target_path=f"#/skills?skill={s.skill_id}",
                        )
                    )

        capped = hits[: max(1, min(limit, 200))]
        return GlobalSearchResponseDTO(query=q, total=len(hits), hits=capped)

    def get_system_settings(self, auth_context: Any) -> SystemSettingsDTO:
        """Return persisted non-secret Mission Control preferences and Governance boundaries."""
        self._authorize_read(auth_context, "task.read", "settings:read")
        stored = self._metadata.list_app_settings() if hasattr(self._metadata, "list_app_settings") else {}
        prefs = {k: v["value"] for k, v in stored.items()}
        return SystemSettingsDTO(
            default_provider_id=str(prefs.get("default_provider_id") or self._default_provider_id),
            default_connection_id=str(prefs.get("default_connection_id") or self._default_connection_id),
            default_model_id=(
                str(prefs["default_model_id"])
                if prefs.get("default_model_id") is not None
                else self._default_model_id
            ),
            preferences=prefs,
            governance_protected_actions=[
                "connection.manage",
                "connection.change_provider",
                "settings.update",
                "trash.purge",
                "files.delete",
                "agent.change_permissions",
            ],
        )

    def get_mission_control_overview(self, auth_context: Any) -> MissionControlOverviewDTO:
        """Aggregate all 7 priority Mission Control Home sections from real stores."""
        self._authorize_read(auth_context, "task.read", "overview:mission_control")
        tasks = self._tasks.list_tasks()
        active_cnt = sum(1 for t in tasks if t.status in {"ASSIGNED", "RUNNING"})
        queued_cnt = sum(1 for t in tasks if t.status == "QUEUED")
        wait_cnt = sum(1 for t in tasks if t.status in {"WAITING_APPROVAL", "WAITING_INPUT"})
        blocked_cnt = sum(1 for t in tasks if t.status == "BLOCKED")
        failed_cnt = sum(1 for t in tasks if t.status == "FAILED")
        resolved_failed_cnt = sum(
            1 for t in tasks if t.status == "FAILED" and bool(t.metadata.get("incident_resolved", False))
        )
        open_failed_cnt = failed_cnt - resolved_failed_cnt
        completed_cnt = sum(1 for t in tasks if t.status == "COMPLETED")

        agents = self._agents.list_agents(include_disabled=True)
        sessions = self._worker_sessions._worker_sessions.list_stored_sessions()
        open_sessions = [s for s in sessions if s.session.status not in {"CLOSED", "FAILED", "TERMINATED"}]
        running_agents = {s.session.agent_id for s in open_sessions if s.session.status == "RUNNING"}

        approvals_pending = (
            self._approval_repo.list_approvals(status="PENDING") if self._approval_repo is not None else []
        )
        inbox_items = self.list_action_inbox(auth_context)
        unread_notes = self.list_notifications(auth_context, unread_only=True)

        recent_tasks = [
            TaskSummaryDTO(
                task_id=t.task_id,
                title=redact_secrets(t.title),
                status=t.status,
                priority=t.priority,
                project_id=t.project_id,
                active_run_id=t.active_run_id,
                assigned_agent_ids=list(t.assigned_agent_ids),
                incident_resolved=bool(t.metadata.get("incident_resolved", False)),
                created_at=t.created_at,
                updated_at=t.updated_at,
            )
            for t in reversed(tasks[-10:])
        ]

        now_ts = datetime.now(timezone.utc)
        artifacts = self._artifact_vault.list_artifacts(auth_context=auth_context, timestamp=now_ts)
        recent_deliveries = [self._artifact_to_detail_dto(a) for a in reversed(artifacts[-8:])]

        try:
            all_entries = self._journal.read_entries(limit=25, latest=True)
        except TypeError:
            all_entries = self._journal.read_entries()[-25:]
        recent_timeline = project_activity_timeline(all_entries).entries
        if hasattr(self._journal, "get_max_sequence"):
            latest_seq = int(self._journal.get_max_sequence())
        elif hasattr(self._journal, "latest_sequence"):
            latest_seq = int(self._journal.latest_sequence())
        else:
            latest_seq = all_entries[-1].sequence_number if all_entries else 0
        res_snap = self.get_system_resource_usage(auth_context)

        return MissionControlOverviewDTO(
            active_tasks=active_cnt,
            queued_tasks=queued_cnt,
            waiting_approval_tasks=wait_cnt,
            blocked_tasks=blocked_cnt,
            failed_tasks=failed_cnt,
            open_failed_tasks=open_failed_cnt,
            resolved_failed_tasks=resolved_failed_cnt,
            completed_tasks=completed_cnt,
            total_tasks=len(tasks),
            active_agents_count=len(running_agents),
            registered_agents_count=len(agents),
            open_sessions_count=len(open_sessions),
            pending_approvals_count=len(approvals_pending),
            action_inbox_count=len(inbox_items),
            unread_notifications_count=len(unread_notes),
            latest_sequence_number=latest_seq,
            recent_tasks=recent_tasks,
            recent_deliveries=recent_deliveries,
            recent_timeline=recent_timeline[-15:],
            resource_snapshot=res_snap,
            action_required_preview=inbox_items[:8],
        )

    def get_task_deliverables(self, auth_context: Any, task_id: str) -> DeliverableBundleDTO:
        """Assemble consolidated DeliverableBundle from Vault artifacts, Meeting decisions, and QA status."""
        self._authorize_read(auth_context, "task.read", f"task:{task_id}:deliverables", task_id=task_id)
        task = self._tasks.get_task(task_id)
        if task is None:
            raise KeyError(f"Task '{task_id}' not found.")

        now_ts = datetime.now(timezone.utc)
        artifacts = self._artifact_vault.list_artifacts(
            auth_context=auth_context,
            task_id=task_id,
            timestamp=now_ts,
        )
        items: list[DeliverableItemDTO] = []
        for a in artifacts:
            preview_text: str | None = None
            rel_lower = (a.relative_path or "").lower()
            ctype = (a.content_type or "").lower()
            is_text_like = ctype.startswith(("text/", "application/json")) or rel_lower.endswith(
                (".md", ".txt", ".json", ".csv", ".yaml", ".yml")
            )
            if (
                is_text_like
                and a.size_bytes <= 65536
                and hasattr(self._artifact_vault, "read_verified_bytes")
            ):
                try:
                    _, raw_bytes = self._artifact_vault.read_verified_bytes(
                        a.artifact_id,
                        auth_context=auth_context,
                        timestamp=now_ts,
                    )
                    decoded = redact_secrets(raw_bytes.decode("utf-8", errors="replace").strip())
                    if decoded:
                        preview_text = decoded[:6000]
                except Exception:
                    preview_text = None

            items.append(
                DeliverableItemDTO(
                    artifact_id=a.artifact_id,
                    logical_key=a.logical_key,
                    relative_path=a.relative_path,
                    owner_agent_id=a.owner_agent_id,
                    verification_status=a.verification_status,
                    sha256=a.blob_sha256,
                    byte_size=a.size_bytes,
                    content_type=a.content_type,
                    download_url=f"/api/v1/artifacts/{a.artifact_id}/download",
                    text_preview=preview_text,
                )
            )

        direct_answer: str | None = None
        preferred_names = ("answer.md", "result.md", "final.md", "summary.md")
        text_items = [it for it in items if it.text_preview]
        if text_items:
            preferred = next(
                (
                    it
                    for it in reversed(text_items)
                    if any(it.relative_path.lower().endswith(sfx) for sfx in preferred_names)
                ),
                None,
            )
            if preferred is not None and (
                len(text_items) == 1 or preferred.relative_path.lower().endswith("answer.md")
            ):
                direct_answer = preferred.text_preview
            elif len(text_items) == 1:
                direct_answer = text_items[0].text_preview
            else:
                sections: list[str] = []
                for it in text_items:
                    fname = PurePosixPath(it.relative_path.replace("\\", "/")).name
                    sections.append(f"### 📄 {fname} ({it.owner_agent_id})\n{it.text_preview}")
                direct_answer = "\n\n---\n\n".join(sections)[:6000]

        qa_res = self.get_qa_result(GetQaResultQuery(task_id=task_id, auth_context=auth_context))
        decision_summary: str | None = None
        if self._collaboration_repo is not None:
            meetings = self._collaboration_repo.list_meetings(task_id=task_id)
            for mtg in reversed(meetings):
                decisions = self._collaboration_repo.list_decisions(meeting_id=mtg.meeting.meeting_id)
                if decisions:
                    decision_summary = redact_secrets(decisions[-1].decision_summary)
                    break

        delivery_summary: str | None = None
        if items:
            delivery_summary = f"{len(items)} tệp kết quả đã lưu trong Vault ({qa_res.overall_verdict})."

        return DeliverableBundleDTO(
            task_id=task.task_id,
            task_title=redact_secrets(task.title),
            task_status=task.status,
            summary=delivery_summary,
            direct_answer=direct_answer,
            meeting_decision_summary=decision_summary,
            qa_status=qa_res.overall_verdict,
            artifacts=items,
            generated_at=now_ts,
        )


__all__ = ["ApplicationCommandService", "ApplicationReadService"]
