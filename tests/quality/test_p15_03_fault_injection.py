"""Phase 15 / P15.03: Fault Injection (Timeout, Quota, Network, DB Rollback, Shared Files, Crash, Dedupe)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import socket
import sqlite3
import threading
from typing import Callable

import pytest

from api.bootstrap import ApplicationOverrides, build_application_container, shutdown_application
from core.contracts.run import Run
from core.contracts.task import Task
from core.departments.reception_models import IncomingSignalRequest
from core.governance.models import TrustedAuthContext
from core.runtime.contracts_app import SubmitTaskCommand
from core.runtime.container_contracts import ApplicationConfig
from core.runtime.coordinator import PipelineExecutionRequest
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
from storage.db import sqlite_connection

REPO_ROOT = Path(__file__).resolve().parents[2]


def _utc(minute: int = 0) -> datetime:
    return datetime(2026, 12, 4, 11, minute, 0, tzinfo=timezone.utc)


def _op_auth() -> TrustedAuthContext:
    return TrustedAuthContext(
        actor_id="operator.alice",
        actor_kind="human_operator",
        auth_source="operator_session",
        authenticated=True,
        allowed_actions=["*"],
        allowed_tools=["*"],
    )


def _cfg(tmp_path: Path, name: str) -> ApplicationConfig:
    root = tmp_path / name
    return ApplicationConfig(
        db_path=root / "village.db",
        workspace_root=root / "workspace",
        output_root=root / "outputs",
        managed_temp_root=root / "managed_temp",
        runtime_dir=root / "runtime",
        agents_dir=REPO_ROOT / "agents",
    )


class _FaultyEngineAdapter(EngineAdapter):
    """Configurable fault-injecting EngineAdapter for timeout, quota, or unhandled crash."""

    def __init__(self, fault_mode: str) -> None:
        self._fault_mode = fault_mode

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
        now = datetime.now(timezone.utc)
        if self._fault_mode == "crash":
            raise RuntimeError("Injected worker runtime crash sk-LeakInCrashMessage1234567890")
        if self._fault_mode == "timeout":
            return EngineResult(
                request_id=request.request_id,
                provider_id="antigravity",
                adapter_id="antigravity_cli",
                connection_id="default_antigravity",
                platform_kind="agent_execution_platform",
                status="TIMED_OUT",
                started_at=now,
                finished_at=now,
                duration_ms=5000,
                telemetry=EngineTelemetry(duration_ms=5000, telemetry_status="UNAVAILABLE_FROM_PROVIDER"),
                error=EngineError(
                    error_code="TIMED_OUT",
                    error_source="timeout",
                    message="Simulated subprocess timeout after 5000ms",
                    retryable=True,
                ),
            )
        if self._fault_mode == "quota":
            return EngineResult(
                request_id=request.request_id,
                provider_id="antigravity",
                adapter_id="antigravity_cli",
                connection_id="default_antigravity",
                platform_kind="agent_execution_platform",
                status="FAILED",
                started_at=now,
                finished_at=now,
                duration_ms=25,
                telemetry=EngineTelemetry(duration_ms=25, telemetry_status="UNAVAILABLE_FROM_PROVIDER"),
                error=EngineError(
                    error_code="QUOTA_EXHAUSTED",
                    error_source="quota",
                    message="Simulated provider quota exhaustion 429",
                    retryable=False,
                ),
            )
        raise AssertionError(f"Unsupported fault_mode: {self._fault_mode}")

    def execute(self, request: EngineRequest, *, connection=None, on_event=None) -> EngineResult:
        return self.execute_cancellable(request, connection=connection, on_event=on_event)


@pytest.mark.parametrize("fault_mode", ["timeout", "quota", "crash"])
def test_p15_03_timeout_quota_and_crash_release_resources_and_preserve_nulls(
    tmp_path: Path,
    fault_mode: str,
) -> None:
    """Inject timeout, quota exhaustion, and unhandled crash; ensure clean failure, release, and null metrics."""
    reg = EngineRegistry()
    reg.register_adapter(_FaultyEngineAdapter(fault_mode), set_default_for_provider=True)
    c = build_application_container(_cfg(tmp_path, f"fault_{fault_mode}"), overrides=ApplicationOverrides(engine_registry=reg))
    auth = _op_auth()
    try:
        sub = c.command_service.submit_task(
            SubmitTaskCommand(prompt=f"Fault test {fault_mode}", auth_context=auth, timestamp=_utc(1))
        )
        res = c.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                task_id=sub.task_id,
                prompt=f"Fault test {fault_mode}",
                auth_context=auth,
                timestamp=_utc(2),
            )
        )
        assert res.task_status in {"FAILED", "BLOCKED"}
        # Zero stuck active leases or active budget reservations after fault
        usage = c.read_service.get_system_resource_usage(auth)
        assert usage.active_reservations_count == 0
        # Missing token/cost telemetry stays None (never fabricated as 0)
        assert usage.input_tokens is None
        assert usage.actual_cost_usd is None
        # Ensure injected secret never leaks in timeline payloads
        tl = c.store.events.read_entries(task_id=sub.task_id)
        assert "sk-LeakInCrashMessage" not in str([e.model_dump(mode="json") for e in tl])
    finally:
        shutdown_application(c)


def test_p15_03_network_unreachable_fault_reports_structured_network_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """Inject unreachable TCP loopback / ConnectionError into GoogleGeminiAdapter; verify structured fault."""
    import requests

    monkeypatch.setenv("AIV_NET_FAULT_KEY", "AIza" + "NetworkFaultKey1234567890")
    conn = EngineConnectionRef(
        connection_id="gemini_net_fault",
        provider_id="google_gemini",
        adapter_id="gemini_api",
        credential_ref="env:AIV_NET_FAULT_KEY",
    )

    def _raise_conn_err(*_args, **_kwargs):
        raise requests.ConnectionError("Simulated network unreachable fault")

    adapter_err = GoogleGeminiAdapter(
        credential_resolver=EnvCredentialResolver(),
        http_post=_raise_conn_err,
        default_model_id="gemini-2.5-flash",
    )
    res_err = adapter_err.execute(
        EngineRequest(
            provider_id="google_gemini",
            connection_id="gemini_net_fault",
            prompt="Ping closed endpoint",
            execution_mode="text",
        ),
        connection=conn,
    )
    assert res_err.status == "FAILED"
    assert res_err.error is not None
    assert res_err.error.error_code == "NETWORK_ERROR"

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        closed_port = s.getsockname()[1]

    adapter_tcp = GoogleGeminiAdapter(
        credential_resolver=EnvCredentialResolver(),
        default_base_url=f"http://127.0.0.1:{closed_port}",
        default_model_id="gemini-2.5-flash",
    )
    res_tcp = adapter_tcp.execute(
        EngineRequest(
            provider_id="google_gemini",
            connection_id="gemini_net_fault",
            prompt="Ping closed port",
            execution_mode="text",
            timeout_seconds=1,
        ),
        connection=conn,
    )
    assert res_tcp.status in {"FAILED", "TIMED_OUT"}
    assert res_tcp.error is not None
    assert res_tcp.error.error_code in {"NETWORK_ERROR", "TIMED_OUT"}


def test_p15_03_db_rollback_shared_file_protection_and_notification_dedupe(tmp_path: Path) -> None:
    """Verify SQLite transaction rollback, cross-task shared file guard, and alert deduplication."""
    c = build_application_container(_cfg(tmp_path, "db_shared_dedupe"))
    auth = _op_auth()
    try:
        # 1. SQLite transaction rollback preserves clean DB integrity
        t1 = c.command_service.submit_task(
            SubmitTaskCommand(prompt="Owner task", auth_context=auth, timestamp=_utc(1))
        )
        t2 = c.command_service.submit_task(
            SubmitTaskCommand(prompt="Consumer task", auth_context=auth, timestamp=_utc(2))
        )
        before_count = len(c.store.tasks.list_tasks())
        with pytest.raises(RuntimeError, match="forced_tx_rollback"):
            with c.store.transaction_scope() as conn:
                conn.execute(
                    "INSERT INTO projects(project_id, name, description, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                    ("proj_rollback", "Rollback Proj", "test rollback", _utc(3).isoformat(), _utc(3).isoformat()),
                )
                raise RuntimeError("forced_tx_rollback")

        with sqlite_connection(c.config.db_path) as conn:
            check_row = conn.execute("PRAGMA integrity_check").fetchone()
            assert check_row is not None and check_row[0] == "ok"
            proj_row = conn.execute("SELECT project_id FROM projects WHERE project_id = 'proj_rollback'").fetchone()
            assert proj_row is None
        assert len(c.store.tasks.list_tasks()) == before_count

        # 2. Shared artifact referenced by Task 1 & Task 2 cannot be destroyed by bulk trash
        r1 = Run(run_id="run_shared_1", task_id=t1.task_id, runtime_id="custom.master_worker_v1")
        r2 = Run(run_id="run_shared_2", task_id=t2.task_id, runtime_id="custom.master_worker_v1")
        c.store.runs.create_run(r1)
        c.store.runs.create_run(r2)
        shared_art = c.artifact_vault.register_artifact(
            auth_context=auth,
            task_id=t1.task_id,
            run_id=r1.run_id,
            owner_agent_id="vault.archive_curator",
            logical_key="shared_spec_doc",
            relative_path="output/shared_spec.txt",
            content_bytes=b"shared contract bytes v1",
            timestamp=_utc(4),
        )
        c.artifact_vault.attach_task_reference(
            shared_art.artifact_id,
            referencing_task_id=t2.task_id,
            referencing_run_id=r2.run_id,
            auth_context=auth,
            timestamp=_utc(5),
        )
        bulk_rep = c.artifact_vault.safe_bulk_trash(
            [shared_art.artifact_id],
            auth_context=auth,
            reason="Attempt accidental bulk delete",
            timestamp=_utc(6),
        )
        assert shared_art.artifact_id not in bulk_rep.trashed_ids
        assert any(item["artifact_id"] == shared_art.artifact_id for item in bulk_rep.skipped_protected)
        _, verified_bytes = c.artifact_vault.read_verified_bytes(
            shared_art.artifact_id, auth_context=auth, timestamp=_utc(7)
        )
        assert verified_bytes == b"shared contract bytes v1"

        # 3. Raw secret-like strings in signal summary fail closed, and repeated fault signals deduplicate cleanly
        with pytest.raises(ValueError):
            IncomingSignalRequest(
                source_channel="telemetry",
                task_id=t1.task_id,
                is_anomaly=True,
                summary="Provider outage fault AIzaFakeLeakInSignal1234567890",
                dedup_key="provider_outage:antigravity",
                timestamp=_utc(9),
            )

        first_notif: str | None = None
        for i in range(4):
            outcome = c.reception_service.triage_incoming_signal(
                IncomingSignalRequest(
                    source_channel="telemetry",
                    task_id=t1.task_id,
                    is_anomaly=True,
                    summary="Provider outage fault detected by telemetry monitor",
                    dedup_key="provider_outage:antigravity",
                    timestamp=_utc(10 + i),
                ),
                auth_context=auth,
            )
            if i == 0:
                assert outcome.deduplicated is False
                first_notif = outcome.notification_id
            else:
                assert outcome.deduplicated is True
                assert outcome.occurrence_count == i + 1
                assert outcome.notification_id == first_notif

        notifs = c.store.metadata.list_notifications(task_id=t1.task_id)
        assert sum(1 for n in notifs if n.notification_id == first_notif) == 1
    finally:
        shutdown_application(c)
