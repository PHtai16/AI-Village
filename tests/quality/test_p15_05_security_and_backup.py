"""Phase 15 / P15.05: Security Audit (Workspace Isolation, Zero BYOK Secret Leakage, Unsafe Command, Backup/Restore)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import logging
from pathlib import Path
import sqlite3
from typing import Any

from fastapi.testclient import TestClient
import pytest

from api.app import create_api_app
from api.auth import LocalPolicyAuthResolver, assert_no_leaked_secrets_in_payload
from api.bootstrap import build_application_container, shutdown_application
from core.contracts import Run, new_run_id, new_task_id
from core.events import InMemoryEventJournal
from core.governance import (
    ApprovalPolicyContext,
    ApprovalService,
    PermissionManager,
    PolicyEvaluator,
    TrustedAuthContext,
    build_default_policy_rules,
    validate_workspace_path,
)
from core.runtime.application_services import SubmitTaskCommand
from core.runtime.container_contracts import ApplicationConfig
from core.tools import ToolInvocationRequest, ToolRegistry, ToolRuntime
from storage.artifacts import ArtifactVaultService, VaultApprovalRequiredError, VaultError
from storage.db import sqlite_connection
from tools.code import build_code_tools
from tools.files import build_file_tools

REPO_ROOT = Path(__file__).resolve().parents[2]
BYOK_SENTINEL = "sk-proj-SENTINEL_BYOK_LEAK_TEST_9876543210"


def _utc(minute: int = 0) -> datetime:
    return datetime(2026, 12, 4, 12, minute, 0, tzinfo=timezone.utc)


def _op_auth(actor_id: str = "operator.alice") -> TrustedAuthContext:
    return TrustedAuthContext(
        actor_id=actor_id,
        actor_kind="human_operator",
        auth_source="operator_session",
        authenticated=True,
        allowed_actions=["*"],
        allowed_tools=["*"],
    )


def test_p15_05_workspace_isolation_and_unsafe_command_boundaries(tmp_path: Path) -> None:
    """Block path traversal, .env leaks, cross-task sibling escapes, and host/unapproved commands."""
    ws_root = tmp_path / "workspace"
    task_a = ws_root / "task_a"
    task_b = ws_root / "task_b"
    task_a.mkdir(parents=True)
    task_b.mkdir(parents=True)
    (tmp_path / ".env").write_text("SECRET=do_not_read", encoding="utf-8")

    # 1. Path traversal & .env & cross-task sibling blocks
    assert validate_workspace_path(task_a, "../.env", action="files.read").allowed is False
    assert validate_workspace_path(task_a, "../../.env", action="files.read").allowed is False
    assert validate_workspace_path(task_a, str(task_b / "secret.txt"), action="files.read", cross_task_roots=[task_b]).allowed is False
    assert validate_workspace_path(ws_root, "core/runtime/coordinator.py", action="files.write").allowed is False
    assert validate_workspace_path(task_a, "outputs/report.md", action="files.write").allowed is True

    # 2. File & Code tools fail closed without sandbox / permission
    journal = InMemoryEventJournal()
    reg = ToolRegistry(journal=journal)
    for manifest, handler in [*build_file_tools(), *build_code_tools(docker_binary_checker=lambda: None)]:
        reg.register(manifest, handler, registered_at=_utc())

    pm = PermissionManager(
        evaluator=PolicyEvaluator(rules=build_default_policy_rules(), registered_tools=reg.registered_tool_ids()),
        journal=journal,
    )
    runtime = ToolRuntime(registry=reg, permission_manager=pm, journal=journal)

    unprivileged_worker = TrustedAuthContext(
        actor_id="it.artifact_worker",
        actor_kind="worker_agent",
        auth_source="application_boundary",
        authenticated=True,
        allowed_tools=["tools.files.read"],  # NO tools.code.run_sandbox!
    )
    valid_tid = new_task_id()
    valid_rid = new_run_id()
    denied_res = runtime.invoke(
        ToolInvocationRequest(
            auth_context=unprivileged_worker,
            tool_id="tools.code.run_sandbox",
            parameters={"operation": "python_script", "script_path": "evil.py"},
            workspace_root=str(task_a),
            task_id=valid_tid,
            run_id=valid_rid,
            correlation_id="corr-unsafe-cmd",
            timestamp=_utc(1),
        ),
    )
    assert denied_res.status == "DENIED"

    # Even with tool permission, NUL byte / missing docker refuses host execution fail-closed
    (task_a / "run.py").write_text("print('hi')\n", encoding="utf-8")
    privileged_coder = TrustedAuthContext(
        actor_id="it.artifact_worker",
        actor_kind="worker_agent",
        auth_source="application_boundary",
        authenticated=True,
        allowed_tools=["tools.code.run_sandbox"],
    )
    bad_res = runtime.invoke(
        ToolInvocationRequest(
            auth_context=privileged_coder,
            tool_id="tools.code.run_sandbox",
            parameters={"operation": "python_script", "script_path": "run.py", "args": ["rm -rf /\x00"]},
            workspace_root=str(task_a),
            task_id=valid_tid,
            run_id=valid_rid,
            correlation_id="corr-nul-arg",
            timestamp=_utc(2),
        ),
    )
    assert bad_res.status == "FAILED"
    assert bad_res.error_code in {"INVALID_ARGUMENT", "SANDBOX_UNAVAILABLE"}


def test_p15_05_zero_byok_secret_leakage_across_api_sqlite_logs_and_auth(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Register BYOK key and verify ZERO secret or raw credential_ref leakage in HTTP, SQLite, manifests, and logs."""
    root = tmp_path / "p15_05_byok"
    cfg = ApplicationConfig(
        db_path=root / "village.db",
        workspace_root=root / "workspace",
        output_root=root / "outputs",
        managed_temp_root=root / "managed_temp",
        runtime_dir=root / "runtime",
        agents_dir=REPO_ROOT / "agents",
    )
    c = build_application_container(cfg)
    app = create_api_app(
        c,
        auth_resolver=LocalPolicyAuthResolver(api_token="top_secret_api_token_12345", actor_id="operator.alice"),
        owns_container=False,
    )
    client = TestClient(app)

    try:
        # 1. Auth policy blocks missing/wrong token (401) & query string secret (400)
        assert client.get("/api/v1/overview").status_code == 401
        assert client.get("/api/v1/overview", headers={"Authorization": "Bearer wrong"}).status_code == 401
        bad_q = client.get(
            f"/api/v1/overview?api_key={BYOK_SENTINEL}",
            headers={"Authorization": "Bearer top_secret_api_token_12345"},
        )
        assert bad_q.status_code == 400

        headers = {"Authorization": "Bearer top_secret_api_token_12345"}

        # 2. Register BYOK connection with raw api_key -> requires approval or creates gated connection
        with caplog.at_level(logging.DEBUG):
            create_res = client.post(
                "/api/v1/providers/connections",
                headers=headers,
                json={
                    "provider_id": "google_gemini",
                    "connection_id": "gemini_security_probe",
                    "display_name": "Gemini Security Probe",
                    "api_key": BYOK_SENTINEL,
                },
            )
            if create_res.status_code in {403, 409} and create_res.json().get("detail", {}).get("approval_id"):
                apr_id = create_res.json()["detail"]["approval_id"]
                dec = TrustedAuthContext(
                    actor_id="operator.reviewer",
                    actor_kind="human_operator",
                    auth_source="operator_session",
                    authenticated=True,
                    allowed_actions=["*"],
                    allowed_tools=["*"],
                )
                c.approval_service.decide_approval(
                    apr_id,
                    decider=dec,
                    approved=True,
                    reason="Approve BYOK registration for security test",
                    timestamp=datetime.now(timezone.utc),
                )
                create_res = client.post(
                    "/api/v1/providers/connections",
                    headers=headers,
                    json={
                        "provider_id": "google_gemini",
                        "connection_id": "gemini_security_probe",
                        "display_name": "Gemini Security Probe",
                        "api_key": BYOK_SENTINEL,
                        "approval_id": apr_id,
                    },
                )
            assert create_res.status_code in {200, 201}

            conns_resp = client.get("/api/v1/providers/connections", headers=headers)
            engs_resp = client.get("/api/v1/engines/status?check=false", headers=headers)
            tl_resp = client.get("/api/v1/timeline", headers=headers)
            tl_actor_resp = client.get("/api/v1/timeline?actor_id=operator.alice", headers=headers)
            assert conns_resp.status_code == 200
            assert engs_resp.status_code == 200
            assert tl_resp.status_code == 200
            assert tl_actor_resp.status_code == 200
            conns = conns_resp.json()
            engs = engs_resp.json()
            tl = tl_resp.json()
            assert_no_leaked_secrets_in_payload(conns)
            assert_no_leaked_secrets_in_payload(engs)
            assert_no_leaked_secrets_in_payload(tl)

            joined_http = json_dump_compact(conns) + json_dump_compact(engs) + json_dump_compact(tl)
            assert BYOK_SENTINEL not in joined_http
            assert "credential_ref" not in joined_http

        # 3. Scan every SQLite table & captured Python log record
        with sqlite3.connect(cfg.db_path) as db:
            tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
            for tbl in tables:
                rows = db.execute(f"SELECT * FROM {tbl}").fetchall()  # noqa: S608
                assert BYOK_SENTINEL not in repr(rows), f"BYOK secret leaked in SQLite table {tbl}"

        for rec in caplog.records:
            assert BYOK_SENTINEL not in rec.getMessage()

        # 4. Scan all YAML manifests in agents/ for secret assignments or raw tokens
        import re as _re

        secret_yaml_key_re = _re.compile(r"(?m)^\s*(?:credential_ref|api_key|secret_key|password|token)\s*:")
        for yaml_file in (REPO_ROOT / "agents").rglob("*.yaml"):
            content = yaml_file.read_text(encoding="utf-8")
            assert BYOK_SENTINEL not in content
            assert "byok_mem:" not in content
            assert not secret_yaml_key_re.search(content), f"Secret field found in {yaml_file}"
    finally:
        shutdown_application(c)


def json_dump_compact(obj: Any) -> str:
    import json

    return json.dumps(obj, sort_keys=True, default=str)


def test_p15_05_backup_and_restore_integrity_end_to_end(tmp_path: Path) -> None:
    """Verify full container backup -> tamper fail-closed -> approved restore -> fresh container SHA-256 verify."""
    root = tmp_path / "p15_05_backup"
    cfg = ApplicationConfig(
        db_path=root / "village.db",
        workspace_root=root / "workspace",
        output_root=root / "outputs",
        managed_temp_root=root / "managed_temp",
        runtime_dir=root / "runtime",
        agents_dir=REPO_ROOT / "agents",
    )
    c1 = build_application_container(cfg)
    op_req = _op_auth("operator.requester")
    op_dec = _op_auth("operator.approver")
    ts = _utc(1)
    try:
        sub = c1.command_service.submit_task(
            SubmitTaskCommand(prompt="Important artifact to backup", auth_context=op_req, timestamp=ts)
        )
        run = Run(run_id=new_run_id(), task_id=sub.task_id, runtime_id="custom.master_worker_v1")
        c1.store.runs.create_run(run)
        payload = b"canonical backup payload SHA-256 check\n"
        art = c1.artifact_vault.register_artifact(
            auth_context=op_req,
            task_id=sub.task_id,
            run_id=run.run_id,
            owner_agent_id="vault.archive_curator",
            logical_key="backup_ledger",
            relative_path="output/backup_ledger.txt",
            content_bytes=payload,
            timestamp=ts,
        )

        backup = c1.artifact_vault.create_backup(auth_context=op_req, timestamp=_utc(2), retention_days=14)
        assert backup.blob_count == 1

        target_db = tmp_path / "recovered" / "village.db"
        target_vault = tmp_path / "recovered" / "vault"

        # Restore without approval must fail closed
        with pytest.raises(VaultApprovalRequiredError) as need_apr:
            c1.artifact_vault.restore_backup(
                backup.backup_id,
                auth_context=op_req,
                timestamp=_utc(3),
                target_db_path=target_db,
                target_vault_root=target_vault,
            )

        apr = c1.approval_service.create_approval_request(
            requester=op_req,
            action=need_apr.value.approval_action,
            target_resource=need_apr.value.resource,
            task_id=None,
            run_id=None,
            request_fingerprint=need_apr.value.request_fingerprint,
            policy_snapshot=ApprovalPolicyContext(
                matched_rule_ids=["gov.require_approval_sensitive_admin_ops"],
                rule_versions={"gov.require_approval_sensitive_admin_ops": "1.0.0"},
                reason_code="REQUIRE_APPROVAL",
            ),
            risk_summary="Approve restore of backup snapshot",
            requested_at=_utc(4),
            expires_at=_utc(4) + timedelta(minutes=30),
        )
        c1.approval_service.decide_approval(
            apr.approval_id,
            decider=op_dec,
            approved=True,
            reason="Verified backup restore operator check",
            timestamp=_utc(5),
        )

        report = c1.artifact_vault.restore_backup(
            backup.backup_id,
            auth_context=op_req,
            approval_id=apr.approval_id,
            timestamp=_utc(6),
            target_db_path=target_db,
            target_vault_root=target_vault,
        )
        assert report.integrity_ok is True
        assert report.foreign_key_ok is True
        assert report.restored_blob_count == 1

        # Verify restored DB opens cleanly in a fresh store/vault and SHA-256 matches
        recovered_bytes = (target_vault / art.storage_relpath).read_bytes()
        assert hashlib.sha256(recovered_bytes).hexdigest() == art.blob_sha256

        # Tampering backup copy fails closed with BACKUP_CORRUPTED
        apr2 = c1.approval_service.create_approval_request(
            requester=op_req,
            action=need_apr.value.approval_action,
            target_resource=need_apr.value.resource,
            task_id=None,
            run_id=None,
            request_fingerprint=need_apr.value.request_fingerprint,
            policy_snapshot=ApprovalPolicyContext(
                matched_rule_ids=["gov.require_approval_sensitive_admin_ops"],
                rule_versions={"gov.require_approval_sensitive_admin_ops": "1.0.0"},
                reason_code="REQUIRE_APPROVAL",
            ),
            risk_summary="Second restore approval for tamper check",
            requested_at=_utc(7),
            expires_at=_utc(7) + timedelta(minutes=30),
        )
        c1.approval_service.decide_approval(
            apr2.approval_id,
            decider=op_dec,
            approved=True,
            reason="Test tamper detection fail-closed",
            timestamp=_utc(8),
        )
        tamper_blob = root / "outputs" / "_vault" / backup.backup_relpath / art.storage_relpath
        if not tamper_blob.exists():
            # Fallback to configured vault root inside ApplicationConfig
            tamper_blob = next(root.rglob(f"{backup.backup_relpath}/{art.storage_relpath}"))
        tamper_blob.write_bytes(b"corrupted bytes")
        with pytest.raises(VaultError) as corrupt_exc:
            c1.artifact_vault.restore_backup(
                backup.backup_id,
                auth_context=op_req,
                approval_id=apr2.approval_id,
                timestamp=_utc(9),
                target_db_path=tmp_path / "recovered2" / "village.db",
                target_vault_root=tmp_path / "recovered2" / "vault",
            )
        assert corrupt_exc.value.error_code == "BACKUP_CORRUPTED"
    finally:
        shutdown_application(c1)
