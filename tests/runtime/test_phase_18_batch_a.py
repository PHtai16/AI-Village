"""Tests for Phase 18 Batch A (P18.15, P18.09, P18.10, P18.11, P18.16)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import time

from fastapi.testclient import TestClient
import pytest

from api.app import create_api_app
from api.auth import LocalPolicyAuthResolver
from api.bootstrap import ApplicationOverrides, build_application_container, shutdown_application
from api.learning_cli import build_parser, run_cli
from core.governance.models import TrustedAuthContext
from core.runtime.coordinator import _assemble_compact_step_context
from engines.antigravity.skill_bridge import AntigravitySkillBridge, select_skills_for_step
from engines.contract import EngineRequest
from engines.providers.http_adapters import _extract_skill_context
from engines.registry import EngineRegistry
from storage.db import sqlite_connection
from storage.knowledge.models import KnowledgeSearchQuery
from tests.api.conftest import REPO_ROOT, StubAntigravityAdapter, build_test_config


def _auth(actor_id: str = "operator.alice", *, role: str = "human_operator") -> TrustedAuthContext:
    return TrustedAuthContext(
        actor_id=actor_id,
        actor_kind=role,
        auth_source="operator_session",
        authenticated=True,
        allowed_actions=["*"],
        allowed_tools=["*"],
    )


def test_p18_15_cli_timeout_and_engine_status_adapter_resolution(tmp_path: Path) -> None:
    parser = build_parser()
    parsed_default = parser.parse_args(["collaborate"])
    assert parsed_default.timeout == 600.0
    parsed_custom = parser.parse_args(["collaborate", "--direct", "--timeout", "900"])
    assert parsed_custom.timeout == 900.0

    with pytest.raises(ValueError, match="1.0 and 3600.0"):
        run_cli(["collaborate", "--timeout", "0"])
    with pytest.raises(ValueError, match="1.0 and 3600.0"):
        run_cli(["collaborate", "--timeout", "4000"])

    reg = EngineRegistry()
    reg.register_adapter(StubAntigravityAdapter(), set_default_for_provider=True)
    cfg = build_test_config(tmp_path, "p18_15_status")
    container = build_application_container(cfg, overrides=ApplicationOverrides(engine_registry=reg))
    try:
        # Before probe: status stays CONFIGURED_NOT_CHECKED, but adapter_id is already populated (never None).
        app = create_api_app(
            container,
            auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.alice"),
            owns_container=False,
        )
        with TestClient(app) as client:
            before = client.get("/api/v1/engines/status").json()
            assert before[0]["status"] == "CONFIGURED_NOT_CHECKED"
            assert before[0]["adapter_id"] == "antigravity_cli"

        # With warm_probe_engines=True on a fresh app, background daemon thread resolves VERIFIED_AVAILABLE.
        app_warm = create_api_app(
            container,
            auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.alice"),
            owns_container=False,
            warm_probe_engines=True,
        )
        with TestClient(app_warm) as client_warm:
            status_after = None
            for _ in range(30):
                row = client_warm.get("/api/v1/engines/status").json()[0]
                if row["status"] == "VERIFIED_AVAILABLE":
                    status_after = row
                    break
                time.sleep(0.05)
            assert status_after is not None
            assert status_after["adapter_id"] == "antigravity_cli"
    finally:
        shutdown_application(container)


def test_p18_09_top3_dynamic_skill_selection_across_cli_and_http(tmp_path: Path) -> None:
    candidates = [f"skill_domain_{idx:02d}" for idx in range(10)] + ["sqlite_schema_audit", "pytest_runner"]
    selected = select_skills_for_step(
        candidates,
        query_text="Audit sqlite schema and run pytest assertions",
        pinned_skills=["custom_pinned"],
        max_skills=3,
    )
    assert len(selected) == 3
    assert selected[0] == "custom_pinned"
    assert "sqlite_schema_audit" in selected
    assert "pytest_runner" in selected

    # Explicit pins exceeding cap are preserved intact.
    over_pinned = select_skills_for_step(
        candidates,
        query_text="hello",
        pinned_skills=["pin_a", "pin_b", "pin_c", "pin_d"],
        max_skills=3,
    )
    assert over_pinned == ["pin_a", "pin_b", "pin_c", "pin_d"]

    # Bridge slot projection honors max_skills=3 while preserving eligible_skills_count.
    skill_root = tmp_path / "skills_repo"
    for name in ["alpha_ops", "beta_mail", "gamma_sqlite", "delta_pytest", "epsilon_docs"]:
        sdir = skill_root / name
        sdir.mkdir(parents=True)
        (sdir / "SKILL.md").write_text(f"---\nname: {name}\ndescription: Guide for {name}\n---\nBody", encoding="utf-8")

    bridge = AntigravitySkillBridge(
        host_skill_roots=[skill_root],
        profiles={
            "departments": {
                "it": {
                    "safe_skills": ["alpha_ops", "beta_mail", "gamma_sqlite", "delta_pytest", "epsilon_docs"]
                }
            },
            "sensitive_mcp_servers": [],
        },
    )
    slot = tmp_path / "slot"
    prep = bridge.prepare_slot_workspace(
        slot,
        agent_id="it.artifact_worker",
        department="it",
        query_text="Fix gamma_sqlite migration and run delta_pytest",
        max_skills=3,
    )
    assert prep.eligible_skills_count == 5
    assert len(prep.projected_skills) == 3
    assert "gamma_sqlite" in prep.projected_skills
    assert "delta_pytest" in prep.projected_skills

    # HTTP adapters also cap requested_skills to 3 unless explicitly pinned.
    req = EngineRequest(
        prompt="Run sqlite check",
        metadata={"requested_skills": "alpha_ops,beta_mail,gamma_sqlite,delta_pytest,epsilon_docs"},
    )
    block, injected = _extract_skill_context(req, lambda s: f"Content of {s}")
    assert len(injected) == 3
    assert "gamma_sqlite" in injected
    assert len(block) <= 4100


def test_p18_10_and_p18_11_compact_context_and_handoff(tmp_path: Path) -> None:
    same = "Implement feature X and verify tests."
    compact = _assemble_compact_step_context(
        task_title="Feature X",
        task_description=same,
        step_description=same,
        step_extra="Extra notes " * 300,
        handoff_summaries=["Step 's1' -> 's2'."],
        retry_note="RETRY_NOTE: Must preserve this error hint.",
        track="standard",
    )
    assert compact is not None
    assert "TASK_BRIEF:" not in compact
    assert "RETRY_NOTE: Must preserve this error hint." in compact
    assert len(compact) <= 4500

    research_compact = _assemble_compact_step_context(
        task_title="Paper",
        task_description="Long brief " * 400,
        step_description="Step instructions",
        step_extra="Evidence " * 400,
        handoff_summaries=[],
        retry_note="KEEP_RETRY",
        track="academic_research",
    )
    assert research_compact is not None
    assert "KEEP_RETRY" in research_compact
    assert 4500 < len(research_compact) <= 7500

    # Handoff > 2000 chars compacts into <= 1000 chars carrying path and SHA-256.
    cfg = build_test_config(tmp_path, "p18_11_handoff")
    reg = EngineRegistry()
    reg.register_adapter(StubAntigravityAdapter(), set_default_for_provider=True)
    container = build_application_container(cfg, overrides=ApplicationOverrides(engine_registry=reg))
    try:
        auth = _auth()
        now = datetime.now(timezone.utc)
        from core.contracts.identifiers import new_run_id, new_task_id
        from core.contracts.run import Run
        from core.contracts.task import Task

        task_id = new_task_id()
        run_id = new_run_id()
        rel_path = f"workspace/{task_id}/outputs/long_report.md"
        out_file = cfg.workspace_root / rel_path
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_text("# Finding\n" + ("Detailed log line.\n" * 300), encoding="utf-8")

        container.store.tasks.create_task(
            Task(
                task_id=task_id,
                title="Compact handoff test",
                description="Test long artifact handoff compaction.",
                status="QUEUED",
                requested_by=auth.actor_id,
                created_at=now,
                updated_at=now,
            )
        )
        container.store.runs.create_run(
            Run(
                run_id=run_id,
                task_id=task_id,
                runtime_id="antigravity_cli",
                status="RUNNING",
                started_at=now,
            )
        )
        ingested = container.artifact_vault.register_artifact(
            auth_context=auth,
            task_id=task_id,
            run_id=run_id,
            owner_agent_id="it.artifact_worker",
            logical_key="long_report",
            relative_path=rel_path,
            source_path=out_file,
            timestamp=now,
        )
        excerpt = container.coordinator._build_handoff_context_excerpt(
            dep_id="step_01",
            target_step_id="step_02",
            dep_artifacts=[ingested.artifact_id],
        )
        assert len(excerpt) <= 1000
        assert "long_report.md" in excerpt
        assert "SHA-256:" in excerpt
    finally:
        shutdown_application(container)


def test_p18_16_fts5_knowledge_vault_and_triggers(tmp_path: Path) -> None:
    cfg = build_test_config(tmp_path, "p18_16_fts5")
    reg = EngineRegistry()
    reg.register_adapter(StubAntigravityAdapter(), set_default_for_provider=True)
    container = build_application_container(cfg, overrides=ApplicationOverrides(engine_registry=reg))
    try:
        op = _auth("operator.alice")
        now = datetime.now(timezone.utc)

        k_vi = container.evidence_vault.record_knowledge(
            auth_context=op,
            title="Hướng dẫn tiếng Việt chuẩn SQLite WAL",
            category="playbook",
            access_scope="global",
            tags=["sqlite", "wal"],
            content_markdown="Thiết lập pragma journal_mode=WAL và checkpoint định kỳ.",
            timestamp=now,
        )
        k_other = container.evidence_vault.record_knowledge(
            auth_context=op,
            title="Frontend React Button Guide",
            category="playbook",
            access_scope="global",
            tags=["react"],
            content_markdown="Use button classes cleanly.",
            timestamp=now,
        )

        # Unaccented Vietnamese query matches accented Vietnamese entry via unicode61 remove_diacritics 2.
        res_vi = container.evidence_vault.search_knowledge(
            KnowledgeSearchQuery(query_text="tieng viet sqlite wal"),
            auth_context=op,
            timestamp=now,
        )
        assert res_vi.search_mode == "fts5_bm25"
        assert res_vi.semantic_search_enabled is False
        assert [h.entry.knowledge_id for h in res_vi.hits] == [k_vi.knowledge_id]

        # Special FTS5 operators in user input never raise OperationalError.
        res_special = container.evidence_vault.search_knowledge(
            KnowledgeSearchQuery(query_text='sqlite "wal" * () : ^'),
            auth_context=op,
            timestamp=now,
        )
        assert res_special.search_mode == "fts5_bm25"
        assert k_vi.knowledge_id in [h.entry.knowledge_id for h in res_special.hits]
        res_ops = container.evidence_vault.search_knowledge(
            KnowledgeSearchQuery(query_text='sqlite OR NOT NEAR ^title:wal'),
            auth_context=op,
            timestamp=now,
        )
        assert res_ops.search_mode == "fts5_bm25"

        # Trigger UPDATE + DELETE keep knowledge_fts synchronized.
        with sqlite_connection(cfg.db_path) as conn:
            conn.execute(
                "UPDATE knowledge_entries SET title = ? WHERE knowledge_id = ?;",
                ("Updated Nebula Token Guide", k_other.knowledge_id),
            )
            conn.commit()
        res_upd = container.evidence_vault.search_knowledge(
            KnowledgeSearchQuery(query_text="Nebula"),
            auth_context=op,
            timestamp=now,
        )
        assert [h.entry.knowledge_id for h in res_upd.hits] == [k_other.knowledge_id]

        with sqlite_connection(cfg.db_path) as conn:
            conn.execute("DELETE FROM knowledge_entries WHERE knowledge_id = ?;", (k_other.knowledge_id,))
            conn.commit()
        res_del = container.evidence_vault.search_knowledge(
            KnowledgeSearchQuery(query_text="Nebula"),
            auth_context=op,
            timestamp=now,
        )
        assert res_del.total_hits == 0

        # Empty query preserves metadata_keyword listing behavior.
        res_empty = container.evidence_vault.search_knowledge(
            KnowledgeSearchQuery(query_text=""),
            auth_context=op,
            timestamp=now,
        )
        assert res_empty.search_mode == "metadata_keyword"
        assert res_empty.total_hits == 1
        _ = REPO_ROOT
    finally:
        shutdown_application(container)
