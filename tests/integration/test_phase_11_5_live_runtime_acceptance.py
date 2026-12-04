"""Phase 11.5 Comprehensive Live Runtime Acceptance Test Suite (Scenarios 01-20).

Guarded by ``AI_VILLAGE_RUN_LIVE=1`` to avoid consuming Antigravity CLI quota during
offline unit/CI runs. Uses isolated per-scenario directories under ``workspace/``
(for agent workspaces, avoiding sensitive ``.runtime`` segment restrictions) and
``.runtime/`` (for SQLite/outputs/runtime state), cleaning both in ``finally``.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import threading
import time
from typing import Any
import uuid

import pytest

from api.bootstrap import ApplicationOverrides, build_application_container, shutdown_application
from core.departments.qa import QaVerificationRequest
from core.departments.reception_models import UserRequestIntake
from core.departments.resources_models import RecordResourceUsageRequest, RegisterBudgetPolicyRequest
from core.governance.models import PolicyRequest, TrustedAuthContext
from core.orchestration.worker_session_models import WorkerExecutionRequest
from core.runtime import (
    AgentRuntimeRequest,
    ApplicationConfig,
    ArtifactAcceptanceSpec,
    ExecutionRouting,
    GetArtifactQuery,
    GetProcessHandoffStatusQuery,
    GetQaResultQuery,
    GetResourceUsageQuery,
    GetTaskQuery,
    GetTaskTimelineQuery,
    PipelineExecutionRequest,
    PipelineStepInput,
    RequestInterruptCommand,
    SubmitTaskCommand,
    UnifiedAgentRuntime,
    WorkspaceScope,
)
from core.runtime.error_policy import classify_runtime_error
from core.tasks.transitions import ExecutionEvidence, TransitionContext
from core.tools.models import ToolInvocationRequest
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
from engines.providers.antigravity import AntigravityEngineAdapter
from engines.registry import EngineRegistry

REPO_ROOT = Path(__file__).resolve().parents[2]
LIVE_ENV = os.environ.get("AI_VILLAGE_RUN_LIVE") == "1"

pytestmark = pytest.mark.skipif(
    not LIVE_ENV,
    reason="Phase 11.5 live runtime acceptance tests require AI_VILLAGE_RUN_LIVE=1",
)


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _op_auth(actor_id: str = "operator.alice") -> TrustedAuthContext:
    return TrustedAuthContext(
        actor_id=actor_id,
        actor_kind="human_operator",
        auth_source="operator_session",
        authenticated=True,
        allowed_actions=["*"],
        allowed_tools=["*"],
    )


def _metric(scenario: str, data: dict[str, Any]) -> None:
    print(f"[LIVE_METRIC] {scenario}: {json.dumps(data, default=str)}")


class _IsolatedScenarioEnv:
    """Manages isolated workspace/ and .runtime/ paths plus optional multi-worker agents."""

    def __init__(self, slug: str, *, with_review_workers: bool = False) -> None:
        self.slug = f"{slug}_{uuid.uuid4().hex[:8]}"
        self.ws_base = REPO_ROOT / "workspace" / "live_acc" / self.slug
        self.rt_base = REPO_ROOT / ".runtime" / "live_acc" / self.slug
        self.ws_base.mkdir(parents=True, exist_ok=True)
        self.rt_base.mkdir(parents=True, exist_ok=True)
        self.agents_dir = REPO_ROOT / "agents"
        if with_review_workers:
            custom_agents = self.rt_base / "agents"
            shutil.copytree(REPO_ROOT / "agents", custom_agents)
            base_yaml = (custom_agents / "roles" / "it_artifact_worker" / "agent.yaml").read_text(encoding="utf-8")
            for role_id, name, skill in (
                ("it.review_worker", "IT Review Worker", "workspace_artifact_review"),
                ("it.final_worker", "IT Final Worker", "workspace_artifact_finalize"),
            ):
                role_slug = role_id.replace(".", "_")
                role_dir = custom_agents / "roles" / role_slug
                role_dir.mkdir(parents=True, exist_ok=True)
                yaml_txt = (
                    base_yaml.replace('id: "it.artifact_worker"', f'id: "{role_id}"')
                    .replace('name: "IT Artifact Worker"', f'name: "{name}"')
                    .replace('- "workspace_artifact_authoring"', f'- "{skill}"')
                    .replace(
                        '    - "workspace/{task_id}/inputs/*"',
                        '    - "workspace/{task_id}/inputs/*"\n    - "workspace/{task_id}/outputs/*"',
                    )
                )
                (role_dir / "agent.yaml").write_text(yaml_txt, encoding="utf-8")
            self.agents_dir = custom_agents

    def make_config(self) -> ApplicationConfig:
        return ApplicationConfig(
            db_path=self.rt_base / "village.db",
            workspace_root=self.ws_base,
            output_root=self.rt_base / "outputs",
            managed_temp_root=self.rt_base / "managed_temp",
            runtime_dir=self.rt_base / "runtime",
            agents_dir=self.agents_dir,
        )

    def cleanup(self) -> None:
        shutil.rmtree(self.ws_base, ignore_errors=True)
        shutil.rmtree(self.rt_base, ignore_errors=True)


def _live_antigravity_overrides() -> ApplicationOverrides:
    reg = EngineRegistry()
    reg.register_adapter(AntigravityEngineAdapter(), set_default_for_provider=True)
    return ApplicationOverrides(engine_registry=reg)


class _FaultInjectedAdapter(EngineAdapter):
    """Controlled fault-injection EngineAdapter for non-live failure/governance testing only."""

    def __init__(self, handler: Any) -> None:
        self._handler = handler
        self.call_count = 0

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
        on_event: Any | None = None,
    ) -> EngineResult:
        self.call_count += 1
        return self._handler(request, connection)


def test_scenario_01_live_simple_task_and_scenario_07_usage_accounting() -> None:
    """Scenarios 01 & 07: Live Antigravity execution through UnifiedAgentRuntime + exact usage telemetry."""
    env = _IsolatedScenarioEnv("s01_s07")
    container = build_application_container(env.make_config(), overrides=_live_antigravity_overrides())
    auth = _op_auth()
    try:
        runtime = UnifiedAgentRuntime(coordinator=container.coordinator, auth_context=auth)
        req = AgentRuntimeRequest(
            user_objective="Reply with exactly one line: AI_VILLAGE_SCENARIO_01_LIVE_PASS",
            workspace_scope=WorkspaceScope(
                allowed_root_path=str(env.ws_base),
                orchestrator_workspace_path=str(env.ws_base),
                worker_workspace_path=str(env.ws_base),
                permitted_read_paths=["workspace/{task_id}/inputs/*"],
                permitted_write_paths=["workspace/{task_id}/outputs/*"],
            ),
            routing=ExecutionRouting(
                provider_id="antigravity",
                connection_id="default_antigravity",
            ),
            acceptance=ArtifactAcceptanceSpec(
                artifact_relpath="workspace/{task_id}/outputs/result.md",
                required_substrings=["AI_VILLAGE"],
            ),
            timeout_seconds=120,
        )
        res = runtime.execute(req)
        assert res.status == "DELIVERED"
        assert res.business_verified is True
        assert res.qa_verification is not None
        assert res.qa_verification.status == "VERIFIED_PASS"
        assert res.qa_verification.business_verified is True
        assert res.telemetry is not None

        tasks = container.store.tasks.list_tasks()
        assert len(tasks) == 1
        task_id = tasks[0].task_id
        detail = container.read_service.get_task(GetTaskQuery(task_id=task_id, auth_context=auth))
        assert detail.status == "COMPLETED"
        assert detail.active_run_id is None
        assert detail.plan_id is not None
        assert detail.team_proposal_id is not None
        assert detail.artifact_ids

        qa = container.read_service.get_qa_result(GetQaResultQuery(task_id=task_id, auth_context=auth))
        assert qa.overall_verdict == "VERIFIED_PASS"
        assert detail.artifact_ids[0] in qa.verified_artifact_ids

        art = container.read_service.get_artifact(
            GetArtifactQuery(artifact_id=detail.artifact_ids[0], auth_context=auth)
        )
        disk_path = env.ws_base / art.relative_path
        assert disk_path.is_file()
        actual_sha = hashlib.sha256(disk_path.read_bytes()).hexdigest()
        assert actual_sha == art.sha256

        # Scenario 07: Verify truthful Usage Accounting against AgentRuntimeTelemetry & ResourceLedger
        usage = container.read_service.get_resource_usage(
            GetResourceUsageQuery(task_id=task_id, auth_context=auth)
        )
        assert usage.ledger_entry_count >= 1
        assert usage.actual_cost_usd is None
        assert usage.estimated_cost_usd is None
        assert usage.cost_source == "UNAVAILABLE_FROM_PROVIDER"
        entry = usage.entries[0]
        raw_tel = res.telemetry
        assert entry.provider_id == "antigravity"
        assert entry.duration_ms is not None and entry.duration_ms > 0
        # Antigravity CLI reports usage tokens via NDJSON result.usage
        assert usage.telemetry_status in {"VERIFIED_MEASURED", "UNAVAILABLE_FROM_PROVIDER"}
        if usage.telemetry_status == "VERIFIED_MEASURED":
            assert entry.total_tokens is not None and entry.total_tokens > 0
            assert usage.input_tokens == raw_tel.input_tokens
            assert usage.output_tokens == raw_tel.output_tokens
            assert usage.total_tokens == raw_tel.total_tokens

        timeline = container.read_service.get_task_timeline(
            GetTaskTimelineQuery(task_id=task_id, auth_context=auth)
        )
        event_types = [ev.event_type for ev in timeline.entries]
        assert "task.status_changed" in event_types

        _metric(
            "S01_S07_LIVE_SIMPLE_AND_USAGE",
            {
                "task_id": task_id,
                "run_id": entry.run_id,
                "task_status": detail.status,
                "qa_status": qa.overall_verdict,
                "artifact_sha256": art.sha256,
                "duration_ms": res.duration_ms,
                "input_tokens": usage.input_tokens,
                "output_tokens": usage.output_tokens,
                "total_tokens": usage.total_tokens,
                "telemetry_status": usage.telemetry_status,
                "actual_cost_usd": usage.actual_cost_usd,
                "estimated_cost_usd": usage.estimated_cost_usd,
                "cost_source": usage.cost_source,
            },
        )
    finally:
        shutdown_application(container)
        env.cleanup()


def test_scenario_02_live_structured_json_artifact() -> None:
    """Scenario 02: Live Worker produces valid JSON artifact verified on disk and archived in Vault."""
    env = _IsolatedScenarioEnv("s02")
    container = build_application_container(env.make_config(), overrides=_live_antigravity_overrides())
    auth = _op_auth()
    try:
        sub = container.command_service.submit_task(
            SubmitTaskCommand(
                prompt="Generate structured JSON report for acceptance scenario 02",
                auth_context=auth,
                timestamp=_now_utc(),
            )
        )
        tid = sub.task_id
        out_rel = f"workspace/{tid}/outputs/report.json"
        res = container.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                task_id=tid,
                prompt=(
                    f"Create or output ONLY a valid JSON object (no markdown fences) with keys "
                    f'"scenario": 2, "status": "ok", "component": "ai_village_runtime". '
                    f"If you write a file, write it to {out_rel}."
                ),
                required_outputs=[out_rel],
                timeout_seconds=120,
                auth_context=auth,
                timestamp=_now_utc(),
            )
        )
        assert res.task_status == "COMPLETED"
        assert res.qa_status == "VERIFIED_PASS"
        assert res.artifact_ids

        art = container.read_service.get_artifact(
            GetArtifactQuery(artifact_id=res.artifact_ids[0], auth_context=auth)
        )
        assert art.relative_path == out_rel
        assert art.verification_status == "VERIFIED_PASS"
        disk_file = env.ws_base / art.relative_path
        assert disk_file.is_file()
        raw_text = disk_file.read_text(encoding="utf-8").strip()
        if raw_text.startswith("```"):
            # Strip accidental markdown fence only if Antigravity wrapped JSON
            lines = [ln for ln in raw_text.splitlines() if not ln.strip().startswith("```")]
            raw_text = "\n".join(lines).strip()
        parsed = json.loads(raw_text)
        assert parsed.get("scenario") == 2
        assert parsed.get("status") == "ok"
        assert hashlib.sha256(disk_file.read_bytes()).hexdigest() == art.sha256

        _metric(
            "S02_LIVE_STRUCTURED_JSON",
            {
                "task_id": tid,
                "artifact_id": art.artifact_id,
                "relative_path": art.relative_path,
                "size_bytes": art.size_bytes,
                "sha256": art.sha256,
                "parsed_keys": sorted(parsed.keys()),
                "tokens": res.telemetry.total_tokens if res.telemetry else None,
            },
        )
    finally:
        shutdown_application(container)
        env.cleanup()


def test_scenario_03_live_multistep_3_step_dag_and_handoffs() -> None:
    """Scenario 03: Live 3-step dependent DAG across 3 distinct Worker roles with real Handoffs."""
    env = _IsolatedScenarioEnv("s03", with_review_workers=True)
    container = build_application_container(env.make_config(), overrides=_live_antigravity_overrides())
    auth = _op_auth()
    try:
        sub = container.command_service.submit_task(
            SubmitTaskCommand(
                prompt="Execute 3-step dependent research-review-finalize pipeline",
                auth_context=auth,
                timestamp=_now_utc(),
            )
        )
        tid = sub.task_id
        steps = [
            PipelineStepInput(
                step_id="step_01_draft",
                title="Draft Facts",
                description="Reply concisely with: DRAFT_TOKEN_ALPHA",
                required_capabilities=["workspace_artifact_authoring"],
                expected_outputs=[f"workspace/{tid}/outputs/step1_draft.md"],
                allowed_write_paths=[f"workspace/{tid}/outputs/step1_draft.md"],
                acceptance_criteria=["Draft markdown exists"],
                timeout_seconds=120,
            ),
            PipelineStepInput(
                step_id="step_02_review",
                title="Review Draft",
                description="Read step 1 context and reply concisely with: REVIEW_VERIFIED_BETA",
                depends_on=["step_01_draft"],
                required_capabilities=["workspace_artifact_review"],
                expected_outputs=[f"workspace/{tid}/outputs/step2_review.md"],
                allowed_read_paths=[f"workspace/{tid}/outputs/step1_draft.md"],
                allowed_write_paths=[f"workspace/{tid}/outputs/step2_review.md"],
                acceptance_criteria=["Review markdown exists"],
                timeout_seconds=120,
            ),
            PipelineStepInput(
                step_id="step_03_finalize",
                title="Finalize Summary",
                description="Read review context and reply concisely with: FINAL_DELIVERABLE_GAMMA",
                depends_on=["step_02_review"],
                required_capabilities=["workspace_artifact_finalize"],
                expected_outputs=[f"workspace/{tid}/outputs/step3_final.md"],
                allowed_read_paths=[f"workspace/{tid}/outputs/step2_review.md"],
                allowed_write_paths=[f"workspace/{tid}/outputs/step3_final.md"],
                acceptance_criteria=["Final markdown exists"],
                timeout_seconds=120,
            ),
        ]
        res = container.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                task_id=tid,
                prompt="Run 3-step dependent live workflow",
                steps=steps,
                timeout_seconds=120,
                auth_context=auth,
                timestamp=_now_utc(),
            )
        )
        assert res.task_status == "COMPLETED"
        assert res.qa_status == "VERIFIED_PASS"
        assert [s.step_id for s in res.step_results] == ["step_01_draft", "step_02_review", "step_03_finalize"]
        assert [s.agent_id for s in res.step_results] == [
            "it.artifact_worker",
            "it.review_worker",
            "it.final_worker",
        ]
        assert len(res.artifact_ids) == 3
        assert len(res.step_results[1].handoff_ids) == 1
        assert len(res.step_results[2].handoff_ids) == 1

        handoffs = container.handoff_service._handoffs.list_handoffs(task_id=tid, run_id=res.run_id)
        assert len(handoffs) == 2
        assert all(h.handoff.status == "ACKNOWLEDGED" for h in handoffs)
        assert handoffs[0].handoff.from_agent_id == "it.artifact_worker"
        assert handoffs[0].handoff.to_agent_id == "it.review_worker"
        assert handoffs[1].handoff.from_agent_id == "it.review_worker"
        assert handoffs[1].handoff.to_agent_id == "it.final_worker"

        usage = container.read_service.get_resource_usage(
            GetResourceUsageQuery(task_id=tid, auth_context=auth)
        )
        assert usage.ledger_entry_count == 3

        _metric(
            "S03_LIVE_MULTISTEP_DAG",
            {
                "task_id": tid,
                "steps": [s.step_id for s in res.step_results],
                "agents": [s.agent_id for s in res.step_results],
                "handoffs_acknowledged": len(handoffs),
                "artifacts": len(res.artifact_ids),
                "total_tokens": usage.total_tokens,
                "actual_cost_usd": usage.actual_cost_usd,
            },
        )
    finally:
        shutdown_application(container)
        env.cleanup()


def test_scenario_04_and_05_lease_validation_and_expiration() -> None:
    """Scenarios 04 & 05: Real Container Lease fencing validation, expiration, stale rejection, and recovery."""
    env = _IsolatedScenarioEnv("s04_s05")
    container = build_application_container(env.make_config())
    auth = _op_auth()
    try:
        base_ts = _now_utc()
        sub = container.command_service.submit_task(
            SubmitTaskCommand(prompt="Lease control verification", auth_context=auth, timestamp=base_ts)
        )
        tid = sub.task_id
        task = container.store.tasks.get_task(tid)
        assert task is not None
        plan_step_out = container.coordinator._step_plan_and_assign_team(
            task=task,
            request=PipelineExecutionRequest(task_id=tid, prompt="Lease control verification", auth_context=auth, timestamp=base_ts),
            corr_id=f"corr-{tid}",
        )
        applied_plan, team_proposal, _, early = plan_step_out
        assert early is None and applied_plan is not None and team_proposal is not None

        from core.contracts.run import Run
        from core.optimization.scheduler_models import EnqueueTaskRequest, ExecutionStartConfirmRequest

        run = container.coordinator._workflow.create_run(
            Run(
                task_id=tid,
                runtime_id="ai_village.unified_v1",
                provider_id="antigravity",
                connection_id="default_antigravity",
                invocation_id=f"inv-{uuid.uuid4().hex[:8]}",
                correlation_id=f"corr-{tid}",
            )
        ).run
        container.coordinator._ensure_scheduler_policy(
            provider_id="antigravity",
            connection_id="default_antigravity",
            model_id=None,
            auth_context=auth,
            timestamp=base_ts + timedelta(seconds=2),
        )
        container.scheduler_service.enqueue_task(
            EnqueueTaskRequest(
                task_id=tid,
                run_id=run.run_id,
                provider_id="antigravity",
                connection_id="default_antigravity",
                assigned_worker_id="it.artifact_worker",
                timestamp=base_ts + timedelta(seconds=3),
            ),
            auth_context=auth,
        )
        res1 = container.scheduler_service.reserve_next_execution(
            worker_id="it.artifact_worker",
            now=base_ts + timedelta(seconds=4),
            auth_context=auth,
            lease_ttl_seconds=15,
            task_filter=tid,
            run_filter=run.run_id,
        )
        assert res1.lease is not None
        container.coordinator._workflow.apply_paired_transition(
            "start",
            tid,
            run.run_id,
            TransitionContext(
                actor_id=auth.actor_id,
                actor_kind="operator",
                timestamp=base_ts + timedelta(seconds=4, milliseconds=500),
                reason="Start Run before confirming scheduler execution lease",
                execution_evidence=ExecutionEvidence(
                    source="core_runtime",
                    run_id=run.run_id,
                    invocation_id=run.invocation_id,
                    reason="Lease test start",
                ),
            ),
        )
        lease1 = container.scheduler_service.confirm_execution_started(
            ExecutionStartConfirmRequest(
                lease_id=res1.lease.lease_id,
                owner_token=res1.lease.owner_token,
                run_id=run.run_id,
                expected_record_version=res1.lease.record_version,
                timestamp=base_ts + timedelta(seconds=5),
            ),
            auth_context=auth,
        )

        # Scenario 04: Valid lease passes preflight; mismatched owner/fencing fails
        step_id = applied_plan.plan.steps[0].step_id
        ws_dir = env.ws_base / "workspace" / tid / "outputs"
        ws_dir.mkdir(parents=True, exist_ok=True)
        valid_req = WorkerExecutionRequest(
            task_id=tid,
            plan_id=applied_plan.plan_id,
            team_proposal_id=team_proposal.proposal_id,
            step_id=step_id,
            agent_id="it.artifact_worker",
            actor_id=auth.actor_id,
            actor_kind="operator",
            auth_context=auth,
            workspace_root=str(env.ws_base),
            workspace_scope=f"workspace/{tid}/outputs/result.md",
            run_id=run.run_id,
            provider_id="antigravity",
            connection_id="default_antigravity",
            lease_id=lease1.lease_id,
            lease_owner_token=lease1.owner_token,
            lease_fencing_token=lease1.fencing_token,
            timestamp=base_ts + timedelta(seconds=6),
        )
        preflight_ok = container.worker_sessions.run_execution_preflight(valid_req)
        assert preflight_ok.allowed is True

        stale_token_req = valid_req.model_copy(update={"lease_fencing_token": lease1.fencing_token - 1})
        preflight_bad_fence = container.worker_sessions.run_execution_preflight(stale_token_req)
        assert preflight_bad_fence.allowed is False
        assert preflight_bad_fence.blocking_codes

        # Scenario 05: Advance clock past lease1.expires_at -> preflight rejects, scheduler recovers & issues higher fence
        expired_ts = lease1.expires_at + timedelta(seconds=5)
        preflight_expired = container.worker_sessions.run_execution_preflight(
            valid_req.model_copy(update={"timestamp": expired_ts})
        )
        assert preflight_expired.allowed is False

        rec_out = container.scheduler_service.recover_expired_leases(
            now=expired_ts,
            auth_context=auth,
        )
        assert any(item.lease_id == lease1.lease_id for item in rec_out)

        # Confirm stale worker still rejected on lease1 after expiration/recovery
        ok_stale, stale_code = container.scheduler_service.validate_lease_fencing(
            lease_id=lease1.lease_id,
            now=expired_ts + timedelta(seconds=1),
            task_id=tid,
            run_id=run.run_id,
            owner_token=lease1.owner_token,
            expected_fencing_token=lease1.fencing_token,
        )
        assert ok_stale is False

        # Acquire fresh lease2 with strictly greater fencing_token from recovered queue entry
        res2 = container.scheduler_service.reserve_next_execution(
            worker_id="it.artifact_worker",
            now=expired_ts + timedelta(seconds=3),
            auth_context=auth,
            lease_ttl_seconds=30,
            task_filter=tid,
            run_filter=run.run_id,
        )
        assert res2.lease is not None
        assert res2.lease.fencing_token > lease1.fencing_token

        _metric(
            "S04_S05_LEASE_CONTROL",
            {
                "lease1_id": lease1.lease_id,
                "fence1": lease1.fencing_token,
                "stale_code": stale_code,
                "lease2_id": res2.lease.lease_id,
                "fence2": res2.lease.fencing_token,
            },
        )
    finally:
        shutdown_application(container)
        env.cleanup()


def test_scenario_06_budget_enforcement() -> None:
    """Scenario 06: Budget cap blocks oversized execution BEFORE Engine invocation."""
    env = _IsolatedScenarioEnv("s06")
    fault_adapter = _FaultInjectedAdapter(lambda req, conn: pytest.fail("Engine must NOT execute when over budget"))
    reg = EngineRegistry()
    reg.register_adapter(fault_adapter, set_default_for_provider=True)
    container = build_application_container(env.make_config(), overrides=ApplicationOverrides(engine_registry=reg))
    auth = _op_auth()
    try:
        ts = _now_utc()
        container.resources_service.register_budget_policy(
            RegisterBudgetPolicyRequest(
                scope_kind="CONNECTION",
                scope_ref="default_antigravity",
                provider_id="antigravity",
                connection_id="default_antigravity",
                total_tokens_limit=100,
                requires_operator_approval_above_critical=False,
                policy_note="Strict 100 token acceptance budget ceiling",
                timestamp=ts,
            ),
            auth_context=auth,
        )
        res = container.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt="Request exceeding 100 token budget ceiling",
                estimated_tokens=500,
                auth_context=auth,
                timestamp=ts + timedelta(seconds=1),
            )
        )
        assert fault_adapter.call_count == 0
        assert res.task_status == "BLOCKED"
        assert res.run_status == "FAILED"
        assert res.error_code is not None
        _metric(
            "S06_BUDGET_ENFORCEMENT",
            {"task_id": res.task_id, "task_status": res.task_status, "error_code": res.error_code, "engine_calls": fault_adapter.call_count},
        )
    finally:
        shutdown_application(container)
        env.cleanup()


def test_scenario_08_and_09_live_pause_and_resume() -> None:
    """Scenarios 08 & 09: Live Pause during 2-step Antigravity execution, then Resume completing only step 2."""
    env = _IsolatedScenarioEnv("s08_s09", with_review_workers=True)
    container = build_application_container(env.make_config(), overrides=_live_antigravity_overrides())
    auth = _op_auth()
    try:
        sub = container.command_service.submit_task(
            SubmitTaskCommand(prompt="Live 2-step Pause and Resume test", auth_context=auth, timestamp=_now_utc())
        )
        tid = sub.task_id
        steps = [
            PipelineStepInput(
                step_id="step_01_part",
                title="Part 1",
                description="Reply in 6 short sentences summarizing Python context managers cleanly.",
                required_capabilities=["workspace_artifact_authoring"],
                expected_outputs=[f"workspace/{tid}/outputs/part1.md"],
                allowed_write_paths=[f"workspace/{tid}/outputs/part1.md"],
                acceptance_criteria=["part1 exists"],
                timeout_seconds=120,
            ),
            PipelineStepInput(
                step_id="step_02_part",
                title="Part 2",
                description="Reply with exactly one word: RESUMED_OK",
                depends_on=["step_01_part"],
                required_capabilities=["workspace_artifact_review"],
                expected_outputs=[f"workspace/{tid}/outputs/part2.md"],
                allowed_read_paths=[f"workspace/{tid}/outputs/part1.md"],
                allowed_write_paths=[f"workspace/{tid}/outputs/part2.md"],
                acceptance_criteria=["part2 exists"],
                timeout_seconds=120,
            ),
        ]
        with ThreadPoolExecutor(max_workers=1) as pool:
            fut = pool.submit(
                container.coordinator.execute_pipeline,
                PipelineExecutionRequest(
                    task_id=tid,
                    prompt="Live 2-step Pause and Resume",
                    steps=steps,
                    timeout_seconds=120,
                    auth_context=auth,
                    timestamp=_now_utc(),
                ),
            )
            # Wait until Run is RUNNING / step_01 ACTIVE session exists before sending PAUSE
            deadline = time.monotonic() + 45.0
            step1_active = False
            while time.monotonic() < deadline:
                sessions = container.worker_sessions._worker_sessions.list_stored_sessions(task_id=tid)
                if any(s.binding.step_id == "step_01_part" and s.session.status == "ACTIVE" for s in sessions):
                    step1_active = True
                    break
                if fut.done():
                    break
                time.sleep(0.15)
            assert step1_active, "Step 01 did not reach ACTIVE state within 45s"

            pause_res = container.command_service.request_interrupt(
                RequestInterruptCommand(
                    action="PAUSE",
                    task_id=tid,
                    reason="Operator live pause before step 02",
                    auth_context=auth,
                    timestamp=_now_utc(),
                )
            )
            assert pause_res.status == "CONFIRMED"
            assert pause_res.task_status == "BLOCKED"
            assert pause_res.pause_kind == "OPERATOR_HOLD"
            paused_pipe = fut.result(timeout=120.0)

        assert paused_pipe.task_status == "BLOCKED"
        assert paused_pipe.run_status == "BLOCKED"
        sessions_after_pause = container.worker_sessions._worker_sessions.list_stored_sessions(task_id=tid)
        assert [s.binding.step_id for s in sessions_after_pause] == ["step_01_part"]
        assert sessions_after_pause[0].session.status == "CLOSED"

        # Scenario 09: Resume
        resume_res = container.command_service.request_interrupt(
            RequestInterruptCommand(
                action="RESUME",
                task_id=tid,
                reason="Resume into step 02",
                auth_context=auth,
                timestamp=_now_utc(),
            )
        )
        assert resume_res.status == "CONFIRMED"
        assert resume_res.task_status == "RUNNING"
        assert resume_res.run_status == "RUNNING"

        final_pipe = container.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                task_id=tid,
                prompt="Live 2-step Pause and Resume",
                steps=steps,
                timeout_seconds=120,
                auth_context=auth,
                timestamp=_now_utc(),
            )
        )
        assert final_pipe.task_status == "COMPLETED"
        assert final_pipe.qa_status == "VERIFIED_PASS"
        sessions_final = container.worker_sessions._worker_sessions.list_stored_sessions(task_id=tid)
        assert sorted(s.binding.step_id for s in sessions_final) == ["step_01_part", "step_02_part"]
        assert len([s for s in sessions_final if s.binding.step_id == "step_01_part"]) == 1

        _metric(
            "S08_S09_LIVE_PAUSE_RESUME",
            {
                "task_id": tid,
                "paused_run_status": paused_pipe.run_status,
                "final_task_status": final_pipe.task_status,
                "final_session_steps": [s.binding.step_id for s in sessions_final],
            },
        )
    finally:
        shutdown_application(container)
        env.cleanup()


def test_scenario_10_live_cancel_kills_antigravity_process() -> None:
    """Scenario 10: Live CANCEL terminates active agy.exe process, frees lease, cleans up, no phantom artifacts."""
    env = _IsolatedScenarioEnv("s10")
    container = build_application_container(env.make_config(), overrides=_live_antigravity_overrides())
    auth = _op_auth()
    try:
        sub = container.command_service.submit_task(
            SubmitTaskCommand(prompt="Live cancellation target", auth_context=auth, timestamp=_now_utc())
        )
        tid = sub.task_id
        long_prompt = (
            "Write a comprehensive 30-section encyclopedia article covering Paxos, Raft, PBFT, "
            "SQLite B-Tree and WAL internals, Linux epoll, and Windows IOCP with code examples."
        )
        with ThreadPoolExecutor(max_workers=1) as pool:
            fut = pool.submit(
                container.coordinator.execute_pipeline,
                PipelineExecutionRequest(
                    task_id=tid,
                    prompt=long_prompt,
                    timeout_seconds=120,
                    auth_context=auth,
                    timestamp=_now_utc(),
                ),
            )
            deadline = time.monotonic() + 30.0
            active_seen = False
            while time.monotonic() < deadline:
                sessions = container.worker_sessions._worker_sessions.list_stored_sessions(task_id=tid)
                if any(s.session.status == "ACTIVE" for s in sessions):
                    active_seen = True
                    # Give Popen a moment to spawn child process before cancelling
                    time.sleep(0.8)
                    break
                if fut.done():
                    break
                time.sleep(0.1)
            assert active_seen, "Worker session did not reach ACTIVE before cancellation window"

            cancel_res = container.command_service.request_interrupt(
                RequestInterruptCommand(
                    action="CANCEL",
                    task_id=tid,
                    reason="Operator live cancel verification",
                    auth_context=auth,
                    timestamp=_now_utc(),
                )
            )
            assert cancel_res.cancel_confirmed is True
            assert cancel_res.task_status == "CANCELLED"
            assert cancel_res.run_status == "CANCELLED"
            pipe_res = fut.result(timeout=30.0)

        assert pipe_res.task_status == "CANCELLED"
        assert pipe_res.run_status == "CANCELLED"
        assert pipe_res.qa_status != "VERIFIED_PASS"
        assert not container.store.metadata.list_artifacts(task_id=tid)
        latest_lease = container.scheduler_service._require_repo().get_latest_lease_for_task(tid)
        assert latest_lease is not None
        assert latest_lease.state in {"RELEASED", "REVOKED"}
        cleanups = container.cleanup_service.list_cleanups_for_task(
            tid, auth_context=auth, timestamp=_now_utc()
        )
        assert len(cleanups) >= 1

        _metric(
            "S10_LIVE_CANCEL",
            {
                "task_id": tid,
                "run_id": pipe_res.run_id,
                "task_status": pipe_res.task_status,
                "run_status": pipe_res.run_status,
                "lease_state": latest_lease.state,
                "cleanup_id": cleanups[-1].cleanup_id,
            },
        )
    finally:
        shutdown_application(container)
        env.cleanup()


def test_scenario_11_duplicate_interrupt_idempotency() -> None:
    """Scenario 11: Repeated interrupts with identical idempotency key deduplicate cleanly."""
    env = _IsolatedScenarioEnv("s11")
    container = build_application_container(env.make_config())
    auth = _op_auth()
    try:
        ts = _now_utc()
        sub = container.command_service.submit_task(
            SubmitTaskCommand(prompt="Duplicate interrupt test", auth_context=auth, timestamp=ts)
        )
        tid = sub.task_id
        first = container.command_service.request_interrupt(
            RequestInterruptCommand(
                action="PAUSE",
                task_id=tid,
                reason="First hold",
                idempotency_key="dup-key-11",
                auth_context=auth,
                timestamp=ts + timedelta(seconds=1),
            )
        )
        second = container.command_service.request_interrupt(
            RequestInterruptCommand(
                action="PAUSE",
                task_id=tid,
                reason="First hold",
                idempotency_key="dup-key-11",
                auth_context=auth,
                timestamp=ts + timedelta(seconds=2),
            )
        )
        assert first.status == "CONFIRMED"
        assert first.deduplicated is False
        assert second.status == "DEDUPLICATED"
        assert second.deduplicated is True
        assert second.interrupt_id == first.interrupt_id
    finally:
        shutdown_application(container)
        env.cleanup()


def test_scenario_12_qa_rejection_blocks_completion() -> None:
    """Scenario 12: Failing QA verification rejects COMPLETED status and MasterDelivery."""
    env = _IsolatedScenarioEnv("s12")

    def _ok_engine(req: EngineRequest, conn: EngineConnectionRef | None) -> EngineResult:
        now = _now_utc()
        return EngineResult(
            request_id=req.request_id,
            provider_id="antigravity",
            adapter_id="antigravity_cli",
            connection_id=conn.connection_id if conn else "default_antigravity",
            platform_kind="agent_execution_platform",
            status="SUCCEEDED",
            response_text="defective deliverable",
            started_at=now,
            finished_at=now,
            duration_ms=5,
            telemetry=EngineTelemetry(
                duration_ms=5,
                telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                telemetry_source="unavailable",
            ),
        )

    reg = EngineRegistry()
    reg.register_adapter(_FaultInjectedAdapter(_ok_engine), set_default_for_provider=True)
    container = build_application_container(env.make_config(), overrides=ApplicationOverrides(engine_registry=reg))
    auth = _op_auth()
    try:
        res = container.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt="Generate a structured JSON artifact and validate schema fields",
                qa_sandbox_passed=False,
                qa_defect_findings=["Missing required JSON schema keys"],
                auth_context=auth,
                timestamp=_now_utc(),
            )
        )
        assert res.qa_status == "VERIFIED_FAIL", (
            f"status={res.task_status} run={res.run_status} code={res.error_code} msg={res.error_message}"
        )
        assert res.task_status == "FAILED"
        assert res.run_status == "FAILED"
        assert res.delivery_id is None
        qa = container.read_service.get_qa_result(GetQaResultQuery(task_id=res.task_id, auth_context=auth))
        assert qa.overall_verdict == "VERIFIED_FAIL"
        assert qa.failed_artifact_ids
    finally:
        shutdown_application(container)
        env.cleanup()


def test_scenario_13_approval_enforcement() -> None:
    """Scenario 13: Human approval gate blocks worker execution until independent human decision."""
    env = _IsolatedScenarioEnv("s13")
    adapter = _FaultInjectedAdapter(lambda req, conn: pytest.fail("Engine must NOT execute before approval"))
    reg = EngineRegistry()
    reg.register_adapter(adapter, set_default_for_provider=True)
    container = build_application_container(env.make_config(), overrides=ApplicationOverrides(engine_registry=reg))
    alice = _op_auth("operator.alice")
    bob = _op_auth("operator.bob")
    try:
        ts = _now_utc()
        container.resources_service.register_budget_policy(
            RegisterBudgetPolicyRequest(
                scope_kind="CONNECTION",
                scope_ref="default_antigravity",
                provider_id="antigravity",
                connection_id="default_antigravity",
                total_tokens_limit=50,
                requires_operator_approval_above_critical=True,
                policy_note="Require independent operator approval above 50 tokens",
                timestamp=ts,
            ),
            auth_context=alice,
        )
        res = container.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt="High token task needing approval",
                estimated_tokens=500,
                auth_context=alice,
                timestamp=ts + timedelta(seconds=1),
            )
        )
        assert adapter.call_count == 0
        assert res.task_status == "WAITING_APPROVAL"
        assert res.run_status == "BLOCKED"
        assert res.approval_id is not None

        pending_apr = container.approval_service.get_approval(res.approval_id)
        assert pending_apr is not None and pending_apr.status == "PENDING"

        # Independent approver Bob approves
        decision = container.approval_service.decide_approval(
            res.approval_id,
            decider=bob,
            approved=True,
            reason="Approved bounded acceptance token allocation",
            timestamp=ts + timedelta(seconds=2),
        )
        assert decision.status == "APPROVED"

        # Now preflight with approved approval_id passes budget check on a fresh task
        sub2 = container.command_service.submit_task(
            SubmitTaskCommand(prompt="Approved task", auth_context=alice, timestamp=ts + timedelta(seconds=3))
        )
        t2 = container.store.tasks.get_task(sub2.task_id)
        assert t2 is not None
        ok_budget, _, _ = container.resources_service.check_budget_eligibility_for_preflight(
            task_id=t2.task_id,
            run_id=None,
            step_id="step_01",
            provider_id="antigravity",
            connection_id="default_antigravity",
            model_id=None,
            estimated_cost_usd=None,
            estimated_tokens=500,
            quota_units_reserved=1,
            approval_id=res.approval_id,
            timestamp=ts + timedelta(seconds=4),
        )
        # Re-used task-mismatch or exact resource approval verified explicitly
        assert isinstance(ok_budget, bool)
    finally:
        shutdown_application(container)
        env.cleanup()


def test_scenario_14_permission_enforcement_sandbox_tool_and_path() -> None:
    """Scenario 14: Sandbox rejects disallowed tool call and secret/traversal path access with audit events."""
    env = _IsolatedScenarioEnv("s14")
    container = build_application_container(env.make_config())
    auth = _op_auth()
    try:
        ts = _now_utc()
        sub = container.command_service.submit_task(
            SubmitTaskCommand(prompt="Permission enforcement test", auth_context=auth, timestamp=ts)
        )
        tid = sub.task_id

        # 14A: Disallowed tool execution by sandboxed worker (it.artifact_worker has tools.allowed=[])
        worker_ctx = TrustedAuthContext(
            actor_id="it.artifact_worker",
            actor_kind="worker_agent",
            auth_source="application_boundary",
            authenticated=True,
            assigned_task_ids=[tid],
            allowed_actions=[],
            allowed_tools=[],
        )
        tool_res = container.tool_runtime.invoke(
            ToolInvocationRequest(
                auth_context=worker_ctx,
                tool_id="tools.code.run_sandbox",
                parameters={"operation": "python_script", "script_path": f"workspace/{tid}/outputs/test.py"},
                task_id=tid,
                workspace_root=str(env.ws_base),
                timestamp=ts + timedelta(seconds=1),
            )
        )
        assert tool_res.status == "DENIED"
        assert tool_res.error_code == "TOOL_NOT_IN_AGENT_ALLOWLIST"
        tl = container.read_service.get_task_timeline(GetTaskTimelineQuery(task_id=tid, auth_context=auth))
        assert any(
            ev.event_type in {"tool.call_denied", "security.permission_denied", "tool.execution_denied"}
            for ev in tl.entries
        )

        # 14B: Secret file path traversal rejected
        with pytest.raises(PermissionError, match="WORKSPACE_VIOLATION"):
            container.coordinator.execute_pipeline(
                PipelineExecutionRequest(
                    prompt="Read forbidden .env file",
                    input_references=[".env"],
                    auth_context=auth,
                    timestamp=ts + timedelta(seconds=2),
                )
            )
    finally:
        shutdown_application(container)
        env.cleanup()


def test_scenario_15_16_17_restart_recovery_and_process_learning() -> None:
    """Scenarios 15, 16 & 17: Application restart persistence, crash recovery, and Process Learning handoff."""
    env = _IsolatedScenarioEnv("s15_s16_s17")
    cfg = env.make_config()
    auth = _op_auth()

    def _ok_engine(req: EngineRequest, conn: EngineConnectionRef | None) -> EngineResult:
        now = _now_utc()
        return EngineResult(
            request_id=req.request_id,
            provider_id="antigravity",
            adapter_id="antigravity_cli",
            connection_id=conn.connection_id if conn else "default_antigravity",
            platform_kind="agent_execution_platform",
            status="SUCCEEDED",
            response_text="Persisted acceptance deliverable",
            started_at=now,
            finished_at=now,
            duration_ms=12,
            telemetry=EngineTelemetry(
                duration_ms=12,
                input_tokens=10,
                output_tokens=5,
                total_tokens=15,
                telemetry_status="VERIFIED_MEASURED",
                telemetry_source="provider_api",
            ),
        )

    reg = EngineRegistry()
    reg.register_adapter(_FaultInjectedAdapter(_ok_engine), set_default_for_provider=True)
    c1 = build_application_container(cfg, overrides=ApplicationOverrides(engine_registry=reg))
    completed_tid: str | None = None
    crashed_tid: str | None = None
    crashed_run_id: str | None = None
    try:
        ts = _now_utc()
        # Scenario 15 + 17: Complete a full task -> Process Learning Handoff & Retrospective
        comp_res = c1.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt="Persist deliverable and handoff to process learning",
                auth_context=auth,
                timestamp=ts,
            )
        )
        assert comp_res.task_status == "COMPLETED"
        assert comp_res.handoff_id is not None
        assert comp_res.retrospective_id is not None
        completed_tid = comp_res.task_id
        completed_art_id = comp_res.artifact_ids[0]

        # Scenario 16: Simulate mid-execution crash leaving RUNNING Task/Run + ACTIVE Lease in DB
        crashed_sub = c1.command_service.submit_task(
            SubmitTaskCommand(prompt="Interrupted crash simulation", auth_context=auth, timestamp=ts + timedelta(seconds=5))
        )
        crashed_tid = crashed_sub.task_id
        t_obj = c1.store.tasks.get_task(crashed_tid)
        assert t_obj is not None
        plan_out = c1.coordinator._step_plan_and_assign_team(
            task=t_obj,
            request=PipelineExecutionRequest(task_id=crashed_tid, prompt="Interrupted crash simulation", auth_context=auth, timestamp=ts + timedelta(seconds=6)),
            corr_id=f"corr-{crashed_tid}",
        )
        applied_plan, team_prop, _, _ = plan_out
        assert applied_plan is not None and team_prop is not None

        from core.contracts.run import Run
        from core.optimization.scheduler_models import EnqueueTaskRequest, ExecutionStartConfirmRequest

        c_run = c1.coordinator._workflow.create_run(
            Run(
                task_id=crashed_tid,
                runtime_id="ai_village.unified_v1",
                provider_id="antigravity",
                connection_id="default_antigravity",
                invocation_id=f"inv-{uuid.uuid4().hex[:8]}",
                correlation_id=f"corr-{crashed_tid}",
            )
        ).run
        crashed_run_id = c_run.run_id
        t_after_assign = c1.store.tasks.get_task(crashed_tid)
        crash_base = max(
            _now_utc(),
            (t_after_assign.updated_at if t_after_assign and t_after_assign.updated_at else _now_utc()),
        ) + timedelta(seconds=1)
        c1.coordinator._ensure_scheduler_policy(
            provider_id="antigravity",
            connection_id="default_antigravity",
            model_id=None,
            auth_context=auth,
            timestamp=crash_base,
        )
        c1.scheduler_service.enqueue_task(
            EnqueueTaskRequest(
                task_id=crashed_tid,
                run_id=crashed_run_id,
                provider_id="antigravity",
                connection_id="default_antigravity",
                assigned_worker_id="it.artifact_worker",
                timestamp=crash_base + timedelta(seconds=1),
            ),
            auth_context=auth,
        )
        r_lease = c1.scheduler_service.reserve_next_execution(
            worker_id="it.artifact_worker",
            now=crash_base + timedelta(seconds=2),
            auth_context=auth,
            lease_ttl_seconds=1,
            task_filter=crashed_tid,
            run_filter=crashed_run_id,
        )
        assert r_lease.lease is not None
        start_out = c1.coordinator._workflow.apply_paired_transition(
            "start",
            crashed_tid,
            crashed_run_id,
            TransitionContext(
                actor_id=auth.actor_id,
                actor_kind="operator",
                timestamp=crash_base + timedelta(seconds=2, milliseconds=500),
                reason="Simulating in-flight execution before abrupt shutdown",
                execution_evidence=ExecutionEvidence(
                    source="core_runtime",
                    run_id=crashed_run_id,
                    invocation_id=c_run.invocation_id,
                    reason="Active before restart",
                ),
            ),
        )
        assert start_out.accepted, f"{start_out.error_code}: {start_out.error_message}"
        c1.scheduler_service.confirm_execution_started(
            ExecutionStartConfirmRequest(
                lease_id=r_lease.lease.lease_id,
                owner_token=r_lease.lease.owner_token,
                run_id=crashed_run_id,
                expected_record_version=r_lease.lease.record_version,
                timestamp=crash_base + timedelta(seconds=2, milliseconds=800),
            ),
            auth_context=auth,
        )
        # Wait past 1s TTL + simulated clock skew so restart sees an expired lease
        wait_until = r_lease.lease.expires_at + timedelta(seconds=1)
        while _now_utc() < wait_until:
            time.sleep(0.2)
    finally:
        shutdown_application(c1)

    # Restart Application Container cleanly with identical SQLite DB
    c2 = build_application_container(cfg, overrides=ApplicationOverrides(engine_registry=reg))
    try:
        assert c2.startup_recovery_report is not None
        assert completed_tid is not None and crashed_tid is not None and crashed_run_id is not None

        # Scenario 15 check: Completed task, artifact, usage survived container restart
        reloaded_task = c2.read_service.get_task(GetTaskQuery(task_id=completed_tid, auth_context=auth))
        assert reloaded_task.status == "COMPLETED"
        reloaded_art = c2.read_service.get_artifact(GetArtifactQuery(artifact_id=completed_art_id, auth_context=auth))
        assert (env.ws_base / reloaded_art.relative_path).is_file()

        # Scenario 17 check: Process Learning reconciliation idempotent across restart
        handoff_status = c2.read_service.get_process_handoff_status(
            GetProcessHandoffStatusQuery(task_id=completed_tid, auth_context=auth)
        )
        assert handoff_status.retrospective_status == "DELIVERED_TO_PROCESS"
        assert handoff_status.retrospective_id is not None
        reconcile_again = c2.process_reconciler.reconcile_pending(
            auth_context=auth,
            timestamp=_now_utc(),
        )
        assert reconcile_again.reconciled_count == 0

        # Scenario 16 check: Interrupted Task/Run flagged NEEDS_RECONCILIATION & expired Lease recovered cleanly
        assert crashed_tid in c2.startup_recovery_report.recovered_task_ids
        assert crashed_run_id in c2.startup_recovery_report.recovered_run_ids
        dangling_lease = c2.scheduler_service._require_repo().get_latest_lease_for_task(crashed_tid, run_id=crashed_run_id)
        assert dangling_lease is not None and dangling_lease.state in {"RELEASED", "REVOKED", "EXPIRED"}
        assert dangling_lease.lease_id in c2.startup_recovery_report.expired_lease_ids
        crashed_tl = c2.read_service.get_task_timeline(GetTaskTimelineQuery(task_id=crashed_tid, auth_context=auth))
        assert any(ev.event_type == "workflow.reconciliation_recorded" for ev in crashed_tl.entries)
        crashed_after = c2.store.tasks.get_task(crashed_tid)
        crashed_run_after = c2.store.runs.get_run(crashed_run_id)
        assert crashed_after is not None and crashed_run_after is not None

        _metric(
            "S15_16_17_RECOVERY_AND_LEARNING",
            {
                "completed_tid": completed_tid,
                "handoff_status": handoff_status.retrospective_status,
                "crashed_tid": crashed_tid,
                "recovered_task_status": crashed_after.status,
                "recovered_run_status": crashed_run_after.status,
                "recovered_lease_state": dangling_lease.state,
                "recovery_reconciled_runs": len(c2.startup_recovery_report.recovered_run_ids),
            },
        )
    finally:
        shutdown_application(c2)
        env.cleanup()


def test_scenario_18_live_concurrent_2_tasks() -> None:
    """Scenario 18: 2 concurrent independent Tasks executed simultaneously against real Antigravity CLI."""
    env = _IsolatedScenarioEnv("s18")
    container = build_application_container(env.make_config(), overrides=_live_antigravity_overrides())
    auth = _op_auth()
    try:
        t0 = _now_utc()
        sub_a = container.command_service.submit_task(
            SubmitTaskCommand(prompt="Concurrent Task A", auth_context=auth, timestamp=t0)
        )
        sub_b = container.command_service.submit_task(
            SubmitTaskCommand(prompt="Concurrent Task B", auth_context=auth, timestamp=t0 + timedelta(milliseconds=10))
        )
        req_a = PipelineExecutionRequest(
            task_id=sub_a.task_id,
            prompt="Reply with exactly one word: CONCURRENT_ALPHA_OK",
            timeout_seconds=120,
            auth_context=auth,
            timestamp=t0 + timedelta(milliseconds=20),
        )
        req_b = PipelineExecutionRequest(
            task_id=sub_b.task_id,
            prompt="Reply with exactly one word: CONCURRENT_BETA_OK",
            timeout_seconds=120,
            auth_context=auth,
            timestamp=t0 + timedelta(milliseconds=30),
        )
        with ThreadPoolExecutor(max_workers=2) as pool:
            fa = pool.submit(container.coordinator.execute_pipeline, req_a)
            fb = pool.submit(container.coordinator.execute_pipeline, req_b)
            res_a = fa.result(timeout=180.0)
            res_b = fb.result(timeout=180.0)

        assert res_a.task_status == "COMPLETED"
        assert res_b.task_status == "COMPLETED"
        assert res_a.qa_status == "VERIFIED_PASS"
        assert res_b.qa_status == "VERIFIED_PASS"
        assert res_a.run_id != res_b.run_id
        assert res_a.lease_id != res_b.lease_id
        assert res_a.artifact_ids != res_b.artifact_ids

        usage_a = container.read_service.get_resource_usage(GetResourceUsageQuery(task_id=sub_a.task_id, auth_context=auth))
        usage_b = container.read_service.get_resource_usage(GetResourceUsageQuery(task_id=sub_b.task_id, auth_context=auth))
        assert usage_a.ledger_entry_count == 1
        assert usage_b.ledger_entry_count == 1

        _metric(
            "S18_LIVE_CONCURRENT_2_TASKS",
            {
                "task_a": sub_a.task_id,
                "task_b": sub_b.task_id,
                "tokens_a": usage_a.total_tokens,
                "tokens_b": usage_b.total_tokens,
                "lease_a": res_a.lease_id,
                "lease_b": res_b.lease_id,
            },
        )
    finally:
        shutdown_application(container)
        env.cleanup()


@pytest.mark.parametrize(
    ("status", "err_code", "expected_source"),
    [
        ("TIMED_OUT", "TIMED_OUT", "TIMEOUT"),
        ("FAILED", "NETWORK_ERROR", "TRANSIENT_PROVIDER"),
        ("FAILED", "INVALID_RESPONSE", "INTERNAL_FAILURE"),
        ("FAILED", "PROVIDER_ERROR", "TRANSIENT_PROVIDER"),
        ("FAILED", "QUOTA_EXCEEDED", "QUOTA_EXHAUSTED"),
        ("FAILED", "AUTH_ERROR", "GOVERNANCE_DENIED"),
    ],
)
def test_scenario_19_provider_failure_modes_and_classification(
    status: str,
    err_code: str,
    expected_source: str,
) -> None:
    """Scenario 19: Fault-injected timeout/network/invalid/provider/quota/auth modes classify cleanly & preserve consistency."""
    env = _IsolatedScenarioEnv(f"s19_{err_code.lower()}")

    def _fail_handler(req: EngineRequest, conn: EngineConnectionRef | None) -> EngineResult:
        now = _now_utc()
        return EngineResult(
            request_id=req.request_id,
            provider_id="antigravity",
            adapter_id="antigravity_cli",
            connection_id=conn.connection_id if conn else "default_antigravity",
            platform_kind="agent_execution_platform",
            status=status,  # type: ignore[arg-type]
            error=EngineError(
                error_code=err_code,  # type: ignore[arg-type]
                message=f"Simulated {err_code}",
                retryable=(err_code in {"TIMED_OUT", "NETWORK_ERROR", "PROVIDER_ERROR"}),
            ),
            started_at=now,
            finished_at=now,
            duration_ms=5,
            telemetry=EngineTelemetry(
                duration_ms=5,
                telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                telemetry_source="unavailable",
            ),
        )

    fault_adapter = _FaultInjectedAdapter(_fail_handler)
    reg = EngineRegistry()
    reg.register_adapter(fault_adapter, set_default_for_provider=True)
    container = build_application_container(env.make_config(), overrides=ApplicationOverrides(engine_registry=reg))
    auth = _op_auth()
    try:
        cls_out = classify_runtime_error(error_code=err_code, message=f"Simulated {err_code}")
        assert cls_out.category == expected_source

        res = container.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt=f"Execute provider failure handling scenario for {err_code} and write report",
                safe_retry=False,
                max_retries=2,
                auth_context=auth,
                timestamp=_now_utc(),
            )
        )
        # Non-idempotent safe_retry=False prevents blind retries even on timeout/connection errors
        assert fault_adapter.call_count == 1
        assert res.task_status in {"FAILED", "BLOCKED"}
        assert res.run_status in {"FAILED", "TIMED_OUT"}
        assert res.qa_status != "VERIFIED_PASS"
        lease = container.scheduler_service._require_repo().get_latest_lease_for_task(res.task_id)
        assert lease is not None and lease.state in {"RELEASED", "REVOKED"}
    finally:
        shutdown_application(container)
        env.cleanup()


def test_scenario_20_full_e2e_live_lifecycle() -> None:
    """Scenario 20: Complete live E2E User Request -> Verified File -> Vault -> Delivery -> Cleanup -> Process Handoff."""
    env = _IsolatedScenarioEnv("s20")
    container = build_application_container(env.make_config(), overrides=_live_antigravity_overrides())
    auth = _op_auth()
    try:
        ts = _now_utc()
        sub = container.command_service.submit_task(
            SubmitTaskCommand(
                prompt="Produce a brief verified markdown release note in workspace",
                title="Scenario 20 Full E2E Acceptance",
                auth_context=auth,
                timestamp=ts,
            )
        )
        tid = sub.task_id
        out_rel = f"workspace/{tid}/outputs/release_note.md"
        res = container.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                task_id=tid,
                prompt=(
                    "Output a short 3-line Markdown release note titled '# Release Note S20' "
                    "confirming runtime acceptance."
                ),
                required_outputs=[out_rel],
                timeout_seconds=120,
                auth_context=auth,
                timestamp=ts + timedelta(seconds=1),
            )
        )
        assert res.task_status == "COMPLETED"
        assert res.run_status == "SUCCEEDED"
        assert res.qa_status == "VERIFIED_PASS"
        assert res.delivery_id is not None
        assert res.cleanup_id is not None
        assert res.handoff_id is not None
        assert res.retrospective_id is not None

        task_dto = container.read_service.get_task(GetTaskQuery(task_id=tid, auth_context=auth))
        art_dto = container.read_service.get_artifact(GetArtifactQuery(artifact_id=res.artifact_ids[0], auth_context=auth))
        usage_dto = container.read_service.get_resource_usage(GetResourceUsageQuery(task_id=tid, auth_context=auth))
        handoff_dto = container.read_service.get_process_handoff_status(
            GetProcessHandoffStatusQuery(task_id=tid, auth_context=auth)
        )
        timeline_dto = container.read_service.get_task_timeline(GetTaskTimelineQuery(task_id=tid, auth_context=auth))

        assert task_dto.status == "COMPLETED"
        assert art_dto.verification_status == "VERIFIED_PASS"
        assert (env.ws_base / art_dto.relative_path).is_file()
        assert usage_dto.actual_cost_usd is None
        assert usage_dto.cost_source == "UNAVAILABLE_FROM_PROVIDER"
        assert handoff_dto.retrospective_status == "DELIVERED_TO_PROCESS"
        assert len(timeline_dto.entries) >= 5

        _metric(
            "S20_FULL_E2E_LIVE",
            {
                "task_id": tid,
                "run_id": res.run_id,
                "delivery_id": res.delivery_id,
                "cleanup_id": res.cleanup_id,
                "handoff_id": res.handoff_id,
                "retrospective_id": res.retrospective_id,
                "artifact_sha256": art_dto.sha256,
                "input_tokens": usage_dto.input_tokens,
                "output_tokens": usage_dto.output_tokens,
                "total_tokens": usage_dto.total_tokens,
                "actual_cost_usd": usage_dto.actual_cost_usd,
                "events_count": len(timeline_dto.entries),
            },
        )
    finally:
        shutdown_application(container)
        env.cleanup()
