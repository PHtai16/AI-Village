"""Batch 1 & Batch 2 verification tests: Migration 0024, Experience Capture, Capability Registry, Campaigns."""

from __future__ import annotations

import ast
from datetime import datetime, timezone
from pathlib import Path
import sqlite3

import pytest

from api.bootstrap import ApplicationOverrides, build_application_container, shutdown_application
from core.governance.models import TrustedAuthContext
from core.learning.campaigns import CampaignTaskExecutionOutcome
from core.learning.models import CampaignLimits, LearningCampaignTaskRecord
from core.runtime.container_contracts import ApplicationConfig
from core.runtime.pipeline import PipelineExecutionRequest
from storage.knowledge.models import KnowledgeSearchQuery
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
from storage.db.migrations import get_latest_migration_version

REPO_ROOT = Path(__file__).resolve().parents[2]


def _utc(hour: int = 10, minute: int = 0) -> datetime:
    return datetime(2026, 12, 5, hour, minute, 0, tzinfo=timezone.utc)


def _op_auth() -> TrustedAuthContext:
    return TrustedAuthContext(
        actor_id="operator.alice",
        actor_kind="human_operator",
        auth_source="operator_session",
        authenticated=True,
        allowed_actions=["*"],
        allowed_tools=["*"],
    )


def _cfg(tmp_path: Path) -> ApplicationConfig:
    return ApplicationConfig(
        db_path=tmp_path / "learning.db",
        workspace_root=tmp_path / "ws",
        output_root=tmp_path / "out",
        managed_temp_root=tmp_path / "tmp",
        runtime_dir=tmp_path / "rt",
        agents_dir=REPO_ROOT / "agents",
    )


def test_core_learning_ast_purity() -> None:
    """Verify core/learning/*.py maintains 100% AST purity without infra imports."""
    forbidden = {"sqlite3", "storage", "api", "ui", "tools", "engines", "fastapi", "starlette", "uvicorn", "httpx", "requests", "subprocess"}
    learning_dir = REPO_ROOT / "core" / "learning"
    for py_file in sorted(learning_dir.glob("*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    assert top not in forbidden, f"{py_file.name} imports forbidden '{alias.name}'"
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".")[0]
                assert top not in forbidden, f"{py_file.name} imports forbidden '{node.module}'"


def test_migration_0024_and_rollback_sql(tmp_path: Path) -> None:
    """Verify migration 0024 tables apply cleanly and rollback SQL removes only migration 24 objects."""
    c = build_application_container(_cfg(tmp_path), now=_utc(9, 0))
    try:
        assert c.schema_version == get_latest_migration_version() >= 24
        with c.store.open_connection() as conn:
            tables = {
                r[0]
                for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()
            }
            expected = {
                "learning_experiences",
                "capabilities",
                "capability_assessments",
                "learning_campaigns",
                "learning_campaign_tasks",
                "skill_compatibility_matrix",
            }
            assert expected.issubset(tables)
    finally:
        shutdown_application(c)

    rollback_sql = (REPO_ROOT / "docs" / "operations" / "sql" / "0024_continuous_learning_engine_rollback.sql").read_text(
        encoding="utf-8"
    )
    with sqlite3.connect(tmp_path / "learning.db") as conn:
        conn.executescript(rollback_sql)
        remaining = {
            r[0]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()
        }
        assert "learning_experiences" not in remaining
        assert "learning_campaigns" not in remaining
        assert "tasks" in remaining


class _StubLearningAdapter(EngineAdapter):
    """Minimal local fake EngineAdapter writing deliverable text cleanly."""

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
        on_event: object = None,
        cancel_event: object = None,
        on_cancel_controller: object = None,
    ) -> EngineResult:
        return self.execute(request, connection=connection)

    def execute(
        self,
        request: EngineRequest,
        *,
        connection: EngineConnectionRef | None = None,
        on_event: object = None,
    ) -> EngineResult:
        now = datetime.now(timezone.utc)
        ws_root = Path(request.workspace_path)
        task_id = str(request.metadata.get("task_id") or "")
        out_dir = ws_root / "workspace" / task_id / "outputs" if task_id else ws_root
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "result.md").write_text("# Result\n\nVerified offline deliverable.\n", encoding="utf-8")
        return EngineResult(
            request_id=request.request_id,
            provider_id="antigravity",
            adapter_id="antigravity_cli",
            connection_id="default_antigravity",
            platform_kind="agent_execution_platform",
            status="SUCCEEDED",
            response_text="# Result\n\nVerified offline deliverable.\n",
            started_at=now,
            finished_at=now,
            duration_ms=5,
            telemetry=EngineTelemetry(
                duration_ms=5,
                telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                telemetry_source="unavailable",
            ),
        )


def test_auto_experience_capture_knowledge_ledger_and_failure_isolation(tmp_path: Path) -> None:
    """Completed and failed pipeline runs capture idempotent Experience rows and never crash on hook failure."""
    from api.bootstrap import ApplicationOverrides
    from engines.registry import EngineRegistry

    fake_engine = _StubLearningAdapter()
    reg = EngineRegistry()
    reg.register_adapter(fake_engine, set_default_for_provider=True)
    c = build_application_container(
        _cfg(tmp_path),
        overrides=ApplicationOverrides(engine_registry=reg),
        now=_utc(9, 0),
    )
    auth = _op_auth()
    try:
        res1 = c.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt="Write a python pytest helper and verify result.md",
                title="Python pytest practice",
                auth_context=auth,
                auto_plan=False,
                orchestration_mode="fast",
                timeout_seconds=120.0,
            )
        )
        assert res1.task_status == "COMPLETED"
        exps = c.store.learning.list_experiences()
        assert len(exps) == 1
        assert exps[0].classification in {"SUCCESSFUL", "RECOVERED"}
        assert exps[0].task_id == res1.task_id
        # Knowledge automatically distilled for verified outcome
        knw = c.evidence_vault.search_knowledge(
            KnowledgeSearchQuery(query_text="Exp"),
            auth_context=auth,
            timestamp=_utc(9, 5),
        )
        assert knw.total_hits >= 1

        # Second identical call must be idempotent
        dup, created = c.store.learning.upsert_experience(exps[0])
        assert created is False
        assert dup.experience_id == exps[0].experience_id

        # Broken hook must NOT fail a task!
        def _boom(**kwargs: object) -> None:
            raise RuntimeError("Simulated experience hook failure")

        c.coordinator._experience_capture_hook = _boom
        res2 = c.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt="Write another python helper cleanly",
                title="Second practice",
                auth_context=auth,
                auto_plan=False,
                orchestration_mode="fast",
                timeout_seconds=120.0,
            )
        )
        assert res2.task_status == "COMPLETED"
    finally:
        shutdown_application(c)


def test_capability_assessment_and_persistent_campaign_resume_and_quota_stop(tmp_path: Path) -> None:
    """Assessments diagnose gaps honestly; campaigns checkpoint across restarts and halt on quota hits."""
    cfg = _cfg(tmp_path)
    auth = _op_auth()
    c1 = build_application_container(cfg, now=_utc(9, 0))
    try:
        asm = c1.capability_registry.run_initial_assessment(auth_context=auth, timestamp=_utc(9, 1))
        assert asm.snapshot["capabilities_total"] >= 20
        assert asm.snapshot["agents_active_count"] == 23
        assert asm.snapshot["registered_tools_count"] == 17
        caps = c1.capability_registry.list_capabilities()
        assert all(c.status in {"MISSING_SKILL", "MISSING_MODEL_CAPABILITY", "MISSING_TOOL"} for c in caps)

        camp = c1.learning_campaigns.create_campaign(
            title="Wave Test",
            goal="Train foundational skills safely",
            auth_context=auth,
            limits=CampaignLimits(max_tasks_per_wave=2, max_retries_per_task=0, max_consecutive_failures=2),
            timestamp=_utc(9, 2),
        )
        tasks = [
            LearningCampaignTaskRecord(
                campaign_id=camp.campaign_id,
                wave_number=1,
                sequence_index=idx,
                stage="PRACTICE",
                department="it",
                capability_id="it_python_pytest_authoring",
                dedup_fingerprint=f"fp_{idx}",
                title=f"Task {idx}",
                prompt=f"Practice {idx}",
                created_at=_utc(9, 2),
                updated_at=_utc(9, 2),
            )
            for idx in range(4)
        ]
        c1.learning_campaigns.enqueue_tasks(camp.campaign_id, tasks, auth_context=auth, timestamp=_utc(9, 2))

        calls: list[str] = []

        def _exec_first_wave(_c: object, item: LearningCampaignTaskRecord, _a: TrustedAuthContext) -> CampaignTaskExecutionOutcome:
            calls.append(item.campaign_task_id)
            return CampaignTaskExecutionOutcome(
                succeeded=True,
                outcome_summary=f"Done {item.title}",
                tokens_used=500,
            )

        mid = c1.learning_campaigns.run_wave(
            camp.campaign_id,
            executor=_exec_first_wave,
            auth_context=auth,
            timestamp=_utc(9, 3),
        )
        assert len(calls) == 2
        assert mid.status == "PAUSED"
        assert mid.progress["completed"] == 2
        assert mid.progress["pending"] == 2
        cmp_id = camp.campaign_id
    finally:
        shutdown_application(c1)

    # Restart container against same SQLite DB and verify checkpointed resume + rate-limit stop
    c2 = build_application_container(cfg, now=_utc(10, 0))
    try:
        reloaded = c2.learning_campaigns.get_campaign(cmp_id)
        assert reloaded is not None
        assert reloaded.progress["completed"] == 2

        resumed_calls: list[str] = []

        def _exec_hit_quota(_c: object, item: LearningCampaignTaskRecord, _a: TrustedAuthContext) -> CampaignTaskExecutionOutcome:
            resumed_calls.append(item.title)
            if len(resumed_calls) == 2:
                return CampaignTaskExecutionOutcome(
                    succeeded=False,
                    error_code="ANTIGRAVITY_RATE_LIMITED",
                    error_message="429 quota exhausted on upstream connection",
                    resource_exhausted=True,
                )
            return CampaignTaskExecutionOutcome(succeeded=True, outcome_summary="OK", tokens_used=400)

        after = c2.learning_campaigns.resume_campaign(
            cmp_id,
            auth_context=auth,
            executor=_exec_hit_quota,
            timestamp=_utc(10, 1),
        )
        assert resumed_calls == ["Task 2", "Task 3"]
        assert after.status == "WAITING_FOR_RESOURCES"
        assert after.progress["completed"] == 3
        assert after.progress["waiting_for_resources"] == 1
    finally:
        shutdown_application(c2)
