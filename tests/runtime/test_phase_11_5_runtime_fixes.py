"""Regression tests for Phase 11.5 live runtime bugs uncovered during acceptance verification."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import threading
import time
from typing import Any, Callable

import pytest

from api.bootstrap import ApplicationOverrides, build_application_container, shutdown_application
from core.governance.models import TrustedAuthContext
from core.runtime import (
    ApplicationConfig,
    PipelineExecutionRequest,
    PipelineStepInput,
    RequestInterruptCommand,
    SubmitTaskCommand,
)
from engines.antigravity.adapter import AntigravityAdapter
from engines.antigravity.models import AntigravityCapabilities, AntigravityDiscoveryResult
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
from engines.providers.antigravity import AntigravityEngineAdapter
from engines.registry import EngineRegistry

REPO_ROOT = Path(__file__).resolve().parents[2]


def _utc(hour: int = 10, minute: int = 0, second: int = 0) -> datetime:
    return datetime(2026, 12, 1, hour, minute, second, tzinfo=timezone.utc)


def _op_auth() -> TrustedAuthContext:
    return TrustedAuthContext(
        actor_id="operator.alice",
        actor_kind="human_operator",
        auth_source="operator_session",
        authenticated=True,
        allowed_actions=["*"],
        allowed_tools=["*"],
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


class _StrictDirectoryCheckingAdapter(EngineAdapter):
    """Engine adapter mimicking AntigravityEngineAdapter's real directory requirement."""

    def __init__(self, on_execute: Callable[[EngineRequest], EngineResult] | None = None) -> None:
        self._on_execute = on_execute
        self.calls: list[EngineRequest] = []
        self.observed_is_dir: list[bool] = []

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

    def execute(
        self,
        request: EngineRequest,
        *,
        connection: EngineConnectionRef | None = None,
        on_event: Callable[[EngineEvent], None] | None = None,
    ) -> EngineResult:
        self.calls.append(request)
        ws = Path(request.workspace_path) if request.workspace_path else None
        is_dir = bool(ws is not None and ws.is_dir())
        self.observed_is_dir.append(is_dir)
        if not is_dir:
            now = datetime.now(timezone.utc)
            return EngineResult(
                request_id=request.request_id,
                provider_id="antigravity",
                adapter_id="antigravity_cli",
                connection_id=connection.connection_id if connection else "default_antigravity",
                platform_kind="agent_execution_platform",
                status="FAILED",
                started_at=now,
                finished_at=now,
                duration_ms=1,
                telemetry=EngineTelemetry(
                    duration_ms=1,
                    telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                    telemetry_source="unavailable",
                ),
            )
        if self._on_execute is not None:
            return self._on_execute(request)
        now = datetime.now(timezone.utc)
        return EngineResult(
            request_id=request.request_id,
            provider_id="antigravity",
            adapter_id="antigravity_cli",
            connection_id=connection.connection_id if connection else "default_antigravity",
            platform_kind="agent_execution_platform",
            status="SUCCEEDED",
            response_text="ok",
            started_at=now,
            finished_at=now,
            duration_ms=5,
            telemetry=EngineTelemetry(
                duration_ms=5,
                telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                telemetry_source="unavailable",
            ),
        )


def test_regression_workspace_dir_created_and_file_scope_resolved_to_dir(tmp_path: Path) -> None:
    """Bug #1: Coordinator & WorkerSession must pass an existing directory to EngineRequest.workspace_path."""
    adapter = _StrictDirectoryCheckingAdapter()
    reg = EngineRegistry()
    reg.register_adapter(adapter, set_default_for_provider=True)
    c = build_application_container(_cfg(tmp_path, "ws_dir"), overrides=ApplicationOverrides(engine_registry=reg))
    try:
        res = c.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt="Write hello.md inside outputs",
                required_outputs=["workspace/{task_id}/outputs/hello.md"],
                auth_context=_op_auth(),
                timestamp=_utc(9, 0),
            )
        )
        assert res.task_status == "COMPLETED"
        assert adapter.observed_is_dir == [True]
        assert adapter.calls[0].workspace_path is not None
        assert not adapter.calls[0].workspace_path.endswith("hello.md")
    finally:
        shutdown_application(c)


def test_regression_pause_on_single_step_preserves_blocked_hold_and_resumes(tmp_path: Path) -> None:
    """Bug #3A: PAUSE sent during a 1-step execution must return BLOCKED, not fall through to QA/COMPLETED."""
    entered = threading.Event()
    release = threading.Event()

    def _slow_step(req: EngineRequest) -> EngineResult:
        entered.set()
        release.wait(timeout=3.0)
        now = datetime.now(timezone.utc)
        return EngineResult(
            request_id=req.request_id,
            provider_id="antigravity",
            adapter_id="antigravity_cli",
            platform_kind="agent_execution_platform",
            status="SUCCEEDED",
            response_text="Step 1 done",
            started_at=now,
            finished_at=now,
            duration_ms=10,
            telemetry=EngineTelemetry(
                duration_ms=10,
                telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                telemetry_source="unavailable",
            ),
        )

    adapter = _StrictDirectoryCheckingAdapter(on_execute=_slow_step)
    reg = EngineRegistry()
    reg.register_adapter(adapter, set_default_for_provider=True)
    c = build_application_container(_cfg(tmp_path, "pause1"), overrides=ApplicationOverrides(engine_registry=reg))
    auth = _op_auth()
    try:
        sub = c.command_service.submit_task(SubmitTaskCommand(prompt="Single step pausable", auth_context=auth, timestamp=_utc(9, 1)))
        tid = sub.task_id
        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor(max_workers=1) as pool:
            fut = pool.submit(
                c.coordinator.execute_pipeline,
                PipelineExecutionRequest(task_id=tid, prompt="Single step pausable", auth_context=auth, timestamp=_utc(9, 2)),
            )
            assert entered.wait(timeout=3.0)
            pause_res = c.command_service.request_interrupt(
                RequestInterruptCommand(action="PAUSE", task_id=tid, reason="Hold before QA", auth_context=auth, timestamp=datetime.now(timezone.utc))
            )
            assert pause_res.task_status == "BLOCKED"
            release.set()
            res = fut.result(timeout=5.0)

        assert res.task_status == "BLOCKED"
        assert res.run_status == "BLOCKED"

        resume_res = c.command_service.request_interrupt(
            RequestInterruptCommand(action="RESUME", task_id=tid, reason="Proceed to QA", auth_context=auth, timestamp=datetime.now(timezone.utc))
        )
        assert resume_res.task_status == "RUNNING"
        final_res = c.coordinator.execute_pipeline(
            PipelineExecutionRequest(task_id=tid, prompt="Single step pausable", auth_context=auth, timestamp=datetime.now(timezone.utc))
        )
        assert final_res.task_status == "COMPLETED"
        assert final_res.qa_status == "VERIFIED_PASS"
        assert len(adapter.calls) == 1
    finally:
        shutdown_application(c)


def test_regression_pause_and_resume_skips_completed_steps(tmp_path: Path) -> None:
    """Bug #3B: Resuming a 2-step paused task runs only step_02 without re-running completed step_01."""
    step1_entered = threading.Event()
    step1_release = threading.Event()
    executed_prompts: list[str] = []

    def _two_step(req: EngineRequest) -> EngineResult:
        executed_prompts.append(req.prompt)
        if "step_01_draft" in req.prompt:
            step1_entered.set()
            step1_release.wait(timeout=3.0)
        now = datetime.now(timezone.utc)
        return EngineResult(
            request_id=req.request_id,
            provider_id="antigravity",
            adapter_id="antigravity_cli",
            platform_kind="agent_execution_platform",
            status="SUCCEEDED",
            response_text=f"output for {req.request_id}",
            started_at=now,
            finished_at=now,
            duration_ms=10,
            telemetry=EngineTelemetry(
                duration_ms=10,
                telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                telemetry_source="unavailable",
            ),
        )

    import shutil

    agents_dir = tmp_path / "pause2_agents"
    shutil.copytree(REPO_ROOT / "agents", agents_dir)
    review_dir = agents_dir / "roles" / "it_review_worker"
    review_dir.mkdir(parents=True, exist_ok=True)
    review_yaml = (agents_dir / "roles" / "it_artifact_worker" / "agent.yaml").read_text(encoding="utf-8")
    review_yaml = (
        review_yaml.replace('id: "it.artifact_worker"', 'id: "it.review_worker"')
        .replace('name: "IT Artifact Worker"', 'name: "IT Review Worker"')
        .replace('- "workspace_artifact_authoring"', '- "workspace_artifact_review"')
        .replace('    - "workspace/{task_id}/inputs/*"', '    - "workspace/{task_id}/inputs/*"\n    - "workspace/{task_id}/outputs/*"')
    )
    (review_dir / "agent.yaml").write_text(review_yaml, encoding="utf-8")

    cfg = _cfg(tmp_path, "pause2").model_copy(update={"agents_dir": agents_dir})
    adapter = _StrictDirectoryCheckingAdapter(on_execute=_two_step)
    reg = EngineRegistry()
    reg.register_adapter(adapter, set_default_for_provider=True)
    c = build_application_container(cfg, overrides=ApplicationOverrides(engine_registry=reg))
    auth = _op_auth()
    try:
        sub = c.command_service.submit_task(SubmitTaskCommand(prompt="Two step pause resume", auth_context=auth, timestamp=_utc(9, 1)))
        tid = sub.task_id
        steps = [
            PipelineStepInput(
                step_id="step_01_draft",
                title="Draft",
                description="Write step 1 draft",
                required_capabilities=["workspace_artifact_authoring"],
                expected_outputs=[f"workspace/{tid}/outputs/step1.md"],
                allowed_write_paths=[f"workspace/{tid}/outputs/step1.md"],
                acceptance_criteria=["step1 written"],
            ),
            PipelineStepInput(
                step_id="step_02_final",
                title="Final",
                description="Write step 2 final",
                depends_on=["step_01_draft"],
                required_capabilities=["workspace_artifact_review"],
                expected_outputs=[f"workspace/{tid}/outputs/step2.md"],
                allowed_read_paths=[f"workspace/{tid}/outputs/step1.md"],
                allowed_write_paths=[f"workspace/{tid}/outputs/step2.md"],
                acceptance_criteria=["step2 written"],
            ),
        ]
        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor(max_workers=1) as pool:
            fut = pool.submit(
                c.coordinator.execute_pipeline,
                PipelineExecutionRequest(task_id=tid, prompt="Two step pause resume", steps=steps, auth_context=auth, timestamp=_utc(9, 2)),
            )
            assert step1_entered.wait(timeout=3.0)
            c.command_service.request_interrupt(
                RequestInterruptCommand(action="PAUSE", task_id=tid, reason="Pause between steps", auth_context=auth, timestamp=datetime.now(timezone.utc))
            )
            step1_release.set()
            paused_res = fut.result(timeout=5.0)

        assert paused_res.task_status == "BLOCKED"
        assert len(executed_prompts) == 1

        c.command_service.request_interrupt(
            RequestInterruptCommand(action="RESUME", task_id=tid, reason="Resume step 2", auth_context=auth, timestamp=datetime.now(timezone.utc))
        )
        resumed_res = c.coordinator.execute_pipeline(
            PipelineExecutionRequest(task_id=tid, prompt="Two step pause resume", steps=steps, auth_context=auth, timestamp=datetime.now(timezone.utc))
        )
        assert resumed_res.task_status == "COMPLETED"
        assert resumed_res.qa_status == "VERIFIED_PASS"
        assert len(executed_prompts) == 2
        assert "step_01_draft" in executed_prompts[0]
        assert "step_02_final" in executed_prompts[1]
    finally:
        shutdown_application(c)


def test_regression_cancel_propagates_to_antigravity_engine_adapter(tmp_path: Path) -> None:
    """Bug #2: Cancelling a running task must propagate cancel_event and kill hook into AntigravityEngineAdapter."""
    entered = threading.Event()
    kill_called = threading.Event()

    class _FakeStreamingAntigravityAdapter(AntigravityAdapter):
        def discover(self) -> AntigravityDiscoveryResult:
            return AntigravityDiscoveryResult(found=True, executable_path="C:/fake/agy.exe", source="explicit", checked_locations=["explicit"])

        def probe(self, timeout_seconds: int = 15) -> AntigravityCapabilities:
            return AntigravityCapabilities(
                executable_path="C:/fake/agy.exe",
                version="1.5.15",
                probe_exit_code=0,
                supports_print_mode=True,
                supports_json_output=True,
                supports_stream_json_flag=True,
                supports_mode_flag=True,
                supports_sandbox_flag=True,
                supports_conversation_flag=True,
                supports_settings_flag=True,
            )

        def _execute_stream_request(self, request: Any, **kwargs: Any) -> Any:
            from engines.antigravity.models import AntigravityError, AntigravityStreamResult, AntigravityTelemetry

            cancel_event: threading.Event | None = kwargs.get("cancel_event")
            controller = kwargs.get("controller")
            entered.set()
            deadline = time.monotonic() + 5.0
            while time.monotonic() < deadline:
                if (cancel_event is not None and cancel_event.is_set()) or (controller is not None and controller.cancel_event.is_set()):
                    kill_called.set()
                    now = datetime.now(timezone.utc)
                    return AntigravityStreamResult(
                        status="CANCELLED",
                        executable_path="C:/fake/agy.exe",
                        version="1.5.15",
                        command_summary="agy --sandbox",
                        started_at=now,
                        finished_at=now,
                        duration_ms=25,
                        telemetry=AntigravityTelemetry(duration_ms=25, telemetry_status="UNAVAILABLE_FROM_PROVIDER"),
                        error=AntigravityError(error_code="CANCELLED", message="Cancelled via controller", error_source="cancellation"),
                    )
                time.sleep(0.02)
            raise AssertionError("AntigravityEngineAdapter never received cancellation signal!")

    reg = EngineRegistry()
    reg.register_adapter(AntigravityEngineAdapter(adapter=_FakeStreamingAntigravityAdapter()), set_default_for_provider=True)
    c = build_application_container(_cfg(tmp_path, "cancel_prop"), overrides=ApplicationOverrides(engine_registry=reg))
    auth = _op_auth()
    try:
        sub = c.command_service.submit_task(SubmitTaskCommand(prompt="Cancellable live engine", auth_context=auth, timestamp=_utc(9, 1)))
        tid = sub.task_id
        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor(max_workers=1) as pool:
            fut = pool.submit(
                c.coordinator.execute_pipeline,
                PipelineExecutionRequest(task_id=tid, prompt="Cancellable live engine", auth_context=auth, timestamp=_utc(9, 2)),
            )
            assert entered.wait(timeout=3.0)
            cancel_res = c.command_service.request_interrupt(
                RequestInterruptCommand(action="CANCEL", task_id=tid, reason="Stop real engine", auth_context=auth, timestamp=datetime.now(timezone.utc))
            )
            pipe_res = fut.result(timeout=5.0)

        assert kill_called.is_set()
        assert cancel_res.cancel_confirmed is True
        assert pipe_res.task_status == "CANCELLED"
    finally:
        shutdown_application(c)


def test_regression_budget_approval_gate_creates_valid_approval_request(tmp_path: Path) -> None:
    """Bug #4: Budget APPROVAL_REQUIRED gate must persist valid ApprovalRequest and WAITING_APPROVAL status."""
    from core.departments.resources_models import RegisterBudgetPolicyRequest

    adapter = _StrictDirectoryCheckingAdapter()
    reg = EngineRegistry()
    reg.register_adapter(adapter, set_default_for_provider=True)
    c = build_application_container(_cfg(tmp_path, "budget_apr"), overrides=ApplicationOverrides(engine_registry=reg))
    auth = _op_auth()
    try:
        ts = _utc(11, 0)
        c.resources_service.register_budget_policy(
            RegisterBudgetPolicyRequest(
                scope_kind="CONNECTION",
                scope_ref="default_antigravity",
                provider_id="antigravity",
                connection_id="default_antigravity",
                total_tokens_limit=50,
                requires_operator_approval_above_critical=True,
                policy_note="Require operator approval above 50 tokens",
                timestamp=ts,
            ),
            auth_context=auth,
        )
        res = c.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt="Run gated operation requiring human budget approval",
                estimated_tokens=500,
                auth_context=auth,
                timestamp=_utc(11, 1),
            )
        )
        assert not adapter.calls
        assert res.task_status == "WAITING_APPROVAL"
        assert res.run_status == "BLOCKED"
        assert res.approval_id is not None
        apr = c.approval_service.get_approval(res.approval_id)
        assert apr is not None
        assert apr.status == "PENDING"
        assert len(apr.request_fingerprint) == 64
        assert apr.policy_snapshot.reason_code == "APPROVAL_REQUIRED"
    finally:
        shutdown_application(c)


def test_regression_preflight_failed_pending_run_cleanly_terminalizes_without_cleanup_error(
    tmp_path: Path,
) -> None:
    """Preflight rejection returning target FAILED on a PENDING run must terminalize cleanly instead of CleanupStateError."""
    adapter = _StrictDirectoryCheckingAdapter()
    reg = EngineRegistry()
    reg.register_adapter(adapter, set_default_for_provider=True)
    c = build_application_container(_cfg(tmp_path, "preflight_fail"), overrides=ApplicationOverrides(engine_registry=reg))
    auth = _op_auth()
    try:
        res = c.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt="Request exceeding worker manifest timeout cap",
                timeout_seconds=300.0,
                auth_context=auth,
                timestamp=_utc(12, 0),
            )
        )
        assert not adapter.calls
        assert res.task_status == "FAILED"
        assert res.run_status == "FAILED"
        assert res.cleanup_status in {"COMPLETED", "SKIPPED"}
    finally:
        shutdown_application(c)
