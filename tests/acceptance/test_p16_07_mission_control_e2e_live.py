"""Phase 16 / P16.07 Live Business Acceptance: Full 11-Step Mission Control 2D + 3D End-to-End with Real agy.exe."""

from __future__ import annotations

import hashlib
import urllib.request

from playwright.sync_api import sync_playwright
import pytest

from api.app import create_api_app
from api.auth import LocalPolicyAuthResolver
from api.bootstrap import shutdown_application
from core.contracts import NotificationRef, new_notification_id
from core.governance.approvals import ApprovalPolicyContext
from core.runtime import (
    GetResourceUsageQuery,
    PipelineExecutionRequest,
    PipelineStepInput,
    SubmitTaskCommand,
)
from tests.acceptance._live_env import (
    UI_DIST_DIR,
    LiveScenarioEnv,
    build_live_container,
    log_live_metric,
    now_utc,
    op_auth,
    qa_auth,
    require_live_mark,
    start_uvicorn,
)

pytestmark = require_live_mark


def test_p16_07_live_mission_control_eleven_step_2d_3d_end_to_end() -> None:
    """P16.07: Run live agy.exe multi-step workflow and verify all 11 Mission Control steps across Chromium 2D + 3D + reload."""
    assert (UI_DIST_DIR / "index.html").is_file(), "Build ui/ first via `cd ui; npm run build`."
    env = LiveScenarioEnv("p16_07_e2e")
    container = build_live_container(env)
    alice = op_auth("operator.alice")
    verifier = qa_auth()

    try:
        # Step 1: Submit live multi-step Task & generate v1.0.0 baseline -> v1.1.0 live agy.exe output
        sub = container.command_service.submit_task(
            SubmitTaskCommand(
                prompt="Generate live Phase 16 Mission Control acceptance deliverable cleanly.",
                title="P16.07 Live End-to-End Deliverable",
                auth_context=alice,
                timestamp=now_utc(),
            )
        )
        task_id = sub.task_id
        out_v1_rel = f"workspace/{task_id}/outputs/final_summary.md"

        # Execute real live agy.exe pipeline step generating v1.0.0 artifact + VERIFIED_MEASURED tokens + cost=None
        step = PipelineStepInput(
            step_id="step_01_live",
            title="Live Agent Execution Deliverable",
            description="Produce final markdown acceptance summary in Vietnamese using live engine.",
            required_capabilities=["workspace_artifact_authoring"],
            expected_outputs=[out_v1_rel],
            allowed_read_paths=[f"workspace/{task_id}/inputs"],
            allowed_write_paths=[f"workspace/{task_id}/outputs"],
            acceptance_criteria=["Summary produced live and verified independently by QA"],
        )
        pipe_res = container.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                task_id=task_id,
                prompt="Write a 3-line Vietnamese summary verifying AI Village live pipeline execution (version 1.0.0).",
                steps=[step],
                auth_context=alice,
                timestamp=now_utc(),
                timeout_seconds=120,
            )
        )
        assert pipe_res.task_status == "COMPLETED"
        assert pipe_res.run_id is not None
        assert pipe_res.qa_status == "VERIFIED_PASS"
        assert pipe_res.artifact_ids

        delivered_art_id = pipe_res.artifact_ids[-1]
        # Register v1.1.0 revision under the same logical_key + run_id for Comparison Board diff verification
        art_v2 = container.artifact_vault.register_artifact(
            auth_context=alice,
            task_id=task_id,
            run_id=pipe_res.run_id,
            owner_agent_id="it.artifact_worker",
            logical_key=f"{task_id}/step_01_live/final_summary.md",
            relative_path=out_v1_rel,
            content_bytes=b"# Post-QA Revision v1.1.0\nstatus=verified_and_archived\n",
            version="1.1.0",
            timestamp=now_utc(),
        )
        usage = container.read_service.get_resource_usage(GetResourceUsageQuery(task_id=task_id, auth_context=alice))
        assert usage.telemetry_status == "VERIFIED_MEASURED"
        assert (usage.total_tokens or 0) > 0
        assert usage.actual_cost_usd is None
        assert usage.estimated_cost_usd is None

        # Seed real linked QA_RESULT notification & real pending ApprovalRequest (authored by alice, approved via UI by bob)
        entries = container.store.events.read_entries(task_id=task_id, limit=10)
        container.store.metadata.save_notification(
            NotificationRef(
                notification_id=new_notification_id(),
                task_id=task_id,
                run_id=pipe_res.run_id,
                event_id=entries[-1].event.event_id,
                severity="WARNING",
                notification_type="QA_RESULT",
                created_at=now_utc(),
            )
        )
        ts_apr = now_utc()
        apr = container.approval_service.create_approval_request(
            requester=alice,
            action="files.delete",
            target_resource=f"task:{task_id}:archive_cleanup",
            task_id=task_id,
            run_id=pipe_res.run_id,
            request_fingerprint=hashlib.sha256(f"p16_07:{task_id}".encode("utf-8")).hexdigest(),
            policy_snapshot=ApprovalPolicyContext(
                matched_rule_ids=["gov.require_approval_sensitive_admin_ops"],
                rule_versions={"gov.require_approval_sensitive_admin_ops": "1.0.0"},
                reason_code="REQUIRE_APPROVAL",
            ),
            risk_summary="Phase 16 UI operator confirmation for archival retention",
            requested_at=ts_apr,
        )

        # Serve real FastAPI + ui/dist as distinct decider operator.bob so UI Approval click works legitimately
        app = create_api_app(
            container,
            auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.bob"),
            static_ui_dir=UI_DIST_DIR,
            owns_container=False,
        )
        base_url, srv, th = start_uvicorn(app)
        page_errors: list[str] = []
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(headless=True)
                context = browser.new_context(viewport={"width": 1280, "height": 860})
                page = context.new_page()
                page.on("pageerror", lambda err: page_errors.append(str(err)))

                # Check 1-2: Home -> Task visible -> Usage cost shows Không có dữ liệu từ Provider
                page.goto(f"{base_url}/#/home", wait_until="domcontentloaded")
                page.get_by_role("heading", name="Mission Control Home").wait_for(timeout=10000)
                page.get_by_text("P16.07 Live End-to-End Deliverable").first.wait_for(timeout=10000)

                # Check 3: Assigned Agent visible in Agent Explorer
                page.goto(f"{base_url}/#/agents", wait_until="domcontentloaded")
                page.get_by_text("it.artifact_worker").first.wait_for(timeout=10000)

                # Check 4 & 1: Task Dashboard Checklist (1 / 1 bước) + real Activity Timeline tab
                page.goto(f"{base_url}/#/tasks?task={task_id}", wait_until="domcontentloaded")
                page.get_by_role("heading", name="Task Dashboard").wait_for(timeout=10000)
                page.locator("[data-component-id='mc.task_checklist']").get_by_text("1 / 1 bước").wait_for(timeout=10000)
                page.get_by_role("tab", name="Activity Journal").click()
                journal_panel = page.locator("[data-component-id='mc.activity_journal']")
                journal_panel.locator(".timeline-item").first.wait_for(timeout=10000)
                journal_panel.get_by_text("task.transition").first.wait_for(timeout=10000)

                # Check 5: Usage Monitor shows measured tokens + Không có dữ liệu từ Provider cost
                page.goto(f"{base_url}/#/resources?tab=usage", wait_until="domcontentloaded")
                usage_panel = page.locator("[data-component-id='mc.usage_cost']")
                usage_panel.get_by_text("VERIFIED_MEASURED").first.wait_for(timeout=10000)
                usage_panel.get_by_text(str(usage.total_tokens)).first.wait_for(timeout=10000)
                usage_panel.get_by_text("Không có dữ liệu từ Provider").first.wait_for(timeout=10000)

                # Check 7: Action Inbox / Approval Center approves real pending ApprovalRequest live
                page.goto(f"{base_url}/#/approvals?tab=approvals", wait_until="domcontentloaded")
                page.get_by_text(apr.approval_id).first.wait_for(timeout=10000)
                page.get_by_placeholder("Nhập lý do phê duyệt hoặc từ chối...").first.fill(
                    "Operator bob verified Phase 16 live UI approval"
                )
                page.get_by_role("button", name="Phê duyệt").first.click()
                page.get_by_text("APPROVED").first.wait_for(timeout=10000)

                # Check 6: NotificationBell deep-link straight to Vault
                page.get_by_role("button", name="Thông báo hệ thống").click()
                page.locator(".notif-drawer .notif-item", has_text="QA_RESULT").first.get_by_role(
                    "button", name="Mở đối tượng"
                ).click()
                page.get_by_role("heading", name="Artifact Vault, QA Station & Comparison").wait_for(timeout=10000)

                # Check 8-10: QA Verification, Artifact Download SHA-256 & Deterministic Diff Comparison
                page.get_by_role("tab", name="QA Inspection").click()
                page.locator("[data-component-id='mc.qa_station']").get_by_text("VERIFIED_PASS").first.wait_for(timeout=10000)

                page.get_by_role("tab", name="Comparison Board").click()
                cmp_panel = page.locator("[data-component-id='mc.comparison_board']")
                selects = cmp_panel.locator("select")
                selects.nth(0).select_option(delivered_art_id)
                selects.nth(1).select_option(art_v2.artifact_id)
                cmp_panel.get_by_role("button", name="Đối chiếu hai phiên bản").click()
                cmp_panel.get_by_text("DETERMINISTIC_TEXT_DIFF").first.wait_for(timeout=10000)

                dl_url = f"{base_url}/api/v1/artifacts/{delivered_art_id}/download"
                with urllib.request.urlopen(dl_url, timeout=10.0) as dl_resp:
                    assert dl_resp.status == 200
                    dl_bytes = dl_resp.read()
                _, expected_bytes = container.artifact_vault.read_verified_bytes(
                    delivered_art_id, auth_context=alice, timestamp=now_utc()
                )
                assert dl_bytes == expected_bytes
                assert len(dl_bytes) > 0

                # Global search
                page.get_by_label("Tìm kiếm toàn hệ thống").fill("P16.07 Live End-to-End")
                page.get_by_role("button", name="Tìm").click()
                page.locator(".search-dropdown").get_by_text("P16.07 Live End-to-End Deliverable").first.click()
                page.get_by_role("heading", name="Task Dashboard").wait_for(timeout=10000)

                # Check 11: 3D Village & 2D reload consistency
                page.get_by_role("button", name="Mở Làng 3D").click()
                village = page.locator("[data-component-id='mc.village_3d']")
                village.get_by_text("Hoàn thành: 1").first.wait_for(timeout=10000)
                page.reload(wait_until="domcontentloaded")
                village.get_by_text("Hoàn thành: 1").first.wait_for(timeout=10000)

                page.get_by_role("button", name="Về 2D Mission Control").click()
                page.get_by_role("heading", name="Mission Control Home").wait_for(timeout=10000)
                page.reload(wait_until="domcontentloaded")
                page.get_by_text("P16.07 Live End-to-End Deliverable").first.wait_for(timeout=10000)

                assert page.evaluate("() => window.localStorage.length") == 0
                assert page.evaluate("() => window.sessionStorage.length") == 0
                assert "credential_ref" not in page.content()
                assert not page_errors, f"Uncaught Playwright errors: {page_errors}"

                context.close()
                browser.close()
        finally:
            srv.should_exit = True
            th.join(timeout=5.0)

        log_live_metric(
            "P16.07",
            {
                "task_id": task_id,
                "run_id": pipe_res.run_id,
                "total_tokens": usage.total_tokens,
                "telemetry_status": usage.telemetry_status,
                "actual_cost_usd": usage.actual_cost_usd,
                "delivered_artifact_id": delivered_art_id,
                "approval_id": apr.approval_id,
                "page_errors": len(page_errors),
            },
        )
    finally:
        shutdown_application(container)
        env.cleanup()
