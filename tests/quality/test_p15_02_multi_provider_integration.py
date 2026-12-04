"""Phase 15 / P15.02: Multi-Provider HTTP Integration, Two-Key Gemini, Fallback, Isolation & Restart."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import threading
import time
from typing import Iterator

from fastapi.testclient import TestClient
import pytest

from api.app import create_api_app
from api.auth import LocalPolicyAuthResolver, assert_no_leaked_secrets_in_payload
from api.bootstrap import ApplicationOverrides, build_application_container, shutdown_application
from core.governance.models import TrustedAuthContext
from core.runtime.contracts_app import (
    RequestInterruptCommand,
    SubmitTaskCommand,
)
from core.runtime.container_contracts import ApplicationConfig
from core.runtime.coordinator import PipelineExecutionRequest
from engines.connections import (
    EngineConnectionRef,
    EnvCredentialResolver,
    ProviderConnectionGroup,
)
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


@contextmanager
def _local_gemini_http_server(*, mode: str = "ok") -> Iterator[tuple[str, list[dict[str, object]]]]:
    """Run a real loopback HTTP server speaking Gemini v1beta generateContent JSON."""
    recorded: list[dict[str, object]] = []
    server_state = {"mode": mode}

    class _Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            return

        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(length).decode("utf-8", errors="replace")
            recorded.append(
                {
                    "path": self.path,
                    "x_goog_api_key": self.headers.get("x-goog-api-key"),
                    "body": raw_body,
                }
            )
            if server_state["mode"] == "quota_429":
                err_payload = {
                    "error": {
                        "code": 429,
                        "message": "Resource has been exhausted (e.g. check quota).",
                        "status": "RESOURCE_EXHAUSTED",
                    }
                }
                encoded = json.dumps(err_payload).encode("utf-8")
                self.send_response(429)
                self.send_header("Content-Type", "application/json")
                self.send_header("Retry-After", "12")
                self.send_header("Content-Length", str(len(encoded)))
                self.end_headers()
                self.wfile.write(encoded)
                return

            ok_payload = {
                "candidates": [
                    {
                        "content": {
                            "parts": [{"text": "GEMINI_LOOPBACK_HTTP_RESPONSE_OK"}],
                            "role": "model",
                        },
                        "finishReason": "STOP",
                    }
                ],
                "usageMetadata": {
                    "promptTokenCount": 18,
                    "candidatesTokenCount": 9,
                    "totalTokenCount": 27,
                },
                "modelVersion": "gemini-2.5-flash",
            }
            encoded = json.dumps(ok_payload).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        yield f"http://127.0.0.1:{port}", recorded
    finally:
        srv.shutdown()
        srv.server_close()
        t.join(timeout=2.0)


class _StubAntigravitySwitchAdapter(EngineAdapter):
    """Stub Antigravity adapter verifying operator-explicit provider switching + isolation."""

    def __init__(self) -> None:
        self.slow_started = threading.Event()
        self.hold_task_id: str | None = None
        self.sessions_seen: dict[str, str | None] = {}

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
        on_event=None,
        cancel_event: threading.Event | None = None,
        on_cancel_controller=None,
    ) -> EngineResult:
        self.sessions_seen[request.request_id] = (
            request.session_reference.session_id if request.session_reference is not None else None
        )
        local_cancel = threading.Event()
        if on_cancel_controller is not None:
            on_cancel_controller(lambda: (local_cancel.set() or True))
        if (
            self.hold_task_id
            and (request.metadata or {}).get("task_id") == self.hold_task_id
            and "preflight probe" not in request.prompt
        ):
            self.slow_started.set()
            deadline = time.monotonic() + 6.0
            while time.monotonic() < deadline:
                if (cancel_event is not None and cancel_event.is_set()) or local_cancel.is_set():
                    now = datetime.now(timezone.utc)
                    return EngineResult(
                        request_id=request.request_id,
                        provider_id="antigravity",
                        adapter_id="antigravity_cli",
                        connection_id="default_antigravity",
                        platform_kind="agent_execution_platform",
                        status="CANCELLED",
                        started_at=now,
                        finished_at=now,
                        duration_ms=10,
                        telemetry=EngineTelemetry(
                            duration_ms=10,
                            telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                            telemetry_source="unavailable",
                        ),
                    )
                time.sleep(0.02)
        now = datetime.now(timezone.utc)
        return EngineResult(
            request_id=request.request_id,
            provider_id="antigravity",
            adapter_id="antigravity_cli",
            connection_id="default_antigravity",
            platform_kind="agent_execution_platform",
            status="SUCCEEDED",
            response_text="ANTIGRAVITY_EXEC_OK",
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


def test_p15_02_gemini_http_loopback_tool_unsupported_and_explicit_switching(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify GoogleGeminiAdapter against real local HTTP server, TOOL_UNSUPPORTED_BY_PROVIDER, and switching."""
    key_a = "AIza" + "LoopbackGeminiTestKeyAlpha12345"
    key_b = "AIza" + "LoopbackGeminiTestKeyBeta678901"
    monkeypatch.setenv("AIV_TEST_GEMINI_A", key_a)
    monkeypatch.setenv("AIV_TEST_GEMINI_B", key_b)

    with _local_gemini_http_server(mode="ok") as (base_url, recorded):
        reg = EngineRegistry()
        gemini_adapter = GoogleGeminiAdapter(
            credential_resolver=EnvCredentialResolver(),
            default_base_url=base_url,
            default_model_id="gemini-2.5-flash",
        )
        agy_adapter = _StubAntigravitySwitchAdapter()
        reg.register_adapter(gemini_adapter, set_default_for_provider=True)
        reg.register_adapter(agy_adapter, set_default_for_provider=True)

        conn_group = ProviderConnectionGroup(
            provider_id="google_gemini",
            connections=[
                EngineConnectionRef(
                    connection_id="gemini_key_a",
                    provider_id="google_gemini",
                    adapter_id="gemini_api",
                    project_ref="shared_gcp_proj",
                    credential_ref="env:AIV_TEST_GEMINI_A",
                    default_model_id="gemini-2.5-flash",
                ),
                EngineConnectionRef(
                    connection_id="gemini_key_b",
                    provider_id="google_gemini",
                    adapter_id="gemini_api",
                    project_ref="shared_gcp_proj",
                    credential_ref="env:AIV_TEST_GEMINI_B",
                    default_model_id="gemini-2.5-flash",
                ),
            ],
        )
        for conn in conn_group.connections:
            reg.register_connection(conn)

        # 1. Text call through GoogleGeminiAdapter on real loopback HTTP
        res = reg.execute(
            EngineRequest(
                provider_id="google_gemini",
                connection_id="gemini_key_a",
                prompt="Say hello cleanly",
                execution_mode="text",
            )
        )
        assert res.status == "SUCCEEDED"
        assert res.response_text == "GEMINI_LOOPBACK_HTTP_RESPONSE_OK"
        assert res.telemetry.total_tokens == 27
        assert len(recorded) == 1
        assert recorded[0]["x_goog_api_key"] == key_a
        assert key_a not in res.model_dump_json()

        # 2. Native tool execution requested on Model API -> TOOL_UNSUPPORTED_BY_PROVIDER (NO silent fallback!)
        tool_res = reg.execute(
            EngineRequest(
                provider_id="google_gemini",
                connection_id="gemini_key_a",
                prompt="Run workspace tool locally",
                execution_mode="accept-edits",
            )
        )
        assert tool_res.status == "BLOCKED"
        assert tool_res.error is not None
        assert tool_res.error.error_code == "TOOL_UNSUPPORTED_BY_PROVIDER"
        assert tool_res.provider_id == "google_gemini"  # Did not silently jump to antigravity

        # 3. Explicit operator-approved switch to Antigravity without changing core/
        agy_res = reg.execute(
            EngineRequest(
                provider_id="antigravity",
                prompt="Now run tool-capable workflow",
                execution_mode="accept-edits",
            )
        )
        assert agy_res.status == "SUCCEEDED"
        assert agy_res.response_text == "ANTIGRAVITY_EXEC_OK"

    # 4. Two-key Gemini shared-project HTTP 429 quota exhaustion -> NEVER rotates keys silently
    with _local_gemini_http_server(mode="quota_429") as (base_url_429, rec_429):
        reg_429 = EngineRegistry()
        reg_429.register_adapter(
            GoogleGeminiAdapter(
                credential_resolver=EnvCredentialResolver(),
                default_base_url=base_url_429,
                default_model_id="gemini-2.5-flash",
            ),
            set_default_for_provider=True,
        )
        reg_429.register_connection(
            EngineConnectionRef(
                connection_id="gemini_key_a",
                provider_id="google_gemini",
                adapter_id="gemini_api",
                project_ref="shared_gcp_proj",
                credential_ref="env:AIV_TEST_GEMINI_A",
            )
        )
        reg_429.register_connection(
            EngineConnectionRef(
                connection_id="gemini_key_b",
                provider_id="google_gemini",
                adapter_id="gemini_api",
                project_ref="shared_gcp_proj",
                credential_ref="env:AIV_TEST_GEMINI_B",
            )
        )
        quota_res = reg_429.execute(
            EngineRequest(
                provider_id="google_gemini",
                connection_id="gemini_key_a",
                prompt="Trigger quota 429",
                execution_mode="text",
            )
        )
        assert quota_res.status == "FAILED"
        assert quota_res.error is not None
        assert quota_res.error.error_code in {"QUOTA_EXCEEDED", "QUOTA_EXHAUSTED", "RATE_LIMITED"}
        # Only key_a was tried once; system NEVER silently failed over to key_b
        assert len(rec_429) == 1
        assert rec_429[0]["x_goog_api_key"] == key_a
        assert key_a not in quota_res.model_dump_json()


def test_p15_02_session_isolation_cancellation_and_restart_dashboard_sync(tmp_path: Path) -> None:
    """Concurrent session isolation, isolated cancellation, and container restart + SSE reconnect consistency."""
    adapter = _StubAntigravitySwitchAdapter()
    reg = EngineRegistry()
    reg.register_adapter(adapter, set_default_for_provider=True)

    root = tmp_path / "p15_02_restart"
    cfg = ApplicationConfig(
        db_path=root / "village.db",
        workspace_root=root / "workspace",
        output_root=root / "outputs",
        managed_temp_root=root / "managed_temp",
        runtime_dir=root / "runtime",
        agents_dir=REPO_ROOT / "agents",
    )
    auth = TrustedAuthContext(
        actor_id="operator.alice",
        actor_kind="human_operator",
        auth_source="operator_session",
        authenticated=True,
        allowed_actions=["*"],
        allowed_tools=["*"],
    )
    c1 = build_application_container(cfg, overrides=ApplicationOverrides(engine_registry=reg))
    try:
        t_a = c1.command_service.submit_task(
            SubmitTaskCommand(prompt="Run HOLD_FOR_CANCEL workflow and produce deliverable report", auth_context=auth, timestamp=datetime.now(timezone.utc))
        )
        t_b = c1.command_service.submit_task(
            SubmitTaskCommand(prompt="Produce independent deliverable report for task B", auth_context=auth, timestamp=datetime.now(timezone.utc))
        )
        adapter.hold_task_id = t_a.task_id

        with ThreadPoolExecutor(max_workers=2) as pool:
            fut_a = pool.submit(
                c1.coordinator.execute_pipeline,
                PipelineExecutionRequest(task_id=t_a.task_id, prompt="Run HOLD_FOR_CANCEL workflow and produce deliverable report", auth_context=auth, timestamp=datetime.now(timezone.utc)),
            )
            assert adapter.slow_started.wait(timeout=6.0), f"fut_a ended early: {fut_a.result(timeout=1.0) if fut_a.done() else 'running'}"
            fut_b = pool.submit(
                c1.coordinator.execute_pipeline,
                PipelineExecutionRequest(task_id=t_b.task_id, prompt="Produce independent deliverable report for task B", auth_context=auth, timestamp=datetime.now(timezone.utc)),
            )
            cancel_a = c1.command_service.request_interrupt(
                RequestInterruptCommand(action="CANCEL", task_id=t_a.task_id, reason="Cancel A only", auth_context=auth, timestamp=datetime.now(timezone.utc))
            )
            res_a = fut_a.result(timeout=5.0)
            res_b = fut_b.result(timeout=5.0)

        assert cancel_a.cancel_confirmed is True
        assert res_a.task_status == "CANCELLED"
        assert res_b.task_status == "COMPLETED"
        assert len(set(adapter.sessions_seen.values())) >= 2  # Isolated sessions

        ov_before = c1.read_service.get_mission_control_overview(auth)
        tl_before = c1.read_service.list_global_timeline(auth, limit=200)
    finally:
        shutdown_application(c1)

    # Restart container cleanly on same SQLite DB & verify API/SSE matches pre-restart overview/timeline
    adapter2 = _StubAntigravitySwitchAdapter()
    reg2 = EngineRegistry()
    reg2.register_adapter(adapter2, set_default_for_provider=True)
    c2 = build_application_container(cfg, overrides=ApplicationOverrides(engine_registry=reg2))
    try:
        app = create_api_app(
            c2,
            auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.alice"),
            owns_container=False,
        )
        client = TestClient(app)
        ov_after = client.get("/api/v1/overview").json()
        assert ov_after["completed_tasks"] == ov_before.completed_tasks
        assert ov_after["latest_sequence_number"] == ov_before.latest_sequence_number

        sse_res = client.get(
            f"/api/v1/events/stream?after_sequence={max(0, len(tl_before.entries) - 2)}&max_events=2&poll_interval_ms=20",
            headers={"Last-Event-ID": str(max(0, len(tl_before.entries) - 2))},
        )
        assert sse_res.status_code == 200
        assert "event: snapshot" in sse_res.text
        assert_no_leaked_secrets_in_payload(ov_after)
    finally:
        shutdown_application(c2)
