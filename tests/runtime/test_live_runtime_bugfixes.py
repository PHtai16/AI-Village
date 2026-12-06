"""Regression tests for timeline ordering, read-ALLOW audit suppression, tool_grounded propagation, and CLI flat limits."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from api import learning_cli
from api.app import create_api_app
from api.auth import LocalPolicyAuthResolver
from api.bootstrap import ApplicationOverrides, build_application_container, shutdown_application
from core.contracts.event import Event
from core.contracts.identifiers import new_event_id, new_task_id
from core.contracts.task import Task
from core.governance.models import TrustedAuthContext
from core.runtime.pipeline import PipelineExecutionRequest
from engines.registry import EngineRegistry
from tests.api.conftest import StubAntigravityAdapter, build_test_config


def test_timeline_tail_and_latest_sequence_number(tmp_path: Path) -> None:
    cfg = build_test_config(tmp_path, "timeline_seq")
    reg = EngineRegistry()
    reg.register_adapter(StubAntigravityAdapter(), set_default_for_provider=True)
    c = build_application_container(cfg, overrides=ApplicationOverrides(engine_registry=reg))
    try:
        tid = new_task_id()
        base_ts = datetime(2026, 12, 6, 8, 0, tzinfo=timezone.utc)
        for i in range(35):
            c.store.events.append(
                Event(
                    event_id=new_event_id(),
                    event_type="task.status_changed",
                    source="core_runtime",
                    task_id=tid,
                    actor_id="operator.alice",
                    timestamp=base_ts + timedelta(seconds=i),
                )
            )
        max_seq = c.store.events.get_max_sequence()
        assert max_seq >= 35

        tail_3 = c.store.events.read_entries(limit=3, latest=True)
        assert [e.sequence_number for e in tail_3] == [max_seq - 2, max_seq - 1, max_seq]

        app = create_api_app(
            c,
            auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.alice"),
            owns_container=False,
        )
        with TestClient(app) as client:
            ov = client.get("/api/v1/overview")
            assert ov.status_code == 200
            assert ov.json()["latest_sequence_number"] == max_seq

            tl = client.get("/api/v1/timeline?limit=5")
            assert tl.status_code == 200
            seqs = [item["sequence_number"] for item in tl.json()["entries"]]
            assert seqs == list(range(max_seq - 4, max_seq + 1))

            tl_fwd = client.get("/api/v1/timeline?after_sequence=1&limit=5")
            assert tl_fwd.status_code == 200
            fwd_seqs = [item["sequence_number"] for item in tl_fwd.json()["entries"]]
            assert fwd_seqs[0] == 2
            assert len(fwd_seqs) == 5
    finally:
        shutdown_application(c)


def test_read_allow_suppresses_audit_while_deny_and_write_audit(tmp_path: Path) -> None:
    cfg = build_test_config(tmp_path, "read_audit")
    reg = EngineRegistry()
    reg.register_adapter(StubAntigravityAdapter(), set_default_for_provider=True)
    c = build_application_container(cfg, overrides=ApplicationOverrides(engine_registry=reg))
    try:
        current_auth = TrustedAuthContext(
            actor_id="operator.alice",
            actor_kind="human_operator",
            auth_source="operator_session",
            authenticated=True,
            allowed_actions=["*"],
            allowed_tools=["*"],
        )
        app = create_api_app(
            c,
            auth_resolver=lambda _req: current_auth,
            owns_container=False,
        )
        with TestClient(app) as client:
            qa_tid = new_task_id()
            c.store.tasks.create_task(
                Task(
                    task_id=qa_tid,
                    title="Read Audit QA Task",
                    description="Verify /qa read produces zero audit rows",
                    requested_by="operator.alice",
                )
            )
            seq_before = c.store.events.get_max_sequence()
            for ep in (
                "/api/v1/overview",
                "/api/v1/tasks?limit=20",
                "/api/v1/timeline?limit=10",
                "/api/v1/notifications?unread_only=false",
                "/api/v1/approvals",
                "/api/v1/learning/overview",
                f"/api/v1/tasks/{qa_tid}/qa",
                "/api/v1/learning/knowledge",
            ):
                resp = client.get(ep)
                assert resp.status_code == 200, f"{ep} failed: {resp.text}"
            seq_after_reads = c.store.events.get_max_sequence()
            assert seq_after_reads == seq_before

            # Read DENY must still persist an audit row (worker_agent restricted to task.read lacks vault.read required by /overview).
            current_auth = TrustedAuthContext(
                actor_id="worker.restricted",
                actor_kind="worker_agent",
                auth_source="application_boundary",
                authenticated=True,
                allowed_actions=["task.read"],
                allowed_tools=[],
            )
            deny_resp = client.get("/api/v1/overview")
            assert deny_resp.status_code == 403
            seq_after_deny = c.store.events.get_max_sequence()
            assert seq_after_deny > seq_after_reads
            tail_deny = c.store.events.read_entries(after_sequence=seq_after_reads)
            assert any(
                e.event.event_type == "governance.decision_recorded"
                and e.event.redacted_payload.get("decision") == "DENY"
                for e in tail_deny
            )

            # Non-read action must still persist ALLOW audit row.
            current_auth = TrustedAuthContext(
                actor_id="operator.alice",
                actor_kind="human_operator",
                auth_source="operator_session",
                authenticated=True,
                allowed_actions=["*"],
                allowed_tools=["*"],
            )
            create_resp = client.post(
                "/api/v1/learning/campaigns",
                json={"title": "Audit Write Check", "goal": "Verify non-read audit", "auto_generate_wave": False},
            )
            assert create_resp.status_code == 201
            assert c.store.events.get_max_sequence() > seq_after_deny
    finally:
        shutdown_application(c)


def test_coordinator_propagates_tool_grounded_execution_evidence_mode(tmp_path: Path) -> None:
    cfg = build_test_config(tmp_path, "propagate_mode")
    reg = EngineRegistry()
    reg.register_adapter(StubAntigravityAdapter(), set_default_for_provider=True)
    c = build_application_container(cfg, overrides=ApplicationOverrides(engine_registry=reg))
    try:
        auth = TrustedAuthContext(
            actor_id="operator.alice",
            actor_kind="human_operator",
            auth_source="operator_session",
            authenticated=True,
            allowed_actions=["*"],
            allowed_tools=["*"],
        )
        c.capability_registry.ensure_seeded()
        res_tg = c.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt="Verify tool_grounded metadata propagation cleanly inside deliverables.",
                title="TG Propagation Check",
                auth_context=auth,
                auto_plan=False,
                orchestration_mode="team",
                auto_meeting=False,
                safe_retry=False,
                max_retries=0,
                metadata={
                    "capability_id": "it_sqlite_schema_query",
                    "execution_evidence_mode": "tool_grounded",
                },
            )
        )
        res_std = c.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt="Verify default single_turn_synthesis fallback cleanly.",
                title="Default Mode Check",
                auth_context=auth,
                auto_plan=False,
                orchestration_mode="team",
                auto_meeting=False,
                safe_retry=False,
                max_retries=0,
                metadata={"capability_id": "it_sqlite_schema_query"},
            )
        )
        exps = {e.task_id: e for e in c.store.learning.list_experiences(limit=20)}
        assert exps[res_tg.task_id].execution_evidence_mode == "tool_grounded"
        assert exps[res_std.task_id].execution_evidence_mode == "single_turn_synthesis"
    finally:
        shutdown_application(c)


def test_learning_cli_train_flattens_limits_and_endpoint_accepts_both(tmp_path: Path, monkeypatch: Any) -> None:
    calls: list[tuple[str, str, dict[str, Any]]] = []

    def _fake_api_request(*, api_url: str, method: str, path: str, payload: dict[str, Any] | None = None, timeout: float = 60.0) -> dict[str, Any]:
        calls.append((method, path, dict(payload or {})))
        if path == "/api/v1/learning/campaigns":
            return {"campaign": {"campaign_id": "cmp_flat_check"}}
        return {"accepted": True, "execute_mode": "background"}

    monkeypatch.setattr(learning_cli, "_api_request", _fake_api_request)
    rc = learning_cli.run_cli(
        [
            "train",
            "--title",
            "Flat CLI Test",
            "--departments",
            "it",
            "--max-tasks",
            "3",
            "--timeout",
            "420",
            "--track",
            "tool_grounded",
            "--no-wait",
        ]
    )
    assert rc == 0
    post_method, post_path, post_body = calls[0]
    assert (post_method, post_path) == ("POST", "/api/v1/learning/campaigns")
    assert "limits" not in post_body
    assert post_body["max_tasks_per_wave"] == 3
    assert post_body["step_timeout_seconds"] == 420.0
    assert post_body["track"] == "tool_grounded"

    cfg = build_test_config(tmp_path, "flat_nested_api")
    reg = EngineRegistry()
    reg.register_adapter(StubAntigravityAdapter(), set_default_for_provider=True)
    c = build_application_container(cfg, overrides=ApplicationOverrides(engine_registry=reg))
    try:
        app = create_api_app(
            c,
            auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.alice"),
            owns_container=False,
        )
        with TestClient(app) as client:
            r_flat = client.post(
                "/api/v1/learning/campaigns",
                json={
                    "title": "Flat Payload",
                    "goal": "Check flat limits",
                    "max_tasks_per_wave": 3,
                    "step_timeout_seconds": 420.0,
                    "auto_generate_wave": False,
                },
            )
            assert r_flat.status_code == 201
            assert r_flat.json()["campaign"]["limits"]["max_tasks_per_wave"] == 3
            assert r_flat.json()["campaign"]["limits"]["step_timeout_seconds"] == 420.0

            r_nested = client.post(
                "/api/v1/learning/campaigns",
                json={
                    "title": "Nested Payload",
                    "goal": "Check nested limits",
                    "limits": {"max_tasks_per_wave": 2, "step_timeout_seconds": 300.0},
                    "auto_generate_wave": False,
                },
            )
            assert r_nested.status_code == 201
            assert r_nested.json()["campaign"]["limits"]["max_tasks_per_wave"] == 2
            assert r_nested.json()["campaign"]["limits"]["step_timeout_seconds"] == 300.0
    finally:
        shutdown_application(c)
