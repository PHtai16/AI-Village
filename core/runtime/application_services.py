"""Phase 11.5 / 11.5-K Clean Application Command & Read Facades ready for Phase 12 HTTP/SSE adapters."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from core.agents.registry import AgentRegistryService
from core.contracts.event import sanitize_event_payload
from core.departments.resources import ResourcesDepartmentService
from core.departments.resources_models import ResourceLedgerQuery
from core.events.journal import EventJournal
from core.events.projections import project_activity_timeline
from core.governance.manager import PermissionManager
from core.governance.models import PolicyRequest
from core.orchestration.worker_sessions import WorkerSessionLifecycleService
from core.runtime.contracts_app import (
    ArtifactDetailDTO,
    GetArtifactQuery,
    GetProcessHandoffStatusQuery,
    GetQaResultQuery,
    GetResourceUsageQuery,
    GetRunQuery,
    GetTaskQuery,
    GetTaskTimelineQuery,
    GetWorkerStatusQuery,
    ListTasksQuery,
    ProcessHandoffItemDTO,
    ProcessHandoffStatusDTO,
    QaEvidenceItemDTO,
    QaResultDTO,
    RequestInterruptCommand,
    RequestInterruptResponse,
    ResourceLedgerItemDTO,
    ResourceUsageDTO,
    RunDetailDTO,
    RunLeaseSummaryDTO,
    SubmitTaskCommand,
    SubmitTaskResponse,
    TaskDetailDTO,
    TaskListPageDTO,
    TaskSummaryDTO,
    TaskTimelineDTO,
    WorkerStatusDTO,
)
from core.runtime.coordinator import ApplicationCoordinator
from core.runtime.pipeline import InterruptCommandRequest, PipelineExecutionRequest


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

    def _authorize_read(self, auth_context: Any, action: str, resource: str, *, task_id: str | None = None) -> None:
        self._pm.evaluate_and_audit(
            PolicyRequest(
                auth_context=auth_context,
                action=action,
                resource=resource,
                task_id=task_id,
                timestamp=datetime.now(timezone.utc),
                correlation_id=f"read-{resource}",
            )
        )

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
        reserved_costs = [r.reserved_cost_usd for r in reservations if r.reserved_cost_usd is not None]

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


__all__ = ["ApplicationCommandService", "ApplicationReadService"]
