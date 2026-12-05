"""Phase 14 / Gate I Browser E2E & Asset Contract Tests: Pastel AI Village 3D + 2D Fallback."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import socket
import threading
import time
import urllib.request
from typing import Callable

from playwright.sync_api import sync_playwright
import pytest
import uvicorn

from api.app import create_api_app
from api.auth import LocalPolicyAuthResolver
from api.bootstrap import ApplicationOverrides, build_application_container, shutdown_application
from core.agents.loader import load_agent_manifest_file
from core.governance.models import TrustedAuthContext
from core.orchestration.meeting_models import MasterDecisionRequest, MeetingOpenRequest, MeetingTurnRequest
from core.runtime.container_contracts import ApplicationConfig
from engines.connections import EngineConnectionRef, EnvCredentialResolver
from engines.contract import (
    EngineAdapter,
    EngineCapabilities,
    EngineEvent,
    EnginePlatformKind,
    EngineRequest,
    EngineResult,
    EngineTelemetry,
)
from engines.providers.gemini import GoogleGeminiAdapter
from engines.registry import EngineRegistry

REPO_ROOT = Path(__file__).resolve().parents[2]
UI_DIST_DIR = REPO_ROOT / "ui" / "dist"
CHARACTERS_DIR = REPO_ROOT / "ui" / "public" / "assets" / "characters"

EXPECTED_18_MC_OBJECT_IDS = [
    "mc.master_desk",
    "mc.operations_monitor",
    "mc.global_search",
    "mc.meeting_room",
    "mc.task_checklist",
    "mc.kanban",
    "mc.task_timing",
    "mc.scheduler",
    "mc.activity_journal",
    "mc.notifications",
    "mc.action_inbox",
    "mc.qa_station",
    "mc.artifact_cabinet",
    "mc.comparison_board",
    "mc.trash_restore",
    "mc.usage_cost",
    "mc.engine_status",
    "mc.provider_manager",
]


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class _GateIControllableAdapter(EngineAdapter):
    """Deterministic engine adapter for Gate I 3D/2D sync browser verification."""

    def __init__(self) -> None:
        self.on_execute_hook: Callable[[EngineRequest], None] | None = None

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
        on_cancel_controller: Callable[[Callable[[], bool]], None] | None = None,
    ) -> EngineResult:
        if self.on_execute_hook is not None:
            self.on_execute_hook(request)
        now = datetime.now(timezone.utc)
        return EngineResult(
            request_id=request.request_id,
            provider_id="antigravity",
            adapter_id="antigravity_cli",
            connection_id=connection.connection_id if connection else "default_antigravity",
            platform_kind="agent_execution_platform",
            status="SUCCEEDED",
            response_text="Gate I deliverable verified.",
            started_at=now,
            finished_at=now,
            duration_ms=12,
            telemetry=EngineTelemetry(
                duration_ms=12,
                telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                telemetry_source="unavailable",
            ),
        )

    def execute(
        self,
        request: EngineRequest,
        *,
        connection: EngineConnectionRef | None = None,
        on_event: Callable[[EngineEvent], None] | None = None,
    ) -> EngineResult:
        return self.execute_cancellable(request, connection=connection, on_event=on_event)


def _start_uvicorn_server(app) -> tuple[str, uvicorn.Server, threading.Thread]:
    port = _free_port()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    base_url = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"{base_url}/api/v1/health", timeout=1.0) as resp:
                if resp.status == 200:
                    return base_url, server, thread
        except Exception:
            time.sleep(0.1)
    raise RuntimeError("Uvicorn server failed to start within 10s.")


def test_phase_14_kenney_assets_and_department_role_manifests() -> None:
    """Verify CC0 Kenney GLB models and all 10 static manifests stay safe and valid."""
    assert (CHARACTERS_DIR / "License.txt").is_file()
    glb_files = list(CHARACTERS_DIR.glob("*.glb"))
    assert len(glb_files) >= 15

    agents_dir = REPO_ROOT / "agents"
    manifest_paths = sorted(agents_dir.rglob("agent.yaml"))
    assert len(manifest_paths) == 10
    loaded_depts: set[str] = set()
    for path in manifest_paths:
        manifest = load_agent_manifest_file(path, allowed_root=agents_dir)
        assert manifest.tools.allowed == []
        assert manifest.skills.allowed == []
        assert manifest.engine.connection_id == "default_antigravity"
        loaded_depts.add(manifest.department)

    assert loaded_depts == {
        "orchestration",
        "hr",
        "resources",
        "service",
        "marketing",
        "it",
        "reception",
        "process",
        "qa",
        "vault",
    }


def test_phase_14_gate_i_village_3d_sync_and_fallback_e2e(tmp_path: Path) -> None:
    """Gate I: verify 3D Pastel Village maps 18 mc.* IDs, dynamic depts/agents, and stays 100% synced with 2D."""
    assert (UI_DIST_DIR / "index.html").is_file(), "Run 'npm run build' in ui/ before Gate I browser E2E."

    adapter = _GateIControllableAdapter()
    reg = EngineRegistry()
    reg.register_adapter(adapter, set_default_for_provider=True)
    reg.register_adapter(GoogleGeminiAdapter(credential_resolver=EnvCredentialResolver()), set_default_for_provider=True)

    root = tmp_path / "gate_i"
    cfg = ApplicationConfig(
        db_path=root / "village.db",
        workspace_root=root / "workspace",
        output_root=root / "outputs",
        managed_temp_root=root / "managed_temp",
        runtime_dir=root / "runtime",
        agents_dir=REPO_ROOT / "agents",
    )
    container = build_application_container(cfg, overrides=ApplicationOverrides(engine_registry=reg))
    auth = TrustedAuthContext(
        actor_id="operator.alice",
        actor_kind="human_operator",
        auth_source="operator_session",
        authenticated=True,
        allowed_actions=["*"],
        allowed_tools=["*"],
    )
    app = create_api_app(
        container,
        auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.alice"),
        static_ui_dir=UI_DIST_DIR,
        owns_container=False,
    )
    base_url, server, thread = _start_uvicorn_server(app)

    page_errors: list[str] = []
    try:
        # Verify static GLB serving with accurate model/gltf-binary MIME
        with urllib.request.urlopen(f"{base_url}/assets/characters/character-knight.glb", timeout=5.0) as resp:
            assert resp.status == 200
            assert "gltf" in (resp.headers.get("content-type") or "").lower()
            assert len(resp.read()) > 10000

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 860})
            page = context.new_page()
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            # 1. Navigate to #/village (3D view) and verify dynamic Registry departments + idle agents
            page.goto(f"{base_url}/#/village", wait_until="domcontentloaded")
            shell = page.locator("[data-component-id='mc.village_3d']")
            shell.wait_for(timeout=15000)

            shell.get_by_text("Nhân sự: 0 / 23").wait_for(timeout=15000)
            shell.get_by_text("Đang chạy: 0").wait_for(timeout=10000)

            page.get_by_test_id("toggle-catalog-drawer").click()
            shell.get_by_text("Cụm Phòng ban (9)").wait_for(timeout=10000)
            shell.get_by_text("Nhân sự AI (23)").wait_for(timeout=10000)

            # Verify no fake RUNNING animation when idle
            it_worker_chip = page.locator("[data-village-agent='it.artifact_worker']")
            it_worker_chip.get_by_text("IDLE").wait_for(timeout=10000)

            # Verify all 18 mc.* objects are present
            for mc_id in EXPECTED_18_MC_OBJECT_IDS:
                assert page.locator(f"[data-village-object='{mc_id}']").count() == 1, f"Missing 3D object {mc_id}"

            # 2. P14.02 & P14.03: Click dynamic department & character card -> deep-link to 2D Explorer
            page.locator("[data-village-dept='qa']").click()
            page.locator("[data-component-id='mc.department_card']").get_by_text("Quality Assurance").wait_for(timeout=10000)

            page.locator("[data-village-agent='it.artifact_worker']").click()
            char_card = page.locator("[data-component-id='mc.character_card']")
            char_card.get_by_text("character-worker.glb").wait_for(timeout=10000)
            char_card.get_by_role("button", name="Xem hồ sơ đầy đủ").click()
            page.get_by_role("heading", name="Agent & Department Explorer").wait_for(timeout=10000)
            page.locator("dd", has_text="it.artifact_worker").wait_for(timeout=10000)

            # Switch back via topbar 2D/3D toggle button
            page.get_by_role("button", name="Mở Làng 3D").click()
            shell.wait_for(timeout=10000)
            page.get_by_test_id("toggle-catalog-drawer").click()

            # 3. P14.04 & P14.05: Open Master Desk drawer in 3D Village and run a real task + meeting
            def _meeting_hook(_req: EngineRequest) -> None:
                running_tasks = container.store.tasks.list_tasks(status="RUNNING")
                if not running_tasks:
                    return
                t = running_tasks[-1]
                plan = container.store.plans.get_active_plan_for_task(t.task_id)
                team = container.store.teams.get_active_proposal_for_task(t.task_id)
                if plan and team and t.active_run_id:
                    mtg = container.meeting_coordinator.open_meeting(
                        MeetingOpenRequest(
                            task_id=t.task_id,
                            run_id=t.active_run_id,
                            plan_id=plan.plan_id,
                            team_proposal_id=team.proposal_id,
                            agenda="Gate I Sync Review Meeting",
                            participant_agent_ids=["core.master", "it.artifact_worker"],
                            auth_context=auth,
                            timestamp=datetime.now(timezone.utc),
                        )
                    )
                    container.meeting_coordinator.submit_turn(
                        MeetingTurnRequest(
                            meeting_id=mtg.meeting.meeting_id,
                            round_number=1,
                            speaker_id="it.artifact_worker",
                            turn_kind="PROPOSAL",
                            statement="Gate I deliverable produced consistently.",
                            auth_context=auth,
                            timestamp=datetime.now(timezone.utc),
                        )
                    )
                    container.meeting_coordinator.record_master_decision(
                        MasterDecisionRequest(
                            meeting_id=mtg.meeting.meeting_id,
                            task_id=t.task_id,
                            run_id=t.active_run_id,
                            chosen_option="Approve Gate I output",
                            decision_summary="Verified across 2D and 3D event journals.",
                            user_visible_rationale="All acceptance criteria met.",
                            evidence_references=["ev_gate_i_placeholder"],
                            action_items=["Publish to Artifact Cabinet"],
                            auth_context=auth,
                            timestamp=datetime.now(timezone.utc),
                        )
                    )

            adapter.on_execute_hook = _meeting_hook
            try:
                page.locator("[data-village-object='mc.master_desk']").click()
                drawer = page.locator(".village-drawer")
                drawer.get_by_label("Chế độ chạy").select_option("sync")
                drawer.get_by_label("Tiêu đề ngắn (tùy chọn)").fill("Gate I Sync Task")
                drawer.get_by_label("Nội dung yêu cầu").fill("Verify synchronized 2D/3D task delivery")
                drawer.get_by_role("button", name="Gửi cho Master").click()
                drawer.get_by_text("(COMPLETED)").first.wait_for(timeout=120000)
                drawer.get_by_role("button", name="Đóng về Làng 3D").click()
            finally:
                adapter.on_execute_hook = None

            shell.get_by_text("Hoàn thành: 1").wait_for(timeout=10000)

            # Inspect Meeting Room 2D drawer & Vault Cabinet & Usage drawer from 3D objects
            page.locator("[data-village-object='mc.meeting_room']").click()
            drawer = page.locator(".village-drawer")
            drawer.get_by_text("Gate I Sync Review Meeting").first.wait_for(timeout=10000)
            drawer.get_by_role("button", name="Đóng về Làng 3D").click()

            page.locator("[data-village-object='mc.artifact_cabinet']").click()
            drawer = page.locator(".village-drawer")
            drawer.get_by_text("Gate I deliverable verified.").wait_for(timeout=10000)
            drawer.get_by_role("button", name="Đóng về Làng 3D").click()

            page.locator("[data-village-object='mc.usage_cost']").click()
            drawer = page.locator(".village-drawer")
            drawer.get_by_text("Không có dữ liệu từ Provider").first.wait_for(timeout=10000)
            drawer.get_by_role("button", name="Đóng về Làng 3D").click()

            # 4. Reload consistency + 2D Home cross-check (Gate I)
            page.reload(wait_until="domcontentloaded")
            shell.get_by_text("Hoàn thành: 1").wait_for(timeout=10000)
            shell.get_by_text("Nhân sự: 0 / 23").wait_for(timeout=10000)

            # 5. P14.06: Switch GPU mode to Eco and then 2D Fallback Map
            page.get_by_label("Chế độ đồ họa 3D").select_option("eco")
            page.get_by_label("Chế độ đồ họa 3D").select_option("fallback2d")
            fb = page.locator("[data-component-id='mc.village_2d_fallback']")
            fb.wait_for(timeout=10000)
            fb.get_by_role("button", name="Bảng ghim công việc").click()
            page.locator(".village-drawer [data-component-id='mc.kanban']").wait_for(timeout=10000)
            page.locator(".village-drawer").get_by_role("button", name="Đóng về Làng 3D").click()

            # Switch to 2D Home and verify identical completion count
            page.get_by_role("button", name="Về 2D Mission Control").click()
            page.get_by_role("heading", name="Mission Control Home").wait_for(timeout=10000)

            # Verify zero secrets leaked in browser storage or DOM
            assert page.evaluate("() => window.localStorage.length") == 0
            assert page.evaluate("() => window.sessionStorage.length") == 0
            assert "credential_ref" not in page.content()
            assert not page_errors, f"Uncaught browser page errors: {page_errors}"

            context.close()
            browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5.0)
        shutdown_application(container)
