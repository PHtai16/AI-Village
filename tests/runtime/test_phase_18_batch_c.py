"""Tests for Phase 18 Batch C (P18.12 Docker guard, P18.13-P18.14 worktree self-healing, P18.18 backup & LAN guard)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import gzip
import json
from pathlib import Path
import subprocess
from typing import Any

from fastapi.testclient import TestClient
import pytest

from api.app import create_api_app
from api.auth import LocalPolicyAuthResolver
from api.bootstrap import ApplicationOverrides, build_application_container, shutdown_application
from api.launcher import backup_sqlite_hot, main as launcher_main
from core.contracts.event import Event
from core.contracts.identifiers import new_event_id, new_task_id
from core.contracts.task import Task
from engines.registry import EngineRegistry
from storage.repositories.cleanup_repo import archive_closed_task_events
from tests.api.conftest import StubAntigravityAdapter, build_test_config
from tools.code.code_tools import build_docker_sandbox_command
from tools.code.worktree import GitWorktreeManager, is_protected_repo_path


def _init_temp_git_repo(repo_dir: Path) -> None:
    repo_dir.mkdir(parents=True, exist_ok=True)
    for args in (
        ["init"],
        ["config", "user.email", "ci@example.com"],
        ["config", "user.name", "CI Bot"],
    ):
        subprocess.run(["git", *args], cwd=str(repo_dir), check=True, capture_output=True)
    (repo_dir / "core").mkdir()
    (repo_dir / "core" / "sample.py").write_text("VALUE = 1\n", encoding="utf-8")
    (repo_dir / "AGENTS.md").write_text("# Immutable rules\n", encoding="utf-8")
    (repo_dir / "storage" / "db" / "migrations").mkdir(parents=True)
    (repo_dir / "storage" / "db" / "migrations" / "0001_initial.sql").write_text("-- init\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=str(repo_dir), check=True, capture_output=True)


def test_p18_12_docker_sandbox_refuses_env_or_git_mount(tmp_path: Path) -> None:
    bad_ws = tmp_path / "repo_like"
    bad_ws.mkdir()
    (bad_ws / ".env").write_text("SECRET=123\n", encoding="utf-8")
    with pytest.raises(ValueError, match="\\.env or \\.git"):
        build_docker_sandbox_command(
            real_workspace=bad_ws,
            operation="python_script",
            rel_target="test.py",
            extra_args=[],
        )

    good_ws = tmp_path / "clean_ws"
    good_ws.mkdir()
    cmd = build_docker_sandbox_command(
        real_workspace=good_ws,
        operation="pytest",
        rel_target="test_ok.py",
        extra_args=[],
    )
    assert "--network=none" in cmd
    assert "--cap-drop=ALL" in cmd


def test_p18_13_and_p18_14_worktree_isolation_protected_block_and_rollback(tmp_path: Path, monkeypatch: Any) -> None:
    assert is_protected_repo_path(".env") is not None
    assert is_protected_repo_path("AGENTS.md") is not None
    assert is_protected_repo_path("core/governance/evaluator.py") is not None
    assert is_protected_repo_path("storage/db/migrations/0001_initial.sql", existing_migrations={"storage/db/migrations/0001_initial.sql"}) is not None
    assert is_protected_repo_path("core/sample.py") is None

    repo = tmp_path / "repo"
    _init_temp_git_repo(repo)
    mgr = GitWorktreeManager(repo_root=repo, worktrees_root=tmp_path / "worktrees")

    # 1. Two parallel worktrees edit the same file independently without touching main.
    s1 = mgr.create_worktree("t1", "s1")
    s2 = mgr.create_worktree("t1", "s2")
    (Path(s1.worktree_path) / "core" / "sample.py").write_text("VALUE = 10\n", encoding="utf-8")
    (Path(s2.worktree_path) / "core" / "sample.py").write_text("VALUE = 20\n", encoding="utf-8")
    assert (repo / "core" / "sample.py").read_text(encoding="utf-8") == "VALUE = 1\n"

    # 2. Failed post-merge health check triggers automatic git revert.
    report1 = mgr.verify_worktree(s1)
    assert report1.passed is True
    rollback_res = mgr.merge_worktree(s1, commit_message="fix: self heal step 1", health_check_fn=lambda: False)
    assert rollback_res.rolled_back is True
    assert rollback_res.merged is False
    assert (repo / "core" / "sample.py").read_text(encoding="utf-8") == "VALUE = 1\n"

    # 3. Orphan cleanup removes s2 cleanly.
    removed = mgr.cleanup_orphan_worktrees(active_keys=[("t1", "s1")])
    assert "t1/s2" in removed
    mgr.remove_worktree(s1)

    # 4. API endpoints enforce 403 GOVERNANCE_DENIED on protected paths and 409 APPROVAL_REQUIRED before merge.
    monkeypatch.setenv("AI_VILLAGE_SELF_HEAL_REPO_ROOT", str(repo))
    cfg = build_test_config(tmp_path, "self_heal_api")
    reg = EngineRegistry()
    reg.register_adapter(StubAntigravityAdapter(), set_default_for_provider=True)
    container = build_application_container(cfg, overrides=ApplicationOverrides(engine_registry=reg))
    try:
        app = create_api_app(
            container,
            auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.alice"),
            owns_container=False,
        )
        with TestClient(app) as client:
            c_bad = client.post("/api/v1/self-heal/worktrees", json={"task_id": "t_bad", "step_id": "s_bad"})
            assert c_bad.status_code == 201
            (Path(c_bad.json()["worktree_path"]) / "AGENTS.md").write_text("tamper\n", encoding="utf-8")
            bad_merge = client.post(
                "/api/v1/self-heal/worktrees/t_bad/s_bad/merge",
                json={"commit_message": "bad edit agents"},
            )
            assert bad_merge.status_code == 403
            assert bad_merge.json()["detail"]["error_code"] == "GOVERNANCE_DENIED"
            assert client.delete("/api/v1/self-heal/worktrees/t_bad/s_bad").status_code == 200

            c_ok = client.post("/api/v1/self-heal/worktrees", json={"task_id": "t_ok", "step_id": "s_ok"})
            assert c_ok.status_code == 201
            (Path(c_ok.json()["worktree_path"]) / "core" / "sample.py").write_text("VALUE = 42\n", encoding="utf-8")

            r409 = client.post(
                "/api/v1/self-heal/worktrees/t_ok/s_ok/merge",
                json={"commit_message": "feat: update sample value"},
            )
            assert r409.status_code == 409
            apr_id = r409.json()["detail"]["approval_id"]
            assert client.post(f"/api/v1/approvals/{apr_id}/decide", json={"decision": "APPROVED", "reason": "Approve merge"}).status_code == 200

            r200 = client.post(
                "/api/v1/self-heal/worktrees/t_ok/s_ok/merge",
                json={"commit_message": "feat: update sample value", "approval_id": apr_id},
            )
            assert r200.status_code == 200, r200.text
            assert r200.json()["merge"]["merged"] is True
            assert (repo / "core" / "sample.py").read_text(encoding="utf-8") == "VALUE = 42\n"
    finally:
        shutdown_application(container)


def test_p18_18_hot_sqlite_backup_archive_and_lan_token_guard(tmp_path: Path, monkeypatch: Any) -> None:
    cfg = build_test_config(tmp_path, "p18_18_ops")
    reg = EngineRegistry()
    reg.register_adapter(StubAntigravityAdapter(), set_default_for_provider=True)
    container = build_application_container(cfg, overrides=ApplicationOverrides(engine_registry=reg))
    try:
        old_ts = datetime(2026, 1, 1, tzinfo=timezone.utc)
        recent_ts = datetime(2026, 12, 5, tzinfo=timezone.utc)
        closed_tid = new_task_id()
        closed_eid = new_event_id()
        active_tid = new_task_id()
        active_eid = new_event_id()
        container.store.tasks.create_task(
            Task(
                task_id=closed_tid,
                title="Closed",
                description="Closed task",
                status="COMPLETED",
                requested_by="operator.alice",
                created_at=old_ts,
                updated_at=old_ts,
            )
        )
        container.store.events.append(
            Event(
                event_id=closed_eid,
                event_type="task.status_changed",
                source="core_runtime",
                task_id=closed_tid,
                actor_id="operator.alice",
                timestamp=old_ts,
            )
        )
        container.store.tasks.create_task(
            Task(
                task_id=active_tid,
                title="Running",
                description="Active task",
                status="RUNNING",
                requested_by="operator.alice",
                created_at=old_ts,
                updated_at=recent_ts,
            )
        )
        container.store.events.append(
            Event(
                event_id=active_eid,
                event_type="run.started",
                source="core_runtime",
                task_id=active_tid,
                actor_id="operator.alice",
                timestamp=old_ts,
            )
        )

        # Hot backup rotates to keep=2 cleanly.
        bdir = tmp_path / "backups"
        for _ in range(3):
            res = backup_sqlite_hot(cfg.db_path, bdir, keep=2, min_free_bytes=1)
            assert res["ok"] is True
            assert res["integrity_check"] == "ok"
        assert len(list(bdir.glob("ai_village_*.db"))) == 2

        # Closed-task event archival preserves active task and writes gzip JSONL.
        arch_dir = tmp_path / "archives"
        arch = archive_closed_task_events(
            cfg.db_path,
            older_than_days=30,
            archive_dir=arch_dir,
            now=datetime(2026, 12, 6, tzinfo=timezone.utc),
        )
        assert arch["archived_count"] == 1
        assert arch["wal_checkpointed"] is True
        with gzip.open(arch["archive_path"], "rt", encoding="utf-8") as gz:
            rows = [json.loads(line) for line in gz]
        assert rows[0]["task_id"] == closed_tid

        # CLI launcher refuses 0.0.0.0 when AI_VILLAGE_API_TOKEN is empty.
        monkeypatch.delenv("AI_VILLAGE_API_TOKEN", raising=False)
        assert launcher_main(["--host", "0.0.0.0", "--check-only", "--skip-cli-probe"]) == 2
        assert launcher_main(["backup", "--db-path", str(cfg.db_path), "--backup-dir", str(bdir), "--check-only"]) == 0
    finally:
        shutdown_application(container)
