"""Regression tests for application read DTO mappings and planner workspace forwarding."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Callable

from fastapi.testclient import TestClient

from api.app import create_api_app
from api.auth import LocalPolicyAuthResolver
from api.bootstrap import ApplicationOverrides, build_application_container, shutdown_application
from core.departments.resources_models import BudgetReservationRequest
from core.governance.models import TrustedAuthContext
from core.orchestration.planning_models import StructuredUserBrief
from core.runtime.container_contracts import ApplicationConfig
from core.runtime.contracts_app import GetResourceUsageQuery, SubmitTaskCommand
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
from tests.skills.conftest import make_candidate_request

REPO_ROOT = Path(__file__).resolve().parents[2]


def _make_config(base_dir: Path) -> ApplicationConfig:
    """Build an isolated ApplicationConfig under pytest tmp_path."""
    return ApplicationConfig(
        db_path=base_dir / "village.db",
        workspace_root=base_dir / "workspace",
        output_root=base_dir / "outputs",
        managed_temp_root=base_dir / "managed_temp",
        runtime_dir=base_dir / "runtime",
        agents_dir=REPO_ROOT / "agents",
    )


def _operator_auth() -> TrustedAuthContext:
    """Return a privileged local operator TrustedAuthContext for regression tests."""
    return TrustedAuthContext(
        actor_id="operator.alice",
        actor_kind="human_operator",
        auth_source="operator_session",
        authenticated=True,
        allowed_actions=["*"],
        allowed_tools=["*"],
    )


def _master_auth() -> TrustedAuthContext:
    """Return a Master orchestrator TrustedAuthContext for planning calls."""
    return TrustedAuthContext(
        actor_id="core.master",
        actor_kind="master_agent",
        auth_source="application_boundary",
        authenticated=True,
        allowed_actions=["*"],
        allowed_tools=["*"],
    )


class _WorkspaceCapturePlanningAdapter(EngineAdapter):
    """Stub engine adapter recording EngineRequests and returning valid planning JSON."""

    def __init__(self, *, plan_json: str) -> None:
        self._plan_json = plan_json
        self.requests: list[EngineRequest] = []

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
        self.requests.append(request)
        now = datetime.now(timezone.utc)
        return EngineResult(
            request_id=request.request_id,
            provider_id="antigravity",
            adapter_id="antigravity_cli",
            connection_id=connection.connection_id if connection else "default_antigravity",
            platform_kind="agent_execution_platform",
            status="SUCCEEDED",
            response_text=self._plan_json,
            started_at=now,
            finished_at=now,
            duration_ms=1,
            telemetry=EngineTelemetry(
                duration_ms=1,
                input_tokens=None,
                output_tokens=None,
                total_tokens=None,
                estimated_cost_usd=None,
                actual_cost_usd=None,
                telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                telemetry_source="unavailable",
            ),
        )

    def check_health(self, connection: EngineConnectionRef | None = None) -> Any:
        from engines.contract import EngineHealthReport

        return EngineHealthReport(
            provider_id="antigravity",
            adapter_id="antigravity_cli",
            healthy=True,
            detail="Stub healthy.",
            checked_at=datetime.now(timezone.utc),
        )


def test_list_skills_and_global_search_with_real_skill_package(tmp_path: Path) -> None:
    """Verify SkillSummaryDTO and unfiltered global_search read real SkillPackageRecord fields."""
    cfg = _make_config(tmp_path / "skills_case")
    container = build_application_container(cfg)
    op_auth = _operator_auth()
    it_auth = TrustedAuthContext(
        actor_id="it.artifact_worker",
        actor_kind="worker_agent",
        auth_source="application_boundary",
        authenticated=True,
        allowed_actions=["*"],
        allowed_tools=["*"],
    )
    try:
        req = make_candidate_request(
            skill_id="regression_skill_lookup",
            version="1.0.0",
            name="Regression Skill Lookup",
        )
        pkg = container.skill_service.create_candidate(req, auth_context=it_auth)

        skills = container.read_service.list_skills(op_auth)
        matched = [item for item in skills if item.skill_id == "regression_skill_lookup"]
        assert len(matched) == 1
        assert matched[0].name == "Regression Skill Lookup"
        assert matched[0].category == "office_automation"
        assert matched[0].status == pkg.lifecycle_status
        assert matched[0].description == pkg.frontmatter.description
        assert matched[0].is_active_pointer is False

        unfiltered = container.read_service.global_search(op_auth, q="Regression Skill")
        skill_hits = [h for h in unfiltered.hits if h.entity_type == "skill"]
        assert len(skill_hits) == 1
        assert skill_hits[0].entity_id == "regression_skill_lookup"
        assert skill_hits[0].status == pkg.lifecycle_status

        filtered = container.read_service.global_search(
            op_auth,
            q="regression_skill_lookup",
            entity_type="skill",
        )
        assert len(filtered.hits) == 1

        app = create_api_app(
            container,
            auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.alice"),
            owns_container=False,
        )
        client = TestClient(app, raise_server_exceptions=False)
        resp_skills = client.get("/api/v1/skills")
        assert resp_skills.status_code == 200
        assert any(row["skill_id"] == "regression_skill_lookup" for row in resp_skills.json())

        resp_search = client.get("/api/v1/search?q=Regression%20Skill")
        assert resp_search.status_code == 200
        assert any(hit["entity_id"] == "regression_skill_lookup" for hit in resp_search.json()["hits"])
    finally:
        shutdown_application(container)


def test_overview_and_resource_usage_with_active_budget_reservation(tmp_path: Path) -> None:
    """Verify active BudgetReservationRecord uses estimated_cost_usd cleanly without 500 errors."""
    op_auth = _operator_auth()
    now = datetime(2026, 12, 4, 15, 0, 0, tzinfo=timezone.utc)

    cfg_valued = _make_config(tmp_path / "res_valued")
    c_valued = build_application_container(cfg_valued)
    try:
        submitted = c_valued.command_service.submit_task(
            SubmitTaskCommand(
                prompt="Verify estimated reservation cost mapping",
                title="Reservation Cost Task",
                auth_context=op_auth,
                timestamp=now,
            )
        )
        outcome, records = c_valued.store.resources.reserve_budget_atomically(
            BudgetReservationRequest(
                task_id=submitted.task_id,
                provider_id="antigravity",
                connection_id="default_antigravity",
                estimated_cost_usd=0.25,
                estimated_tokens=150,
                timestamp=now,
            )
        )
        assert outcome.eligible is True
        assert len(records) == 1

        task_res = c_valued.read_service.get_resource_usage(
            GetResourceUsageQuery(task_id=submitted.task_id, auth_context=op_auth)
        )
        assert task_res.active_reservations_count == 1
        assert task_res.reserved_cost_usd == 0.25

        sys_res = c_valued.read_service.get_system_resource_usage(op_auth)
        assert sys_res.active_reservations_count == 1
        assert sys_res.reserved_cost_usd == 0.25

        overview = c_valued.read_service.get_mission_control_overview(op_auth)
        assert overview.resource_snapshot.active_reservations_count == 1
        assert overview.resource_snapshot.reserved_cost_usd == 0.25

        app = create_api_app(
            c_valued,
            auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.alice"),
            owns_container=False,
        )
        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/api/v1/overview")
        assert resp.status_code == 200
        assert resp.json()["resource_snapshot"]["reserved_cost_usd"] == 0.25
    finally:
        shutdown_application(c_valued)

    cfg_none = _make_config(tmp_path / "res_none")
    c_none = build_application_container(cfg_none)
    try:
        submitted_none = c_none.command_service.submit_task(
            SubmitTaskCommand(
                prompt="Verify None reservation cost honesty",
                title="Reservation None Cost Task",
                auth_context=op_auth,
                timestamp=now,
            )
        )
        c_none.store.resources.reserve_budget_atomically(
            BudgetReservationRequest(
                task_id=submitted_none.task_id,
                provider_id="antigravity",
                connection_id="default_antigravity",
                estimated_cost_usd=None,
                timestamp=now,
            )
        )
        sys_none = c_none.read_service.get_system_resource_usage(op_auth)
        assert sys_none.active_reservations_count == 1
        assert sys_none.reserved_cost_usd is None
        ov_none = c_none.read_service.get_mission_control_overview(op_auth)
        assert ov_none.resource_snapshot.reserved_cost_usd is None
    finally:
        shutdown_application(c_none)


def test_create_plan_with_engine_passes_workspace_path(tmp_path: Path) -> None:
    """Verify create_plan_with_engine forwards default workspace_root or explicit workspace_path."""
    valid_plan_json = json.dumps(
        {
            "status": "VALIDATED",
            "goal_summary": "Produce regression output report",
            "assumptions": [],
            "missing_information": [],
            "steps": [
                {
                    "step_id": "step_01_write",
                    "order": 0,
                    "title": "Author report",
                    "description": "Write summary deliverable.",
                    "depends_on": [],
                    "required_capabilities": ["workspace_artifact_authoring"],
                    "input_formats": [],
                    "output_formats": ["workspace_file_artifact"],
                    "expected_inputs": [],
                    "expected_outputs": ["summary.md"],
                    "allowed_read_paths": [],
                    "allowed_write_paths": ["summary.md"],
                    "required_tools": [],
                    "acceptance_criteria": ["summary.md exists"],
                    "proposed_agent_ids": ["it.artifact_worker"],
                    "requires_human_approval": False,
                }
            ],
            "acceptance_criteria": ["QA verifies summary.md"],
            "routing_proposal": {
                "engine_id": "antigravity",
                "provider_id": "antigravity",
                "data_residency_policy": "cloud_allowed",
                "routing_reason": "Stub planner verification",
            },
        }
    )

    op_auth = _operator_auth()
    master_auth = _master_auth()
    now = datetime(2026, 12, 4, 15, 5, 0, tzinfo=timezone.utc)

    # Case 1: default workspace_root from container config
    adapter_default = _WorkspaceCapturePlanningAdapter(plan_json=valid_plan_json)
    reg_default = EngineRegistry()
    reg_default.register_adapter(adapter_default, set_default_for_provider=True)
    cfg_default = _make_config(tmp_path / "ws_default")
    c_default = build_application_container(
        cfg_default,
        overrides=ApplicationOverrides(engine_registry=reg_default),
    )
    try:
        sub = c_default.command_service.submit_task(
            SubmitTaskCommand(
                prompt="Generate summary.md deliverable",
                title="Default Workspace Plan Task",
                auth_context=op_auth,
                timestamp=now,
            )
        )
        brief = StructuredUserBrief(
            task_id=sub.task_id,
            title="Default Workspace Plan Task",
            objective="Generate summary.md deliverable inside task workspace.",
            requested_by="operator.alice",
            required_outputs=["summary.md"],
            acceptance_criteria=["summary.md verified"],
        )
        outcome = c_default.planning_service.create_plan_with_engine(
            brief=brief,
            auth_context=master_auth,
            timestamp=now,
        )
        assert outcome.outcome_status == "PLAN_READY"
        assert len(adapter_default.requests) == 1
        assert adapter_default.requests[0].workspace_path == str(cfg_default.workspace_root)

        custom_ws = tmp_path / "custom_override_ws"
        outcome_override = c_default.planning_service.create_plan_with_engine(
            brief=brief,
            auth_context=master_auth,
            timestamp=now,
            workspace_path=custom_ws,
        )
        assert outcome_override.outcome_status == "PLAN_READY"
        assert adapter_default.requests[-1].workspace_path == str(custom_ws)
    finally:
        shutdown_application(c_default)

    # Case 2: workspace_root is None and workspace_path is omitted -> stays None
    adapter_none = _WorkspaceCapturePlanningAdapter(plan_json=valid_plan_json)
    reg_none = EngineRegistry()
    reg_none.register_adapter(adapter_none, set_default_for_provider=True)
    c_none = build_application_container(
        _make_config(tmp_path / "ws_none"),
        overrides=ApplicationOverrides(engine_registry=reg_none),
    )
    try:
        sub_none = c_none.command_service.submit_task(
            SubmitTaskCommand(
                prompt="Generate summary.md without workspace root",
                title="No Workspace Plan Task",
                auth_context=op_auth,
                timestamp=now,
            )
        )
        c_none.planning_service._workspace_root = None
        brief_none = StructuredUserBrief(
            task_id=sub_none.task_id,
            title="No Workspace Plan Task",
            objective="Generate summary.md deliverable cleanly.",
            requested_by="operator.alice",
            required_outputs=["summary.md"],
            acceptance_criteria=["summary.md verified"],
        )
        outcome_none = c_none.planning_service.create_plan_with_engine(
            brief=brief_none,
            auth_context=master_auth,
            timestamp=now,
        )
        assert outcome_none.outcome_status == "PLAN_READY"
        assert adapter_none.requests[-1].workspace_path is None
    finally:
        shutdown_application(c_none)
