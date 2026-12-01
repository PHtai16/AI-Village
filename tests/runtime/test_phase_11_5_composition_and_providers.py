"""Phase 11.5 Composition Root, Provider Management, and AST Boundary Purity tests (G1, G7)."""

from __future__ import annotations

import ast
from datetime import datetime, timezone
import os
from pathlib import Path
import sqlite3
from typing import Any, Callable

import pytest

from api.bootstrap import ApplicationOverrides, build_application_container, shutdown_application
from core.governance.models import TrustedAuthContext
from core.runtime.container_contracts import ApplicationConfig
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
from tools.code import CommandRunResult

REPO_ROOT = Path(__file__).resolve().parents[2]


def _utc(hour: int = 10, minute: int = 0) -> datetime:
    return datetime(2026, 12, 1, hour, minute, tzinfo=timezone.utc)


def _op_auth() -> TrustedAuthContext:
    return TrustedAuthContext(
        actor_id="operator.alice",
        actor_kind="human_operator",
        auth_source="operator_session",
        authenticated=True,
        allowed_actions=["*"],
        allowed_tools=["*"],
    )


def _cfg(base: Path, name: str, **kwargs: Any) -> ApplicationConfig:
    root = base / name
    return ApplicationConfig(
        db_path=root / "village.db",
        workspace_root=root / "workspace",
        output_root=root / "outputs",
        managed_temp_root=root / "managed_temp",
        runtime_dir=root / "runtime",
        agents_dir=REPO_ROOT / "agents",
        **kwargs,
    )


class _StubEngineAdapter(EngineAdapter):
    """Deterministic stub adapter proving Dependency Injection without touching core/."""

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
            usage_telemetry="UNSUPPORTED",
            requires_authentication=False,
        )

    def execute(
        self,
        request: EngineRequest,
        *,
        connection: EngineConnectionRef | None = None,
        on_event: Callable[[EngineEvent], None] | None = None,
    ) -> EngineResult:
        now = _utc(10, 5)
        return EngineResult(
            request_id=request.request_id,
            provider_id="antigravity",
            adapter_id="antigravity_cli",
            connection_id=connection.connection_id if connection else "default_antigravity",
            platform_kind="agent_execution_platform",
            status="SUCCEEDED",
            response_text="Stub output ready",
            started_at=now,
            finished_at=now,
            duration_ms=5,
            telemetry=EngineTelemetry(
                duration_ms=5,
                telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                telemetry_source="unavailable",
            ),
        )


def test_composition_root_builds_isolated_containers_and_closes_cleanly(tmp_path: Path) -> None:
    """Two parallel containers own independent SQLite stores and release Windows file locks on close."""
    c1 = build_application_container(_cfg(tmp_path, "app_a"), now=_utc(9, 0))
    c2 = build_application_container(_cfg(tmp_path, "app_b"), now=_utc(9, 1))
    try:
        assert c1.store is not c2.store
        out_a = c1.coordinator.submit_task(prompt="Isolated Task A", auth_context=_op_auth(), timestamp=_utc(9, 2))
        assert out_a.created_task is not None
        assert len(c1.store.tasks.list_tasks()) == 1
        assert len(c2.store.tasks.list_tasks()) == 0
        assert c1.agent_registry.get_agent("core.master") is not None
        assert c1.agent_registry.get_agent("it.artifact_worker") is not None
    finally:
        shutdown_application(c1)
        shutdown_application(c2)

    # Verify Windows SQLite handles are fully released after shutdown
    c1.config.db_path.unlink()
    c2.config.db_path.unlink()
    assert not c1.config.db_path.exists()
    assert not c2.config.db_path.exists()


def test_composition_root_rejects_unmigrated_database_when_strict(tmp_path: Path) -> None:
    """Strict auto_migrate=False rejects unmigrated SQLite files fail-closed."""
    cfg = _cfg(tmp_path, "unmigrated", auto_migrate=False, enable_startup_recovery=False)
    cfg.db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(cfg.db_path) as conn:
        conn.execute("CREATE TABLE dummy (id INTEGER PRIMARY KEY);")
        conn.commit()

    with pytest.raises(Exception):
        build_application_container(cfg)


def test_composition_root_hydrates_connections_and_runs_startup_recovery(tmp_path: Path) -> None:
    """Persisted connections survive container restart and trigger startup recovery report."""
    cfg = _cfg(tmp_path, "persist")
    c1 = build_application_container(cfg, now=_utc(9, 0))
    c1.provider_manager.register_and_persist_connection(
        EngineConnectionRef(
            connection_id="custom_conn",
            provider_id="google_gemini",
            default_model_id="gemini-2.5-pro",
            credential_ref="env:GEMINI_TEST_KEY_NOT_SET",
            enabled=True,
        )
    )
    shutdown_application(c1)

    c2 = build_application_container(cfg, now=_utc(10, 0))
    try:
        assert c2.startup_recovery_report is not None
        assert c2.startup_recovery_report.hydrated_connections_count >= 2
        hydrated = c2.engine_registry.connections.get("custom_conn")
        assert hydrated is not None
        assert hydrated.default_model_id == "gemini-2.5-pro"
        assert c2.startup_recovery_report.audit_event_id is not None
    finally:
        shutdown_application(c2)


def test_composition_root_accepts_mock_engine_and_tool_sandbox_overrides(tmp_path: Path) -> None:
    """Composition root cleanly injects fake EngineRegistry and command runner overrides."""
    reg = EngineRegistry()
    reg.register_adapter(_StubEngineAdapter(), set_default_for_provider=True)

    def _fake_cmd(cmd: list[str], cwd: Path, timeout_s: float) -> CommandRunResult:
        return CommandRunResult(exit_code=0, stdout="ok", stderr="", timed_out=False, duration_ms=1)

    c = build_application_container(
        _cfg(tmp_path, "ovr"),
        overrides=ApplicationOverrides(engine_registry=reg, command_runner=_fake_cmd),
        now=_utc(9, 0),
    )
    try:
        assert c.engine_registry.get_adapter("antigravity_cli") is not None
        res = c.provider_manager.check_connection_health("default_antigravity")
        assert res is not None
        assert res.healthy is True
    finally:
        shutdown_application(c)


def test_provider_manager_secret_rejection_capability_and_health_checks(tmp_path: Path) -> None:
    """ProviderManager rejects raw secrets, reports missing credentials honestly, and persists disable toggle."""
    with pytest.raises(Exception):
        ApplicationConfig(
            db_path=tmp_path / "x.db",
            workspace_root=tmp_path / "ws",
            output_root=tmp_path / "out",
            managed_temp_root=tmp_path / "tmp",
            runtime_dir=tmp_path / "rt",
            default_model_id="sk-1234567890abcdef1234567890abcdef",
        )

    with pytest.raises(Exception):
        EngineConnectionRef(
            connection_id="bad_secret",
            provider_id="google_gemini",
            credential_ref="AIzaSyDummyRawKeyValue123456789012345",
        )

    cfg = _cfg(tmp_path, "prov")
    c = build_application_container(cfg, now=_utc(9, 0))
    try:
        os.environ.pop("TEST_MISSING_ENV_VAR_XYZ", None)
        c.provider_manager.register_and_persist_connection(
            EngineConnectionRef(
                connection_id="gemini_missing_cred",
                provider_id="google_gemini",
                credential_ref="env:TEST_MISSING_ENV_VAR_XYZ",
                enabled=True,
            )
        )
        health = c.provider_manager.check_connection_health("gemini_missing_cred")
        assert health is not None
        assert health.healthy is False
        assert health.credential_status == "MISSING"

        c.provider_manager.set_connection_enabled("google_gemini", "gemini_missing_cred", False)
    finally:
        shutdown_application(c)

    c2 = build_application_container(cfg, now=_utc(9, 5))
    try:
        reloaded = c2.engine_registry.connections.get("gemini_missing_cred")
        assert reloaded is not None
        assert reloaded.enabled is False
    finally:
        shutdown_application(c2)


def test_ast_boundary_purity_all_core_modules() -> None:
    """Parse AST of every module under core/ and reject sqlite3, storage, api, ui, or fastapi imports."""
    forbidden_roots = {"sqlite3", "storage", "api", "ui", "fastapi", "starlette", "uvicorn"}
    violations: list[str] = []
    for py_file in sorted((REPO_ROOT / "core").rglob("*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".", 1)[0]
                    if root in forbidden_roots:
                        violations.append(f"{py_file.relative_to(REPO_ROOT)}:{node.lineno} import {alias.name}")
            elif isinstance(node, ast.ImportFrom) and node.module:
                root = node.module.split(".", 1)[0]
                if root in forbidden_roots:
                    violations.append(f"{py_file.relative_to(REPO_ROOT)}:{node.lineno} from {node.module}")
    assert not violations, f"AST architectural purity violations in core/: {violations}"
