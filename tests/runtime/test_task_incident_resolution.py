"""Tests for governed FAILED-task incident resolution and open vs resolved incident counters."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
import pytest

from api.app import create_api_app
from api.bootstrap import ApplicationOverrides, build_application_container, shutdown_application
from core.contracts.task import Task
from core.governance.manager import PermissionDeniedError
from core.governance.models import TrustedAuthContext
from core.runtime import (
    ApplicationConfig,
)
from core.runtime.application_services import ApplicationCommandService
from core.runtime.contracts_app import ResolveTaskIncidentCommand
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


def _utc(hour: int = 10, minute: int = 0, second: int = 0) -> datetime:
    return datetime(2026, 12, 5, hour, minute, second, tzinfo=timezone.utc)


def _op_auth(actor_id: str = "operator.local") -> TrustedAuthContext:
    return TrustedAuthContext(
        actor_id=actor_id,
        actor_kind="human_operator",
        auth_source="operator_session",
        authenticated=True,
        allowed_actions=["*"],
        allowed_tools=["*"],
    )


def _worker_auth() -> TrustedAuthContext:
    return TrustedAuthContext(
        actor_id="it.artifact_worker",
        actor_kind="worker_agent",
        auth_source="application_boundary",
        authenticated=True,
        allowed_actions=["tool.invoke"],
        allowed_tools=[],
    )


def _cfg(base: Path, name: str) -> ApplicationConfig:
    root = base / name
    return ApplicationConfig(
        db_path=root / "village.db",
        workspace_root=root / "workspace",
        output_root=root / "outputs",
        managed_temp_root=root / "managed_temp",
        runtime_dir=root / "runtime",
        agents_dir=REPO_ROOT / "agents",
    )


class _DummyEngineAdapter(EngineAdapter):
    """Minimal offline EngineAdapter avoiding local CLI process invocation."""

    @property
    def adapter_id(self) -> str:
        return "antigravity_cli"

    @property
    def provider_id(self) -> str:
        return "antigravity"

    @property
    def platform_kind(self) -> EnginePlatformKind:
        return "agent_execution_platform"

    def get_capabilities(self, connection: EngineConnectionRef | None = None) -> EngineCapabilities:
        del connection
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
        on_event: Any = None,
        cancel_event: Any = None,
    ) -> EngineResult:
        del connection, on_event, cancel_event
        return EngineResult(
            status="COMPLETED",
            final_text="ok",
            provider_id="antigravity",
            adapter_id="antigravity_cli",
            connection_id=request.connection_id,
            telemetry=EngineTelemetry(
                duration_ms=10,
                status="VERIFIED_MEASURED",
                source="test_stub",
                model_id="gemini-2.5-flash",
            ),
            events=[
                EngineEvent(
                    event_type="completed",
                    sequence=1,
                    timestamp=_utc(),
                    message="done",
                )
            ],
        )


def _build_container(tmp_path: Path, name: str) -> Any:
    reg = EngineRegistry()
    reg.register_adapter(_DummyEngineAdapter(), set_default_for_provider=True)
    return build_application_container(
        _cfg(tmp_path, name),
        overrides=ApplicationOverrides(engine_registry=reg),
    )


def _seed_task(
    c: Any,
    *,
    task_id: str,
    status: str,
    title: str,
    minute: int = 0,
) -> Task:
    t = Task(
        task_id=task_id,
        title=title,
        description=f"Seeded {status} task {task_id}",
        requested_by="operator.local",
        status=status,  # type: ignore[arg-type]
        priority="NORMAL",
        created_at=_utc(10, minute, 0),
        updated_at=_utc(10, minute, 5),
        metadata={"source_channel": "test"},
    )
    c.store.tasks.create_task(t)
    return t


def test_resolve_failed_task_incident_via_service_preserves_history_and_updates_counts(
    tmp_path: Path,
) -> None:
    """Resolving FAILED incidents keeps task.status==FAILED, records metadata+event, and skips vault scan."""
    c = _build_container(tmp_path, "svc_resolve")
    auth = _op_auth()
    try:
        _seed_task(c, task_id="task_fail_01", status="FAILED", title="Failed job 1", minute=1)
        _seed_task(c, task_id="task_fail_02", status="FAILED", title="Failed job 2", minute=2)
        _seed_task(c, task_id="task_ok_01", status="COMPLETED", title="Completed replacement", minute=3)
        _seed_task(c, task_id="task_queued_01", status="QUEUED", title="Pending queued job", minute=4)

        cmd_svc = ApplicationCommandService(coordinator=c.coordinator)
        read_svc = c.read_service

        before_ov = read_svc.get_mission_control_overview(auth)
        assert before_ov.failed_tasks == 2
        assert before_ov.open_failed_tasks == 2
        assert before_ov.resolved_failed_tasks == 0

        res = cmd_svc.resolve_task_incident(
            ResolveTaskIncidentCommand(
                task_id="task_fail_01",
                reason="Superseded by clean retry",
                superseded_by_task_id="task_ok_01",
                auth_context=auth,
                timestamp=_utc(11, 0, 0),
            )
        )
        assert res.task_id == "task_fail_01"
        assert res.status == "FAILED"
        assert res.incident_resolved is True
        assert res.superseded_by_task_id == "task_ok_01"
        assert res.already_resolved is False
        assert res.audit_event_id.startswith("evt_")

        # Immutable FAILED status preserved in SQLite with flat scalar metadata.
        persisted = c.store.tasks.get_task("task_fail_01")
        assert persisted is not None
        assert persisted.status == "FAILED"
        assert persisted.metadata["incident_resolved"] is True
        assert persisted.metadata["incident_resolution_reason"] == "Superseded by clean retry"
        assert persisted.metadata["incident_resolved_by"] == "operator.local"
        assert persisted.metadata["incident_superseded_by_task_id"] == "task_ok_01"

        # Audited workflow.reconciliation_recorded entry persisted to EventJournal.
        entries = c.store.events.read_entries(task_id="task_fail_01", limit=20)
        reconcil_events = [
            e for e in entries if e.event.event_type == "workflow.reconciliation_recorded"
        ]
        assert len(reconcil_events) == 1
        assert reconcil_events[0].event.redacted_payload["kind"] == "task_incident_resolved"
        assert reconcil_events[0].event.redacted_payload["superseded_by_task_id"] == "task_ok_01"

        # Overview separates open vs resolved while keeping historical failed_tasks total intact.
        after_ov = read_svc.get_mission_control_overview(auth)
        assert after_ov.failed_tasks == 2
        assert after_ov.open_failed_tasks == 1
        assert after_ov.resolved_failed_tasks == 1
        by_id = {t.task_id: t for t in after_ov.recent_tasks}
        assert by_id["task_fail_01"].incident_resolved is True
        assert by_id["task_fail_02"].incident_resolved is False

        # Idempotent re-call returns already_resolved=True without appending a second audit event.
        res_again = cmd_svc.resolve_task_incident(
            ResolveTaskIncidentCommand(
                task_id="task_fail_01",
                reason="Superseded by clean retry",
                superseded_by_task_id="task_ok_01",
                auth_context=auth,
                timestamp=_utc(11, 5, 0),
            )
        )
        assert res_again.already_resolved is True
        assert res_again.audit_event_id == res.audit_event_id

        # list_action_inbox skips vault scan for already-resolved FAILED tasks.
        vault_read_calls: list[str | None] = []
        orig_list = read_svc._artifact_vault.list_artifacts

        def _spy_list_artifacts(*args: Any, **kwargs: Any) -> Any:
            vault_read_calls.append(kwargs.get("task_id"))
            return orig_list(*args, **kwargs)

        read_svc._artifact_vault.list_artifacts = _spy_list_artifacts  # type: ignore[method-assign]
        read_svc.list_action_inbox(auth)
        assert vault_read_calls == ["task_fail_02"]
    finally:
        shutdown_application(c)


def test_resolve_failed_task_incident_negative_and_boundary_guards(tmp_path: Path) -> None:
    """Reject non-FAILED tasks, unknown tasks, invalid superseding targets, and worker callers."""
    c = _build_container(tmp_path, "svc_guards")
    auth = _op_auth()
    try:
        _seed_task(c, task_id="task_fail_guard", status="FAILED", title="Failed", minute=1)
        _seed_task(c, task_id="task_queued_guard", status="QUEUED", title="Queued", minute=2)
        _seed_task(c, task_id="task_done_guard", status="COMPLETED", title="Done", minute=3)
        cmd_svc = ApplicationCommandService(coordinator=c.coordinator)

        with pytest.raises(KeyError):
            cmd_svc.resolve_task_incident(
                ResolveTaskIncidentCommand(
                    task_id="task_missing_999",
                    reason="Missing check",
                    auth_context=auth,
                )
            )

        for non_failed_id in ("task_queued_guard", "task_done_guard"):
            with pytest.raises(ValueError, match="Only FAILED"):
                cmd_svc.resolve_task_incident(
                    ResolveTaskIncidentCommand(
                        task_id=non_failed_id,
                        reason="Invalid non-failed check",
                        auth_context=auth,
                    )
                )

        with pytest.raises(ValueError, match="itself"):
            cmd_svc.resolve_task_incident(
                ResolveTaskIncidentCommand(
                    task_id="task_fail_guard",
                    reason="Self reference check",
                    superseded_by_task_id="task_fail_guard",
                    auth_context=auth,
                )
            )

        with pytest.raises(KeyError):
            cmd_svc.resolve_task_incident(
                ResolveTaskIncidentCommand(
                    task_id="task_fail_guard",
                    reason="Missing replacement check",
                    superseded_by_task_id="task_missing_replacement",
                    auth_context=auth,
                )
            )

        with pytest.raises(PermissionDeniedError):
            cmd_svc.resolve_task_incident(
                ResolveTaskIncidentCommand(
                    task_id="task_fail_guard",
                    reason="Unauthorized worker attempt",
                    auth_context=_worker_auth(),
                )
            )
    finally:
        shutdown_application(c)


def test_resolve_task_incident_http_endpoint_and_read_projections(tmp_path: Path) -> None:
    """Verify POST /api/v1/tasks/{id}/resolve-incident updates /overview and /tasks cleanly."""
    c = _build_container(tmp_path, "http_resolve")
    _seed_task(c, task_id="task_http_fail", status="FAILED", title="HTTP failed task", minute=1)
    _seed_task(c, task_id="task_http_ok", status="COMPLETED", title="HTTP completed task", minute=2)
    _seed_task(c, task_id="task_http_queued", status="QUEUED", title="HTTP queued task", minute=3)

    app = create_api_app(container=c, owns_container=True)
    with TestClient(app) as client:
        res = client.post(
            "/api/v1/tasks/task_http_fail/resolve-incident",
            json={
                "reason": "Verified superseded via API",
                "superseded_by_task_id": "task_http_ok",
            },
        )
        assert res.status_code == 200, res.text
        body = res.json()
        assert body["status"] == "FAILED"
        assert body["incident_resolved"] is True
        assert body["superseded_by_task_id"] == "task_http_ok"
        assert body["already_resolved"] is False

        ov_res = client.get("/api/v1/overview")
        assert ov_res.status_code == 200
        ov = ov_res.json()
        assert ov["failed_tasks"] == 1
        assert ov["open_failed_tasks"] == 0
        assert ov["resolved_failed_tasks"] == 1

        list_res = client.get("/api/v1/tasks?limit=20")
        assert list_res.status_code == 200
        items = {it["task_id"]: it for it in list_res.json()["items"]}
        assert items["task_http_fail"]["status"] == "FAILED"
        assert items["task_http_fail"]["incident_resolved"] is True

        # Non-FAILED and missing task validation via HTTP.
        bad_non_failed = client.post(
            "/api/v1/tasks/task_http_queued/resolve-incident",
            json={"reason": "Cannot resolve queued task"},
        )
        assert bad_non_failed.status_code in (400, 409, 422)

        bad_missing = client.post(
            "/api/v1/tasks/task_missing_http/resolve-incident",
            json={"reason": "Does not exist"},
        )
        assert bad_missing.status_code == 404
