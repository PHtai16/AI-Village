"""Shared isolation harness for Phase 16 Live Business Acceptance tests (`P16.01`–`P16.07`)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import shutil
import socket
import threading
import time
from typing import Any
import urllib.request
import uuid

import pytest
import uvicorn

from api.bootstrap import (
    ApplicationContainer,
    ApplicationOverrides,
    build_application_container,
    shutdown_application,
)
from core.agents.loader import load_agent_manifest_file
from core.agents.manifest import AgentManifest
from core.governance.approvals import ApprovalPolicyContext
from core.governance.models import PolicyRequest, TrustedAuthContext
from core.runtime import ApplicationConfig
from engines.providers.antigravity import AntigravityEngineAdapter
from engines.registry import EngineRegistry

REPO_ROOT = Path(__file__).resolve().parents[2]
UI_DIST_DIR = REPO_ROOT / "ui" / "dist"
LIVE_ENV = os.environ.get("AI_VILLAGE_RUN_LIVE") == "1"

require_live_mark = pytest.mark.skipif(
    not LIVE_ENV,
    reason="Phase 16 live business acceptance tests require AI_VILLAGE_RUN_LIVE=1",
)


def now_utc() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


def op_auth(actor_id: str = "operator.alice") -> TrustedAuthContext:
    """Return authenticated human_operator context for live acceptance."""
    return TrustedAuthContext(
        actor_id=actor_id,
        actor_kind="human_operator",
        auth_source="operator_session",
        authenticated=True,
        allowed_actions=["*"],
        allowed_tools=["*"],
    )


def master_auth(actor_id: str = "core.master") -> TrustedAuthContext:
    """Return authenticated master_agent context."""
    return TrustedAuthContext(
        actor_id=actor_id,
        actor_kind="master_agent",
        auth_source="application_boundary",
        authenticated=True,
        allowed_actions=[
            "task.read",
            "task.create",
            "task.transition",
            "task.update_plan",
            "agent.read",
            "agent.assign",
            "agent.handoff",
            "meeting.convene",
            "meeting.participate",
            "meeting.decide",
            "master.deliver",
            "approval.request",
            "knowledge.read",
            "knowledge.write",
            "skill.propose",
            "skill.activate",
            "skill.rollback",
        ],
        allowed_tools=[],
    )


def qa_auth(actor_id: str = "qa.verification_auditor") -> TrustedAuthContext:
    """Return independent QA verifier context distinct from producer worker."""
    return TrustedAuthContext(
        actor_id=actor_id,
        actor_kind="trusted_verifier",
        auth_source="application_boundary",
        authenticated=True,
        allowed_actions=["*"],
        allowed_tools=["*"],
    )


def worker_auth(
    actor_id: str,
    *,
    allowed_tools: list[str] | None = None,
    assigned_task_ids: list[str] | None = None,
) -> TrustedAuthContext:
    """Return scoped worker_agent context."""
    return TrustedAuthContext(
        actor_id=actor_id,
        actor_kind="worker_agent",
        auth_source="application_boundary",
        authenticated=True,
        allowed_actions=[
            "task.read",
            "files.read",
            "files.write",
            "office.read",
            "office.write",
            "network.fetch",
            "network.search",
            "tool.invoke",
            "code.execute",
            "agent.read",
            "agent.handoff",
            "meeting.participate",
            "approval.request",
            "vault.read",
            "vault.write",
            "knowledge.read",
            "knowledge.write",
            "skill.propose",
            "skill.review_technical",
        ],
        allowed_tools=list(allowed_tools or []),
        assigned_task_ids=list(assigned_task_ids or []),
    )


def log_live_metric(scenario: str, payload: dict[str, Any]) -> None:
    """Print structured observable live metric line for acceptance audit reports."""
    print(f"[P16_LIVE_METRIC] {scenario}: {json.dumps(payload, default=str, ensure_ascii=False)}")


class LiveScenarioEnv:
    """Isolated workspace/ + .runtime/ directories avoiding .runtime & OS %TEMP% blocks."""

    def __init__(self, slug: str) -> None:
        self.slug = f"{slug}_{uuid.uuid4().hex[:8]}"
        self.ws_base = REPO_ROOT / "workspace" / "live_p16" / self.slug
        self.rt_base = REPO_ROOT / ".runtime" / "live_p16" / self.slug
        self.ws_base.mkdir(parents=True, exist_ok=True)
        self.rt_base.mkdir(parents=True, exist_ok=True)
        self.agents_dir = REPO_ROOT / "agents"

    def make_config(self) -> ApplicationConfig:
        """Return ApplicationConfig scoped to isolated SQLite and workspace paths."""
        return ApplicationConfig(
            db_path=self.rt_base / "village.db",
            workspace_root=self.ws_base,
            output_root=self.rt_base / "outputs",
            managed_temp_root=self.rt_base / "managed_temp",
            runtime_dir=self.rt_base / "runtime",
            agents_dir=self.agents_dir,
        )

    def cleanup(self) -> None:
        """Delete temporary live scenario workspace and runtime files cleanly."""
        shutil.rmtree(self.ws_base, ignore_errors=True)
        shutil.rmtree(self.rt_base, ignore_errors=True)


def build_live_container(
    env: LiveScenarioEnv,
    *,
    allow_private_urls_for_test: bool = False,
) -> ApplicationContainer:
    """Build real ApplicationContainer wired to real AntigravityEngineAdapter (agy.exe)."""
    reg = EngineRegistry()
    reg.register_adapter(AntigravityEngineAdapter(), set_default_for_provider=True)
    return build_application_container(
        env.make_config(),
        overrides=ApplicationOverrides(
            engine_registry=reg,
            allow_private_urls_for_test=allow_private_urls_for_test,
        ),
    )


def register_ephemeral_worker_with_tools(
    container: ApplicationContainer,
    *,
    agent_id: str,
    department: str,
    tool_ids: list[str],
    skills: list[str] | None = None,
) -> AgentManifest:
    """Register a temporary worker with explicit tool allowlist inside isolated test DB only."""
    base_manifest = load_agent_manifest_file(
        REPO_ROOT / "agents" / "roles" / "it_artifact_worker" / "agent.yaml",
        allowed_root=REPO_ROOT / "agents",
    )
    updated = base_manifest.model_copy(
        update={
            "id": agent_id,
            "name": f"Live Ephemeral {agent_id}",
            "department": department,
            "skills": base_manifest.skills.model_copy(
                update={"allowed": list(skills or base_manifest.skills.allowed)}
            ),
            "tools": base_manifest.tools.model_copy(update={"allowed": list(tool_ids)}),
        }
    )
    ts = now_utc()
    manifest_sha = updated.canonical_sha256()
    requester = op_auth("operator.alice")
    decider = op_auth("operator.bob")
    policy_req = PolicyRequest(
        auth_context=requester,
        action="agent.change_permissions",
        resource=f"agent:{updated.id}",
        parameters={
            "target_agent_id": updated.id,
            "department": updated.department,
            "initial_status": "ACTIVE",
            "manifest_sha256": manifest_sha,
            "sensitive_initial_grants": True,
        },
        timestamp=ts,
    )
    decision = container.permission_manager.evaluator.evaluate(policy_req)
    apr = container.approval_service.create_approval_request(
        requester=requester,
        action="agent.change_permissions",
        target_resource=f"agent:{updated.id}",
        task_id=None,
        run_id=None,
        request_fingerprint=decision.request_fingerprint,
        policy_snapshot=ApprovalPolicyContext(
            matched_rule_ids=decision.matched_rule_ids,
            rule_versions=decision.rule_versions,
            reason_code=decision.reason_code,
        ),
        risk_summary=f"Approve ephemeral live acceptance tools for {updated.id}",
        requested_at=ts,
        expires_at=ts + timedelta(minutes=10),
    )
    container.approval_service.decide_approval(
        apr.approval_id,
        decider=decider,
        approved=True,
        reason="Operator approved ephemeral Phase 16 live acceptance tool allowlist",
        timestamp=ts + timedelta(seconds=1),
    )
    container.agent_registry.register_agent(
        updated,
        auth_context=requester,
        timestamp=ts + timedelta(seconds=2),
        initial_status="ACTIVE",
        validated_capabilities=list(skills or []),
        approval_id=apr.approval_id,
    )
    return updated


def free_port() -> int:
    """Bind ephemeral localhost TCP port for real uvicorn Browser E2E."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def start_uvicorn(app: Any) -> tuple[str, uvicorn.Server, threading.Thread]:
    """Start local FastAPI uvicorn server for live Chromium E2E."""
    port = free_port()
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    th = threading.Thread(target=srv.run, daemon=True)
    th.start()
    base = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"{base}/api/v1/health", timeout=1.0) as resp:
                if resp.status == 200:
                    return base, srv, th
        except Exception:
            time.sleep(0.1)
    raise RuntimeError("Uvicorn server failed to start for Phase 16 live acceptance.")
