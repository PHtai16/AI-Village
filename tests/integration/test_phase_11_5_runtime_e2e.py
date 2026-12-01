"""Phase 11.5 End-to-End Runtime Integration Suite (14 Mandatory P0 Scenarios + P1 Scenario #11).

NOTE: All scenarios in this module run via Composition Root + UnifiedAgentRuntime / Coordinator +
real SQLite over ``tmp_path`` using ``FakeEngineAdapter`` (``OFFLINE_E2E_VERIFIED`` scope only;
never claimed as live external provider CLI/HTTP verification).
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import threading
from typing import Any, Callable

import pytest

from api.bootstrap import ApplicationOverrides, build_application_container, shutdown_application
from core.agents.manifest import AgentManifest
from core.contracts.references import ProjectRef
from core.contracts.run import Run
from core.contracts.task import Task
from core.departments.interrupt_models import InterruptSubmitRequest
from core.departments.reception_models import IntakeIdempotencyConflictError
from core.departments.resources_models import (
    BudgetReservationRequest,
    RecordResourceUsageRequest,
    RegisterBudgetPolicyRequest,
)
from core.governance.manager import PermissionDeniedError
from core.governance.models import TrustedAuthContext
from core.optimization.scheduler_models import (
    EnqueueTaskRequest,
    RegisterQuotaPolicyRequest,
)
from core.orchestration.planning_models import StructuredUserBrief
from core.orchestration.team_models import TeamBuildRequest
from core.orchestration.worker_session_models import WorkerExecutionRequest
from core.tasks import ExecutionEvidence, TransitionContext
from core.runtime import (
    ApplicationConfig,
    CustomAgentRuntime,
    GetArtifactQuery,
    GetProcessHandoffStatusQuery,
    GetQaResultQuery,
    GetResourceUsageQuery,
    GetRunQuery,
    GetTaskQuery,
    GetTaskTimelineQuery,
    PipelineExecutionRequest,
    PipelineStepInput,
    RequestInterruptCommand,
    SubmitTaskCommand,
    execute_agent_workflow,
)
from core.runtime.contract import (
    AgentRuntimeRequest,
    ArtifactAcceptanceSpec,
    ExecutionRouting,
    WorkspaceScope,
)
from engines.connections import EngineConnectionRef
from engines.contract import (
    EngineAdapter,
    EngineCapabilities,
    EngineError,
    EngineEvent,
    EnginePlatformKind,
    EngineRequest,
    EngineResult,
    EngineTelemetry,
)
from engines.registry import EngineRegistry
from storage.repositories.recovery import recover_task

REPO_ROOT = Path(__file__).resolve().parents[2]


def _utc(hour: int = 10, minute: int = 0, second: int = 0) -> datetime:
    return datetime(2026, 12, 1, hour, minute, second, tzinfo=timezone.utc)


def _op_auth(actor_id: str = "operator.alice") -> TrustedAuthContext:
    return TrustedAuthContext(
        actor_id=actor_id,
        actor_kind="human_operator",
        auth_source="operator_session",
        authenticated=True,
        allowed_actions=["*"],
        allowed_tools=["*"],
    )


class _ScriptedFakeAdapter(EngineAdapter):
    """Configurable EngineAdapter double for OFFLINE_E2E_VERIFIED tests."""

    def __init__(self, handler: Callable[[EngineRequest], EngineResult] | None = None) -> None:
        self._handler = handler
        self.calls: list[EngineRequest] = []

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
            usage_telemetry="SUPPORTED",
            requires_authentication=False,
        )

    def execute(
        self,
        request: EngineRequest,
        *,
        connection: EngineConnectionRef | None = None,
        on_event: Callable[[EngineEvent], None] | None = None,
    ) -> EngineResult:
        self.calls.append(request)
        if self._handler is not None:
            return self._handler(request)
        now = datetime.now(timezone.utc)
        if on_event is not None:
            on_event(
                EngineEvent(
                    event_id=f"eng-ev-{len(self.calls)}",
                    sequence_number=1,
                    timestamp=now,
                    event_type="execution_completed",
                    source="adapter",
                    provider_id="antigravity",
                    connection_id=connection.connection_id if connection else "default_antigravity",
                    status="COMPLETED",
                )
            )
        return EngineResult(
            request_id=request.request_id,
            provider_id="antigravity",
            adapter_id="antigravity_cli",
            connection_id=connection.connection_id if connection else "default_antigravity",
            platform_kind="agent_execution_platform",
            status="SUCCEEDED",
            response_text=f"Deliverable content for request {request.request_id}.",
            started_at=now,
            finished_at=now,
            duration_ms=15,
            telemetry=EngineTelemetry(
                duration_ms=15,
                telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                telemetry_source="unavailable",
            ),
        )


def _build_e2e_container(
    tmp_path: Path,
    *,
    name: str = "e2e",
    adapter: _ScriptedFakeAdapter | None = None,
    cfg_overrides: dict[str, Any] | None = None,
    now: datetime | None = None,
) -> tuple[Any, _ScriptedFakeAdapter]:
    fake = adapter or _ScriptedFakeAdapter()
    reg = EngineRegistry()
    reg.register_adapter(fake, set_default_for_provider=True)
    root = tmp_path / name
    cfg_kwargs: dict[str, Any] = {
        "db_path": root / "village.db",
        "workspace_root": root / "workspace",
        "output_root": root / "outputs",
        "managed_temp_root": root / "managed_temp",
        "runtime_dir": root / "runtime",
        "agents_dir": REPO_ROOT / "agents",
    }
    if cfg_overrides:
        cfg_kwargs.update(cfg_overrides)
    c = build_application_container(
        ApplicationConfig(**cfg_kwargs),
        overrides=ApplicationOverrides(engine_registry=reg),
        now=now or _utc(9, 0),
    )
    return c, fake


def _register_second_worker(c: Any, auth: TrustedAuthContext) -> None:
    manifest = AgentManifest.model_validate(
        {
            "spec_version": "1.0.0",
            "id": "it.review_worker",
            "name": "IT Review Worker",
            "role": "Isolated Deliverable Reviewer",
            "system_role": "worker",
            "department": "it",
            "description": "Performs step 2 downstream review inside isolated task workspace.",
            "mission": {
                "purpose": "Review and finalize upstream artifacts.",
                "responsibilities": ["Inspect prior step handoffs and synthesize review output."],
                "non_goals": ["Never bypass QA verification or write outside workspace."],
            },
            "capabilities": {
                "skills": ["code_review_summary"],
                "inputs": ["text", "workspace_file_artifact"],
                "outputs": ["workspace_file_artifact"],
            },
            "engine": {
                "default_type": "antigravity",
                "provider_id": "antigravity",
                "adapter_id": "antigravity_cli",
                "connection_id": "default_antigravity",
                "model_tier": "code",
                "model_id": None,
                "routing_profile": "workspace_sandboxed",
                "fallback_policy": "operator_approved_only",
                "parameters": {},
            },
            "memory": {"scopes": ["private"]},
            "skills": {"allowed": []},
            "tools": {"allowed": []},
            "permissions": {
                "fs_read": ["workspace/{task_id}/inputs/*", "workspace/{task_id}/outputs/*"],
                "fs_write": ["workspace/{task_id}/outputs/*"],
                "network": "none",
                "requires_approval": [],
            },
            "limits": {"timeout_seconds": 60, "max_retries": 1},
        }
    )
    c.agent_registry.register_agent(manifest, auth_context=auth, timestamp=_utc(9, 5), initial_status="ACTIVE")


# ==============================================================================
# MANDATORY P0 E2E SCENARIOS (#1-#10, #12-#15)
# ==============================================================================


def test_e2e_scenario_01_simple_task_submission_unified_and_custom_runtime(tmp_path: Path) -> None:
    """Scenario #1 (P0): Simple task submission runs 20 steps to COMPLETED, QA, Vault, and Cleanup."""
    c, fake = _build_e2e_container(tmp_path, name="sc01")
    try:
        ws_scope = WorkspaceScope(
            allowed_root_path=str(c.config.workspace_root),
            orchestrator_workspace_path=str(c.config.workspace_root),
            worker_workspace_path=str(c.config.workspace_root),
            permitted_read_paths=["workspace/**"],
            permitted_write_paths=["workspace/**"],
        )
        # 1A: Via UnifiedAgentRuntime + execute_agent_workflow
        req = AgentRuntimeRequest(
            user_objective="Create initial project release note inside isolated workspace",
            workspace_scope=ws_scope,
            routing=ExecutionRouting(provider_id="antigravity", connection_id="default_antigravity"),
            acceptance=ArtifactAcceptanceSpec(artifact_relpath="workspace/release_note.md"),
        )
        res = execute_agent_workflow(c.unified_runtime, req)
        assert res.status == "DELIVERED"
        assert res.business_verified is True
        assert res.qa_verification is not None and res.qa_verification.status == "VERIFIED_PASS"
        assert res.artifact is not None and res.artifact.exists_on_disk is True
        assert res.telemetry.telemetry_status == "UNAVAILABLE_FROM_PROVIDER"
        assert res.telemetry.actual_cost_usd is None
        assert len(fake.calls) == 1

        tasks = c.store.tasks.list_tasks()
        assert len(tasks) == 1
        t = tasks[0]
        assert t.status == "COMPLETED"
        replayed = recover_task(c.store, t.task_id)
        assert replayed.snapshot_task is not None and replayed.snapshot_task.status == "COMPLETED"
        assert replayed.recovery_status == "VERIFIED_CLEAN"
        assert len(c.store.cleanup.list_cleanups_for_task(t.task_id)) == 1
        assert c.store.cleanup.list_cleanups_for_task(t.task_id)[0].cleanup_status == "COMPLETED"

        # 1B: CustomAgentRuntime with injected coordinator declares supports_workflow_cancellation=True
        legacy_with_coord = CustomAgentRuntime(registry=c.engine_registry, coordinator=c.coordinator)
        assert legacy_with_coord.get_runtime_info().supports_workflow_cancellation is True
        req2 = AgentRuntimeRequest(
            user_objective="Second task via CustomAgentRuntime coordinator bridge",
            workspace_scope=ws_scope,
            routing=ExecutionRouting(provider_id="antigravity", connection_id="default_antigravity"),
            acceptance=ArtifactAcceptanceSpec(artifact_relpath="workspace/second.md"),
        )
        res2 = execute_agent_workflow(legacy_with_coord, req2)
        assert res2.status == "DELIVERED"
        assert len(fake.calls) == 2
    finally:
        shutdown_application(c)


def test_e2e_scenario_02_multi_worker_task_handoff(tmp_path: Path) -> None:
    """Scenario #2 (P0): Two distinct workers execute dependent steps linked by ACKNOWLEDGED handoff."""
    c, _ = _build_e2e_container(tmp_path, name="sc02")
    auth = _op_auth()
    try:
        _register_second_worker(c, auth)
        sub = c.command_service.submit_task(
            SubmitTaskCommand(prompt="Build draft then review", auth_context=auth, timestamp=_utc(9, 10))
        )
        tid = sub.task_id
        pipe_res = c.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                task_id=tid,
                prompt="Two step workflow with handoff",
                auth_context=auth,
                steps=[
                    PipelineStepInput(
                        step_id="step_01_draft",
                        title="Produce draft",
                        description="Author initial draft output",
                        required_capabilities=["workspace_artifact_authoring"],
                        expected_outputs=[f"workspace/{tid}/outputs/draft.md"],
                        allowed_write_paths=[f"workspace/{tid}/outputs/draft.md"],
                        acceptance_criteria=["Draft saved cleanly"],
                    ),
                    PipelineStepInput(
                        step_id="step_02_review",
                        title="Review draft",
                        description="Produce final reviewed deliverable from draft",
                        depends_on=["step_01_draft"],
                        required_capabilities=["code_review_summary"],
                        expected_outputs=[f"workspace/{tid}/outputs/review.md"],
                        allowed_write_paths=[f"workspace/{tid}/outputs/review.md"],
                        acceptance_criteria=["Review incorporates upstream draft"],
                    ),
                ],
                timestamp=_utc(9, 11),
            )
        )
        assert pipe_res.task_status == "COMPLETED"
        assert pipe_res.qa_status == "VERIFIED_PASS"
        assert pipe_res.delivery_id is not None
        assert len(pipe_res.step_results) == 2
        assert pipe_res.step_results[0].agent_id == "it.artifact_worker"
        assert pipe_res.step_results[1].agent_id == "it.review_worker"

        sessions = c.store.worker_sessions.list_stored_sessions(task_id=tid)
        assert len(sessions) == 2
        assert {s.binding.agent_id for s in sessions} == {"it.artifact_worker", "it.review_worker"}

        handoffs = c.store.handoffs.list_handoffs(task_id=tid, run_id=pipe_res.run_id)
        assert len(handoffs) == 1
        assert handoffs[0].handoff.status == "ACKNOWLEDGED"

        delivery = c.store.collaboration.get_delivery(pipe_res.delivery_id)
        assert delivery is not None and delivery.qa_verified is True
        assert len(delivery.artifacts) == 2
    finally:
        shutdown_application(c)


def test_e2e_scenario_03_lease_expiration_releases_slot(tmp_path: Path) -> None:
    """Scenario #3 (P0): Expired lease transitions to EXPIRED and returns concurrency slot to 0."""
    c, _ = _build_e2e_container(tmp_path, name="sc03")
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
        sub1 = c.command_service.submit_task(SubmitTaskCommand(prompt="First task", auth_context=auth, timestamp=_utc(9, 2)))
        run1 = c.workflow_service.create_run(
            Run(task_id=sub1.task_id, runtime_id="ai_village.unified_v1", status="PENDING", provider_id="antigravity", connection_id="default_antigravity")
        ).run
        c.scheduler_service.enqueue_task(
            EnqueueTaskRequest(task_id=sub1.task_id, run_id=run1.run_id, provider_id="antigravity", connection_id="default_antigravity", timestamp=_utc(9, 3)),
            auth_context=auth,
        )
        lease1 = c.scheduler_service.reserve_next_execution(
            worker_id="it.artifact_worker", now=_utc(9, 4), auth_context=auth, lease_ttl_seconds=1
        ).lease
        assert lease1 is not None

        expired = c.scheduler_service.recover_expired_leases(now=_utc(9, 5), auth_context=auth)
        assert len(expired) == 1 and expired[0].state == "EXPIRED"
        assert c.store.scheduler.list_active_leases() == []

        # Next task executes cleanly end-to-end
        pipe2 = c.coordinator.execute_pipeline(
            PipelineExecutionRequest(prompt="Task after expiry", auth_context=auth, timestamp=_utc(9, 6))
        )
        assert pipe2.task_status == "COMPLETED"
    finally:
        shutdown_application(c)


def test_e2e_scenario_04_stale_worker_fencing_rejection(tmp_path: Path) -> None:
    """Scenario #4 (P0): Stale worker presenting expired Lease A fencing_token is rejected fail-closed."""
    c, _ = _build_e2e_container(tmp_path, name="sc04")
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
        t1 = c.command_service.submit_task(SubmitTaskCommand(prompt="Stale fencing test", auth_context=auth, timestamp=_utc(9, 2)))
        plan_out = c.planning_service.create_plan(
            brief=StructuredUserBrief(
                task_id=t1.task_id,
                title="Stale test",
                objective="Plan for stale fencing",
                requested_by=auth.actor_id,
                required_outputs=[f"workspace/{t1.task_id}/outputs/a.md"],
                acceptance_criteria=["done"],
            ),
            auth_context=auth,
            timestamp=_utc(9, 3),
        )
        applied, _ = c.planning_service.apply_plan_to_task(
            plan_out.stored_plan.plan_id,
            expected_plan_record_version=plan_out.stored_plan.record_version,
            auth_context=auth,
            timestamp=_utc(9, 4),
        )
        prop = c.team_builder.build_team_proposal(
            TeamBuildRequest(task_id=t1.task_id, plan_id=applied.plan_id), auth_context=auth, timestamp=_utc(9, 5)
        )
        c.team_builder.apply_team_assignment(
            prop.proposal_id, expected_proposal_record_version=prop.record_version, auth_context=auth, timestamp=_utc(9, 6)
        )
        run1 = c.workflow_service.create_run(
            Run(task_id=t1.task_id, runtime_id="ai_village.unified_v1", status="PENDING", provider_id="antigravity", connection_id="default_antigravity")
        ).run
        c.scheduler_service.enqueue_task(
            EnqueueTaskRequest(task_id=t1.task_id, run_id=run1.run_id, provider_id="antigravity", connection_id="default_antigravity", timestamp=_utc(9, 7)),
            auth_context=auth,
        )
        lease_a = c.scheduler_service.reserve_next_execution(
            worker_id="it.artifact_worker", now=_utc(9, 8), auth_context=auth, lease_ttl_seconds=1
        ).lease
        assert lease_a is not None
        c.scheduler_service.recover_expired_leases(now=_utc(9, 9), auth_context=auth)

        # Re-dispatch the re-queued entry; Lease B gets higher fencing token
        lease_b = c.scheduler_service.reserve_next_execution(
            worker_id="it.artifact_worker", now=_utc(9, 11), auth_context=auth, lease_ttl_seconds=120
        ).lease
        assert lease_b is not None and lease_b.fencing_token > lease_a.fencing_token

        stale_out = c.worker_sessions.execute_worker_step(
            WorkerExecutionRequest(
                task_id=t1.task_id,
                plan_id=applied.plan_id,
                team_proposal_id=prop.proposal_id,
                step_id=applied.plan.steps[0].step_id,
                agent_id="it.artifact_worker",
                actor_id=auth.actor_id,
                actor_kind="operator",
                auth_context=auth,
                workspace_root=str(c.config.workspace_root),
                workspace_scope=f"workspace/{t1.task_id}/outputs/a.md",
                timestamp=_utc(9, 12),
                run_id=run1.run_id,
                provider_id="antigravity",
                connection_id="default_antigravity",
                lease_id=lease_b.lease_id,
                lease_owner_token=lease_b.owner_token,
                lease_fencing_token=lease_a.fencing_token,
            )
        )
        assert stale_out.status == "BLOCKED"
        assert stale_out.preflight is not None
        assert "STALE_LEASE_FENCING_REJECTED" in stale_out.preflight.blocking_codes
    finally:
        shutdown_application(c)


def test_e2e_scenario_05_insufficient_budget_blocks_before_engine(tmp_path: Path) -> None:
    """Scenario #5 (P0): Budget hard-stop blocks execution BEFORE Engine call and logs CRITICAL alert."""
    c, fake = _build_e2e_container(tmp_path, name="sc05")
    auth = _op_auth()
    try:
        c.store.metadata.save_project(ProjectRef(project_id="prj_tight", name="Tight Budget Project"))
        c.resources_service.register_budget_policy(
            RegisterBudgetPolicyRequest(
                scope_kind="PROJECT",
                scope_ref="prj_tight",
                budget_cost_usd_limit=0.05,
                warning_ratio=0.7,
                critical_ratio=1.0,
                requires_operator_approval_above_critical=False,
                policy_note="Hard cap 0.05",
                timestamp=_utc(9, 0, 5),
            ),
            auth_context=auth,
        )
        prior_t = c.command_service.submit_task(
            SubmitTaskCommand(prompt="Prior spend", project_id="prj_tight", auth_context=auth, timestamp=_utc(9, 1))
        )
        c.resources_service.record_usage(
            RecordResourceUsageRequest(
                task_id=prior_t.task_id,
                project_id="prj_tight",
                provider_id="antigravity",
                actual_cost_usd=0.04,
                cost_source="PROVIDER_BILLED",
                token_usage_status="UNAVAILABLE_FROM_PROVIDER",
                idempotency_key="prior-04",
                timestamp=_utc(9, 2),
            ),
            auth_context=auth,
        )
        res = c.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt="Step requiring 0.03 above remaining 0.01",
                project_id="prj_tight",
                auth_context=auth,
                estimated_cost_usd=0.03,
                timestamp=_utc(9, 5),
            )
        )
        assert len(fake.calls) == 0
        assert res.task_status == "BLOCKED"
        assert res.error_code == "BUDGET_EXCEEDED"
        alerts = c.store.resources.list_alerts(scope_ref="prj_tight")
        assert len(alerts) >= 1
        tl = c.read_service.get_task_timeline(GetTaskTimelineQuery(task_id=res.task_id, auth_context=auth))
        assert any(e.event_type == "resources.budget_critical_triggered" for e in tl.entries)
    finally:
        shutdown_application(c)


def test_e2e_scenario_06_concurrent_budget_reservation_thread_safe(tmp_path: Path) -> None:
    """Scenario #6 (P0): Parallel Step-8 reservations under BEGIN IMMEDIATE never breach shared cap."""
    c, fake = _build_e2e_container(tmp_path, name="sc06")
    auth = _op_auth()
    try:
        c.store.metadata.save_project(ProjectRef(project_id="prj_parallel", name="Parallel Budget Project"))
        c.resources_service.register_budget_policy(
            RegisterBudgetPolicyRequest(
                scope_kind="PROJECT",
                scope_ref="prj_parallel",
                budget_cost_usd_limit=0.05,
                requires_operator_approval_above_critical=False,
                policy_note="Shared 0.05 cap",
                timestamp=_utc(9, 0, 5),
            ),
            auth_context=auth,
        )

        def _run_task(label: str) -> Any:
            return c.coordinator.execute_pipeline(
                PipelineExecutionRequest(
                    prompt=f"Parallel task {label}",
                    project_id="prj_parallel",
                    auth_context=auth,
                    estimated_cost_usd=0.03,
                )
            )

        with ThreadPoolExecutor(max_workers=2) as pool:
            res_a, res_b = list(pool.map(_run_task, ["A", "B"]))

        completed = [r for r in (res_a, res_b) if r.task_status == "COMPLETED"]
        blocked = [r for r in (res_a, res_b) if r.task_status == "BLOCKED"]
        assert len(completed) == 1
        assert len(blocked) == 1
        assert len(fake.calls) == 1
    finally:
        shutdown_application(c)


def test_e2e_scenario_07_running_task_cancellation_confirms_and_cleans_up(tmp_path: Path) -> None:
    """Scenario #7 (P0): Cancelling a running task confirms stop, releases lease, transitions CANCELLED, and cleans."""
    entered = threading.Event()
    release_exec = threading.Event()

    def _slow_cancelable(req: EngineRequest) -> EngineResult:
        entered.set()
        release_exec.wait(timeout=3.0)
        now = datetime.now(timezone.utc)
        return EngineResult(
            request_id=req.request_id,
            provider_id="antigravity",
            adapter_id="antigravity_cli",
            platform_kind="agent_execution_platform",
            status="CANCELLED",
            started_at=now,
            finished_at=now,
            duration_ms=20,
            telemetry=EngineTelemetry(
                duration_ms=20,
                telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                telemetry_source="unavailable",
            ),
            error=EngineError(error_code="CANCELLED", error_source="cancellation", message="Stopped by operator"),
        )

    c, _ = _build_e2e_container(tmp_path, name="sc07", adapter=_ScriptedFakeAdapter(_slow_cancelable))
    auth = _op_auth()
    try:
        sub = c.command_service.submit_task(SubmitTaskCommand(prompt="Cancellable task", auth_context=auth, timestamp=_utc(9, 1)))
        tid = sub.task_id

        with ThreadPoolExecutor(max_workers=1) as pool:
            fut = pool.submit(
                c.coordinator.execute_pipeline,
                PipelineExecutionRequest(
                    task_id=tid,
                    prompt="Long running task to cancel",
                    auth_context=auth,
                    timestamp=_utc(9, 2),
                ),
            )
            assert entered.wait(timeout=4.0), "Worker never entered Engine execution"
            cancel_resp = c.command_service.request_interrupt(
                RequestInterruptCommand(
                    action="CANCEL",
                    task_id=tid,
                    reason="Operator requested immediate stop",
                    auth_context=auth,
                    timestamp=datetime.now(timezone.utc),
                )
            )
            release_exec.set()
            pipe_res = fut.result(timeout=5.0)

        assert cancel_resp.cancel_confirmed is True
        assert cancel_resp.task_status == "CANCELLED"
        assert pipe_res.task_status == "CANCELLED"
        cleanups = c.store.cleanup.list_cleanups_for_task(tid)
        assert len(cleanups) == 1 and cleanups[0].cleanup_status == "COMPLETED"
        tl = c.read_service.get_task_timeline(GetTaskTimelineQuery(task_id=tid, auth_context=auth))
        assert any(e.event_type == "run.cancelled" for e in tl.entries)
    finally:
        shutdown_application(c)


def test_e2e_scenario_08_provider_timeout_non_idempotent_blocks_blind_retry(tmp_path: Path) -> None:
    """Scenario #8 (P0): Non-idempotent step timing out runs strictly once without blind retry."""
    def _timeout_handler(req: EngineRequest) -> EngineResult:
        now = datetime.now(timezone.utc)
        return EngineResult(
            request_id=req.request_id,
            provider_id="antigravity",
            adapter_id="antigravity_cli",
            platform_kind="agent_execution_platform",
            status="TIMED_OUT",
            started_at=now,
            finished_at=now,
            duration_ms=100,
            telemetry=EngineTelemetry(
                duration_ms=100,
                telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                telemetry_source="unavailable",
            ),
            error=EngineError(error_code="TIMED_OUT", error_source="network", message="Provider socket timeout"),
        )

    c, fake = _build_e2e_container(tmp_path, name="sc08", adapter=_ScriptedFakeAdapter(_timeout_handler))
    auth = _op_auth()
    try:
        res = c.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt="Non-idempotent payment dispatch",
                auth_context=auth,
                safe_retry=False,
                max_retries=3,
                timestamp=_utc(9, 10),
            )
        )
        assert len(fake.calls) == 1
        assert res.run_status == "TIMED_OUT"
        assert res.error_code == "UNVERIFIED_EXTERNAL_STATE"
        assert res.task_status != "COMPLETED"
        usage = c.read_service.get_resource_usage(GetResourceUsageQuery(task_id=res.task_id, auth_context=auth))
        assert usage.ledger_entry_count == 1
        tl = c.read_service.get_task_timeline(GetTaskTimelineQuery(task_id=res.task_id, auth_context=auth))
        assert any(e.event_type == "run.timed_out" for e in tl.entries)
    finally:
        shutdown_application(c)


def test_e2e_scenario_09_qa_failure_forbids_completed_status(tmp_path: Path) -> None:
    """Scenario #9 (P0): QA failure produces VERIFIED_FAIL evidence and forbids COMPLETED transition."""
    c, _ = _build_e2e_container(tmp_path, name="sc09")
    auth = _op_auth()
    try:
        res = c.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt="Generate report with QA defect",
                auth_context=auth,
                qa_sandbox_passed=False,
                qa_defect_findings=["Expected checksum did not pass functional check"],
                timestamp=_utc(9, 10),
            )
        )
        assert res.qa_status == "VERIFIED_FAIL"
        assert res.task_status != "COMPLETED"
        assert res.task_status == "FAILED"
        qa_dto = c.read_service.get_qa_result(GetQaResultQuery(task_id=res.task_id, auth_context=auth))
        assert qa_dto.overall_verdict == "VERIFIED_FAIL"
        assert len(qa_dto.failed_artifact_ids) == 1
        assert len(qa_dto.evidence_records) >= 1
    finally:
        shutdown_application(c)


def test_e2e_scenario_10_artifact_persistence_across_container_restart(tmp_path: Path) -> None:
    """Scenario #10 (P0): Produced Vault artifact bytes & SHA-256 survive full container restart."""
    c1, _ = _build_e2e_container(tmp_path, name="sc10")
    auth = _op_auth()
    try:
        res = c1.coordinator.execute_pipeline(
            PipelineExecutionRequest(prompt="Persist verifiable artifact", auth_context=auth, timestamp=_utc(9, 10))
        )
        assert res.task_status == "COMPLETED"
        assert len(res.artifact_ids) == 1
        aid = res.artifact_ids[0]
        dto1 = c1.read_service.get_artifact(GetArtifactQuery(artifact_id=aid, auth_context=auth))
        _, bytes1 = c1.artifact_vault.read_verified_bytes(aid, auth_context=auth, timestamp=_utc(9, 15))
    finally:
        shutdown_application(c1)

    c2, _ = _build_e2e_container(tmp_path, name="sc10")
    try:
        t_dto = c2.read_service.get_task(GetTaskQuery(task_id=res.task_id, auth_context=auth))
        assert aid in t_dto.artifact_ids
        dto2 = c2.read_service.get_artifact(GetArtifactQuery(artifact_id=aid, auth_context=auth))
        _, bytes2 = c2.artifact_vault.read_verified_bytes(aid, auth_context=auth, timestamp=_utc(9, 20))
        assert dto2.sha256 == dto1.sha256
        assert dto2.version == dto1.version == "1.0.0"
        assert bytes2 == bytes1
    finally:
        shutdown_application(c2)


def test_e2e_scenario_12_restart_recovery_needs_reconciliation(tmp_path: Path) -> None:
    """Scenario #12 (P0): Restart cleanly recovers interrupted RUNNING task, expired lease, and open interrupt."""
    c1, _ = _build_e2e_container(tmp_path, name="sc12")
    auth = _op_auth()
    try:
        c1.scheduler_service.register_quota_policy(
            RegisterQuotaPolicyRequest(provider_id="antigravity", connection_id="default_antigravity", max_concurrency=2, timestamp=_utc(9, 1)),
            auth_context=auth,
        )
        sub = c1.command_service.submit_task(SubmitTaskCommand(prompt="Interrupted work", auth_context=auth, timestamp=_utc(9, 2)))
        run1 = c1.workflow_service.create_run(
            Run(task_id=sub.task_id, runtime_id="ai_village.unified_v1", status="PENDING", provider_id="antigravity", connection_id="default_antigravity")
        ).run
        c1.scheduler_service.enqueue_task(
            EnqueueTaskRequest(task_id=sub.task_id, run_id=run1.run_id, provider_id="antigravity", connection_id="default_antigravity", timestamp=_utc(9, 3)),
            auth_context=auth,
        )
        lease = c1.scheduler_service.reserve_next_execution(
            worker_id="it.artifact_worker", now=_utc(9, 4), auth_context=auth, lease_ttl_seconds=2
        ).lease
        assert lease is not None
        st_t = c1.store.tasks.get_stored_task(sub.task_id)
        st_r = c1.store.runs.get_stored_run(run1.run_id)
        assert st_t and st_r
        c1.workflow_service.apply_task_transition(
            sub.task_id,
            "ASSIGNED",
            TransitionContext(actor_id=auth.actor_id, actor_kind="operator", timestamp=_utc(9, 5), reason="assign", assigned_agent_ids=["it.artifact_worker"]),
            expected_task_version=st_t.version,
        )
        st_t = c1.store.tasks.get_stored_task(sub.task_id)
        assert st_t
        c1.workflow_service.apply_paired_transition(
            "start",
            sub.task_id,
            run1.run_id,
            TransitionContext(actor_id=auth.actor_id, actor_kind="operator", timestamp=_utc(9, 6), reason="start", execution_evidence=ExecutionEvidence(source="core_runtime", run_id=run1.run_id, reason="start")),
            expected_task_version=st_t.version,
            expected_run_version=st_r.version,
        )
        intr = c1.interrupt_service.submit_interrupt(
            InterruptSubmitRequest(source="user", event_category="anomaly", summary="Check after crash", task_id=sub.task_id, run_id=run1.run_id, claimed_actor_id=auth.actor_id, timestamp=_utc(9, 7)),
            auth_context=auth,
        )
    finally:
        shutdown_application(c1)

    c2, _ = _build_e2e_container(tmp_path, name="sc12", now=_utc(10, 0))
    try:
        rep = c2.startup_recovery_report
        assert rep is not None
        assert sub.task_id in rep.recovered_task_ids
        assert lease.lease_id in rep.expired_lease_ids
        assert intr.incident.incident_id in rep.open_interrupt_ids
        rec_report = c2.lifecycle_controller.reconcile_interrupted_task(sub.task_id, timestamp=_utc(10, 0), actor_id="core.master")
        assert rec_report.recovery_status == "NEEDS_RECONCILIATION"
    finally:
        shutdown_application(c2)


def test_e2e_scenario_13_duplicate_request_replay_and_conflict(tmp_path: Path) -> None:
    """Scenario #13 (P0): Same idempotency key + payload replays safely; mismatched payload is rejected."""
    c, _ = _build_e2e_container(tmp_path, name="sc13")
    auth = _op_auth()
    try:
        r1 = c.command_service.submit_task(
            SubmitTaskCommand(
                prompt="Stable report task",
                idempotency_key="dup-key-1",
                idempotency_scope="api_submit",
                auth_context=auth,
                timestamp=_utc(9, 1),
            )
        )
        r2 = c.command_service.submit_task(
            SubmitTaskCommand(
                prompt="Stable report task",
                idempotency_key="dup-key-1",
                idempotency_scope="api_submit",
                auth_context=auth,
                timestamp=_utc(9, 2),
            )
        )
        assert r2.task_id == r1.task_id
        assert r2.idempotent_replay is True
        assert len(c.store.tasks.list_tasks()) == 1

        with pytest.raises(IntakeIdempotencyConflictError):
            c.command_service.submit_task(
                SubmitTaskCommand(
                    prompt="Completely different task reusing key",
                    idempotency_key="dup-key-1",
                    idempotency_scope="api_submit",
                    auth_context=auth,
                    timestamp=_utc(9, 3),
                )
            )
        assert len(c.store.tasks.list_tasks()) == 1
    finally:
        shutdown_application(c)


def test_e2e_scenario_14_permission_denial_and_path_traversal(tmp_path: Path) -> None:
    """Scenario #14 (P0): Unauthorized path traversal and missing tool grants are denied fail-closed."""
    c, fake = _build_e2e_container(tmp_path, name="sc14")
    auth = _op_auth()
    try:
        # 14A: Path traversal blocked upfront
        with pytest.raises(PermissionError, match="WORKSPACE_VIOLATION"):
            c.coordinator.execute_pipeline(
                PipelineExecutionRequest(
                    prompt="Try reading secret file outside workspace",
                    input_references=["../secrets/.env"],
                    auth_context=auth,
                    timestamp=_utc(9, 1),
                )
            )
        assert len(fake.calls) == 0

        # 14B: Step requiring tools.code.run_sandbox fails Governance/tool gate on minimal worker
        sub = c.command_service.submit_task(SubmitTaskCommand(prompt="Tool denial test", auth_context=auth, timestamp=_utc(9, 2)))
        res = c.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                task_id=sub.task_id,
                prompt="Try running forbidden tool",
                auth_context=auth,
                steps=[
                    PipelineStepInput(
                        step_id="step_01_forbidden",
                        title="Run sandbox command",
                        description="Attempt unauthorized tool",
                        required_capabilities=["workspace_artifact_authoring"],
                        expected_outputs=[f"workspace/{sub.task_id}/outputs/deny.md"],
                        allowed_write_paths=[f"workspace/{sub.task_id}/outputs/deny.md"],
                        required_tools=["tools.code.run_sandbox"],
                        acceptance_criteria=["Should be blocked"],
                    )
                ],
                timestamp=_utc(9, 3),
            )
        )
        assert len(fake.calls) == 0
        assert res.task_status != "COMPLETED"
    finally:
        shutdown_application(c)


def test_e2e_scenario_15_event_timeline_pause_resume_and_secret_scrubbing(tmp_path: Path) -> None:
    """Scenario #15 (P0): Timeline captures PAUSE->BLOCKED->RESUME hold metadata with zero raw secrets."""
    c, _ = _build_e2e_container(tmp_path, name="sc15")
    auth = _op_auth()
    try:
        sub = c.command_service.submit_task(SubmitTaskCommand(prompt="Lifecycle timeline task", auth_context=auth, timestamp=_utc(9, 1)))
        tid = sub.task_id
        st = c.store.tasks.get_stored_task(tid)
        assert st
        c.workflow_service.apply_task_transition(
            tid,
            "ASSIGNED",
            TransitionContext(actor_id=auth.actor_id, actor_kind="operator", timestamp=_utc(9, 2), reason="assign", assigned_agent_ids=["it.artifact_worker"]),
            expected_task_version=st.version,
        )
        run1 = c.workflow_service.create_run(
            Run(task_id=tid, runtime_id="ai_village.unified_v1", status="PENDING", provider_id="antigravity", connection_id="default_antigravity")
        ).run
        st = c.store.tasks.get_stored_task(tid)
        sr = c.store.runs.get_stored_run(run1.run_id)
        assert st and sr
        c.workflow_service.apply_paired_transition(
            "start",
            tid,
            run1.run_id,
            TransitionContext(actor_id=auth.actor_id, actor_kind="operator", timestamp=_utc(9, 3), reason="start", execution_evidence=ExecutionEvidence(source="core_runtime", run_id=run1.run_id, reason="start")),
            expected_task_version=st.version,
            expected_run_version=sr.version,
        )

        # Reject raw secret material fail-closed at Command boundary
        with pytest.raises(Exception):
            c.command_service.request_interrupt(
                RequestInterruptCommand(
                    action="PAUSE",
                    task_id=tid,
                    run_id=run1.run_id,
                    reason="Pause with leaked token sk-1234567890abcdef1234567890abcdef inside text",
                    auth_context=auth,
                    timestamp=_utc(9, 4),
                )
            )

        # PAUSE -> maps cleanly to BLOCKED + pause_kind="OPERATOR_HOLD"
        pause_res = c.command_service.request_interrupt(
            RequestInterruptCommand(
                action="PAUSE",
                task_id=tid,
                run_id=run1.run_id,
                reason="Operator requested temporary hold for verification",
                auth_context=auth,
                timestamp=_utc(9, 4, 1),
            )
        )
        assert pause_res.task_status == "BLOCKED"
        assert pause_res.pause_kind == "OPERATOR_HOLD"
        assert pause_res.resumable is True

        resume_res = c.command_service.request_interrupt(
            RequestInterruptCommand(
                action="RESUME",
                task_id=tid,
                run_id=run1.run_id,
                reason="Resume execution cleanly",
                auth_context=auth,
                timestamp=_utc(9, 5),
            )
        )
        assert resume_res.task_status == "RUNNING"

        tl = c.read_service.get_task_timeline(GetTaskTimelineQuery(task_id=tid, auth_context=auth))
        assert tl.total_entries >= 4
        assert any(
            e.event_type == "task.status_changed" and e.allowlisted_details.get("pause_kind") == "OPERATOR_HOLD"
            for e in tl.entries
        )
        for entry in tl.entries:
            assert "sk-1234567890" not in entry.summary
            assert "sk-1234567890" not in str(entry.allowlisted_details)
    finally:
        shutdown_application(c)


# ==============================================================================
# EXTENDED P1 VERIFICATION SCENARIO (#11 / Gate G11 / 11.5-H)
# ==============================================================================


def test_e2e_scenario_11_p1_process_handoff_reconciliation_retry(tmp_path: Path) -> None:
    """Scenario #11 (P1 / G11): Reconciles PENDING_PROCESS_LINK cleanly across restart without touching 0020 row."""
    c1, _ = _build_e2e_container(tmp_path, name="sc11")
    auth = _op_auth()
    try:
        res = c1.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt="Deferred retrospective reconciliation task",
                auth_context=auth,
                auto_reconcile_process_handoff=False,
                deliver_to_process_on_cleanup=True,
                timestamp=_utc(9, 10),
            )
        )
        assert res.task_status == "COMPLETED"
        assert res.handoff_status == "PENDING_PROCESS_LINK"
        pre = c1.read_service.get_process_handoff_status(
            GetProcessHandoffStatusQuery(task_id=res.task_id, auth_context=auth)
        )
        assert pre.retrospective_status == "PENDING_PROCESS_LINK"
    finally:
        shutdown_application(c1)

    c2, _ = _build_e2e_container(tmp_path, name="sc11")
    try:
        rep = c2.process_reconciler.reconcile_pending(auth_context=auth, timestamp=_utc(10, 0))
        assert rep.reconciled_count == 1
        assert rep.failed_count == 0
        post = c2.read_service.get_process_handoff_status(
            GetProcessHandoffStatusQuery(task_id=res.task_id, auth_context=auth)
        )
        assert post.retrospective_status == "DELIVERED_TO_PROCESS"
        assert post.retrospective_id is not None
        assert len(c2.store.process.list_retrospectives()) == 1
    finally:
        shutdown_application(c2)
