"""Phase 15 / P15.04: Comprehensive Chromium E2E across 2D Mission Control, Notifications, QA, Diff, Trash & 3D Sync."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
from pathlib import Path
import socket
import threading
import time
import urllib.request
from typing import Callable

from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright
import uvicorn

from api.app import create_api_app
from api.auth import LocalPolicyAuthResolver
from api.bootstrap import ApplicationOverrides, build_application_container, shutdown_application
from core.contracts import Run, new_evidence_id, new_notification_id, new_run_id
from core.contracts.references import NotificationRef
from core.governance.models import TrustedAuthContext
from core.orchestration.meeting_models import MasterDecisionRequest, MeetingOpenRequest, MeetingTurnRequest
from core.runtime.contracts_app import SubmitTaskCommand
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


class _P15BrowserAdapter(EngineAdapter):
    """Deterministic engine adapter for P15.04 comprehensive browser E2E."""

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
        return EngineResult(
            request_id=request.request_id,
            provider_id="antigravity",
            adapter_id="antigravity_cli",
            connection_id="default_antigravity",
            platform_kind="agent_execution_platform",
            status="SUCCEEDED",
            response_text="Phase 15 verified output",
            started_at=now,
            finished_at=now,
            duration_ms=10,
            telemetry=EngineTelemetry(
                duration_ms=10,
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


def test_p15_04_comprehensive_2d_3d_browser_e2e(tmp_path: Path) -> None:
    """Verify Notifications deep-link, QA linkage, Diff comparison, Search permissions, Shared Trash guard & 2D/3D sync."""
    assert (UI_DIST_DIR / "index.html").is_file(), "Build ui/ first with npm run build."

    reg = EngineRegistry()
    reg.register_adapter(_P15BrowserAdapter(), set_default_for_provider=True)
    reg.register_adapter(GoogleGeminiAdapter(credential_resolver=EnvCredentialResolver()), set_default_for_provider=True)
    root = tmp_path / "p15_04"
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

    # Seed Task A + Task B with versioned text artifacts (v1.0.0 -> v1.1.0), shared artifact, QA evidence, and Notification
    t_a = container.command_service.submit_task(
        SubmitTaskCommand(prompt="Prepare alpha release report", title="Alpha Report Task", auth_context=op_auth, timestamp=now)
    )
    t_b = container.command_service.submit_task(
        SubmitTaskCommand(prompt="Keep shared consumer report intact", title="Beta Consumer Task", auth_context=op_auth, timestamp=now)
    )
    r_a = Run(run_id=new_run_id(), task_id=t_a.task_id, runtime_id="custom.master_worker_v1")
    r_b = Run(run_id=new_run_id(), task_id=t_b.task_id, runtime_id="custom.master_worker_v1")
    container.store.runs.create_run(r_a)
    container.store.runs.create_run(r_b)

    art_v1 = container.artifact_vault.register_artifact(
        auth_context=op_auth,
        task_id=t_a.task_id,
        run_id=r_a.run_id,
        owner_agent_id="it.artifact_worker",
        logical_key="alpha_spec",
        relative_path="output/alpha_spec.md",
        content_bytes=b"line 1: initial draft\nline 2: value=100\n",
        version="1.0.0",
        timestamp=now,
    )
    ev_id = new_evidence_id()
    art_v2 = container.artifact_vault.register_artifact(
        auth_context=op_auth,
        task_id=t_a.task_id,
        run_id=r_a.run_id,
        owner_agent_id="it.artifact_worker",
        logical_key="alpha_spec",
        relative_path="output/alpha_spec.md",
        content_bytes=b"line 1: initial draft\nline 2: value=250 verified\n",
        version="1.1.0",
        verification_status="VERIFIED_PASS",
        evidence_reference=ev_id,
        timestamp=now,
    )
    shared_art = container.artifact_vault.register_artifact(
        auth_context=op_auth,
        task_id=t_a.task_id,
        run_id=r_a.run_id,
        owner_agent_id="vault.archive_curator",
        logical_key="shared_bundle",
        relative_path="output/shared_bundle.txt",
        content_bytes=b"shared bundle bytes preserved",
        version="1.0.0",
        timestamp=now,
    )
    container.artifact_vault.attach_task_reference(
        shared_art.artifact_id,
        referencing_task_id=t_b.task_id,
        referencing_run_id=r_b.run_id,
        auth_context=op_auth,
        timestamp=now,
    )
    container.evidence_vault.record_evidence(
        auth_context=op_auth,
        evidence_kind="qa_log",
        task_id=t_a.task_id,
        run_id=r_a.run_id,
        artifact_id=art_v2.artifact_id,
        evidence_id=ev_id,
        summary="Deterministic QA check verified alpha_spec v1.1.0 SHA-256",
        timestamp=now,
    )
    ev_entries = container.store.events.read_entries(task_id=t_a.task_id, limit=5)
    container.store.metadata.save_notification(
        NotificationRef(
            notification_id=new_notification_id(),
            task_id=t_a.task_id,
            run_id=r_a.run_id,
            event_id=ev_entries[0].event.event_id,
            severity="WARNING",
            notification_type="QA_RESULT",
            created_at=now,
        )
    )

    app = create_api_app(
        container,
        auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.alice"),
        static_ui_dir=UI_DIST_DIR,
        owns_container=False,
    )
    # Verify global search enforces permissions: unassigned worker sees ZERO private tasks/artifacts/projects; blocked action gets 403
    unassigned_worker = TrustedAuthContext(
        actor_id="worker.unassigned",
        actor_kind="worker_agent",
        auth_source="application_boundary",
        authenticated=True,
        allowed_actions=["task.read"],
        assigned_task_ids=[],
    )
    unassigned_app = create_api_app(container, auth_resolver=lambda _req: unassigned_worker, owns_container=False)
    search_scoped = TestClient(unassigned_app).get("/api/v1/search?q=Alpha")
    assert search_scoped.status_code == 200
    assert search_scoped.json()["hits"] == []

    denied_actor = TrustedAuthContext(
        actor_id="viewer.none",
        actor_kind="worker_agent",
        auth_source="application_boundary",
        authenticated=True,
        allowed_actions=["status.only"],
        allowed_tools=[],
    )
    denied_app = create_api_app(container, auth_resolver=lambda _req: denied_actor, owns_container=False)
    assert TestClient(denied_app).get("/api/v1/search?q=Alpha").status_code == 403

    base_url, srv, th = _start_uvicorn(app)
    page_errors: list[str] = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 860})
            page = context.new_page()
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            # 1. Home + NotificationBell deep-link straight to Vault/Task target
            page.goto(f"{base_url}/#/home", wait_until="domcontentloaded")
            page.get_by_role("heading", name="Mission Control Home").wait_for(timeout=10000)
            page.get_by_text("Không có dữ liệu từ Provider").first.wait_for(timeout=10000)

            page.get_by_role("button", name="Thông báo hệ thống").click()
            page.locator(".notif-drawer .notif-item", has_text="QA_RESULT").first.get_by_role(
                "button", name="Mở đối tượng"
            ).click()
            page.get_by_role("heading", name="Artifact Vault, QA Station & Comparison").wait_for(timeout=10000)

            # 2. QA Inspection linked to Task A + artifact
            page.get_by_role("tab", name="QA Inspection").click()
            qa_panel = page.locator("[data-component-id='mc.qa_station']")
            qa_panel.get_by_text("Deterministic QA check verified alpha_spec v1.1.0 SHA-256").wait_for(timeout=10000)

            # 3. Deterministic Comparison Board diff between v1.0.0 and v1.1.0
            page.get_by_role("tab", name="Comparison Board").click()
            cmp_panel = page.locator("[data-component-id='mc.comparison_board']")
            selects = cmp_panel.locator("select")
            selects.nth(0).select_option(art_v1.artifact_id)
            selects.nth(1).select_option(art_v2.artifact_id)
            cmp_panel.get_by_role("button", name="Đối chiếu hai phiên bản").click()
            cmp_panel.get_by_text("deterministic_text_diff").wait_for(timeout=10000)
            cmp_panel.get_by_text("+line 2: value=250 verified").wait_for(timeout=10000)

            # 4. Trash shared artifact through UI -> verify SHARED_PROTECTED disables Purge and restore preserves Task B bytes
            page.get_by_role("tab", name="Artifact Cabinet", exact=False).click()
            page.locator("[data-component-id='mc.artifact_cabinet']").get_by_text("shared_bundle (v1.0.0)").click()
            page.locator("[data-component-id='mc.artifact_cabinet']").get_by_role("button", name="Đưa vào thùng rác").click()
            page.get_by_role("tab", name="Trash & Restore (1)").wait_for(timeout=10000)
            page.get_by_role("tab", name="Trash & Restore (1)").click()
            trash_panel = page.locator("[data-component-id='mc.trash_restore']")
            trash_panel.get_by_text("SHARED_PROTECTED").wait_for(timeout=10000)
            purge_btn = trash_panel.get_by_role("button", name="Xóa vĩnh viễn").first
            assert purge_btn.is_disabled() is True

            # Restore via bulk checkbox action
            trash_panel.get_by_label(f"Chọn {shared_art.artifact_id}").check()
            trash_panel.get_by_role("button", name="Khôi phục đã chọn (1)").click()
            page.get_by_role("tab", name="Trash & Restore (0)").wait_for(timeout=10000)

            # Verify Task B shared bytes untouched
            _, raw_b = container.artifact_vault.read_verified_bytes(
                shared_art.artifact_id, auth_context=op_auth, timestamp=now
            )
            assert hashlib.sha256(raw_b).hexdigest() == shared_art.blob_sha256

            # 5. Global search finds Alpha Report Task and navigates directly
            page.get_by_label("Tìm kiếm toàn hệ thống").fill("Alpha Report Task")
            page.get_by_role("button", name="Tìm").click()
            page.locator(".search-dropdown").get_by_text("Alpha Report Task").first.click()
            page.get_by_role("heading", name="Task Dashboard").wait_for(timeout=10000)

            # 6. Switch to 3D Village & verify identical counts across reload
            page.get_by_role("button", name="Mở Làng 3D").click()
            village = page.locator("[data-component-id='mc.village_3d']")
            village.get_by_text("Đang chờ: 2").wait_for(timeout=10000)
            page.reload(wait_until="domcontentloaded")
            village.get_by_text("Đang chờ: 2").wait_for(timeout=10000)

            assert page.evaluate("() => window.localStorage.length") == 0
            assert page.evaluate("() => window.sessionStorage.length") == 0
            assert "credential_ref" not in page.content()
            assert not page_errors, f"Uncaught page errors: {page_errors}"

            context.close()
            browser.close()
    finally:
        srv.should_exit = True
        th.join(timeout=5.0)
        shutdown_application(container)
