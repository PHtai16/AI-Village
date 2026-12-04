"""Shared pytest fixtures for Phase 12 HTTP API, Realtime SSE, and Local Policy tests."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from fastapi.testclient import TestClient
import pytest

from api.app import create_api_app
from api.auth import LocalPolicyAuthResolver
from api.bootstrap import ApplicationContainer, ApplicationOverrides, build_application_container, shutdown_application
from core.governance.models import TrustedAuthContext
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


class StubAntigravityAdapter(EngineAdapter):
    """Deterministic offline EngineAdapter writing an optional deliverable and keeping cost None."""

    def __init__(
        self,
        *,
        write_file_name: str = "deliverable.md",
        on_execute: Callable[[EngineRequest], None] | None = None,
    ) -> None:
        self._write_file_name = write_file_name
        self._on_execute = on_execute
        self.calls: list[EngineRequest] = []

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
        if self._on_execute is not None:
            self._on_execute(request)
        now = datetime.now(timezone.utc)
        if request.workspace_path:
            out_dir = Path(request.workspace_path)
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / self._write_file_name).write_text(
                f"# Output for {request.request_id}\n\nPrompt: {request.prompt}\n",
                encoding="utf-8",
            )
        return EngineResult(
            request_id=request.request_id,
            provider_id="antigravity",
            adapter_id="antigravity_cli",
            connection_id=connection.connection_id if connection else "default_antigravity",
            platform_kind="agent_execution_platform",
            status="SUCCEEDED",
            response_text="Completed deterministic task deliverable.",
            started_at=now,
            finished_at=now,
            duration_ms=12,
            telemetry=EngineTelemetry(
                duration_ms=12,
                input_tokens=None,
                output_tokens=None,
                total_tokens=None,
                estimated_cost_usd=None,
                actual_cost_usd=None,
                telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                telemetry_source="unavailable",
            ),
        )


def build_test_config(base: Path, name: str = "phase12") -> ApplicationConfig:
    root = base / name
    return ApplicationConfig(
        db_path=root / "village.db",
        workspace_root=root / "workspace",
        output_root=root / "outputs",
        managed_temp_root=root / "managed_temp",
        runtime_dir=root / "runtime",
        agents_dir=REPO_ROOT / "agents",
    )


def operator_auth(actor_id: str = "operator.alice") -> TrustedAuthContext:
    return TrustedAuthContext(
        actor_id=actor_id,
        actor_kind="human_operator",
        auth_source="operator_session",
        authenticated=True,
        allowed_actions=["*"],
        allowed_tools=["*"],
    )


@pytest.fixture
def api_bundle(tmp_path: Path) -> tuple[ApplicationContainer, TestClient, ApplicationConfig]:
    """Yield a deterministic ApplicationContainer + FastAPI TestClient pair."""
    reg = EngineRegistry()
    reg.register_adapter(StubAntigravityAdapter(), set_default_for_provider=True)
    reg.register_adapter(GoogleGeminiAdapter(credential_resolver=EnvCredentialResolver()), set_default_for_provider=True)
    cfg = build_test_config(tmp_path)
    container = build_application_container(cfg, overrides=ApplicationOverrides(engine_registry=reg))
    app = create_api_app(
        container,
        auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.alice"),
        owns_container=False,
    )
    with TestClient(app) as client:
        yield container, client, cfg
    shutdown_application(container)
