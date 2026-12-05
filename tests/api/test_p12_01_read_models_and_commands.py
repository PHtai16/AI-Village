"""Phase 12 / P12.01 HTTP Endpoints & Unified Read Models verification."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
from pathlib import Path

from api.auth import LocalPolicyAuthResolver, assert_no_leaked_secrets_in_payload
from api.bootstrap import ApplicationOverrides, build_application_container, shutdown_application
from api.app import create_api_app
from core.contracts.identifiers import new_notification_id
from core.contracts.references import NotificationRef
from core.governance.models import ApprovalPolicyContext, TrustedAuthContext
from core.orchestration.meeting_models import (
    MasterDecisionRequest,
    MeetingOpenRequest,
    MeetingParticipant,
    MeetingTurnRequest,
)
from core.runtime.contracts_app import SubmitTaskCommand
from engines.registry import EngineRegistry
from fastapi.testclient import TestClient

from tests.api.conftest import StubAntigravityAdapter, build_test_config, operator_auth


def test_p12_01_mission_control_full_endpoints_and_null_truthfulness(api_bundle) -> None:
    container, client, cfg = api_bundle
    auth = operator_auth()

    # 1. Create Project + submit sync task via HTTP POST /api/v1/tasks
    proj_res = client.post(
        "/api/v1/projects",
        json={"name": "Mission Control Alpha", "description": "Phase 12 API integration test"},
    )
    assert proj_res.status_code == 201
    project_id = proj_res.json()["project_id"]

    submit_res = client.post(
        "/api/v1/tasks",
        json={
            "prompt": "Generate deterministic deliverable report",
            "title": "Report Alpha",
            "project_id": project_id,
            "priority": "HIGH",
            "execute_mode": "sync",
        },
    )
    assert submit_res.status_code == 201
    submitted = submit_res.json()
    task_id = submitted["task_id"]
    run_id = submitted["run_id"]
    assert submitted["status"] == "COMPLETED"
    assert run_id is not None

    # 2. Overview, Task Detail, Checklist, Timing, Timeline, Runs, QA, Handoffs
    ov = client.get("/api/v1/overview")
    assert ov.status_code == 200
    ov_data = ov.json()
    assert ov_data["total_tasks"] >= 1
    assert ov_data["completed_tasks"] >= 1
    assert ov_data["resource_snapshot"]["telemetry_status"] == "UNAVAILABLE_FROM_PROVIDER"
    assert ov_data["resource_snapshot"]["input_tokens"] is None
    assert ov_data["resource_snapshot"]["actual_cost_usd"] is None
    assert_no_leaked_secrets_in_payload(ov_data)

    task_res = client.get(f"/api/v1/tasks/{task_id}")
    assert task_res.status_code == 200
    td = task_res.json()
    assert td["checklist_total_count"] >= 1
    assert td["checklist_completed_count"] == td["checklist_total_count"]
    assert len(td["artifact_ids"]) >= 1
    artifact_id = td["artifact_ids"][0]

    chk_res = client.get(f"/api/v1/tasks/{task_id}/checklist")
    assert chk_res.status_code == 200
    assert chk_res.json()["total_count"] == td["checklist_total_count"]

    timing_res = client.get(f"/api/v1/tasks/{task_id}/timing")
    assert timing_res.status_code == 200
    assert timing_res.json()["is_terminal"] is True
    assert timing_res.json()["started_at"] is not None

    tl_res = client.get(f"/api/v1/tasks/{task_id}/timeline")
    assert tl_res.status_code == 200
    assert tl_res.json()["total_entries"] >= 1

    runs_res = client.get(f"/api/v1/tasks/{task_id}/runs")
    assert runs_res.status_code == 200
    assert len(runs_res.json()) == 1

    qa_res = client.get(f"/api/v1/tasks/{task_id}/qa")
    assert qa_res.status_code == 200
    assert qa_res.json()["overall_verdict"] == "VERIFIED_PASS"

    ho_res = client.get(f"/api/v1/tasks/{task_id}/handoffs")
    assert ho_res.status_code == 200
    assert len(ho_res.json()["handoffs"]) >= 1

    res_usage = client.get(f"/api/v1/tasks/{task_id}/resources")
    assert res_usage.status_code == 200
    assert res_usage.json()["input_tokens"] is None
    assert res_usage.json()["actual_cost_usd"] is None

    # 3. Kanban transition guard fail-closed on terminal task
    bad_tr = client.post(
        f"/api/v1/tasks/{task_id}/transition",
        json={"target_status": "RUNNING", "reason": "Try illegal reopen"},
    )
    assert bad_tr.status_code == 409

    # Valid Kanban transition on queued task (QUEUED -> BLOCKED)
    q_res = client.post(
        "/api/v1/tasks",
        json={"prompt": "Queued task for Kanban transition", "execute_mode": "queue"},
    )
    assert q_res.status_code == 201
    q_tid = q_res.json()["task_id"]
    ok_tr = client.post(
        f"/api/v1/tasks/{q_tid}/transition",
        json={"target_status": "BLOCKED", "reason": "Missing customer spec"},
    )
    assert ok_tr.status_code == 200
    assert ok_tr.json()["status"] == "BLOCKED"

    # 4. Agents, Departments, Engine Status (CONFIGURED_NOT_CHECKED before probe!)
    depts = client.get("/api/v1/departments")
    assert depts.status_code == 200
    assert len(depts.json()) == 9

    agents = client.get("/api/v1/agents")
    assert agents.status_code == 200
    assert any(a["agent_id"] == "core.master" for a in agents.json())
    assert_no_leaked_secrets_in_payload(agents.json())

    eng_before = client.get("/api/v1/engines/status")
    assert eng_before.status_code == 200
    assert eng_before.json()[0]["status"] == "CONFIGURED_NOT_CHECKED"

    eng_after = client.get("/api/v1/engines/status?check=true")
    assert eng_after.status_code == 200
    assert eng_after.json()[0]["status"] == "VERIFIED_AVAILABLE"

    # 5. Artifacts, Preview, Download SHA-256, Trash, Restore, Shared File Protection
    art_meta = client.get(f"/api/v1/artifacts/{artifact_id}")
    assert art_meta.status_code == 200
    expected_sha = art_meta.json()["blob_sha256"]

    dl = client.get(f"/api/v1/artifacts/{artifact_id}/download")
    assert dl.status_code == 200
    assert hashlib.sha256(dl.content).hexdigest() == expected_sha

    prev = client.get(f"/api/v1/artifacts/{artifact_id}/preview")
    assert prev.status_code == 200

    tr_res = client.post(f"/api/v1/artifacts/{artifact_id}/trash", json={"reason": "Clean up old report"})
    assert tr_res.status_code == 200
    assert len(client.get("/api/v1/trash").json()) == 1

    # Shared task reference protects against bulk trash
    restore_res = client.post(f"/api/v1/trash/{artifact_id}/restore")
    assert restore_res.status_code == 200
    container.artifact_vault.attach_task_reference(
        artifact_id,
        referencing_task_id=q_tid,
        auth_context=auth,
        timestamp=datetime.now(timezone.utc),
    )
    bulk_rep = client.post(
        "/api/v1/trash/bulk-trash",
        json={"artifact_ids": [artifact_id], "action": "trash", "reason": "Bulk attempt"},
    )
    assert bulk_rep.status_code == 200
    assert artifact_id in [s["artifact_id"] for s in bulk_rep.json()["skipped_protected"]]

    # 6. Meetings + Chat + Interrupt + Deterministic Artifact Comparison
    chat_res = client.post(
        "/api/v1/chat/messages",
        json={
            "message": "Coordinate multi-agent design review and publish v2",
            "project_id": project_id,
            "execute_mode": "queue",
        },
    )
    assert chat_res.status_code == 201
    chat_task_id = chat_res.json()["task_id"]
    conv_id = chat_res.json()["conversation_id"]
    assert conv_id is not None
    assert client.get(f"/api/v1/conversations/{conv_id}").status_code == 200

    # Cancel queued chat task cleanly via interrupt endpoint
    int_res = client.post(
        f"/api/v1/tasks/{chat_task_id}/interrupt",
        json={"action": "CANCEL", "reason": "Operator cancelled queued chat task"},
    )
    assert int_res.status_code == 200
    assert int_res.json()["task_status"] == "CANCELLED"

    # Run a live-like sync pipeline with an active-phase hook to open a real Meeting while RUNNING
    stub_adapter = container.engine_registry.get_adapter("antigravity_cli")
    assert stub_adapter is not None and hasattr(stub_adapter, "_on_execute")
    meeting_ids_created: list[str] = []

    def _open_real_meeting(req) -> None:
        running_tasks = container.store.tasks.list_tasks(status="RUNNING")
        if not running_tasks:
            return
        active_t = running_tasks[-1]
        active_plan = container.store.plans.get_active_plan_for_task(active_t.task_id)
        active_team = container.store.teams.get_active_proposal_for_task(active_t.task_id)
        if active_plan is None or active_team is None or active_t.active_run_id is None:
            return
        mtg = container.meeting_coordinator.open_meeting(
            MeetingOpenRequest(
                task_id=active_t.task_id,
                run_id=active_t.active_run_id,
                plan_id=active_plan.plan_id,
                team_proposal_id=active_team.proposal_id,
                agenda="Review report format and QA acceptance criteria",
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
                statement="Verified markdown deliverable ready for review.",
                evidence_references=[artifact_id],
                auth_context=auth,
                timestamp=datetime.now(timezone.utc),
            )
        )
        container.meeting_coordinator.record_master_decision(
            MasterDecisionRequest(
                meeting_id=mtg.meeting.meeting_id,
                task_id=active_t.task_id,
                run_id=active_t.active_run_id,
                chosen_option="Publish markdown deliverable to Vault",
                decision_summary="Proceed with QA-verified markdown deliverable.",
                user_visible_rationale="Artifact passed SHA-256 and QA verification checks.",
                evidence_references=[artifact_id],
                action_items=["Publish to Vault"],
                auth_context=auth,
                timestamp=datetime.now(timezone.utc),
            )
        )
        meeting_ids_created.append(mtg.meeting.meeting_id)

    stub_adapter._on_execute = _open_real_meeting
    try:
        mtg_task_res = client.post(
            "/api/v1/tasks",
            json={
                "prompt": "Generate deterministic deliverable report v2",
                "title": "Report Beta",
                "project_id": project_id,
                "execute_mode": "sync",
            },
        )
        assert mtg_task_res.status_code == 201
        mtg_task_id = mtg_task_res.json()["task_id"]
    finally:
        stub_adapter._on_execute = None

    assert len(meeting_ids_created) == 1
    mtgs = client.get(f"/api/v1/meetings?task_id={mtg_task_id}")
    assert mtgs.status_code == 200
    assert len(mtgs.json()) == 1
    mtg_detail = client.get(f"/api/v1/meetings/{meeting_ids_created[0]}")
    assert mtg_detail.status_code == 200
    assert len(mtg_detail.json()["decisions"]) == 1

    # Compare two artifacts deterministically
    mtg_task_detail = client.get(f"/api/v1/tasks/{mtg_task_id}").json()
    second_art_id = mtg_task_detail["artifact_ids"][0]
    cmp_res = client.post(
        "/api/v1/artifacts/compare",
        json={"left_artifact_id": artifact_id, "right_artifact_id": second_art_id},
    )
    assert cmp_res.status_code == 200
    assert cmp_res.json()["left_artifact_id"] == artifact_id
    assert cmp_res.json()["right_artifact_id"] == second_art_id

    # 7. Notifications vs Action Inbox + Approvals decide
    entries = container.store.events.read_entries(task_id=task_id, limit=5)
    notif = container.store.metadata.save_notification(
        NotificationRef(
            notification_id=new_notification_id(),
            task_id=task_id,
            run_id=run_id,
            event_id=entries[0].event.event_id,
            severity="INFO",
            notification_type="TASK_UPDATE",
            created_at=datetime.now(timezone.utc),
        )
    )
    notes = client.get("/api/v1/notifications?unread_only=true")
    assert notes.status_code == 200
    assert any(n["notification_id"] == notif.notification_id for n in notes.json())
    ack = client.post(f"/api/v1/notifications/{notif.notification_id}/ack")
    assert ack.status_code == 200
    assert all(n["notification_id"] != notif.notification_id for n in client.get("/api/v1/notifications?unread_only=true").json())

    # Pending approval appears in Action Inbox & can be decided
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
        target_resource=f"task:{q_tid}",
        task_id=q_tid,
        run_id=None,
        request_fingerprint="a" * 64,
        policy_snapshot=ApprovalPolicyContext(
            matched_rule_ids=["gov.require_approval_sensitive_admin_ops"],
            rule_versions={"gov.require_approval_sensitive_admin_ops": "1.0.0"},
            reason_code="REQUIRE_APPROVAL",
        ),
        risk_summary="Approve test action",
        requested_at=datetime.now(timezone.utc),
    )
    inbox = client.get("/api/v1/action-inbox")
    assert inbox.status_code == 200
    assert any(i["target_id"] == apr.approval_id and i["kind"] == "APPROVAL" for i in inbox.json())

    dec = client.post(
        f"/api/v1/approvals/{apr.approval_id}/decide",
        json={"decision": "APPROVED", "reason": "Reviewed and safe"},
    )
    assert dec.status_code == 200
    assert dec.json()["status"] == "APPROVED"

    # 8. Global Search, Scheduler, Skills
    search_res = client.get("/api/v1/search?q=Report Alpha")
    assert search_res.status_code == 200
    assert any(h["entity_id"] == task_id for h in search_res.json()["hits"])
    assert client.get("/api/v1/scheduler").status_code == 200
    assert client.get("/api/v1/skills").status_code == 200


def test_p12_01_settings_persist_across_container_restart(tmp_path: Path) -> None:
    reg = EngineRegistry()
    reg.register_adapter(StubAntigravityAdapter(), set_default_for_provider=True)
    cfg = build_test_config(tmp_path, "settings_restart")
    c1 = build_application_container(cfg, overrides=ApplicationOverrides(engine_registry=reg))
    try:
        app1 = create_api_app(c1, auth_resolver=LocalPolicyAuthResolver(api_token=None), owns_container=False)
        with TestClient(app1) as client1:
            # First PATCH settings hits Approval Gate (409 -> returns approval_id)
            r409 = client1.patch("/api/v1/settings", json={"updates": {"ui_theme": "slate", "default_model_id": "gemini-pro"}})
            assert r409.status_code == 409
            apr_id = r409.json()["detail"]["approval_id"]
            dec = client1.post(f"/api/v1/approvals/{apr_id}/decide", json={"decision": "APPROVED", "reason": "Allow UI theme"})
            assert dec.status_code == 200
            r200 = client1.patch(
                "/api/v1/settings",
                json={"updates": {"ui_theme": "slate", "default_model_id": "gemini-pro"}, "approval_id": apr_id},
            )
            assert r200.status_code == 200
            assert r200.json()["default_model_id"] == "gemini-pro"
    finally:
        shutdown_application(c1)

    c2 = build_application_container(cfg, overrides=ApplicationOverrides(engine_registry=reg))
    try:
        app2 = create_api_app(c2, auth_resolver=LocalPolicyAuthResolver(api_token=None), owns_container=False)
        with TestClient(app2) as client2:
            loaded = client2.get("/api/v1/settings")
            assert loaded.status_code == 200
            assert loaded.json()["preferences"]["ui_theme"] == "slate"
            assert loaded.json()["default_model_id"] == "gemini-pro"
    finally:
        shutdown_application(c2)


def test_p12_01_missing_task_404_has_clean_unquoted_message_and_version(api_bundle) -> None:
    """Verify KeyError 404 responses unwrap single-string messages and API version equals 0.17.0."""
    _container, client, _cfg = api_bundle
    assert client.app.version == "0.17.0"
    res = client.get("/api/v1/tasks/task_0000000000000000")
    assert res.status_code == 404
    detail = res.json()["detail"]
    assert detail["error_code"] == "NOT_FOUND"
    assert detail["message"] == "Task 'task_0000000000000000' not found."
