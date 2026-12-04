"""Autonomous UX/UI Optimization & Human Control Experience Playwright E2E Verification."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import socket
import threading
import time
from typing import Callable
import urllib.request

from playwright.sync_api import sync_playwright
import uvicorn

from api.app import create_api_app
from api.auth import LocalPolicyAuthResolver
from api.bootstrap import ApplicationOverrides, build_application_container, shutdown_application
from core.governance.models import ApprovalPolicyContext, TrustedAuthContext
from core.runtime.container_contracts import ApplicationConfig
from core.runtime.contracts_app import SubmitTaskCommand
from core.runtime.pipeline import PipelineExecutionRequest
from engines.connections import EngineConnectionRef, EnvCredentialResolver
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
from engines.providers.gemini import GoogleGeminiAdapter
from engines.registry import EngineRegistry

REPO_ROOT = Path(__file__).resolve().parents[2]
UI_DIST_DIR = REPO_ROOT / "ui" / "dist"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class _UxAdapter(EngineAdapter):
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
        now = datetime.now(timezone.utc)
        if "quota-bound" in request.prompt:
            return EngineResult(
                request_id=request.request_id,
                provider_id="antigravity",
                adapter_id="antigravity_cli",
                connection_id="default_antigravity",
                platform_kind="agent_execution_platform",
                status="FAILED",
                error=EngineError(
                    error_code="QUOTA_EXCEEDED",
                    error_source="provider",
                    message="Monthly quota exhausted on default connection",
                    retryable=False,
                ),
                started_at=now,
                finished_at=now,
                duration_ms=10,
                telemetry=EngineTelemetry(
                    duration_ms=10,
                    telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                    telemetry_source="unavailable",
                ),
            )
        return EngineResult(
            request_id=request.request_id,
            provider_id="antigravity",
            adapter_id="antigravity_cli",
            connection_id="default_antigravity",
            platform_kind="agent_execution_platform",
            status="SUCCEEDED",
            response_text="UX control check completed.",
            started_at=now,
            finished_at=now,
            duration_ms=8,
            telemetry=EngineTelemetry(
                duration_ms=8,
                telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                telemetry_source="unavailable",
            ),
        )

    def execute(self, request: EngineRequest, *, connection=None, on_event=None) -> EngineResult:
        return self.execute_cancellable(request, connection=connection, on_event=on_event)


def _start_uvicorn(app) -> tuple[str, uvicorn.Server, threading.Thread]:
    port = _free_port()
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    th = threading.Thread(target=srv.run, daemon=True)
    th.start()
    base = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"{base}/api/v1/health", timeout=1.0) as r:
                if r.status == 200:
                    return base, srv, th
        except Exception:
            time.sleep(0.1)
    raise RuntimeError("Uvicorn server failed to start.")


def test_ux_human_control_accessibility_triage_and_responsive_e2e(tmp_path: Path) -> None:
    """Verify Ctrl+K palette, LiveOpsStrip, diagnostics, Error Prevention, WCAG 2.2 hooks & mobile/tablet layout."""
    assert (UI_DIST_DIR / "index.html").is_file(), "Build ui/ first via `cd ui; npm run build`."

    reg = EngineRegistry()
    reg.register_adapter(_UxAdapter(), set_default_for_provider=True)
    reg.register_adapter(GoogleGeminiAdapter(credential_resolver=EnvCredentialResolver()), set_default_for_provider=True)
    root = tmp_path / "ux_e2e"
    cfg = ApplicationConfig(
        db_path=root / "village.db",
        workspace_root=root / "workspace",
        output_root=root / "outputs",
        managed_temp_root=root / "managed_temp",
        runtime_dir=root / "runtime",
        agents_dir=REPO_ROOT / "agents",
    )
    container = build_application_container(cfg, overrides=ApplicationOverrides(engine_registry=reg))
    op_auth = TrustedAuthContext(
        actor_id="operator.alice",
        actor_kind="human_operator",
        auth_source="operator_session",
        authenticated=True,
        allowed_actions=["*"],
        allowed_tools=["*"],
    )
    now = datetime.now(timezone.utc)

    # Seed one FAILED/BLOCKED task via real execute_pipeline + one COMPLETED task for Error Prevention
    failed_sub = container.command_service.submit_task(
        SubmitTaskCommand(prompt="Run quota-bound export", title="Quota Failure Triage Task", auth_context=op_auth, timestamp=now)
    )
    failed_tid = failed_sub.task_id
    pipe_fail = container.coordinator.execute_pipeline(
        PipelineExecutionRequest(
            task_id=failed_tid,
            prompt="Run quota-bound export",
            auth_context=op_auth,
            timestamp=now,
        )
    )
    assert pipe_fail.task_status in {"FAILED", "BLOCKED"}
    assert pipe_fail.run_id is not None

    done_sub = container.command_service.submit_task(
        SubmitTaskCommand(prompt="Generate quick completion note", title="Terminal Lock Check Task", auth_context=op_auth, timestamp=now)
    )
    done_tid = done_sub.task_id
    pipe_done = container.coordinator.execute_pipeline(
        PipelineExecutionRequest(
            task_id=done_tid,
            prompt="Generate quick completion note",
            auth_context=op_auth,
            timestamp=now,
        )
    )
    assert pipe_done.task_status == "COMPLETED"

    # Seed a pending ApprovalRequest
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
        target_resource=f"task:{failed_tid}:temp",
        task_id=failed_tid,
        run_id=pipe_fail.run_id,
        request_fingerprint="c" * 64,
        policy_snapshot=ApprovalPolicyContext(
            matched_rule_ids=["gov.require_approval_sensitive_admin_ops"],
            rule_versions={"gov.require_approval_sensitive_admin_ops": "1.0.0"},
            reason_code="REQUIRE_APPROVAL",
        ),
        risk_summary="Operator confirmation for cleanup after failed export",
        requested_at=now,
    )

    app = create_api_app(
        container,
        auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.alice"),
        static_ui_dir=UI_DIST_DIR,
        owns_container=False,
    )
    base_url, srv, th = _start_uvicorn(app)
    page_errors: list[str] = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 840})
            page = context.new_page()
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            # 1. Home: WCAG skip link + aria-current + Urgent Attention Banner + LiveOpsStrip
            page.goto(f"{base_url}/#/home", wait_until="domcontentloaded")
            page.get_by_role("heading", name="Mission Control Home").wait_for(timeout=10000)
            assert page.locator("a.skip-link[href='#main-content']").count() == 1
            assert page.locator(".nav-item[aria-current='page']").count() == 1
            assert page.locator(".btn.mobile-menu-btn").is_visible() is False
            assert page.locator(".btn.mobile-close-btn").is_visible() is False

            # Theme switcher (dark / contrast / light) without browser storage persistence
            theme_sel = page.get_by_label("Chọn giao diện màu")
            theme_sel.select_option("dark")
            assert page.evaluate("() => document.documentElement.dataset.theme") == "dark"
            theme_sel.select_option("contrast")
            assert page.evaluate("() => document.documentElement.dataset.theme") == "contrast"
            theme_sel.select_option("light")
            assert page.evaluate("() => document.documentElement.dataset.theme") == "light"

            strip = page.get_by_role("region", name="Thanh giám sát trạng thái thời gian thực")
            strip.wait_for(timeout=10000)
            strip.get_by_text("Sự cố:").wait_for(timeout=10000)
            strip.get_by_text("Cần duyệt:").wait_for(timeout=10000)

            attn = page.locator("[data-component-id='mc.attention_banner']")
            attn.get_by_text("Phát hiện 1 tác vụ đang bị chặn hoặc thất bại").wait_for(timeout=10000)

            # 2. Triage click from Attention Banner -> Task Dashboard diagnostics + back/forward + search/sort
            attn.get_by_role("button", name="Truy vết sự cố ngay").click()
            page.get_by_role("heading", name="Task Dashboard").wait_for(timeout=10000)
            page.go_back()
            page.get_by_role("heading", name="Mission Control Home").wait_for(timeout=10000)
            page.go_forward()
            page.get_by_role("heading", name="Task Dashboard").wait_for(timeout=10000)

            diag = page.locator("[data-component-id='mc.task_diagnostics']")
            diag.get_by_text("QUOTA_EXCEEDED").wait_for(timeout=10000)
            diag.get_by_text("Monthly quota exhausted on default connection").wait_for(timeout=10000)
            assert diag.get_by_role("button", name="Tạm dừng").is_disabled() is True

            # Task Dashboard search & sort on Kanban board
            page.get_by_role("tab", name="Kanban").click()
            kanban = page.locator("[data-component-id='mc.kanban']")
            page.get_by_label("Tìm kiếm tác vụ").fill("Quota Failure")
            page.get_by_label("Sắp xếp tác vụ").select_option("priority")
            kanban.get_by_text("Quota Failure Triage Task").first.wait_for(timeout=10000)
            page.get_by_label("Tìm kiếm tác vụ").fill("")

            # Activity Journal filter chips + keyword search using classifyTimelineSeverity
            page.get_by_role("tab", name="Activity Journal").click()
            journal = page.locator("[data-component-id='mc.activity_journal']")
            journal.get_by_role("button", name="Lỗi & Cảnh báo").click()
            first_warn_row = journal.locator(".timeline-item").first
            first_warn_row.wait_for(timeout=10000)
            warn_evt = first_warn_row.locator(".mono").inner_text().strip()
            journal.get_by_label("Lọc sự kiện theo từ khóa").fill(warn_evt)
            journal.get_by_text(warn_evt).first.wait_for(timeout=10000)
            journal.get_by_role("button", name="Trạng thái Task").click()
            journal.get_by_label("Lọc sự kiện theo từ khóa").fill("task.status_changed")
            journal.get_by_text("task.status_changed").first.wait_for(timeout=10000)

            # 3. Ctrl+K Command Palette opens, filters, and Escape closes; then navigate to Chat via Palette
            page.keyboard.press("Control+k")
            dialog = page.get_by_role("dialog", name="Bảng lệnh nhanh")
            dialog.wait_for(timeout=5000)
            page.keyboard.press("Escape")
            assert page.get_by_role("dialog", name="Bảng lệnh nhanh").count() == 0

            page.get_by_role("button", name="Lệnh nhanh (Ctrl+K)").click()
            dialog.get_by_label("Tìm nhanh lệnh, màn hình, tác vụ hoặc nhân sự").fill("Giao việc mới")
            dialog.get_by_role("option", name="Giao việc mới cho Master", exact=False).click()
            page.get_by_role("heading", name="Chat với Master & Điều khiển Tác vụ").wait_for(timeout=10000)

            # Error Prevention in MasterChatView on terminal COMPLETED task
            page.get_by_label("Chọn nhiệm vụ đang theo dõi").select_option(done_tid)
            page.get_by_test_id("terminal-control-lock-hint").wait_for(timeout=10000)
            assert page.get_by_role("button", name="Tạm dừng (Pause)").is_disabled() is True
            assert page.get_by_role("button", name="Tiếp tục (Resume)").is_disabled() is True
            assert page.get_by_role("button", name="Hủy (Cancel)").is_disabled() is True

            # Master Chat Ctrl+Enter quick submit
            chat_prompt = page.get_by_placeholder("Mô tả rõ mục tiêu, tệp đầu vào hoặc tiêu chí nghiệm thu...")
            chat_prompt.fill("Verify keyboard shortcut task submission")
            chat_prompt.press("Control+Enter")
            page.get_by_text("Đã gửi yêu cầu tới Master").wait_for(timeout=10000)

            # 4. Approval empty-reject guard & Quick Rationale Chips
            page.goto(f"{base_url}/#/approvals?tab=approvals", wait_until="domcontentloaded")
            page.get_by_role("button", name="Từ chối", exact=True).first.click()
            page.get_by_text("Vui lòng nhập hoặc chọn lý do từ chối trước khi xác nhận.").wait_for(timeout=5000)
            page.get_by_role("button", name="+ Đã rà soát phạm vi và bằng chứng hợp lệ").first.click()
            assert (
                page.get_by_label(f"Lý do quyết định {apr.approval_id}").input_value()
                == "Đã rà soát phạm vi và bằng chứng hợp lệ"
            )

            # 5. Agent Explorer filter chips + search
            page.goto(f"{base_url}/#/agents", wait_until="domcontentloaded")
            page.get_by_role("button", name="Nhàn rỗi").click()
            page.get_by_label("Lọc nhân sự AI").fill("core.master")
            page.get_by_text("core.master").first.wait_for(timeout=10000)

            # 5b. Artifact Vault search, QA filter & Purge ConfirmationDialog (Escape cancels cleanly)
            page.goto(f"{base_url}/#/vault", wait_until="domcontentloaded")
            page.get_by_role("heading", name="Artifact Vault, QA Station & Comparison").wait_for(timeout=10000)
            page.locator("text=Đang tải dữ liệu...").wait_for(state="detached", timeout=10000)
            page.get_by_label("Tìm kiếm Artifact").fill("result.md")
            page.get_by_role("button", name="VERIFIED_PASS", exact=True).click()
            page.locator(".list-select").first.click()
            page.get_by_role("button", name="Đưa vào thùng rác").click()
            page.get_by_role("tab", name="Trash & Restore (1)").click()
            page.get_by_label("Tôi xác nhận hiểu rằng xóa vĩnh viễn (Purge) không thể hoàn tác và phải qua Approval Gate.").check()
            page.get_by_role("button", name="Xóa vĩnh viễn").first.click()
            alert_dlg = page.get_by_role("alertdialog")
            alert_dlg.wait_for(timeout=5000)
            page.keyboard.press("Escape")
            assert page.get_by_role("alertdialog").count() == 0
            page.get_by_role("button", name="Khôi phục", exact=True).first.click()

            # 6. Responsive checks across all 7 required viewports: zero horizontal overflow
            for vw, vh in [
                (1920, 1080),
                (1440, 900),
                (1366, 768),
                (1280, 840),
                (768, 1024),
                (390, 844),
                (360, 780),
            ]:
                page.set_viewport_size({"width": vw, "height": vh})
                page.goto(f"{base_url}/#/home", wait_until="domcontentloaded")
                page.get_by_role("heading", name="Mission Control Home").wait_for(timeout=10000)
                overflow = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
                assert overflow <= 2, f"Horizontal overflow {overflow}px detected at {vw}x{vh}"

            # Open mobile slide-over drawer at 360x780 and close with Escape
            page.get_by_role("button", name="Mở menu điều hướng").click()
            page.get_by_role("button", name="Đóng menu điều hướng").wait_for(state="visible", timeout=5000)
            page.keyboard.press("Escape")

            assert page.evaluate("() => window.localStorage.length") == 0
            assert page.evaluate("() => window.sessionStorage.length") == 0
            assert "credential_ref" not in page.content()
            assert not page_errors, f"Uncaught UX E2E errors: {page_errors}"

            context.close()
            browser.close()
    finally:
        srv.should_exit = True
        th.join(timeout=5.0)
        shutdown_application(container)
