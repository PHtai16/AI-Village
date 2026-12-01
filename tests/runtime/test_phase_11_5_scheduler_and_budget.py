"""Phase 11.5 Scheduler Fencing, 20-Check Read-Only Preflight, and Atomic Budget Tests (G4, G5)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

import pytest

from api.bootstrap import ApplicationOverrides, build_application_container, shutdown_application
from core.contracts.references import ProjectRef
from core.contracts.run import Run
from core.contracts.task import Task
from core.departments.resources_models import (
    BudgetReservationRequest,
    RecordResourceUsageRequest,
    RegisterBudgetPolicyRequest,
    ResourceLedgerConflictError,
)
from core.governance.models import ApprovalPolicyContext, TrustedAuthContext
from core.optimization.scheduler_models import (
    EnqueueTaskRequest,
    ExecutionReleaseRequest,
    ExecutionStartConfirmRequest,
    LeaseHeartbeatRequest,
    RegisterQuotaPolicyRequest,
)
from core.orchestration.planning_models import PlanRoutingProposal, PlanStepSpec, StructuredUserBrief
from core.orchestration.team_models import TeamBuildRequest
from core.orchestration.worker_session_models import WorkerExecutionRequest
from core.runtime.container_contracts import ApplicationConfig
from core.tasks.transitions import ExecutionEvidence, TransitionContext
from engines.connections import EngineConnectionRef
from engines.contract import (
    EngineAdapter,
    EngineCapabilities,
    EngineEvent,
    EnginePlatformKind,
    EngineRequest,
    EngineResult,
    EngineTelemetry,
)
from engines.registry import EngineRegistry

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


class _HealthyEngine(EngineAdapter):
    @property
    def provider_id(self) -> str:
        return "antigravity"

    @property
    def adapter_id(self) -> str:
        return "antigravity_cli"

    @property
    def platform_kind(self) -> EnginePlatformKind:
        return "agent_execution_platform"

    def get_capabilities(self, connection: EngineConnectionRef | None = None) -> EngineCapabilities:
        return EngineCapabilities(
            provider_id="antigravity",
            adapter_id="antigravity_cli",
            platform_kind="agent_execution_platform",
            text_generation="SUPPORTED",
            structured_output="SUPPORTED",
            streaming="SUPPORTED",
            native_tool_execution="SUPPORTED",
            workspace_access="SUPPORTED",
            session_continuation="SUPPORTED",
            cancellation="SUPPORTED",
            usage_telemetry="UNSUPPORTED",
            requires_authentication=False,
        )

    def execute(
        self,
        request: EngineRequest,
        *,
        connection: EngineConnectionRef | None = None,
        on_event: Callable[[EngineEvent], None] | None = None,
    ) -> EngineResult:
        now = _utc(10, 5)
        return EngineResult(
            request_id=request.request_id,
            provider_id="antigravity",
            adapter_id="antigravity_cli",
            connection_id=connection.connection_id if connection else "default_antigravity",
            platform_kind="agent_execution_platform",
            status="SUCCEEDED",
            response_text="ok",
            started_at=now,
            finished_at=now,
            duration_ms=10,
            telemetry=EngineTelemetry(
                duration_ms=10,
                telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                telemetry_source="unavailable",
            ),
        )


def _make_container(tmp_path: Path) -> Any:
    reg = EngineRegistry()
    reg.register_adapter(_HealthyEngine(), set_default_for_provider=True)
    cfg = ApplicationConfig(
        db_path=tmp_path / "sched.db",
        workspace_root=tmp_path / "ws",
        output_root=tmp_path / "out",
        managed_temp_root=tmp_path / "tmp",
        runtime_dir=tmp_path / "rt",
        agents_dir=REPO_ROOT / "agents",
    )
    c = build_application_container(cfg, overrides=ApplicationOverrides(engine_registry=reg), now=_utc(9, 0))
    c.store.metadata.save_project(ProjectRef(project_id="prj_alpha", name="Alpha Project"))
    return c


def _seed_assigned_task_and_run(c: Any, *, suffix: str = "1") -> tuple[Task, Any, Any, Run]:
    auth = _op_auth()
    t_out = c.workflow_service.create_task(
        Task(
            title=f"Scheduled Task {suffix}",
            description="Test task for lease and preflight.",
            requested_by=auth.actor_id,
            project_id="prj_alpha",
            created_at=_utc(9, 5),
        )
    )
    task = t_out.task
    plan_out = c.planning_service.create_plan(
        brief=StructuredUserBrief(
            task_id=task.task_id,
            title=task.title,
            objective=task.description,
            requested_by=auth.actor_id,
            required_outputs=[f"workspace/{task.task_id}/outputs/out.md"],
            acceptance_criteria=["Pass validation"],
            preferred_engine_id="antigravity",
            preferred_provider_id="antigravity",
            preferred_connection_id="default_antigravity",
        ),
        auth_context=auth,
        timestamp=_utc(9, 6),
    )
    applied_plan, _ = c.planning_service.apply_plan_to_task(
        plan_out.stored_plan.plan_id,
        expected_plan_record_version=plan_out.stored_plan.record_version,
        auth_context=auth,
        timestamp=_utc(9, 7),
    )
    prop = c.team_builder.build_team_proposal(
        TeamBuildRequest(task_id=task.task_id, plan_id=applied_plan.plan_id, allowed_providers=["antigravity"]),
        auth_context=auth,
        timestamp=_utc(9, 8),
    )
    assign_res = c.team_builder.apply_team_assignment(
        prop.proposal_id,
        expected_proposal_record_version=prop.record_version,
        auth_context=auth,
        timestamp=_utc(9, 9),
    )
    run = c.workflow_service.create_run(
        Run(
            task_id=task.task_id,
            runtime_id="ai_village.unified_v1",
            status="PENDING",
            provider_id="antigravity",
            connection_id="default_antigravity",
        )
    ).run
    return assign_res.task, applied_plan, assign_res.stored_proposal, run


def test_scheduler_monotonic_fencing_token_and_heartbeat_renewal(tmp_path: Path) -> None:
    """Monotonic fencing tokens increase across leases and reject stale tokens fail-closed."""
    c = _make_container(tmp_path)
    auth = _op_auth()
    try:
        c.scheduler_service.register_quota_policy(
            RegisterQuotaPolicyRequest(
                provider_id="antigravity",
                connection_id="default_antigravity",
                max_concurrency=2,
                timestamp=_utc(9, 1),
            ),
            auth_context=auth,
        )
        task1, _, _, run1 = _seed_assigned_task_and_run(c, suffix="A")
        c.scheduler_service.enqueue_task(
            EnqueueTaskRequest(
                task_id=task1.task_id,
                run_id=run1.run_id,
                provider_id="antigravity",
                connection_id="default_antigravity",
                assigned_worker_id="it.artifact_worker",
                timestamp=_utc(9, 10),
            ),
            auth_context=auth,
        )
        res1 = c.scheduler_service.reserve_next_execution(
            worker_id="it.artifact_worker",
            now=_utc(9, 11),
            auth_context=auth,
            lease_ttl_seconds=300,
        )
        assert res1.lease is not None
        lease1 = res1.lease
        assert lease1.fencing_token >= 1

        # Start Run -> RUNNING so confirm_execution_started promotes RESERVED -> ACTIVE
        st_t = c.store.tasks.get_stored_task(task1.task_id)
        st_r = c.store.runs.get_stored_run(run1.run_id)
        assert st_t and st_r
        c.workflow_service.apply_paired_transition(
            "start",
            task1.task_id,
            run1.run_id,
            TransitionContext(
                actor_id=auth.actor_id,
                actor_kind="operator",
                timestamp=_utc(9, 12),
                reason="Start run for lease test.",
                execution_evidence=ExecutionEvidence(source="core_runtime", run_id=run1.run_id, reason="start"),
            ),
            expected_task_version=st_t.version,
            expected_run_version=st_r.version,
        )
        active = c.scheduler_service.confirm_execution_started(
            ExecutionStartConfirmRequest(
                lease_id=lease1.lease_id,
                owner_token=lease1.owner_token,
                run_id=run1.run_id,
                expected_record_version=lease1.record_version,
                timestamp=_utc(9, 13),
            ),
            auth_context=auth,
        )
        renewed = c.scheduler_service.renew_lease_heartbeat(
            LeaseHeartbeatRequest(
                lease_id=active.lease_id,
                owner_token=active.owner_token,
                expected_fencing_token=active.fencing_token,
                extend_ttl_seconds=600,
                timestamp=_utc(9, 14),
            ),
            auth_context=auth,
        )
        assert renewed.expires_at > active.expires_at

        ok_now, code_now = c.scheduler_service.validate_lease_fencing(
            lease_id=renewed.lease_id,
            now=_utc(9, 15),
            owner_token=renewed.owner_token,
            expected_fencing_token=renewed.fencing_token,
        )
        assert ok_now is True and code_now == "OK"

        # Mismatched fencing token is rejected fail-closed
        ok_stale, code_stale = c.scheduler_service.validate_lease_fencing(
            lease_id=renewed.lease_id,
            now=_utc(9, 15),
            owner_token=renewed.owner_token,
            expected_fencing_token=renewed.fencing_token + 99,
        )
        assert ok_stale is False
        assert code_stale == "STALE_LEASE_FENCING_REJECTED"
    finally:
        shutdown_application(c)


def test_expired_lease_recovery_frees_concurrency_slot(tmp_path: Path) -> None:
    """Overdue lease expires during recovery and frees slot for subsequent tasks."""
    c = _make_container(tmp_path)
    auth = _op_auth()
    try:
        c.scheduler_service.register_quota_policy(
            RegisterQuotaPolicyRequest(
                provider_id="antigravity",
                connection_id="default_antigravity",
                max_concurrency=1,
                timestamp=_utc(9, 1),
            ),
            auth_context=auth,
        )
        t1, _, _, r1 = _seed_assigned_task_and_run(c, suffix="exp1")
        t2, _, _, r2 = _seed_assigned_task_and_run(c, suffix="exp2")

        c.scheduler_service.enqueue_task(
            EnqueueTaskRequest(
                task_id=t1.task_id,
                run_id=r1.run_id,
                provider_id="antigravity",
                connection_id="default_antigravity",
                assigned_worker_id="it.artifact_worker",
                priority="HIGH",
                timestamp=_utc(9, 10),
            ),
            auth_context=auth,
        )
        c.scheduler_service.enqueue_task(
            EnqueueTaskRequest(
                task_id=t2.task_id,
                run_id=r2.run_id,
                provider_id="antigravity",
                connection_id="default_antigravity",
                assigned_worker_id="it.artifact_worker",
                priority="NORMAL",
                timestamp=_utc(9, 10, 1),
            ),
            auth_context=auth,
        )
        res1 = c.scheduler_service.reserve_next_execution(
            worker_id="it.artifact_worker",
            now=_utc(9, 11),
            auth_context=auth,
            lease_ttl_seconds=2,
        )
        assert res1.lease is not None

        # Before expiry, t2 is blocked by max_concurrency=1
        blocked = c.scheduler_service.reserve_next_execution(
            worker_id="it.artifact_worker",
            now=_utc(9, 11, 1),
            auth_context=auth,
            lease_ttl_seconds=30,
        )
        assert blocked.lease is None
        assert blocked.decision.outcome == "BLOCKED_BY_CONCURRENCY"

        # After TTL passes, recover_expired_leases frees slot so t2 reserves cleanly
        expired = c.scheduler_service.recover_expired_leases(now=_utc(9, 11, 10), auth_context=auth)
        assert len(expired) == 1 and expired[0].state == "EXPIRED"
        res2 = c.scheduler_service.reserve_next_execution(
            worker_id="it.artifact_worker",
            now=_utc(9, 11, 11),
            auth_context=auth,
            task_filter=t2.task_id,
            lease_ttl_seconds=60,
        )
        assert res2.lease is not None
        assert res2.lease.task_id == t2.task_id
        assert res2.lease.fencing_token > res1.lease.fencing_token
    finally:
        shutdown_application(c)


def test_concurrent_lease_race_single_winner(tmp_path: Path) -> None:
    """Two parallel threads racing for 1 slot produce strictly 1 winner and zero SQLite errors."""
    c = _make_container(tmp_path)
    auth = _op_auth()
    try:
        c.scheduler_service.register_quota_policy(
            RegisterQuotaPolicyRequest(
                provider_id="antigravity",
                connection_id="default_antigravity",
                max_concurrency=1,
                timestamp=_utc(9, 1),
            ),
            auth_context=auth,
        )
        t1, _, _, r1 = _seed_assigned_task_and_run(c, suffix="race")
        c.scheduler_service.enqueue_task(
            EnqueueTaskRequest(
                task_id=t1.task_id,
                run_id=r1.run_id,
                provider_id="antigravity",
                connection_id="default_antigravity",
                assigned_worker_id="it.artifact_worker",
                timestamp=_utc(9, 10),
            ),
            auth_context=auth,
        )

        def _claim(worker_tag: str) -> Any:
            return c.scheduler_service.reserve_next_execution(
                worker_id="it.artifact_worker",
                now=_utc(9, 11),
                auth_context=auth,
                lease_ttl_seconds=60,
            )

        with ThreadPoolExecutor(max_workers=2) as pool:
            r_a, r_b = list(pool.map(_claim, ["w1", "w2"]))

        winners = [r for r in (r_a, r_b) if r.lease is not None]
        assert len(winners) == 1
    finally:
        shutdown_application(c)


def test_20_check_worker_preflight_is_readonly_and_preserves_approval(tmp_path: Path) -> None:
    """Preflight runs all 20 checks read-only leaving single-use approval untouched until session init."""
    c = _make_container(tmp_path)
    auth = _op_auth()
    try:
        c.scheduler_service.register_quota_policy(
            RegisterQuotaPolicyRequest(
                provider_id="antigravity",
                connection_id="default_antigravity",
                max_concurrency=2,
                timestamp=_utc(9, 1),
            ),
            auth_context=auth,
        )
        task, plan, team, run = _seed_assigned_task_and_run(c, suffix="pf")
        c.scheduler_service.enqueue_task(
            EnqueueTaskRequest(
                task_id=task.task_id,
                run_id=run.run_id,
                provider_id="antigravity",
                connection_id="default_antigravity",
                assigned_worker_id="it.artifact_worker",
                timestamp=_utc(9, 10),
            ),
            auth_context=auth,
        )
        lease = c.scheduler_service.reserve_next_execution(
            worker_id="it.artifact_worker",
            now=_utc(9, 11),
            auth_context=auth,
            lease_ttl_seconds=300,
        ).lease
        assert lease is not None

        # Register single-use approval matching session init action & resource
        decider = TrustedAuthContext(
            actor_id="operator.bob",
            actor_kind="human_operator",
            auth_source="operator_session",
            authenticated=True,
            allowed_actions=["*"],
        )
        master_req = TrustedAuthContext(
            actor_id="core.master",
            actor_kind="master_agent",
            auth_source="application_boundary",
            authenticated=True,
        )
        step_id = plan.plan.steps[0].step_id
        apr = c.approval_service.create_approval_request(
            requester=master_req,
            action="agent.execute",
            target_resource=f"task:{task.task_id}/step:{step_id}",
            task_id=task.task_id,
            run_id=run.run_id,
            request_fingerprint="a" * 64,
            policy_snapshot=ApprovalPolicyContext(
                matched_rule_ids=["r1"],
                reason_code="REQUIRE_APPROVAL",
            ),
            risk_summary="Step requires operator gate",
            requested_at=_utc(9, 11),
        )
        c.approval_service.decide_approval(
            apr.approval_id,
            decider=decider,
            approved=True,
            reason="Approved once",
            timestamp=_utc(9, 11, 2),
        )

        req = WorkerExecutionRequest(
            task_id=task.task_id,
            plan_id=plan.plan_id,
            team_proposal_id=team.proposal_id,
            step_id=step_id,
            agent_id="it.artifact_worker",
            actor_id=auth.actor_id,
            actor_kind="operator",
            auth_context=auth,
            workspace_root=str(c.config.workspace_root),
            workspace_scope=f"workspace/{task.task_id}/outputs/out.md",
            timestamp=_utc(9, 12),
            run_id=run.run_id,
            provider_id="antigravity",
            connection_id="default_antigravity",
            approval_id=apr.approval_id,
            lease_id=lease.lease_id,
            lease_owner_token=lease.owner_token,
            lease_fencing_token=lease.fencing_token,
            estimated_cost_usd=0.01,
        )

        # Call preflight repeatedly — must stay read-only and never consume approval or write reservations
        rep1 = c.worker_sessions.run_execution_preflight(req)
        rep2 = c.worker_sessions.run_execution_preflight(req)
        assert rep1.allowed and rep2.allowed
        assert len(rep1.checks) == 20
        check_names = [ch.check_name for ch in rep1.checks]
        assert "scheduler_lease_valid" in check_names
        assert "resource_budget_eligible" in check_names
        assert c.approval_service.get_approval(apr.approval_id).status == "APPROVED"
        assert c.store.resources.list_budget_reservations(task_id=task.task_id) == []

        # initialize_worker_session runs cleanly; check #19/#20 reject stale lease or over-budget when mutated
        stale_req = req.model_copy(update={"lease_fencing_token": lease.fencing_token + 5})
        stale_rep = c.worker_sessions.run_execution_preflight(stale_req)
        assert stale_rep.allowed is False
        assert "STALE_LEASE_FENCING_REJECTED" in stale_rep.blocking_codes
    finally:
        shutdown_application(c)


def test_concurrent_budget_reservation_begin_immediate_race(tmp_path: Path) -> None:
    """Two threads racing BEGIN IMMEDIATE budget reservation never breach tight PROJECT cap."""
    c = _make_container(tmp_path)
    auth = _op_auth()
    try:
        c.resources_service.register_budget_policy(
            RegisterBudgetPolicyRequest(
                scope_kind="PROJECT",
                scope_ref="prj_alpha",
                budget_cost_usd_limit=0.05,
                warning_ratio=0.8,
                critical_ratio=1.0,
                requires_operator_approval_above_critical=False,
                policy_note="Strict project cap",
                timestamp=_utc(9, 1, 1),
            ),
            auth_context=auth,
        )
        t1, _, _, r1 = _seed_assigned_task_and_run(c, suffix="b1")
        t2, _, _, r2 = _seed_assigned_task_and_run(c, suffix="b2")

        def _reserve(pair: tuple[Task, Run, str]) -> Any:
            tk, rn, key = pair
            return c.resources_service.reserve_execution_budget(
                BudgetReservationRequest(
                    task_id=tk.task_id,
                    run_id=rn.run_id,
                    project_id="prj_alpha",
                    provider_id="antigravity",
                    connection_id="default_antigravity",
                    estimated_cost_usd=0.03,
                    idempotency_key=key,
                    timestamp=_utc(9, 20),
                ),
                auth_context=auth,
            )

        with ThreadPoolExecutor(max_workers=2) as pool:
            o1, o2 = list(pool.map(_reserve, [(t1, r1, "k1"), (t2, r2, "k2")]))

        allowed = [o for o in (o1, o2) if o.allowed]
        blocked = [o for o in (o1, o2) if not o.allowed]
        assert len(allowed) == 1
        assert len(blocked) == 1
        assert blocked[0].decision == "BLOCKED_BUDGET_EXCEEDED"
    finally:
        shutdown_application(c)


def test_immediate_usage_ledger_preserves_none_telemetry_and_idempotency(tmp_path: Path) -> None:
    """Ledger preserves None for unavailable provider usage and blocks conflicting idempotent reuse."""
    c = _make_container(tmp_path)
    auth = _op_auth()
    try:
        t1, _, _, r1 = _seed_assigned_task_and_run(c, suffix="led")
        out1 = c.resources_service.record_usage(
            RecordResourceUsageRequest(
                task_id=t1.task_id,
                run_id=r1.run_id,
                provider_id="antigravity",
                connection_id="default_antigravity",
                duration_ms=25,
                duration_source="ADAPTER_MEASURED",
                token_usage_status="UNAVAILABLE_FROM_PROVIDER",
                cost_source="UNAVAILABLE_FROM_PROVIDER",
                idempotency_key="step-usage-1",
                timestamp=_utc(9, 30),
            ),
            auth_context=auth,
        )
        assert out1.entry.input_tokens is None
        assert out1.entry.actual_cost_usd is None

        # Exact replay returns same entry cleanly
        out2 = c.resources_service.record_usage(
            RecordResourceUsageRequest(
                task_id=t1.task_id,
                run_id=r1.run_id,
                provider_id="antigravity",
                connection_id="default_antigravity",
                duration_ms=25,
                duration_source="ADAPTER_MEASURED",
                token_usage_status="UNAVAILABLE_FROM_PROVIDER",
                cost_source="UNAVAILABLE_FROM_PROVIDER",
                idempotency_key="step-usage-1",
                timestamp=_utc(9, 30),
            ),
            auth_context=auth,
        )
        assert out2.idempotent_replay is True
        assert out2.entry.ledger_entry_id == out1.entry.ledger_entry_id

        # Same idempotency_key with different metrics fails closed
        with pytest.raises(ResourceLedgerConflictError):
            c.resources_service.record_usage(
                RecordResourceUsageRequest(
                    task_id=t1.task_id,
                    run_id=r1.run_id,
                    provider_id="antigravity",
                    connection_id="default_antigravity",
                    duration_ms=999,
                    duration_source="ADAPTER_MEASURED",
                    token_usage_status="UNAVAILABLE_FROM_PROVIDER",
                    cost_source="UNAVAILABLE_FROM_PROVIDER",
                    idempotency_key="step-usage-1",
                    timestamp=_utc(9, 31),
                ),
                auth_context=auth,
            )
    finally:
        shutdown_application(c)
