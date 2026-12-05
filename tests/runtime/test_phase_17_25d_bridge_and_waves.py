"""Verification suite for Batch 0-2: Workspace isolation, Skill Bridge, R1 23-agent roster, 3-phase waves, auto-plan/meeting, DeliverableBundle, and full-bleed 2.5D UI."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import socket
import tempfile
import threading
import time
from typing import Callable

from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright
import pytest
import uvicorn

from api.app import create_api_app
from api.auth import LocalPolicyAuthResolver
from api.bootstrap import ApplicationOverrides, build_application_container, shutdown_application
from core.agents.manifest import AgentManifest
from core.governance.models import TrustedAuthContext
from core.orchestration.planning_models import MasterWorkPlan, PlanRoutingProposal, PlanStepSpec
from core.runtime.container_contracts import ApplicationConfig, default_workspace_root
from core.runtime.contracts_app import SubmitTaskCommand
from core.runtime.pipeline import PipelineExecutionRequest
from engines.antigravity.sessions import build_ephemeral_deny_settings
from engines.antigravity.skill_bridge import (
    SENSITIVE_MCP_DENY_RULES,
    AntigravitySkillBridge,
    load_r1_specialist_manifests,
)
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
UI_DIST_DIR = REPO_ROOT / "ui" / "dist"


def _op_auth() -> TrustedAuthContext:
    return TrustedAuthContext(
        actor_id="operator.alice",
        actor_kind="human_operator",
        auth_source="operator_session",
        authenticated=True,
        allowed_actions=["*"],
        allowed_tools=["*"],
    )


def _utc(minute: int = 0, sec: int = 0) -> datetime:
    return datetime(2026, 12, 5, 1, minute, sec, tzinfo=timezone.utc)


class _WaveAndPlanTestAdapter(EngineAdapter):
    """Thread-safe fake EngineAdapter verifying wave concurrency, auto-plan JSON, fallback, and cancel."""

    def __init__(self, *, plan_json_text: str | None = None, slow_parallel_barrier: bool = False) -> None:
        self.plan_json_text = plan_json_text
        self.slow_parallel_barrier = slow_parallel_barrier
        self.lock = threading.Lock()
        self.active_calls = 0
        self.max_parallel_observed = 0
        self.prompts_seen: list[str] = []
        self.started_event = threading.Event()
        self.cancelled_observed = threading.Event()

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

    def execute_cancellable(
        self,
        request: EngineRequest,
        *,
        connection: EngineConnectionRef | None = None,
        on_event: Callable[[EngineEvent], None] | None = None,
        cancel_event: threading.Event | None = None,
        on_cancel_controller=None,
    ) -> EngineResult:
        with self.lock:
            self.prompts_seen.append(request.prompt)
            self.active_calls += 1
            if self.active_calls > self.max_parallel_observed:
                self.max_parallel_observed = self.active_calls

        try:
            now = datetime.now(timezone.utc)
            if request.metadata.get("stage") == "master_planning":
                text = self.plan_json_text if self.plan_json_text is not None else "non-json prose fallback"
                return EngineResult(
                    request_id=request.request_id,
                    provider_id="antigravity",
                    adapter_id="antigravity_cli",
                    connection_id="default_antigravity",
                    platform_kind="agent_execution_platform",
                    status="SUCCEEDED",
                    response_text=text,
                    started_at=now,
                    finished_at=now,
                    duration_ms=5,
                    telemetry=EngineTelemetry(
                        duration_ms=5,
                        telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                        telemetry_source="unavailable",
                    ),
                )

            if self.slow_parallel_barrier:
                self.started_event.set()
                deadline = time.monotonic() + 0.35
                while time.monotonic() < deadline:
                    if cancel_event is not None and cancel_event.is_set():
                        self.cancelled_observed.set()
                        fin = datetime.now(timezone.utc)
                        return EngineResult(
                            request_id=request.request_id,
                            provider_id="antigravity",
                            adapter_id="antigravity_cli",
                            connection_id="default_antigravity",
                            platform_kind="agent_execution_platform",
                            status="CANCELLED",
                            started_at=now,
                            finished_at=fin,
                            duration_ms=20,
                            telemetry=EngineTelemetry(
                                duration_ms=20,
                                telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                                telemetry_source="unavailable",
                            ),
                        )
                    time.sleep(0.01)

            if on_event is not None:
                on_event(
                    EngineEvent(
                        event_id=f"ev_{threading.get_ident()}",
                        sequence_number=1,
                        timestamp=datetime.now(timezone.utc),
                        provider_id="antigravity",
                        event_type="text_delta",
                        source="provider",
                        status="IN_PROGRESS",
                        text_delta="step progress chunk",
                    )
                )

            fin = datetime.now(timezone.utc)
            return EngineResult(
                request_id=request.request_id,
                provider_id="antigravity",
                adapter_id="antigravity_cli",
                connection_id="default_antigravity",
                platform_kind="agent_execution_platform",
                status="SUCCEEDED",
                response_text=f"Executed cleanly by {request.metadata.get('agent_id')}",
                started_at=now,
                finished_at=fin,
                duration_ms=12,
                telemetry=EngineTelemetry(
                    duration_ms=12,
                    telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                    telemetry_source="unavailable",
                ),
            )
        finally:
            with self.lock:
                self.active_calls -= 1

    def execute(self, request: EngineRequest, *, connection=None, on_event=None) -> EngineResult:
        return self.execute_cancellable(request, connection=connection, on_event=on_event)


def _make_cfg(tmp_path: Path, *, seed_r1: bool = True) -> ApplicationConfig:
    rt = tmp_path / "runtime"
    return ApplicationConfig(
        db_path=rt / "ai_village.db",
        workspace_root=tmp_path / "workspaces",
        output_root=tmp_path / "output",
        managed_temp_root=rt / "tmp",
        runtime_dir=rt,
        agents_dir=REPO_ROOT / "agents",
        seed_r1_specialists=seed_r1,
        enable_startup_recovery=True,
    )


def test_default_workspace_root_outside_repo_and_temp(monkeypatch: pytest.MonkeyPatch) -> None:
    """Production default workspace_root sits outside REPO_ROOT and OS temp dir."""
    monkeypatch.delenv("AI_VILLAGE_WORKSPACE_ROOT", raising=False)
    resolved = default_workspace_root().resolve()
    assert not resolved.is_relative_to(REPO_ROOT.resolve())
    assert not resolved.is_relative_to(Path(tempfile.gettempdir()).resolve())


def test_skill_bridge_slot_isolation_and_mcp_deny_gating(tmp_path: Path) -> None:
    """AntigravitySkillBridge projects role skills without .git and gates sensitive MCPs by default."""
    host_skills = tmp_path / "host_skills"
    (host_skills / "deep-research").mkdir(parents=True)
    (host_skills / "deep-research" / "SKILL.md").write_text("# Deep Research\n", encoding="utf-8")
    (host_skills / "codebase-investigator").mkdir(parents=True)
    (host_skills / "codebase-investigator" / "SKILL.md").write_text("# Investigator\n", encoding="utf-8")

    bridge = AntigravitySkillBridge(host_skill_roots=[host_skills])
    slot = tmp_path / "slot_marketing"
    prep = bridge.prepare_slot_workspace(
        slot,
        agent_id="marketing.data_analyst",
        department="marketing",
    )
    assert not (slot / ".git").exists()
    assert (slot / ".agents" / "skills" / "deep-research" / "SKILL.md").is_file()
    assert not (slot / ".agents" / "skills" / "codebase-investigator").exists()
    assert "mcp(computer-control/*)" in prep.deny_rules
    assert "mcp(canva_canva/*)" in prep.deny_rules

    settings = build_ephemeral_deny_settings(
        [tmp_path / "other_slot"],
        deny_shell_commands=True,
        extra_deny_rules=prep.deny_rules,
    )
    deny_list = settings["permissions"]["deny"]
    assert "command(*)" in deny_list
    for rule in SENSITIVE_MCP_DENY_RULES:
        assert rule in deny_list

    # Approving a single MCP removes only that MCP from deny rules
    unlocked = bridge.prepare_slot_workspace(
        slot,
        agent_id="marketing.data_analyst",
        department="marketing",
        approved_mcps=["canva_canva"],
    )
    assert "mcp(canva_canva/*)" not in unlocked.deny_rules
    assert "mcp(computer-control/*)" in unlocked.deny_rules


def test_r1_23_agent_roster_seeded_without_touching_static_manifests(tmp_path: Path) -> None:
    """Bootstrap seeds 13 R1 specialists alongside 10 static agent.yaml -> 23 total active agents."""
    raw_specialists = load_r1_specialist_manifests()
    assert len(raw_specialists) == 13
    for item in raw_specialists:
        parsed = AgentManifest.model_validate(item)
        assert parsed.tools.allowed == []
        assert parsed.skills.allowed == []

    static_yamls = [p for p in (REPO_ROOT / "agents").rglob("agent.yaml") if "departments" not in p.parts]
    assert len(static_yamls) == 10

    container = build_application_container(_make_cfg(tmp_path, seed_r1=True), now=_utc())
    try:
        all_agents = container.agent_registry.list_agents(include_disabled=True)
        assert len(all_agents) == 23
        by_dept: dict[str, int] = {}
        for rec in all_agents:
            if rec.manifest.system_role == "worker":
                by_dept[rec.manifest.department] = by_dept.get(rec.manifest.department, 0) + 1
        assert len(by_dept) == 9
        assert all(cnt >= 2 for cnt in by_dept.values())
    finally:
        shutdown_application(container)


def test_topological_layers_groups_parallel_waves() -> None:
    """MasterWorkPlan.topological_layers groups independent roots together before dependent steps."""
    plan = MasterWorkPlan(
        task_id="task_wave01",
        goal_summary="Parallel fan-out then synthesis",
        steps=[
            PlanStepSpec(
                step_id="step_01_research",
                order=0,
                title="Research branch",
                description="Branch A",
                required_capabilities=["research_synthesis"],
                expected_outputs=["workspace/task_wave01/outputs/a.md"],
                acceptance_criteria=["a.md exists"],
            ),
            PlanStepSpec(
                step_id="step_02_design",
                order=1,
                title="Design branch",
                description="Branch B",
                required_capabilities=["ui_design"],
                expected_outputs=["workspace/task_wave01/outputs/b.md"],
                acceptance_criteria=["b.md exists"],
            ),
            PlanStepSpec(
                step_id="step_03_merge",
                order=2,
                title="Merge step",
                description="Combine A and B",
                depends_on=["step_01_research", "step_02_design"],
                required_capabilities=["qa_verification"],
                expected_outputs=["workspace/task_wave01/outputs/final.md"],
                acceptance_criteria=["final.md exists"],
            ),
        ],
        acceptance_criteria=["All outputs verified"],
        routing_proposal=PlanRoutingProposal(
            engine_id="antigravity",
            provider_id="antigravity",
            routing_reason="Wave test",
        ),
        created_at=_utc(),
    )
    layers = plan.topological_layers()
    assert [[s.step_id for s in layer] for layer in layers] == [
        ["step_01_research", "step_02_design"],
        ["step_03_merge"],
    ]


def test_wave_parallel_auto_plan_auto_meeting_and_deliverable_bundle(tmp_path: Path) -> None:
    """Verify auto_plan multi-agent wave execution, concurrent thread execution, auto-meeting, and DeliverableBundle HTTP."""
    plan_json = json.dumps(
        {
            "status": "VALIDATED",
            "goal_summary": "Research data and craft copy then verify QA",
            "assumptions": ["Local workspace isolation"],
            "missing_information": [],
            "steps": [
                {
                    "step_id": "step_research",
                    "order": 0,
                    "title": "Market & Data Brief",
                    "description": "Synthesize data points inside task workspace.",
                    "depends_on": [],
                    "required_capabilities": ["data_analysis"],
                    "input_formats": ["text"],
                    "output_formats": ["workspace_file_artifact"],
                    "expected_inputs": [],
                    "expected_outputs": ["workspace/{task_id}/outputs/research.md"],
                    "allowed_read_paths": [],
                    "allowed_write_paths": ["workspace/{task_id}/outputs/research.md"],
                    "required_tools": [],
                    "acceptance_criteria": ["research.md non-empty"],
                    "proposed_agent_ids": ["marketing.data_analyst"],
                    "requires_human_approval": False,
                },
                {
                    "step_id": "step_copy",
                    "order": 1,
                    "title": "UI Spec & Copy",
                    "description": "Draft UI layout and copy inside task workspace.",
                    "depends_on": [],
                    "required_capabilities": ["ui_design"],
                    "input_formats": ["text"],
                    "output_formats": ["workspace_file_artifact"],
                    "expected_inputs": [],
                    "expected_outputs": ["workspace/{task_id}/outputs/design.md"],
                    "allowed_read_paths": [],
                    "allowed_write_paths": ["workspace/{task_id}/outputs/design.md"],
                    "required_tools": [],
                    "acceptance_criteria": ["design.md non-empty"],
                    "proposed_agent_ids": ["service.ui_designer"],
                    "requires_human_approval": False,
                },
                {
                    "step_id": "step_qa",
                    "order": 2,
                    "title": "Security & Quality Review",
                    "description": "Verify combined research and design deliverables.",
                    "depends_on": ["step_research", "step_copy"],
                    "required_capabilities": ["security_audit"],
                    "input_formats": ["text"],
                    "output_formats": ["workspace_file_artifact"],
                    "expected_inputs": [],
                    "expected_outputs": ["workspace/{task_id}/outputs/final.md"],
                    "allowed_read_paths": [
                        "workspace/{task_id}/outputs/research.md",
                        "workspace/{task_id}/outputs/design.md",
                    ],
                    "allowed_write_paths": ["workspace/{task_id}/outputs/final.md"],
                    "required_tools": [],
                    "acceptance_criteria": ["final.md verified"],
                    "proposed_agent_ids": ["qa.security_auditor"],
                    "requires_human_approval": False,
                },
            ],
            "acceptance_criteria": ["All 3 artifacts delivered and verified"],
            "routing_proposal": {
                "engine_id": "antigravity",
                "provider_id": "antigravity",
                "data_residency_policy": "cloud_allowed",
                "routing_reason": "Multi-department wave routing",
            },
        }
    )

    adapter = _WaveAndPlanTestAdapter(plan_json_text=plan_json, slow_parallel_barrier=True)
    reg = EngineRegistry()
    reg.register_adapter(adapter, set_default_for_provider=True)

    container = build_application_container(
        _make_cfg(tmp_path, seed_r1=True),
        overrides=ApplicationOverrides(engine_registry=reg),
        now=_utc(),
    )
    app = create_api_app(
        container,
        auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.alice"),
        owns_container=False,
    )
    try:
        res = container.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt="Analyze market metrics, draft UI layout, and verify deliverables cleanly",
                title="Auto Wave & Meeting Task",
                auto_plan=True,
                auto_meeting=True,
                auth_context=_op_auth(),
                timestamp=_utc(1),
            )
        )
        assert res.task_status == "COMPLETED", f"failed code={res.error_code} msg={res.error_message} steps={res.step_results}"
        assert res.qa_status == "VERIFIED_PASS"
        assert len(res.artifact_ids) == 3
        assert adapter.max_parallel_observed >= 2, "Wave 1 (research + copy) must run concurrently"

        meetings = container.store.collaboration.list_meetings(task_id=res.task_id)
        assert len(meetings) == 1
        decisions = container.store.collaboration.list_decisions(meeting_id=meetings[0].meeting.meeting_id)
        assert len(decisions) == 1
        assert "3 step(s)" in decisions[0].decision_summary

        client = TestClient(app)
        bundle_resp = client.get(f"/api/v1/tasks/{res.task_id}/deliverables")
        assert bundle_resp.status_code == 200, bundle_resp.text
        bundle = bundle_resp.json()
        assert bundle["task_id"] == res.task_id
        assert bundle["qa_status"] == "VERIFIED_PASS"
        assert len(bundle["artifacts"]) == 3
        assert bundle["meeting_decision_summary"]
        assert bundle["artifacts"][0]["download_url"].startswith("/api/v1/artifacts/")

        # Also verify fallback to deterministic_planner when auto_plan returns non-JSON prose
        fallback_adapter = _WaveAndPlanTestAdapter(plan_json_text="Sorry, plain prose response")
        reg2 = EngineRegistry()
        reg2.register_adapter(fallback_adapter, set_default_for_provider=True)
        c2 = build_application_container(
            _make_cfg(tmp_path / "fallback", seed_r1=True),
            overrides=ApplicationOverrides(engine_registry=reg2),
            now=_utc(2),
        )
        try:
            fb_res = c2.coordinator.execute_pipeline(
                PipelineExecutionRequest(
                    prompt="Produce single fallback brief cleanly without stalling",
                    title="Auto Fallback Task",
                    auto_plan=True,
                    auth_context=_op_auth(),
                    timestamp=_utc(3),
                )
            )
            assert fb_res.task_status == "COMPLETED"
            assert len(fb_res.artifact_ids) >= 1
        finally:
            shutdown_application(c2)
    finally:
        shutdown_application(container)


def test_auto_plan_normalizes_non_outputs_work_paths_to_manifest_bounds(tmp_path: Path) -> None:
    """Engine plans emitting workspace/{task_id}/work/... are safely normalized into outputs/ without WORKSPACE_VIOLATION."""
    plan_json = json.dumps(
        {
            "status": "VALIDATED",
            "goal_summary": "Evaluate rebuild feasibility across IT and QA",
            "assumptions": [],
            "missing_information": [],
            "steps": [
                {
                    "step_id": "step_assess_it",
                    "order": 0,
                    "title": "Assess technical feasibility",
                    "description": "Evaluate architecture and constraints.",
                    "depends_on": [],
                    "required_capabilities": ["backend_architecture"],
                    "input_formats": ["text"],
                    "output_formats": ["workspace_file_artifact"],
                    "expected_inputs": [],
                    "expected_outputs": ["workspace/{task_id}/work/technical_feasibility.md"],
                    "allowed_read_paths": [],
                    "allowed_write_paths": ["workspace/{task_id}/work/technical_feasibility.md"],
                    "required_tools": [],
                    "acceptance_criteria": ["Report generated"],
                    "proposed_agent_ids": ["it.backend_architect"],
                    "requires_human_approval": False,
                },
                {
                    "step_id": "step_synthesize_doc",
                    "order": 1,
                    "title": "Synthesize Vietnamese answer",
                    "description": "Combine findings into final report.",
                    "depends_on": ["step_assess_it"],
                    "required_capabilities": ["document_synthesis"],
                    "input_formats": ["text"],
                    "output_formats": ["workspace_file_artifact"],
                    "expected_inputs": ["workspace/{task_id}/work/technical_feasibility.md"],
                    "expected_outputs": ["workspace/{task_id}/outputs/final_answer.md"],
                    "allowed_read_paths": ["workspace/{task_id}/work/technical_feasibility.md"],
                    "allowed_write_paths": ["workspace/{task_id}/outputs/final_answer.md"],
                    "required_tools": [],
                    "acceptance_criteria": ["Final answer complete"],
                    "proposed_agent_ids": ["service.doc_intelligence"],
                    "requires_human_approval": False,
                },
            ],
            "acceptance_criteria": ["All steps pass QA"],
            "routing_proposal": {"engine_id": "antigravity", "provider_id": "antigravity", "routing_reason": "test"},
        }
    )

    adapter = _WaveAndPlanTestAdapter(plan_json_text=plan_json)
    reg = EngineRegistry()
    reg.register_adapter(adapter, set_default_for_provider=True)
    container = build_application_container(
        _make_cfg(tmp_path, seed_r1=True),
        overrides=ApplicationOverrides(engine_registry=reg),
        now=_utc(),
    )
    try:
        res = container.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt="Hỏi: nếu bây giờ giao cho bạn xây dựng lại văn phòng thì có làm được không?",
                title="Feasibility Check",
                auto_plan=True,
                orchestration_mode="team",
                auth_context=_op_auth(),
                timestamp=_utc(5),
            )
        )
        assert res.task_status == "COMPLETED", f"Unexpected fail: {res.error_code} {res.error_message}"
        assert res.qa_status == "VERIFIED_PASS"
        plan = container.store.plans.get_active_plan_for_task(res.task_id)
        assert plan is not None
        assert plan.plan.steps[0].allowed_write_paths == [f"workspace/{res.task_id}/outputs/technical_feasibility.md"]
        assert plan.plan.steps[1].allowed_read_paths == [f"workspace/{res.task_id}/outputs/technical_feasibility.md"]
    finally:
        shutdown_application(container)


def test_wave_parallel_cancel_interrupt_terminates_active_handles(tmp_path: Path) -> None:
    """CANCEL interrupt terminates all concurrently running handles in a wave cleanly."""
    from core.runtime.contracts_app import RequestInterruptCommand

    plan_json = json.dumps(
        {
            "status": "VALIDATED",
            "goal_summary": "Two parallel steps cancelled mid-flight",
            "assumptions": [],
            "missing_information": [],
            "steps": [
                {
                    "step_id": "step_p1",
                    "order": 0,
                    "title": "Parallel 1",
                    "description": "Branch 1",
                    "depends_on": [],
                    "required_capabilities": ["data_analysis"],
                    "input_formats": ["text"],
                    "output_formats": ["workspace_file_artifact"],
                    "expected_inputs": [],
                    "expected_outputs": ["workspace/{task_id}/outputs/p1.md"],
                    "allowed_read_paths": [],
                    "allowed_write_paths": ["workspace/{task_id}/outputs/p1.md"],
                    "required_tools": [],
                    "acceptance_criteria": ["p1.md exists"],
                    "proposed_agent_ids": ["marketing.data_analyst"],
                    "requires_human_approval": False,
                },
                {
                    "step_id": "step_p2",
                    "order": 1,
                    "title": "Parallel 2",
                    "description": "Branch 2",
                    "depends_on": [],
                    "required_capabilities": ["ui_design"],
                    "input_formats": ["text"],
                    "output_formats": ["workspace_file_artifact"],
                    "expected_inputs": [],
                    "expected_outputs": ["workspace/{task_id}/outputs/p2.md"],
                    "allowed_read_paths": [],
                    "allowed_write_paths": ["workspace/{task_id}/outputs/p2.md"],
                    "required_tools": [],
                    "acceptance_criteria": ["p2.md exists"],
                    "proposed_agent_ids": ["service.ui_designer"],
                    "requires_human_approval": False,
                },
            ],
            "acceptance_criteria": ["Wave cancelled cleanly"],
            "routing_proposal": {"engine_id": "antigravity", "provider_id": "antigravity", "routing_reason": "Cancel test"},
        }
    )

    adapter = _WaveAndPlanTestAdapter(plan_json_text=plan_json, slow_parallel_barrier=True)
    reg = EngineRegistry()
    reg.register_adapter(adapter, set_default_for_provider=True)
    container = build_application_container(
        _make_cfg(tmp_path, seed_r1=True),
        overrides=ApplicationOverrides(engine_registry=reg),
        now=_utc(),
    )
    try:
        sub = container.command_service.submit_task(
            SubmitTaskCommand(prompt="Run two slow branches", auth_context=_op_auth(), timestamp=_utc(4))
        )
        out_holder: list[Any] = []

        def _run_bg() -> None:
            res = container.coordinator.execute_pipeline(
                PipelineExecutionRequest(
                    task_id=sub.task_id,
                    prompt="Run two slow branches",
                    auto_plan=True,
                    auth_context=_op_auth(),
                    timestamp=_utc(4, 1),
                )
            )
            out_holder.append(res)

        worker_thread = threading.Thread(target=_run_bg, daemon=True)
        worker_thread.start()
        assert adapter.started_event.wait(timeout=5.0), "Parallel wave did not enter engine adapter"

        cancel_res = container.command_service.request_interrupt(
            RequestInterruptCommand(
                action="CANCEL",
                task_id=sub.task_id,
                reason="Test wave cancel",
                auth_context=_op_auth(),
                timestamp=_utc(4, 5),
            )
        )
        assert cancel_res.cancel_confirmed is True
        worker_thread.join(timeout=10.0)
        assert not worker_thread.is_alive()
        assert adapter.cancelled_observed.is_set()
        assert out_holder and out_holder[0].task_status == "CANCELLED"
    finally:
        shutdown_application(container)


def test_full_bleed_25d_default_route_desktop_and_mobile_layout(tmp_path: Path) -> None:
    """Verify empty hash defaults to full-bleed #/village with 360x780 & 1440x900 zero overflow."""
    adapter = _WaveAndPlanTestAdapter(plan_json_text="plain text")
    reg = EngineRegistry()
    reg.register_adapter(adapter, set_default_for_provider=True)
    container = build_application_container(
        _make_cfg(tmp_path, seed_r1=True),
        overrides=ApplicationOverrides(engine_registry=reg),
        now=_utc(),
    )
    app = create_api_app(
        container,
        auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.alice"),
        static_ui_dir=UI_DIST_DIR,
        owns_container=False,
    )
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        port = int(s.getsockname()[1])
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    th = threading.Thread(target=srv.run, daemon=True)
    th.start()
    base_url = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        try:
            import urllib.request

            with urllib.request.urlopen(f"{base_url}/api/v1/health", timeout=1.0) as r:
                if r.status == 200:
                    break
        except Exception:
            time.sleep(0.1)

    page_errors: list[str] = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            # Empty root path defaults cleanly to Simplified 3-Zone #/workspace
            page.goto(f"{base_url}/", wait_until="domcontentloaded")
            page.get_by_role("heading", name="AI-Village Workspace").wait_for(timeout=15000)
            assert "#/workspace" in page.url
            assert page.locator(".nav-item").count() == 3

            # Explicit #/village renders full-bleed 2.5D stage cleanly
            page.goto(f"{base_url}/#/village", wait_until="domcontentloaded")
            page.locator("[data-component-id='mc.village_3d']").wait_for(timeout=15000)
            assert "#/village" in page.url
            assert page.locator(".mc-sidebar").count() == 0
            assert page.locator(".mc-topbar").count() == 0
            page.get_by_text("Nhân sự: 0 / 23").wait_for(timeout=10000)

            prompt_box = page.get_by_label("Giao việc nhanh cho AI Village")
            assert prompt_box.evaluate("el => el.tagName") == "TEXTAREA"
            h_single = prompt_box.evaluate("el => el.clientHeight")
            prompt_box.click()
            page.keyboard.type("Dong 1")
            page.keyboard.press("Shift+Enter")
            page.keyboard.type("Dong 2")
            page.keyboard.press("Shift+Enter")
            page.keyboard.type("Dong 3")
            assert prompt_box.input_value() == "Dong 1\nDong 2\nDong 3"
            assert prompt_box.evaluate("el => el.clientHeight") > h_single
            prompt_box.fill("")
            assert prompt_box.evaluate("el => el.clientHeight") <= h_single + 2

            overflow_desktop = page.evaluate(
                "() => document.documentElement.scrollWidth > window.innerWidth"
            )
            assert overflow_desktop is False

            # Full-HD 1920x1080 must fill 100% viewport with zero white right column or fake approvals
            page.set_viewport_size({"width": 1920, "height": 1080})
            page.wait_for_timeout(200)
            layout_1920 = page.evaluate(
                """() => {
                    const canvas = document.querySelector('.village-canvas-mount-fullbleed canvas');
                    return {
                        scrollW: document.documentElement.scrollWidth,
                        innerW: window.innerWidth,
                        canvasW: canvas ? canvas.clientWidth : 0,
                        canvasH: canvas ? canvas.clientHeight : 0,
                    };
                }"""
            )
            assert layout_1920["scrollW"] <= layout_1920["innerW"]
            assert layout_1920["canvasW"] >= 1900, f"1920x1080 canvas clipped: {layout_1920}"
            assert layout_1920["canvasH"] >= 1060, f"1920x1080 height clipped: {layout_1920}"
            assert page.get_by_text("Cần duyệt: 0").is_visible()
            assert page.get_by_role("button", name="Duyệt gấp").count() == 0

            # Mobile 360x780 responsive HUD + Bottom Sheet drawer without overflow
            page.set_viewport_size({"width": 360, "height": 780})
            page.get_by_test_id("toggle-catalog-drawer").click()
            page.locator("[data-village-object='mc.master_desk']").wait_for(timeout=10000)
            overflow_mobile = page.evaluate(
                "() => document.documentElement.scrollWidth > window.innerWidth"
            )
            assert overflow_mobile is False
            assert page.evaluate("() => window.localStorage.length") == 0
            assert page.evaluate("() => window.sessionStorage.length") == 0
            assert not page_errors, f"Uncaught errors: {page_errors}"

            ctx.close()
            browser.close()
    finally:
        srv.should_exit = True
        th.join(timeout=5.0)
        shutdown_application(container)


@pytest.mark.skipif(
    os.getenv("AI_VILLAGE_RUN_LIVE") != "1",
    reason="Live agy.exe CLI check is opt-in via AI_VILLAGE_RUN_LIVE=1.",
)
def test_agy_mcp_deny_settings_live(tmp_path: Path) -> None:
    """Opt-in live check confirming Antigravity CLI accepts MCP deny settings."""
    from engines.antigravity.adapter import AntigravityAdapter
    from engines.antigravity.models import AntigravityStreamRequest

    slot = tmp_path / "live_slot"
    bridge = AntigravitySkillBridge()
    prep = bridge.prepare_slot_workspace(slot, agent_id="it.artifact_worker", department="it")
    adapter = AntigravityAdapter()
    req = AntigravityStreamRequest(
        prompt="Respond with ONLY the single word OK.",
        workspace_path=str(slot),
        timeout_seconds=60,
        deny_shell_commands=True,
        extra_deny_rules=prep.deny_rules,
    )
    res = adapter.stream_task(req)
    assert res.status == "SUCCEEDED"


def test_fast_conversational_qa_skips_engine_plan_and_populates_direct_answer(tmp_path: Path) -> None:
    """Short conversational questions skip redundant engine planning and return direct_answer in DeliverableBundle."""
    from core.orchestration.planning import is_direct_conversational_query

    assert is_direct_conversational_query("Hỏi: bây giờ giao làm lại giao diện văn phòng có được không?") is True
    assert (
        is_direct_conversational_query(
            "Lập kế hoạch chi tiết nghiên cứu thị trường, viết nội dung website và thiết kế hệ thống"
        )
        is False
    )

    adapter = _WaveAndPlanTestAdapter(plan_json_text="{}", slow_parallel_barrier=False)
    reg = EngineRegistry()
    reg.register_adapter(adapter, set_default_for_provider=True)

    container = build_application_container(
        _make_cfg(tmp_path, seed_r1=True),
        overrides=ApplicationOverrides(engine_registry=reg),
        now=_utc(),
    )
    app = create_api_app(
        container,
        auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.alice"),
        owns_container=False,
    )
    try:
        res = container.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt="Hỏi: bây giờ hệ thống có trả lời trực tiếp được không?",
                auto_plan=True,
                orchestration_mode="auto",
                auth_context=_op_auth(),
                timestamp=_utc(1),
            )
        )
        assert res.task_status == "COMPLETED", f"{res.error_code}: {res.error_message}"
        assert len(adapter.prompts_seen) == 1, (
            f"Expected 1 direct engine call without planning call, got {len(adapter.prompts_seen)}"
        )

        client = TestClient(app)
        resp = client.get(f"/api/v1/tasks/{res.task_id}/deliverables")
        assert resp.status_code == 200, resp.text
        bundle = resp.json()
        assert bundle["direct_answer"]
        assert bundle["artifacts"][0]["download_url"].endswith("/download")
        assert bundle["artifacts"][0]["text_preview"]
    finally:
        shutdown_application(container)


def test_stage1_stage2_slideover_pip_accent_search_and_split_diff(tmp_path: Path) -> None:
    """Verify Slide-Over Drawer width, Ctrl+K accent-free search, 2D PiP Minimap, Eco preset & Split Diff toggle."""
    from playwright.sync_api import sync_playwright

    adapter = _WaveAndPlanTestAdapter(plan_json_text="plain text")
    reg = EngineRegistry()
    reg.register_adapter(adapter, set_default_for_provider=True)
    container = build_application_container(
        _make_cfg(tmp_path, seed_r1=True),
        overrides=ApplicationOverrides(engine_registry=reg),
        now=_utc(),
    )
    app = create_api_app(
        container,
        auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.alice"),
        static_ui_dir=UI_DIST_DIR,
        owns_container=False,
    )
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        port = int(s.getsockname()[1])
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    th = threading.Thread(target=srv.run, daemon=True)
    th.start()
    base_url = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        try:
            import urllib.request

            with urllib.request.urlopen(f"{base_url}/api/v1/health", timeout=1.0) as r:
                if r.status == 200:
                    break
        except Exception:
            time.sleep(0.1)

    page_errors: list[str] = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            # 1. Start on 2D Vault Comparison Board -> verify Split Diff toggle & Live PiP Minimap
            page.goto(f"{base_url}/#/vault?tab=compare", wait_until="domcontentloaded")
            page.get_by_role("button", name="Split Diff (Song song)").wait_for(timeout=15000)
            page.get_by_role("button", name="Split Diff (Song song)").click()

            pip = page.get_by_test_id("village-pip-minimap")
            pip.wait_for(timeout=10000)
            assert pip.is_visible()
            pip.locator(".pip-pill-toggle").click()
            page.get_by_label("Sơ đồ vị trí trực tiếp các phòng ban và nhân sự AI").wait_for(timeout=5000)

            # 2. Press Ctrl+K and search without Vietnamese accents: "tu ho so"
            page.keyboard.press("Control+k")
            search_box = page.get_by_label("Tìm nhanh lệnh, màn hình, tác vụ hoặc nhân sự")
            search_box.wait_for(timeout=5000)
            search_box.fill("tu ho so")
            option = page.get_by_role("option", name="Tủ hồ sơ").first
            option.wait_for(timeout=5000)
            option.click()

            # 3. Verify jump to #/village with non-blocking right Slide-Over Drawer leaving 2.5D Village visible
            drawer = page.locator(".village-drawer")
            drawer.wait_for(timeout=15000)
            drawer.get_by_role("button", name="🎯 Focus vật thể").wait_for(timeout=5000)
            drawer_box = drawer.bounding_box()
            assert drawer_box is not None and drawer_box["width"] < 1440 * 0.65, f"Drawer too wide: {drawer_box}"

            # 4. Close drawer, verify Departments preset & Eco mode render cleanly
            drawer.get_by_role("button", name="Đóng về Làng 3D").click()
            page.get_by_role("button", name="Khu Phòng ban").click()
            page.get_by_label("Chế độ đồ họa 3D").select_option("eco")
            page.wait_for_timeout(200)

            # 5. Switch back to 2.5D Chuẩn and verify live 9-Room Patrol Tour + zero storage leakage
            page.get_by_label("Chế độ đồ họa 3D").select_option("high")
            patrol_btn = page.get_by_test_id("village-patrol-btn")
            patrol_btn.wait_for(timeout=5000)
            patrol_btn.click()
            page.get_by_role("button", name="⏹ Dừng tuần tra").wait_for(timeout=5000)
            page.wait_for_timeout(350)
            patrol_btn.click()
            page.get_by_role("button", name="🚶 Tuần tra 9 Phòng").wait_for(timeout=5000)
            ls_len = page.evaluate("() => window.localStorage.length + window.sessionStorage.length")
            assert ls_len == 0
            assert not page_errors, f"Uncaught errors: {page_errors}"

            ctx.close()
            browser.close()
    finally:
        srv.should_exit = True
        th.join(timeout=5.0)
        shutdown_application(container)


def test_spatial_inspection_routing_output_recovery_and_multistep_direct_answer(tmp_path: Path) -> None:
    """Verify spatial prompts trigger full planning, nested outputs/ writes recover cleanly, and multi-step answers combine."""
    from core.orchestration.planning import is_direct_conversational_query, is_spatial_inspection_prompt
    from core.orchestration.planning_models import PlanStepSpec
    from core.runtime.coordinator import PipelineExecutionRequest

    assert is_spatial_inspection_prompt("kêu thằng master đi tới các phòng để test giao diện đi") is True
    assert is_direct_conversational_query("kêu thằng master đi tới các phòng để test giao diện được không?") is False

    class _DiskOutputOnlyAdapter(_WaveAndPlanTestAdapter):
        def execute_cancellable(
            self,
            request: EngineRequest,
            *,
            connection: Any = None,
            on_event: Any = None,
            cancel_event: Any = None,
            on_cancel_controller: Any = None,
        ) -> EngineResult:
            ws = Path(request.workspace_path or str(tmp_path))
            # Simulate CLI writing relative inside workspace/{task_id}/outputs instead of returning response_text
            task_id_meta = str(request.metadata.get("task_id") or "")
            step_id_meta = str(request.metadata.get("step_id") or "")
            if step_id_meta == "step_research":
                f1 = ws / f"{step_id_meta}.md"
                f1.parent.mkdir(parents=True, exist_ok=True)
                f1.write_text("# Nghiên cứu từ Phòng Nghiên cứu\nĐã kiểm tra đủ dữ liệu.", encoding="utf-8")
            elif step_id_meta == "step_qa":
                nested = ws / "workspace" / task_id_meta / "outputs" / "qa_audit.md"
                nested.parent.mkdir(parents=True, exist_ok=True)
                nested.write_text("# Báo cáo QA độc lập\nToàn bộ khu vực đều đạt.", encoding="utf-8")
            res = super().execute_cancellable(
                request,
                connection=connection,
                on_event=on_event,
                cancel_event=cancel_event,
                on_cancel_controller=on_cancel_controller,
            )
            if step_id_meta in {"step_research", "step_qa"}:
                return res.model_copy(update={"response_text": ""})
            return res

    plan_json = json.dumps(
        {
            "status": "VALIDATED",
            "goal_summary": "Inspect UI rooms and summarize findings",
            "assumptions": [],
            "missing_information": [],
            "steps": [
                {
                    "step_id": "step_research",
                    "order": 0,
                    "title": "Inspect Research room",
                    "description": "Write room check report",
                    "depends_on": [],
                    "required_capabilities": ["data_analysis"],
                    "input_formats": ["text"],
                    "output_formats": ["workspace_file_artifact"],
                    "expected_inputs": [],
                    "expected_outputs": ["workspace/{task_id}/outputs/step_research.md"],
                    "allowed_read_paths": [],
                    "allowed_write_paths": ["workspace/{task_id}/outputs/step_research.md"],
                    "required_tools": [],
                    "acceptance_criteria": ["Real markdown authored"],
                    "proposed_agent_ids": ["marketing.data_analyst"],
                    "requires_human_approval": False,
                },
                {
                    "step_id": "step_qa",
                    "order": 1,
                    "title": "Audit QA room",
                    "description": "Audit UI compliance",
                    "depends_on": ["step_research"],
                    "required_capabilities": ["security_audit"],
                    "input_formats": ["text"],
                    "output_formats": ["workspace_file_artifact"],
                    "expected_inputs": ["workspace/{task_id}/outputs/step_research.md"],
                    "expected_outputs": ["workspace/{task_id}/outputs/qa_audit.md"],
                    "allowed_read_paths": ["workspace/{task_id}/outputs/step_research.md"],
                    "allowed_write_paths": ["workspace/{task_id}/outputs/qa_audit.md"],
                    "required_tools": [],
                    "acceptance_criteria": ["QA report authored"],
                    "proposed_agent_ids": ["qa.security_auditor"],
                    "requires_human_approval": False,
                },
            ],
            "acceptance_criteria": ["Both real artifacts recovered"],
            "routing_proposal": {"engine_id": "antigravity", "provider_id": "antigravity", "routing_reason": "test"},
        }
    )

    adapter = _DiskOutputOnlyAdapter(plan_json_text=plan_json)
    reg = EngineRegistry()
    reg.register_adapter(adapter, set_default_for_provider=True)
    container = build_application_container(
        _make_cfg(tmp_path, seed_r1=True),
        overrides=ApplicationOverrides(engine_registry=reg),
        now=_utc(),
    )
    app = create_api_app(
        container,
        auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.alice"),
        owns_container=False,
    )
    try:
        res = container.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt="Kêu thằng Master đi tới các phòng kiểm tra giao diện",
                title="Test UI Across Rooms",
                auto_plan=True,
                auto_meeting=True,
                auth_context=_op_auth(),
                timestamp=_utc(2),
            )
        )
        assert res.task_status == "COMPLETED", f"{res.error_code}: {res.error_message}"
        bundle = TestClient(app).get(f"/api/v1/tasks/{res.task_id}/deliverables").json()
        assert "Completed step " not in (bundle["direct_answer"] or "")
        assert "Phòng Nghiên cứu" in (bundle["direct_answer"] or "")
        assert "Báo cáo QA độc lập" in (bundle["direct_answer"] or "")
    finally:
        shutdown_application(container)


def test_auto_review_meeting_closes_cleanly_for_eight_plus_steps(tmp_path: Path) -> None:
    """8+ step auto-review meetings exceed default max_turns=6 cleanly and close via MasterDecision."""
    steps = []
    step_agents = [
        ("step_01", "it.frontend_engineer", "frontend_engineering"),
        ("step_02", "it.backend_architect", "backend_architecture"),
        ("step_03", "marketing.data_analyst", "data_analysis"),
        ("step_04", "process.retrospective_coach", "process_optimization"),
        ("step_05", "qa.security_auditor", "security_audit"),
        ("step_06", "reception.intake_analyst", "intake_triage"),
        ("step_07", "marketing.copywriter", "content_copywriting"),
        ("step_08", "service.doc_intelligence", "document_synthesis"),
    ]
    for idx, (sid, aid, cap) in enumerate(step_agents):
        steps.append(
            {
                "step_id": sid,
                "order": idx,
                "title": f"Audit phase {idx + 1}",
                "description": f"Audit department for {aid}",
                "depends_on": [] if idx < 7 else [s[0] for s in step_agents[:7]],
                "required_capabilities": [cap],
                "input_formats": ["text"],
                "output_formats": ["workspace_file_artifact"],
                "expected_inputs": [],
                "expected_outputs": [f"workspace/{{task_id}}/outputs/{sid}.md"],
                "allowed_read_paths": [],
                "allowed_write_paths": [f"workspace/{{task_id}}/outputs/{sid}.md"],
                "required_tools": [],
                "acceptance_criteria": ["Detailed audit written"],
                "proposed_agent_ids": [aid],
                "requires_human_approval": False,
            }
        )
    plan_json = json.dumps(
        {
            "status": "VALIDATED",
            "goal_summary": "Audit all 8 specialist rooms and synthesize meeting outcome",
            "assumptions": [],
            "missing_information": [],
            "steps": steps,
            "acceptance_criteria": ["All 8 steps audited and closed in meeting"],
            "routing_proposal": {"engine_id": "antigravity", "provider_id": "antigravity", "routing_reason": "test"},
        }
    )

    reg = EngineRegistry()
    reg.register_adapter(_WaveAndPlanTestAdapter(plan_json_text=plan_json), set_default_for_provider=True)
    container = build_application_container(
        _make_cfg(tmp_path, seed_r1=True),
        overrides=ApplicationOverrides(engine_registry=reg),
        now=_utc(),
    )
    try:
        res = container.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt="Họp toàn bộ các phòng ban rà soát chất lượng",
                title="8-step Auto Meeting Closure",
                auto_plan=True,
                auto_meeting=True,
                auth_context=_op_auth(),
                timestamp=_utc(2),
            )
        )
        assert res.task_status == "COMPLETED", f"{res.error_code}: {res.error_message}"
        mtgs = container.store.collaboration.list_meetings(task_id=res.task_id)
        assert len(mtgs) == 1
        mtg = mtgs[0].meeting
        assert mtg.status == "CLOSED"
        assert mtg.max_turns >= 10
        assert len(mtg.turns) >= 8
        assert len(mtg.decision_ids) >= 1
    finally:
        shutdown_application(container)


def test_denied_empty_worker_output_retries_and_fails_closed(tmp_path: Path) -> None:
    """Empty outputs after denied tool calls retry cleanly with plain-text directive and never fake VERIFIED_PASS."""
    from core.runtime.contracts_app import GetQaResultQuery

    single_step_plan = json.dumps(
        {
            "status": "VALIDATED",
            "goal_summary": "Write concrete markdown deliverable without shell commands",
            "assumptions": [],
            "missing_information": [],
            "steps": [
                {
                    "step_id": "step_audit",
                    "order": 0,
                    "title": "Author report",
                    "description": "Write full markdown report",
                    "depends_on": [],
                    "required_capabilities": ["security_audit"],
                    "input_formats": ["text"],
                    "output_formats": ["workspace_file_artifact"],
                    "expected_inputs": [],
                    "expected_outputs": ["workspace/{task_id}/outputs/audit_report.md"],
                    "allowed_read_paths": [],
                    "allowed_write_paths": ["workspace/{task_id}/outputs/audit_report.md"],
                    "required_tools": [],
                    "acceptance_criteria": ["Real markdown written"],
                    "proposed_agent_ids": ["qa.security_auditor"],
                    "requires_human_approval": False,
                }
            ],
            "acceptance_criteria": ["Deliverable authored cleanly"],
            "routing_proposal": {"engine_id": "antigravity", "provider_id": "antigravity", "routing_reason": "test"},
        }
    )

    class _AlwaysDeniedEmptyAdapter(_WaveAndPlanTestAdapter):
        def __init__(self, *, recover_on_retry: bool) -> None:
            super().__init__(plan_json_text=single_step_plan)
            self.recover_on_retry = recover_on_retry
            self.worker_calls = 0
            self.worker_contexts: list[str] = []

        def execute_cancellable(self, request: EngineRequest, **kwargs) -> EngineResult:
            if request.metadata.get("stage") == "master_planning":
                return super().execute_cancellable(request, **kwargs)
            self.worker_calls += 1
            self.worker_contexts.append(request.context or "")
            res = super().execute_cancellable(request, **kwargs)
            if self.recover_on_retry and self.worker_calls >= 2:
                return res.model_copy(
                    update={"response_text": "# Báo cáo kiểm tra thật\nKhông có lỗi bảo mật nghiêm trọng."}
                )
            return res.model_copy(
                update={
                    "response_text": "",
                    "metadata": {"denied_actions_count": 1},
                }
            )

    # Part 1: Exhausted retry fails closed (no fake placeholder, no VERIFIED_PASS)
    fail_adapter = _AlwaysDeniedEmptyAdapter(recover_on_retry=False)
    reg_fail = EngineRegistry()
    reg_fail.register_adapter(fail_adapter, set_default_for_provider=True)
    c_fail = build_application_container(
        _make_cfg(tmp_path / "fail_case", seed_r1=True),
        overrides=ApplicationOverrides(engine_registry=reg_fail),
        now=_utc(),
    )
    try:
        fail_res = c_fail.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt="Kiểm tra toàn bộ hệ thống và xuất báo cáo",
                title="Empty Denied Fail-Closed Test",
                auto_plan=True,
                auto_meeting=False,
                auth_context=_op_auth(),
                timestamp=_utc(3),
            )
        )
        assert fail_adapter.worker_calls >= 2
        assert fail_res.task_status == "FAILED"
        arts = c_fail.artifact_vault.list_artifacts(
            auth_context=_op_auth(),
            timestamp=_utc(4),
            task_id=fail_res.task_id,
        )
        assert not any(a.verification_status == "VERIFIED_PASS" for a in arts)
        qa_res = c_fail.read_service.get_qa_result(GetQaResultQuery(task_id=fail_res.task_id, auth_context=_op_auth()))
        assert qa_res.overall_verdict != "VERIFIED_PASS"
    finally:
        shutdown_application(c_fail)

    # Part 2: Attempt 1 denied-empty recovers cleanly via plain-text retry on attempt 2
    rec_adapter = _AlwaysDeniedEmptyAdapter(recover_on_retry=True)
    reg_rec = EngineRegistry()
    reg_rec.register_adapter(rec_adapter, set_default_for_provider=True)
    c_rec = build_application_container(
        _make_cfg(tmp_path / "recover_case", seed_r1=True),
        overrides=ApplicationOverrides(engine_registry=reg_rec),
        now=_utc(),
    )
    try:
        rec_res = c_rec.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt="Kiểm tra toàn bộ hệ thống và xuất báo cáo",
                title="Empty Denied Retry Recovery Test",
                auto_plan=True,
                auto_meeting=False,
                auth_context=_op_auth(),
                timestamp=_utc(5),
            )
        )
        assert rec_adapter.worker_calls == 2
        assert "Do NOT call ANY tools" in rec_adapter.worker_contexts[1]
        assert rec_res.task_status == "COMPLETED"
        app = create_api_app(
            c_rec,
            auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.alice"),
            owns_container=False,
        )
        bundle = TestClient(app).get(f"/api/v1/tasks/{rec_res.task_id}/deliverables").json()
        assert "Báo cáo kiểm tra thật" in (bundle["direct_answer"] or "")
        assert "Completed step " not in (bundle["direct_answer"] or "")
    finally:
        shutdown_application(c_rec)


def test_terminal_tasks_auto_resolve_and_filter_intake_inbox(tmp_path: Path) -> None:
    """Completed and cancelled tasks resolve NEW_TASK_INTAKE items and yield zero ghost inbox rows."""
    from core.runtime.contracts_app import RequestInterruptCommand

    reg = EngineRegistry()
    reg.register_adapter(_WaveAndPlanTestAdapter(), set_default_for_provider=True)
    container = build_application_container(
        _make_cfg(tmp_path, seed_r1=True),
        overrides=ApplicationOverrides(engine_registry=reg),
        now=_utc(),
    )
    try:
        # Task 1: Submit queued task then complete via coordinator pipeline
        sub1 = container.command_service.submit_task(
            SubmitTaskCommand(
                prompt="Phân tích nhanh chất lượng hệ thống",
                title="Complete Inbox Cleanup",
                auth_context=_op_auth(),
                timestamp=_utc(1),
            )
        )
        res1 = container.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                task_id=sub1.task_id,
                prompt="Phân tích nhanh chất lượng hệ thống",
                title="Complete Inbox Cleanup",
                auto_plan=False,
                auto_meeting=False,
                auth_context=_op_auth(),
                timestamp=_utc(2),
            )
        )
        assert res1.task_status == "COMPLETED"
        assert container.reception_service.list_action_inbox(task_id=sub1.task_id, include_closed=False) == []

        # Task 2: Submit queued task then cancel via operator interrupt
        sub2 = container.command_service.submit_task(
            SubmitTaskCommand(
                prompt="Nhiệm vụ bị hủy kiểm tra inbox",
                title="Cancel Inbox Cleanup",
                auth_context=_op_auth(),
                timestamp=_utc(3),
            )
        )
        intr = container.command_service.request_interrupt(
            RequestInterruptCommand(
                action="CANCEL",
                task_id=sub2.task_id,
                reason="Operator cancelled during test",
                auth_context=_op_auth(),
                timestamp=_utc(4),
            )
        )
        assert intr.task_status == "CANCELLED"
        assert container.reception_service.list_action_inbox(task_id=sub2.task_id, include_closed=False) == []

        assert container.read_service.list_action_inbox(_op_auth()) == []
        ov = container.read_service.get_mission_control_overview(_op_auth())
        assert ov.action_inbox_count == 0
    finally:
        shutdown_application(container)


def test_cong1_orphan_session_sweep_lean_skills_and_resume_bg(tmp_path: Path) -> None:
    """Cổng 1: 120s timeout default, lean SKILL.md projection, and UI RESUME dispatches background run."""
    assert PipelineExecutionRequest.model_fields["timeout_seconds"].default == 120.0

    # Lean SKILL.md projection skips heavy helper directories when SKILL.md exists
    fake_repo_skills = tmp_path / "skills_src"
    sample_skill = fake_repo_skills / "deep-research"
    sample_skill.mkdir(parents=True)
    (sample_skill / "SKILL.md").write_text("# Deep Research\n", encoding="utf-8")
    (sample_skill / "helper.py").write_text("print('heavy')\n", encoding="utf-8")
    cache_dir = sample_skill / "__pycache__"
    cache_dir.mkdir()
    (cache_dir / "junk.pyc").write_bytes(b"123")

    slot_dir = tmp_path / "slot_lean"
    bridge = AntigravitySkillBridge(
        host_skill_roots=[fake_repo_skills],
        profiles={"departments": {"service": {"safe_skills": ["deep-research"]}}},
    )
    bridge.prepare_slot_workspace(
        slot_dir,
        agent_id="service.researcher",
        department="service",
    )
    projected_dir = slot_dir / ".agents" / "skills" / "deep-research"
    assert (projected_dir / "SKILL.md").is_file()
    assert not (projected_dir / "helper.py").exists()
    assert not (projected_dir / "__pycache__").exists()

    # RESUME on an ASSIGNED task with active_run_id=None triggers background execution
    adapter = _WaveAndPlanTestAdapter()
    reg = EngineRegistry()
    reg.register_adapter(adapter, set_default_for_provider=True)
    container = build_application_container(
        _make_cfg(tmp_path, seed_r1=True),
        overrides=ApplicationOverrides(engine_registry=reg),
        now=_utc(),
    )
    try:
        sub = container.command_service.submit_task(
            SubmitTaskCommand(
                prompt="Resume interrupted work safely",
                title="Resume Background Test",
                auth_context=_op_auth(),
                timestamp=_utc(1),
            )
        )
        # Transition QUEUED -> ASSIGNED (simulating orphan stop before resume)
        stored_t = container.store.tasks.get_stored_task(sub.task_id)
        assert stored_t is not None
        container.store.tasks.save_task_state(
            stored_t.task.model_copy(
                update={"status": "ASSIGNED", "active_run_id": None, "updated_at": _utc(2)}
            ),
            expected_version=stored_t.version,
        )

        app = create_api_app(
            container,
            auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.alice"),
            owns_container=False,
        )
        with TestClient(app) as client:
            resp = client.post(
                f"/api/v1/tasks/{sub.task_id}/interrupt",
                json={"action": "RESUME", "reason": "Operator resume", "auto_execute": True},
            )
            assert resp.status_code == 200, resp.text
            deadline = time.monotonic() + 5.0
            final_t = None
            while time.monotonic() < deadline:
                final_t = container.store.tasks.get_task(sub.task_id)
                if (
                    final_t is not None
                    and final_t.status == "COMPLETED"
                    and not container.coordinator.has_active_run(sub.task_id)
                ):
                    break
                time.sleep(0.05)
        assert final_t is not None and final_t.status == "COMPLETED"
        assert container.coordinator.has_active_run(sub.task_id) is False
    finally:
        shutdown_application(container)


def test_cong2_simple_single_agent_vs_multi_agent_skills_and_ui(tmp_path: Path) -> None:
    """Cổng 2: Checklist API exposes department Role and agent_skills cleanly for live Workspace."""
    from core.runtime.pipeline import PipelineStepInput

    adapter = _WaveAndPlanTestAdapter()
    reg = EngineRegistry()
    reg.register_adapter(adapter, set_default_for_provider=True)
    container = build_application_container(
        _make_cfg(tmp_path, seed_r1=True),
        overrides=ApplicationOverrides(engine_registry=reg),
        now=_utc(),
    )
    app = create_api_app(
        container,
        auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.alice"),
        owns_container=False,
    )
    try:
        res = container.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt="Nghiên cứu thị trường AI Agent và tạo báo cáo chiến lược",
                steps=[
                    PipelineStepInput(
                        step_id="step_01_research",
                        title="Thu thập dữ liệu thị trường",
                        description="Research market metrics",
                        required_capabilities=["workspace_artifact_authoring"],
                        expected_outputs=["workspace/{task_id}/outputs/research.md"],
                        allowed_write_paths=["workspace/{task_id}/outputs/research.md"],
                        acceptance_criteria=["Research output written"],
                        proposed_agent_ids=["it.artifact_worker"],
                    ),
                    PipelineStepInput(
                        step_id="step_02_report",
                        title="Viết báo cáo đề xuất",
                        description="Write final strategy",
                        required_capabilities=["workspace_artifact_authoring"],
                        expected_outputs=["workspace/{task_id}/outputs/final.md"],
                        allowed_write_paths=["workspace/{task_id}/outputs/final.md"],
                        acceptance_criteria=["Final report written"],
                        proposed_agent_ids=["it.artifact_worker"],
                    ),
                ],
                auto_plan=False,
                auto_meeting=False,
                orchestration_mode="team",
                auth_context=_op_auth(),
                timestamp=_utc(1),
            )
        )
        assert res.task_status == "COMPLETED", f"{res.error_code}: {res.error_message}"
        chk = TestClient(app).get(f"/api/v1/tasks/{res.task_id}/checklist").json()
        assert len(chk["items"]) == 2
        for it in chk["items"]:
            assert it["department"] in {"it", "qa"}
            assert isinstance(it["agent_skills"], list)
            assert len(it["agent_skills"]) > 0
    finally:
        shutdown_application(container)


def test_cong3_flow_library_versioning_rollback_ledgers_and_brain(tmp_path: Path) -> None:
    """Cổng 3: Save flow from task, version promotion w/ high-risk gate, rollback, re-run, 2 ledgers & Brain."""
    adapter = _WaveAndPlanTestAdapter()
    reg = EngineRegistry()
    reg.register_adapter(adapter, set_default_for_provider=True)
    container = build_application_container(
        _make_cfg(tmp_path, seed_r1=True),
        overrides=ApplicationOverrides(engine_registry=reg),
        now=_utc(),
    )
    app = create_api_app(
        container,
        auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.alice"),
        owns_container=False,
    )
    client = TestClient(app)
    try:
        res = container.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt="Phân tích nhanh chất lượng mã nguồn",
                title="Code Audit Flow Base",
                auto_plan=False,
                auto_meeting=False,
                auth_context=_op_auth(),
                timestamp=_utc(1),
            )
        )
        assert res.task_status == "COMPLETED"

        # 1. Save task as reusable Flow v1.0.0
        saved_resp = client.post(
            f"/api/v1/tasks/{res.task_id}/save-flow",
            json={"name": "Audit Flow Chuẩn", "description": "Quy trình audit tái sử dụng"},
        )
        assert saved_resp.status_code == 201, saved_resp.text
        detail = saved_resp.json()
        flow_id = detail["flow"]["flow_id"]
        v1_id = detail["active_version"]["version_id"]
        assert detail["active_version"]["version"] == "1.0.0"
        assert detail["active_version"]["status"] == "ACTIVE"
        for st in detail["active_version"]["steps"]:
            for out_p in st["expected_outputs"]:
                assert res.task_id not in out_p, f"Unnormalized task_id left in expected_outputs: {out_p}"

        # Also check list/get/create endpoints
        assert client.get("/api/v1/flows").status_code == 200
        assert client.get(f"/api/v1/flows/{flow_id}").status_code == 200
        created_flow_resp = client.post(
            "/api/v1/flows",
            json={
                "name": "Manual Flow Sample",
                "description": "Created directly",
                "steps": detail["active_version"]["steps"],
                "activate": True,
            },
        )
        assert created_flow_resp.status_code == 201

        # 2. Draft HIGH risk v1.1.0 requires human approval before ACTIVE
        draft_resp = client.post(
            f"/api/v1/flows/{flow_id}/versions",
            json={
                "steps": detail["active_version"]["steps"],
                "changelog": "Bổ sung bước kiểm định bảo mật",
                "risk_level": "HIGH",
            },
        )
        assert draft_resp.status_code == 201, draft_resp.text
        v2 = next(v for v in draft_resp.json()["versions"] if v["version"] == "1.1.0")
        v2_id = v2["version_id"]

        blocked = client.post(
            f"/api/v1/flows/{flow_id}/versions/{v2_id}/status",
            json={"status": "ACTIVE", "human_approved": False},
        )
        assert blocked.status_code >= 400

        approved = client.post(
            f"/api/v1/flows/{flow_id}/versions/{v2_id}/status",
            json={"status": "ACTIVE", "human_approved": True},
        )
        assert approved.status_code == 200, approved.text
        assert approved.json()["active_version"]["version_id"] == v2_id
        assert approved.json()["active_version"]["status"] == "ACTIVE"

        # 3. 1-click rollback restores v1.0.0 to ACTIVE
        rb = client.post(f"/api/v1/flows/{flow_id}/rollback", json={"target_version_id": v1_id})
        assert rb.status_code == 200, rb.text
        assert rb.json()["active_version"]["version_id"] == v1_id

        # 4. Sync re-run of saved Flow passes without WORKSPACE_VIOLATION
        rerun = client.post(
            f"/api/v1/flows/{flow_id}/run",
            json={"prompt": "Chạy lại cho dự án Alpha", "execute_mode": "sync"},
        )
        assert rerun.status_code == 201, rerun.text
        assert rerun.json()["task_status"] == "COMPLETED"

        # 5. Technical Error Ledger & Quality Feedback Ledger (repeat >= 2 auto-rule suggestion)
        t_err = client.post(
            "/api/v1/ledgers/technical-error",
            json={
                "error_tag": "LEASE_STALE",
                "where_failed": "phase_2_wave",
                "root_cause": "CLI exceeded 60s",
                "fix_applied": "Heartbeat lease renewal",
                "prevention_rule": "Renew lease every half TTL",
                "flow_id": flow_id,
            },
        )
        assert t_err.status_code == 201, t_err.text

        qf1 = client.post(
            "/api/v1/ledgers/quality-feedback",
            json={
                "error_tag": "tone_too_formal",
                "complaint": "Văn phong quá cứng nhắc",
                "fix_applied": "Viết tự nhiên trực diện",
                "scope": "skill",
            },
        )
        assert qf1.status_code == 201
        assert qf1.json()["repeat_count"] == 1
        assert qf1.json()["auto_rule_suggestion"] is None

        qf2 = client.post(
            "/api/v1/ledgers/quality-feedback",
            json={
                "error_tag": "tone_too_formal",
                "complaint": "Lặp lại mở bài rào trước đón sau",
                "fix_applied": "Bỏ mở đầu rào đón",
                "scope": "skill",
            },
        )
        assert qf2.status_code == 201
        assert qf2.json()["repeat_count"] == 2
        assert qf2.json()["auto_rule_suggestion"] is not None
        assert len(client.get("/api/v1/ledgers").json()) >= 3

        # 6. Project Brain Markdown persistence
        put_brain = client.put("/api/v1/brain/default", json={"markdown": "# Brain\n- Mục tiêu chuẩn"})
        assert put_brain.status_code == 200
        get_brain = client.get("/api/v1/brain/default")
        assert get_brain.status_code == 200
        assert "# Brain" in get_brain.json()["markdown"]
    finally:
        shutdown_application(container)


@pytest.mark.skipif(
    not (UI_DIST_DIR / "index.html").is_file(),
    reason="ui/dist must be built before running Playwright 3-zone UI verification.",
)
def test_cong4_playwright_3zone_workspace_flows_system(tmp_path: Path) -> None:
    """Cổng 4: Verify 3-zone Workspace, Flow Library & System Hub render cleanly without errors or storage state."""
    reg = EngineRegistry()
    reg.register_adapter(_WaveAndPlanTestAdapter(), set_default_for_provider=True)
    container = build_application_container(
        _make_cfg(tmp_path, seed_r1=True),
        overrides=ApplicationOverrides(engine_registry=reg),
        now=_utc(),
    )
    app = create_api_app(
        container,
        auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.alice"),
        static_ui_dir=UI_DIST_DIR,
        owns_container=False,
    )
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        port = int(s.getsockname()[1])
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    th = threading.Thread(target=srv.run, daemon=True)
    th.start()
    base_url = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        try:
            import urllib.request

            with urllib.request.urlopen(f"{base_url}/api/v1/health", timeout=1.0) as r:
                if r.status == 200:
                    break
        except Exception:
            time.sleep(0.1)

    page_errors: list[str] = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            # Zone 1: Workspace
            page.goto(f"{base_url}/#/workspace", wait_until="domcontentloaded")
            page.get_by_role("heading", name="AI-Village Workspace").wait_for(timeout=15000)
            assert page.locator(".nav-item").count() == 3
            page.get_by_role("button", name="Luồng trực tiếp").wait_for()
            page.get_by_role("button", name="Văn phòng 2.5D").wait_for()
            page.get_by_role("button", name="Chia đôi").wait_for()
            assert page.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth")

            # Zone 2: Flow Library & Ledgers
            page.goto(f"{base_url}/#/flows", wait_until="domcontentloaded")
            page.get_by_role("heading", name="Thư viện Quy trình & Sổ kinh nghiệm").wait_for(timeout=10000)
            page.get_by_role("tab", name="Quy trình (Flows)").wait_for()
            page.get_by_role("tab", name="Sổ kinh nghiệm", exact=False).wait_for()

            # Zone 3: System Hub (Role -> Subagent -> Skill + Project Brain)
            page.goto(f"{base_url}/#/system", wait_until="domcontentloaded")
            page.get_by_role("heading", name="Quản trị Hệ thống AI-Village").wait_for(timeout=10000)
            page.get_by_role("tab", name="Đội ngũ & Kỹ năng").wait_for()
            page.get_by_role("tab", name="Bộ nhớ dự án (Brain)").click()
            page.get_by_role("heading", name="Bộ nhớ dự án (Project Brain · Markdown)").wait_for(timeout=5000)

            assert page.evaluate("() => window.localStorage.length") == 0
            assert page.evaluate("() => window.sessionStorage.length") == 0
            assert not page_errors, f"Uncaught page errors: {page_errors}"
            ctx.close()
            browser.close()
    finally:
        srv.should_exit = True
        th.join(timeout=5.0)
        shutdown_application(container)
