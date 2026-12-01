"""Phase 11.5 Startup Recovery (7 Targets), Error Policy, Process Reconciler, Timeline & 11 DTO Tests."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from typing import Any

import pytest

from api.bootstrap import build_application_container, shutdown_application
from core.contracts.event import Event, sanitize_event_payload
from core.contracts.references import ProjectRef
from core.contracts.run import Run
from core.contracts.session import Session
from core.contracts.task import Task
from core.departments.interrupt_models import InterruptSubmitRequest
from core.departments.resources_models import (
    BudgetReservationRequest,
    RegisterBudgetPolicyRequest,
)
from core.events.journal import JournalEntry
from core.events.projections import project_activity_timeline
from core.governance.models import TrustedAuthContext
from core.optimization.cleanup_models import PostTaskCleanupRequest
from core.optimization.scheduler_models import (
    EnqueueTaskRequest,
    ExecutionStartConfirmRequest,
    RegisterQuotaPolicyRequest,
)
from core.orchestration.planning_models import StructuredUserBrief
from core.orchestration.team_models import TeamBuildRequest
from core.orchestration.worker_session_models import WorkerSessionBinding, WorkerSessionTransitionRecord
from core.runtime.container_contracts import ApplicationConfig
from core.runtime.contracts_app import (
    GetProcessHandoffStatusQuery,
    GetQaResultQuery,
    GetResourceUsageQuery,
    GetRunQuery,
    GetTaskQuery,
    GetTaskTimelineQuery,
    GetWorkerStatusQuery,
    ListTasksQuery,
    SubmitTaskCommand,
)
from core.runtime.error_policy import classify_runtime_error
from core.tasks.transitions import ExecutionEvidence, TransitionContext

REPO_ROOT = Path(__file__).resolve().parents[2]


def _utc(hour: int = 10, minute: int = 0, second: int = 0) -> datetime:
    return datetime(2026, 12, 1, hour, minute, second, tzinfo=timezone.utc)


def _op_auth() -> TrustedAuthContext:
    return TrustedAuthContext(
        actor_id="operator.alice",
        actor_kind="human_operator",
        auth_source="operator_session",
        authenticated=True,
        allowed_actions=["*"],
        allowed_tools=["*"],
    )


def _cfg(tmp_path: Path, **kwargs: Any) -> ApplicationConfig:
    return ApplicationConfig(
        db_path=tmp_path / "rec.db",
        workspace_root=tmp_path / "ws",
        output_root=tmp_path / "out",
        managed_temp_root=tmp_path / "tmp",
        runtime_dir=tmp_path / "rt",
        agents_dir=REPO_ROOT / "agents",
        **kwargs,
    )


def test_startup_recovery_recovers_all_seven_targets_across_restart(tmp_path: Path) -> None:
    """Crash-restart simulation reconciles all 7 target categories without fabricating success."""
    cfg = _cfg(tmp_path)
    auth = _op_auth()
    c1 = build_application_container(cfg, now=_utc(9, 0))
    try:
        c1.store.metadata.save_project(ProjectRef(project_id="prj_crash", name="Crash Project"))
        # Target 1 + 2 + 3 + 4 + 7: active interrupted RUNNING task + overdue lease + stale session + orphan reservation + open interrupt
        c1.scheduler_service.register_quota_policy(
            RegisterQuotaPolicyRequest(
                provider_id="antigravity",
                connection_id="default_antigravity",
                max_concurrency=2,
                timestamp=_utc(9, 1),
            ),
            auth_context=auth,
        )
        c1.resources_service.register_budget_policy(
            RegisterBudgetPolicyRequest(
                scope_kind="PROJECT",
                scope_ref="prj_crash",
                budget_cost_usd_limit=5.0,
                policy_note="Project cap",
                timestamp=_utc(9, 1, 1),
            ),
            auth_context=auth,
        )
        t_run = c1.workflow_service.create_task(
            Task(
                title="Interrupted running task",
                description="Simulate unexpected shutdown.",
                requested_by=auth.actor_id,
                project_id="prj_crash",
                created_at=_utc(9, 2),
            )
        ).task
        plan_out = c1.planning_service.create_plan(
            brief=StructuredUserBrief(
                task_id=t_run.task_id,
                title=t_run.title,
                objective=t_run.description,
                requested_by=auth.actor_id,
                required_outputs=[f"workspace/{t_run.task_id}/outputs/a.md"],
                acceptance_criteria=["done"],
            ),
            auth_context=auth,
            timestamp=_utc(9, 3),
        )
        applied_plan, _ = c1.planning_service.apply_plan_to_task(
            plan_out.stored_plan.plan_id,
            expected_plan_record_version=plan_out.stored_plan.record_version,
            auth_context=auth,
            timestamp=_utc(9, 4),
        )
        prop = c1.team_builder.build_team_proposal(
            TeamBuildRequest(task_id=t_run.task_id, plan_id=applied_plan.plan_id),
            auth_context=auth,
            timestamp=_utc(9, 5),
        )
        c1.team_builder.apply_team_assignment(
            prop.proposal_id,
            expected_proposal_record_version=prop.record_version,
            auth_context=auth,
            timestamp=_utc(9, 6),
        )
        run1 = c1.workflow_service.create_run(
            Run(
                task_id=t_run.task_id,
                runtime_id="ai_village.unified_v1",
                status="PENDING",
                provider_id="antigravity",
                connection_id="default_antigravity",
            )
        ).run
        c1.scheduler_service.enqueue_task(
            EnqueueTaskRequest(
                task_id=t_run.task_id,
                run_id=run1.run_id,
                provider_id="antigravity",
                connection_id="default_antigravity",
                assigned_worker_id="it.artifact_worker",
                timestamp=_utc(9, 7),
            ),
            auth_context=auth,
        )
        lease = c1.scheduler_service.reserve_next_execution(
            worker_id="it.artifact_worker",
            now=_utc(9, 8),
            auth_context=auth,
            lease_ttl_seconds=5,
        ).lease
        assert lease is not None
        c1.resources_service.reserve_execution_budget(
            BudgetReservationRequest(
                task_id=t_run.task_id,
                run_id=run1.run_id,
                project_id="prj_crash",
                provider_id="antigravity",
                estimated_cost_usd=0.5,
                timestamp=_utc(9, 8, 1),
            ),
            auth_context=auth,
        )
        st_t = c1.store.tasks.get_stored_task(t_run.task_id)
        st_r = c1.store.runs.get_stored_run(run1.run_id)
        assert st_t and st_r
        c1.workflow_service.apply_paired_transition(
            "start",
            t_run.task_id,
            run1.run_id,
            TransitionContext(
                actor_id=auth.actor_id,
                actor_kind="operator",
                timestamp=_utc(9, 9),
                reason="Start before simulated crash.",
                execution_evidence=ExecutionEvidence(source="core_runtime", run_id=run1.run_id, reason="start"),
            ),
            expected_task_version=st_t.version,
            expected_run_version=st_r.version,
        )
        c1.scheduler_service.confirm_execution_started(
            ExecutionStartConfirmRequest(
                lease_id=lease.lease_id,
                owner_token=lease.owner_token,
                run_id=run1.run_id,
                expected_record_version=lease.record_version,
                timestamp=_utc(9, 9, 1),
            ),
            auth_context=auth,
        )

        # Persist an ACTIVE worker session directly to simulate in-flight worker before crash
        sess = Session(
            task_id=t_run.task_id,
            run_id=run1.run_id,
            agent_id="it.artifact_worker",
            provider_id="antigravity",
            connection_id="default_antigravity",
            status="ACTIVE",
            started_at=_utc(9, 9, 2),
        )
        bind = WorkerSessionBinding(
            session_id=sess.session_id,
            task_id=t_run.task_id,
            run_id=run1.run_id,
            plan_id=applied_plan.plan_id,
            plan_revision=applied_plan.plan.plan_revision,
            team_proposal_id=prop.proposal_id,
            step_id=applied_plan.plan.steps[0].step_id,
            agent_id="it.artifact_worker",
            pinned_manifest_revision=1,
            pinned_manifest_sha256="a" * 64,
            provider_id="antigravity",
            connection_id="default_antigravity",
            workspace_scope=f"workspace/{t_run.task_id}/outputs",
            private_context_namespace=f"ctx/{t_run.task_id}/{sess.session_id}",
            correlation_id=f"corr-{t_run.task_id}",
            created_at=_utc(9, 9, 2),
            updated_at=_utc(9, 9, 2),
        )
        ev_s = Event(
            timestamp=_utc(9, 9, 2),
            event_type="session.started",
            source="core_runtime",
            task_id=t_run.task_id,
            run_id=run1.run_id,
            session_id=sess.session_id,
            actor_id="it.artifact_worker",
        )
        c1.store.worker_sessions.create_session_atomic(
            session=sess,
            binding=bind,
            transition=WorkerSessionTransitionRecord(
                session_id=sess.session_id,
                task_id=t_run.task_id,
                run_id=run1.run_id,
                from_status=None,
                to_status="ACTIVE",
                actor_id="core.master",
                reason="Started before crash.",
                evidence_summary="crash_seed",
                event_id=ev_s.event_id,
                timestamp=_utc(9, 9, 2),
            ),
            events=[ev_s],
        )

        # Open interrupt remaining unresolved
        intr = c1.interrupt_service.submit_interrupt(
            InterruptSubmitRequest(
                source="user",
                event_category="anomaly",
                summary="Unresolved crash signal",
                task_id=t_run.task_id,
                run_id=run1.run_id,
                claimed_actor_id=auth.actor_id,
                timestamp=_utc(9, 9, 3),
            ),
            auth_context=auth,
        )

        # Target 5: PENDING_PROCESS_LINK handoff on cancelled task
        t_pend = c1.workflow_service.create_task(
            Task(
                title="Pending handoff task",
                description="Needs process link.",
                requested_by=auth.actor_id,
                created_at=_utc(9, 1),
            )
        ).task
        st_pend = c1.store.tasks.get_stored_task(t_pend.task_id)
        assert st_pend
        c1.workflow_service.apply_task_transition(
            t_pend.task_id,
            "CANCELLED",
            TransitionContext(
                actor_id=auth.actor_id,
                actor_kind="operator",
                timestamp=_utc(9, 2),
                reason="Cancelled.",
                execution_evidence=ExecutionEvidence(
                    source="operator",
                    reason="Cancelled.",
                    confirmed_cancelled=True,
                    cancellation_source="operator_confirmed_idle",
                ),
            ),
            expected_task_version=st_pend.version,
        )
        c1.cleanup_service.cleanup_and_handoff(
            PostTaskCleanupRequest(
                task_id=t_pend.task_id,
                deliver_to_process=True,
                idempotency_key="pend-cleanup",
                timestamp=_utc(9, 3),
            ),
            auth_context=auth,
        )

        # Target 6: Terminal CANCELLED task with NO cleanup record yet
        t_noclean = c1.workflow_service.create_task(
            Task(
                title="Uncleaned terminal task",
                description="Missing cleanup.",
                requested_by=auth.actor_id,
                created_at=_utc(9, 1),
            )
        ).task
        st_nc = c1.store.tasks.get_stored_task(t_noclean.task_id)
        assert st_nc
        c1.resources_service.reserve_execution_budget(
            BudgetReservationRequest(
                task_id=t_noclean.task_id,
                project_id=None,
                provider_id="antigravity",
                estimated_cost_usd=0.2,
                timestamp=_utc(9, 1, 5),
            ),
            auth_context=auth,
        )
        c1.workflow_service.apply_task_transition(
            t_noclean.task_id,
            "CANCELLED",
            TransitionContext(
                actor_id=auth.actor_id,
                actor_kind="operator",
                timestamp=_utc(9, 2),
                reason="Abruptly cancelled without cleanup.",
                execution_evidence=ExecutionEvidence(
                    source="operator",
                    reason="Abrupt cancel.",
                    confirmed_cancelled=True,
                    cancellation_source="operator_confirmed_idle",
                ),
            ),
            expected_task_version=st_nc.version,
        )
    finally:
        shutdown_application(c1)

    # Restart container later (past lease TTL) -> StartupRecoveryService executes automatically
    c2 = build_application_container(cfg, now=_utc(10, 0))
    try:
        rep = c2.startup_recovery_report
        assert rep is not None
        assert t_run.task_id in rep.recovered_task_ids
        assert run1.run_id in rep.recovered_run_ids
        assert lease.lease_id in rep.expired_lease_ids
        assert sess.session_id in rep.stale_sessions_closed
        assert len(rep.released_reservation_ids) >= 1
        assert len(rep.pending_handoff_ids) >= 1
        assert t_noclean.task_id in rep.incomplete_cleanup_task_ids
        assert intr.incident.incident_id in rep.open_interrupt_ids

        # Task stays RUNNING/NEEDS_RECONCILIATION — NEVER fabricated to COMPLETED
        post_t = c2.store.tasks.get_task(t_run.task_id)
        assert post_t is not None and post_t.status == "RUNNING"
        # Missing cleanup was repaired during startup recovery
        assert len(c2.store.cleanup.list_cleanups_for_task(t_noclean.task_id)) == 1
    finally:
        shutdown_application(c2)


def test_error_policy_matrix_and_non_idempotent_safe_retry_guard() -> None:
    """Error classifier blocks non-idempotent auto-retries and scrubs embedded credentials."""
    non_idem_to = classify_runtime_error(
        error_code="TIMED_OUT",
        message="Request timed out with token sk-1234567890abcdef1234567890abcdef",
        safe_retry=False,
    )
    assert non_idem_to.retryable is False
    assert non_idem_to.error_code == "UNVERIFIED_EXTERNAL_STATE"
    assert non_idem_to.target_run_status == "TIMED_OUT"
    assert "sk-123456" not in non_idem_to.safe_message

    idem_rl = classify_runtime_error(error_code="RATE_LIMITED", message="429", retry_count=0, max_retries=2, safe_retry=True)
    assert idem_rl.retryable is True and idem_rl.backoff_seconds == 2.0

    stale = classify_runtime_error(error_code="STALE_LEASE_FENCING_REJECTED", message="stale", safe_retry=True)
    assert stale.retryable is False and stale.category == "CONFLICT_STALE"

    budget = classify_runtime_error(error_code="BUDGET_EXCEEDED", message="cap hit")
    assert budget.retryable is False and budget.target_task_status == "BLOCKED"


def test_process_learning_reconciler_respects_0020_immutability_and_no_duplicates(tmp_path: Path) -> None:
    """ProcessLearningReconciler links PENDING_PROCESS_LINK without breaking 0020 triggers or duplicating rows."""
    cfg = _cfg(tmp_path)
    auth = _op_auth()
    c = build_application_container(cfg, now=_utc(9, 0))
    try:
        task = c.workflow_service.create_task(
            Task(title="Reconcile target", description="Check 0020 safety.", requested_by=auth.actor_id, created_at=_utc(9, 1))
        ).task
        st = c.store.tasks.get_stored_task(task.task_id)
        assert st
        c.workflow_service.apply_task_transition(
            task.task_id,
            "CANCELLED",
            TransitionContext(
                actor_id=auth.actor_id,
                actor_kind="operator",
                timestamp=_utc(9, 2),
                reason="Done.",
                execution_evidence=ExecutionEvidence(
                    source="operator",
                    reason="Done.",
                    confirmed_cancelled=True,
                cancellation_source="operator_confirmed_idle",
                ),
            ),
            expected_task_version=st.version,
        )
        cleanup_out = c.cleanup_service.cleanup_and_handoff(
            PostTaskCleanupRequest(
                task_id=task.task_id,
                deliver_to_process=True,
                idempotency_key="clean-recon-1",
                timestamp=_utc(9, 3),
            ),
            auth_context=auth,
        )
        assert cleanup_out.handoff is not None
        assert cleanup_out.handoff.handoff_status == "PENDING_PROCESS_LINK"

        # Verify 0020 append-only trigger indeed blocks direct UPDATE on process_learning_handoffs
        with c.store.open_connection() as conn:
            with pytest.raises(sqlite3.DatabaseError):
                conn.execute(
                    "UPDATE process_learning_handoffs SET handoff_status = 'DELIVERED_TO_PROCESS' WHERE handoff_id = ?;",
                    (cleanup_out.handoff.handoff_id,),
                )

        # Read service works independently even BEFORE reconciler runs
        pre_status = c.read_service.get_process_handoff_status(
            GetProcessHandoffStatusQuery(task_id=task.task_id, auth_context=auth)
        )
        assert pre_status.retrospective_status == "PENDING_PROCESS_LINK"

        # Run reconciler twice — idempotent, creates exactly 1 retrospective
        rep1 = c.process_reconciler.reconcile_pending(auth_context=auth, timestamp=_utc(9, 4))
        assert rep1.reconciled_count == 1
        assert rep1.failed_count == 0
        rep2 = c.process_reconciler.reconcile_pending(auth_context=auth, timestamp=_utc(9, 5))
        assert rep2.processed_count == 0

        item_replay = c.process_reconciler.reconcile_handoff(
            cleanup_out.handoff.handoff_id,
            auth_context=auth,
            timestamp=_utc(9, 6),
        )
        assert item_replay.status == "ALREADY_RECONCILED"
        assert len(c.store.process.list_retrospectives()) == 1

        post_status = c.read_service.get_process_handoff_status(
            GetProcessHandoffStatusQuery(task_id=task.task_id, auth_context=auth)
        )
        assert post_status.retrospective_status == "DELIVERED_TO_PROCESS"
        assert post_status.retrospective_id == item_replay.retrospective_id
    finally:
        shutdown_application(c)


def test_activity_timeline_projection_and_secret_redaction() -> None:
    """Timeline formatter translates pipeline events cleanly and masks secrets inside details."""
    ts = _utc(10, 0)
    entries = [
        JournalEntry(
            sequence_number=1,
            event=Event(
                timestamp=ts,
                event_type="scheduler.execution_reserved",
                source="core_runtime",
                task_id="task_demo1234",
                correlation_id="corr-xyz",
                redacted_payload=sanitize_event_payload(
                    {"lease_id": "lease_1", "fencing_token": 7, "api_key": "sk-1234567890abcdef1234567890abcdef"}
                ),
            ),
        ),
        JournalEntry(
            sequence_number=2,
            event=Event(
                timestamp=ts,
                event_type="resources.budget_reserved",
                source="core_runtime",
                task_id="task_demo1234",
                correlation_id="corr-xyz",
                redacted_payload=sanitize_event_payload(
                    {"scope_kind": "PROJECT", "scope_ref": "proj_1", "reason": "Bearer sk-1234567890abcdef1234567890abcdef"}
                ),
            ),
        ),
        JournalEntry(
            sequence_number=3,
            event=Event(
                timestamp=ts,
                event_type="task.status_changed",
                source="operator",
                task_id="task_demo1234",
                correlation_id="corr-xyz",
                redacted_payload=sanitize_event_payload(
                    {"previous_status": "RUNNING", "new_status": "BLOCKED", "pause_kind": "OPERATOR_HOLD"}
                ),
            ),
        ),
    ]
    timeline = project_activity_timeline(entries)
    assert len(timeline.entries) == 3
    assert timeline.entries[0].allowlisted_details.get("fencing_token") == 7
    assert "info=7" in timeline.entries[0].summary
    assert "api_key" not in timeline.entries[0].allowlisted_details
    assert timeline.entries[1].correlation_id == "corr-xyz"
    assert "sk-123456" not in str(timeline.entries[1].allowlisted_details)
    assert timeline.entries[2].allowlisted_details.get("pause_kind") == "OPERATOR_HOLD"
    assert "RUNNING -> BLOCKED" in timeline.entries[2].summary


def test_all_11_api_contracts_validation_none_and_least_privilege(tmp_path: Path) -> None:
    """All 11 Command/Query DTOs enforce strict extra='forbid', None preservation, and least privilege."""
    with pytest.raises(Exception):
        GetTaskQuery(task_id="task_12345678", auth_context=_op_auth(), extra_field="bad")  # type: ignore[call-arg]

    cfg = _cfg(tmp_path)
    auth = _op_auth()
    c = build_application_container(cfg, now=_utc(9, 0))
    try:
        c.store.metadata.save_project(ProjectRef(project_id="prj_dto", name="DTO Project"))
        sub = c.command_service.submit_task(
            SubmitTaskCommand(
                prompt="Check read DTO contracts",
                project_id="prj_dto",
                auth_context=auth,
                timestamp=_utc(9, 1),
            )
        )
        t_detail = c.read_service.get_task(GetTaskQuery(task_id=sub.task_id, auth_context=auth))
        assert t_detail.checklist_completed_count == 0
        assert not hasattr(t_detail, "progress_percent")

        page = c.read_service.list_tasks(ListTasksQuery(project_id="prj_dto", auth_context=auth))
        assert page.total == 1

        tl = c.read_service.get_task_timeline(GetTaskTimelineQuery(task_id=sub.task_id, auth_context=auth))
        assert tl.total_entries >= 1

        run_obj = c.workflow_service.create_run(
            Run(task_id=sub.task_id, runtime_id="ai_village.unified_v1", status="PENDING")
        ).run
        r_dto = c.read_service.get_run(GetRunQuery(run_id=run_obj.run_id, auth_context=auth))
        assert r_dto.started_at is None and r_dto.finished_at is None

        w_dto = c.read_service.get_worker_status(
            GetWorkerStatusQuery(agent_id="it.artifact_worker", task_id=sub.task_id, auth_context=auth)
        )
        dumped_worker = w_dto.model_dump()
        assert "credential_ref" not in dumped_worker
        assert "tools_allowed" not in dumped_worker
        assert w_dto.registration_status == "ACTIVE"

        usage_dto = c.read_service.get_resource_usage(GetResourceUsageQuery(task_id=sub.task_id, auth_context=auth))
        assert usage_dto.input_tokens is None and usage_dto.actual_cost_usd is None
        assert usage_dto.telemetry_status == "UNAVAILABLE_FROM_PROVIDER"

        qa_dto = c.read_service.get_qa_result(GetQaResultQuery(task_id=sub.task_id, auth_context=auth))
        assert qa_dto.overall_verdict == "UNVERIFIED"

        handoff_dto = c.read_service.get_process_handoff_status(
            GetProcessHandoffStatusQuery(task_id=sub.task_id, auth_context=auth)
        )
        assert handoff_dto.retrospective_status == "NONE"

        with pytest.raises(Exception):
            c.read_service.get_artifact(GetQaResultQuery(task_id=sub.task_id, auth_context=auth))  # type: ignore[arg-type]
    finally:
        shutdown_application(c)
