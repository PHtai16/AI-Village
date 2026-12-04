"""Phase 13 / Gate H Real Browser End-to-End Verification (2D Mission Control UI + FastAPI + SQLite)."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import os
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
from core.contracts.identifiers import new_notification_id
from core.contracts.references import NotificationRef
from core.governance.models import ApprovalPolicyContext, TrustedAuthContext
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


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class _GateHControllableAdapter(EngineAdapter):
    """Deterministic engine adapter supporting both fast completion and controllable mid-run cancel."""

    def __init__(self) -> None:
        self.slow_prompt_token = "SLOW_CANCELLABLE_TASK"
        self.entered_slow = threading.Event()
        self.release_slow = threading.Event()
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
        local_cancel = threading.Event()
        if on_cancel_controller is not None:
            def _cancel_now() -> bool:
                local_cancel.set()
                return True

            on_cancel_controller(_cancel_now)

        if self.slow_prompt_token in request.prompt:
            self.entered_slow.set()
            deadline = time.monotonic() + 8.0
            while time.monotonic() < deadline:
                if (cancel_event is not None and cancel_event.is_set()) or local_cancel.is_set():
                    now = datetime.now(timezone.utc)
                    return EngineResult(
                        request_id=request.request_id,
                        provider_id="antigravity",
                        adapter_id="antigravity_cli",
                        connection_id=connection.connection_id if connection else "default_antigravity",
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
                    )
                if self.release_slow.is_set():
                    break
                time.sleep(0.05)

        if self.on_execute_hook is not None:
            self.on_execute_hook(request)

        now = datetime.now(timezone.utc)
        if request.workspace_path:
            ws = Path(request.workspace_path)
            ws.mkdir(parents=True, exist_ok=True)
            (ws / "mission_report.md").write_text(
                f"# Mission Report\n\nPrompt: {request.prompt}\nRequest: {request.request_id}\n",
                encoding="utf-8",
            )
        return EngineResult(
            request_id=request.request_id,
            provider_id="antigravity",
            adapter_id="antigravity_cli",
            connection_id=connection.connection_id if connection else "default_antigravity",
            platform_kind="agent_execution_platform",
            status="SUCCEEDED",
            response_text="Gate H deterministic deliverable ready.",
            started_at=now,
            finished_at=now,
            duration_ms=15,
            telemetry=EngineTelemetry(
                duration_ms=15,
                input_tokens=None,
                output_tokens=None,
                total_tokens=None,
                estimated_cost_usd=None,
                actual_cost_usd=None,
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


def test_phase_13_gate_h_2d_mission_control_browser_e2e(tmp_path: Path) -> None:
    """Gate H (Offline Browser E2E): exercise all 2D Mission Control sections end-to-end in Chromium."""
    assert (UI_DIST_DIR / "index.html").is_file(), "Run 'npm run build' in ui/ before Gate H browser E2E."

    adapter = _GateHControllableAdapter()
    reg = EngineRegistry()
    reg.register_adapter(adapter, set_default_for_provider=True)
    reg.register_adapter(GoogleGeminiAdapter(credential_resolver=EnvCredentialResolver()), set_default_for_provider=True)

    root = tmp_path / "gate_h"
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
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 840})
            page = context.new_page()
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            # 1. P13.01: Mission Control Home (7 regions, null truthfulness, responsive mobile)
            page.goto(f"{base_url}/#/home", wait_until="domcontentloaded")
            page.get_by_role("heading", name="Mission Control Home").wait_for(timeout=10000)
            page.get_by_text("Không có dữ liệu từ Provider").first.wait_for(timeout=10000)
            body_text = page.inner_text("body")
            assert "Action Required" in body_text
            assert "Resource Snapshot" in body_text
            assert "My Tasks" in body_text
            assert "Recent Deliveries" in body_text
            assert "Activity Timeline" in body_text
            assert "Không có dữ liệu từ Provider" in body_text

            # Mobile viewport check (390px)
            page.set_viewport_size({"width": 390, "height": 844})
            page.get_by_role("button", name="Mở menu điều hướng").wait_for(state="visible")
            page.set_viewport_size({"width": 1280, "height": 840})

            # 2. P13.02: Chat with Master -> background slow task -> mid-run Cancel via UI
            page.goto(f"{base_url}/#/chat", wait_until="domcontentloaded")
            page.get_by_role("heading", name="Chat với Master & Điều khiển Tác vụ").wait_for(timeout=10000)
            page.get_by_label("Chế độ chạy").select_option("background")
            page.get_by_label("Nội dung yêu cầu").fill(f"Run {adapter.slow_prompt_token} and verify UI interrupt")
            page.get_by_role("button", name="Gửi cho Master").click()
            assert adapter.entered_slow.wait(timeout=5.0), "Background task did not reach engine adapter"
            page.get_by_role("button", name="Hủy (Cancel)").click()
            page.get_by_text("Tín hiệu CANCEL:").first.wait_for(timeout=10000)

            # Submit second synchronous task with real Meeting hook to populate deliverables + meeting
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
                            agenda="Review Gate H deliverable quality",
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
                            statement="Deliverable report produced cleanly in workspace.",
                            auth_context=auth,
                            timestamp=datetime.now(timezone.utc),
                        )
                    )
                    container.meeting_coordinator.record_master_decision(
                        MasterDecisionRequest(
                            meeting_id=mtg.meeting.meeting_id,
                            task_id=t.task_id,
                            run_id=t.active_run_id,
                            chosen_option="Deliver mission_report.md after QA check",
                            decision_summary="Proceed with QA verification and delivery.",
                            user_visible_rationale="All requirements satisfied and traceable.",
                            evidence_references=["ev_gate_h_placeholder"],
                            action_items=["Run QA verification"],
                            auth_context=auth,
                            timestamp=datetime.now(timezone.utc),
                        )
                    )

            adapter.on_execute_hook = _meeting_hook
            try:
                page.get_by_label("Chế độ chạy").select_option("sync")
                page.get_by_label("Tiêu đề ngắn (tùy chọn)").fill("Gate H Report Task")
                page.get_by_label("Nội dung yêu cầu").fill("Produce final Gate H verified deliverable report")
                page.get_by_role("button", name="Gửi cho Master").click()
                page.get_by_text("(COMPLETED)").first.wait_for(timeout=15000)
                page.locator(".task-live-box").get_by_text("Gate H Report Task").wait_for(timeout=10000)
            finally:
                adapter.on_execute_hook = None

            # 3. P13.03: Task Dashboard (Checklist x/y, Timing stable after reload, Kanban guard)
            page.get_by_role("button", name="Mở Checklist đầy đủ").click()
            page.get_by_role("heading", name="Task Dashboard").wait_for(timeout=10000)
            chk_panel = page.locator("[data-component-id='mc.task_checklist']")
            chk_panel.get_by_text("Gate H Report Task").wait_for(timeout=10000)
            chk_panel.get_by_text("1 / 1 bước").wait_for(timeout=10000)
            checklist_text = chk_panel.inner_text()
            assert "bước" in checklist_text and "%" not in checklist_text

            page.get_by_role("tab", name="Task Timing").click()
            timing_panel = page.locator("[data-component-id='mc.task_timing']")
            timing_panel.get_by_text("Tổng thời gian thực thi").wait_for(timeout=10000)
            page.reload(wait_until="domcontentloaded")
            page.get_by_role("tab", name="Task Timing").wait_for(timeout=10000)
            page.get_by_role("tab", name="Task Timing").click()
            timing_panel.get_by_text("COMPLETED").wait_for(timeout=10000)

            page.get_by_role("tab", name="Kanban").click()
            completed_tasks = container.store.tasks.list_tasks(status="COMPLETED")
            assert completed_tasks
            completed_tid = completed_tasks[-1].task_id
            page.get_by_label(f"Chuyển trạng thái {completed_tid}").select_option("RUNNING")
            page.get_by_text("Bị chặn bởi State Machine Guard").wait_for(timeout=10000)

            # 4. P13.04: Agent & Department Explorer
            page.goto(f"{base_url}/#/agents", wait_until="domcontentloaded")
            page.get_by_role("heading", name="Agent & Department Explorer").wait_for(timeout=10000)
            page.get_by_text("Phòng ban (9)").first.wait_for(timeout=10000)
            page.get_by_text("core.master").first.wait_for(timeout=10000)
            assert "tools.allowed" not in page.inner_text("body")

            # 5. P13.05: Meeting Room 2D
            page.goto(f"{base_url}/#/meetings", wait_until="domcontentloaded")
            page.get_by_role("heading", name="Phòng họp đa Agent 2D").wait_for(timeout=10000)
            page.get_by_text("Review Gate H deliverable quality").first.wait_for(timeout=10000)
            page.get_by_text("Proceed with QA verification and delivery.").first.wait_for(timeout=10000)

            # 6. P13.06: Approval Center & Action Inbox vs Notifications
            apr = container.approval_service.create_approval_request(
                requester=TrustedAuthContext(
                    actor_id="core.master",
                    actor_kind="master_agent",
                    auth_source="application_boundary",
                    authenticated=True,
                    allowed_actions=["approval.request"],
                    allowed_tools=[],
                ),
                action="files.delete",
                target_resource=f"task:{completed_tid}",
                task_id=completed_tid,
                run_id=None,
                request_fingerprint="b" * 64,
                policy_snapshot=ApprovalPolicyContext(
                    matched_rule_ids=["gov.require_approval_sensitive_admin_ops"],
                    rule_versions={"gov.require_approval_sensitive_admin_ops": "1.0.0"},
                    reason_code="REQUIRE_APPROVAL",
                ),
                risk_summary="Approve Gate H cleanup test",
                requested_at=datetime.now(timezone.utc),
            )
            ev_entries = container.store.events.read_entries(task_id=completed_tid, limit=5)
            container.store.metadata.save_notification(
                NotificationRef(
                    notification_id=new_notification_id(),
                    task_id=completed_tid,
                    run_id=None,
                    event_id=ev_entries[0].event.event_id,
                    severity="INFO",
                    notification_type="TASK_UPDATE",
                    created_at=datetime.now(timezone.utc),
                )
            )
            page.goto(f"{base_url}/#/approvals?tab=inbox", wait_until="domcontentloaded")
            page.get_by_text("Approve Gate H cleanup test").first.wait_for(timeout=10000)
            page.get_by_role("tab", name="Approval Center", exact=False).click()
            page.get_by_label(f"Lý do quyết định {apr.approval_id}").fill("Đã kiểm tra hợp lệ qua Gate H UI")
            page.get_by_role("button", name="Phê duyệt").first.click()
            page.get_by_text(f"Đã ghi nhận quyết định APPROVED cho {apr.approval_id}").wait_for(timeout=10000)

            page.get_by_role("tab", name="Notifications", exact=False).click()
            page.get_by_role("button", name="Đã đọc").first.click()

            # 7. P13.07: Vault UI (Preview, Download SHA-256, Comparison, Trash & Restore)
            page.goto(f"{base_url}/#/vault", wait_until="domcontentloaded")
            page.get_by_role("heading", name="Artifact Vault, QA Station & Comparison").wait_for(timeout=10000)
            cabinet = page.locator("[data-component-id='mc.artifact_cabinet']")
            cabinet.get_by_text("Gate H deterministic deliverable ready.").wait_for(timeout=10000)
            artifacts = container.artifact_vault.list_artifacts(auth_context=auth, timestamp=datetime.now(timezone.utc))
            art = artifacts[0]
            with urllib.request.urlopen(f"{base_url}/api/v1/artifacts/{art.artifact_id}/download") as dl_resp:
                dl_bytes = dl_resp.read()
                assert hashlib.sha256(dl_bytes).hexdigest() == art.blob_sha256

            page.get_by_role("tab", name="Comparison Board").click()
            page.get_by_role("button", name="Đối chiếu hai phiên bản").click()
            page.locator("[data-component-id='mc.comparison_board']").get_by_text("Chế độ so sánh:").wait_for(timeout=10000)

            page.get_by_role("tab", name="Artifact Cabinet", exact=False).click()
            page.get_by_role("button", name="Đưa vào thùng rác").click()
            page.get_by_role("tab", name="Trash & Restore (1)").wait_for(timeout=10000)
            page.get_by_role("tab", name="Trash & Restore (1)").click()
            page.get_by_role("button", name="Khôi phục", exact=True).first.click()
            page.get_by_role("tab", name="Trash & Restore (0)").wait_for(timeout=10000)

            # 8. P13.08: Resources, BYOK Provider Manager, Engine Status, Zero localStorage/DOM secret leak
            page.goto(f"{base_url}/#/resources", wait_until="domcontentloaded")
            page.get_by_text("Không có dữ liệu từ Provider").first.wait_for(timeout=10000)
            page.get_by_role("tab", name="Engine Status", exact=False).click()
            page.get_by_text("CONFIGURED_NOT_CHECKED").first.wait_for()
            page.get_by_role("button", name="Kiểm tra sức khỏe Engine thật").click()
            page.get_by_text("VERIFIED_AVAILABLE").first.wait_for(timeout=10000)

            # Verify zero secrets or credential_ref in browser storage or DOM
            ls_len = page.evaluate("() => window.localStorage.length")
            ss_len = page.evaluate("() => window.sessionStorage.length")
            assert ls_len == 0 and ss_len == 0
            assert "credential_ref" not in page.content()

            # 9. Global Search verification
            page.get_by_label("Tìm kiếm toàn hệ thống").fill("Gate H Report Task")
            page.get_by_role("button", name="Tìm").click()
            page.get_by_text("Tìm thấy").first.wait_for(timeout=10000)

            assert not page_errors, f"Uncaught browser page errors: {page_errors}"
            context.close()
            browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5.0)
        shutdown_application(container)


@pytest.mark.skipif(
    os.getenv("AI_VILLAGE_RUN_LIVE") != "1",
    reason="Requires AI_VILLAGE_RUN_LIVE=1 to execute real agy.exe through Gate H UI",
)
def test_phase_13_gate_h_live_antigravity_ui_e2e(tmp_path: Path) -> None:
    """Opt-in live Gate H test driving real agy.exe via 2D Mission Control UI."""
    assert (UI_DIST_DIR / "index.html").is_file()
    root = tmp_path / "gate_h_live"
    cfg = ApplicationConfig(
        db_path=root / "village.db",
        workspace_root=root / "workspace",
        output_root=root / "outputs",
        managed_temp_root=root / "managed_temp",
        runtime_dir=root / "runtime",
        agents_dir=REPO_ROOT / "agents",
    )
    container = build_application_container(cfg)
    app = create_api_app(container, static_ui_dir=UI_DIST_DIR, owns_container=False)
    base_url, server, thread = _start_uvicorn_server(app)
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1280, "height": 840})
            page.goto(f"{base_url}/#/chat", wait_until="domcontentloaded")
            page.get_by_label("Chế độ chạy").wait_for(timeout=10000)
            page.get_by_label("Chế độ chạy").select_option("sync")
            page.get_by_label("Nội dung yêu cầu").fill("Create a concise live_ui_check.txt confirming Gate H live run")
            page.get_by_role("button", name="Gửi cho Master").click()
            page.get_by_text("(COMPLETED)").first.wait_for(timeout=120000)
            browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5.0)
        shutdown_application(container)
