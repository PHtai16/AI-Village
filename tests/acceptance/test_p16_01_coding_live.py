"""Phase 16 / P16.01 Live Business Acceptance: Coding (Request -> Live IT Code -> Real Pytest QA -> Master Delivery)."""

from __future__ import annotations

import ast
import hashlib
from pathlib import Path
import subprocess
import sys

import pytest

from api.bootstrap import shutdown_application
from core.contracts import new_evidence_id
from core.runtime import (
    AgentRuntimeRequest,
    ArtifactAcceptanceSpec,
    ExecutionRouting,
    GetArtifactQuery,
    GetQaResultQuery,
    GetTaskQuery,
    UnifiedAgentRuntime,
    WorkspaceScope,
)
from tests.acceptance._live_env import (
    LiveScenarioEnv,
    build_live_container,
    log_live_metric,
    now_utc,
    op_auth,
    qa_auth,
    require_live_mark,
)

pytestmark = require_live_mark


def test_p16_01_live_coding_it_qa_and_master_delivery() -> None:
    """P16.01: Real agy.exe codes invoice_calc.py, independent QA runs real pytest & hashes, Master delivers."""
    env = LiveScenarioEnv("p16_01_coding")
    container = build_live_container(env)
    auth = op_auth()
    verifier = qa_auth()

    try:
        runtime = UnifiedAgentRuntime(coordinator=container.coordinator, auth_context=auth)
        req = AgentRuntimeRequest(
            user_objective=(
                "Reply directly with ONLY valid Python source code (no explanation, no markdown fences, "
                "and if you create a file write it to invoice_calc.py in the current directory). "
                "Implement function `calculate_invoice(items, tax_rate=0.1, discount_rate=0.0)` where "
                "each item dict has numeric keys qty (int >= 0) and unit_price (float >= 0). "
                "Raise ValueError if tax_rate < 0, discount_rate < 0, discount_rate >= 1, or any item "
                "has negative qty/unit_price. Return dict with keys subtotal, discount, taxable_amount, "
                "tax, and total rounded to 2 decimal places."
            ),
            workspace_scope=WorkspaceScope(
                allowed_root_path=str(env.ws_base),
                orchestrator_workspace_path=str(env.ws_base),
                worker_workspace_path=str(env.ws_base),
                permitted_read_paths=["workspace/{task_id}/inputs/*"],
                permitted_write_paths=["workspace/{task_id}/outputs/*"],
            ),
            routing=ExecutionRouting(
                provider_id="antigravity",
                connection_id="default_antigravity",
            ),
            acceptance=ArtifactAcceptanceSpec(
                artifact_relpath="workspace/{task_id}/outputs/invoice_calc.py",
                required_substrings=["def calculate_invoice"],
            ),
            timeout_seconds=120,
        )
        res = runtime.execute(req)
        assert res.status == "DELIVERED"
        assert res.business_verified is True

        tasks = container.store.tasks.list_tasks()
        assert len(tasks) == 1
        task_id = tasks[0].task_id
        detail = container.read_service.get_task(GetTaskQuery(task_id=task_id, auth_context=auth))
        assert detail.status == "COMPLETED"
        assert detail.artifact_ids

        # Read generated source artifact and verify real Python syntax via AST
        src_art = container.read_service.get_artifact(
            GetArtifactQuery(artifact_id=detail.artifact_ids[0], auth_context=auth)
        )
        src_disk_path = (env.ws_base / src_art.relative_path).resolve()
        assert src_disk_path.is_file()
        src_text = src_disk_path.read_text(encoding="utf-8")
        # Strip accidental markdown code fences only if an external agent wrapped code, and compile strictly
        if src_text.lstrip().startswith("```"):
            lines = [ln for ln in src_text.splitlines() if not ln.lstrip().startswith("```")]
            src_text = "\n".join(lines) + "\n"
            src_disk_path.write_text(src_text, encoding="utf-8")
        ast.parse(src_text, filename=str(src_disk_path))

        # Independent QA writes behavioral verification pytest file and executes real subprocess pytest
        qa_test_path = src_disk_path.parent / "test_qa_invoice_calc.py"
        qa_test_path.write_text(
            "import importlib.util\n"
            "import pytest\n\n"
            f"_spec = importlib.util.spec_from_file_location('invoice_calc', r'{src_disk_path}')\n"
            "_mod = importlib.util.module_from_spec(_spec)\n"
            "_spec.loader.exec_module(_mod)\n"
            "calculate_invoice = _mod.calculate_invoice\n\n"
            "def test_invoice_happy_path():\n"
            "    out = calculate_invoice([{'qty': 2, 'unit_price': 50.0}, {'qty': 1, 'unit_price': 100.0}], tax_rate=0.1, discount_rate=0.1)\n"
            "    assert out['subtotal'] == pytest.approx(200.0)\n"
            "    assert out['discount'] == pytest.approx(20.0)\n"
            "    assert out['taxable_amount'] == pytest.approx(180.0)\n"
            "    assert out['tax'] == pytest.approx(18.0)\n"
            "    assert out['total'] == pytest.approx(198.0)\n\n"
            "def test_invoice_rejects_negative_qty():\n"
            "    with pytest.raises(ValueError):\n"
            "        calculate_invoice([{'qty': -1, 'unit_price': 10.0}])\n",
            encoding="utf-8",
        )
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", str(qa_test_path), "-v", "--no-header"],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        qa_log_text = (proc.stdout or "") + "\n" + (proc.stderr or "")
        assert proc.returncode == 0, f"Independent QA pytest failed on live-generated code:\n{qa_log_text}"
        assert "2 passed" in qa_log_text

        qa_log_rel = f"workspace/{task_id}/outputs/qa_pytest.log"
        ev_id = new_evidence_id()
        live_runs = container.store.runs.list_runs(task_id=task_id)
        assert live_runs
        run_id = live_runs[0].run_id
        qa_log_art = container.artifact_vault.register_artifact(
            auth_context=verifier,
            task_id=task_id,
            run_id=run_id,
            owner_agent_id="qa.verification_auditor",
            logical_key="coding_qa_pytest_log",
            relative_path=qa_log_rel,
            content_bytes=qa_log_text.encode("utf-8"),
            content_type="text/plain; charset=utf-8",
            version="1.0.0",
            verification_status="VERIFIED_PASS",
            evidence_reference=ev_id,
            timestamp=now_utc(),
        )
        ev = container.evidence_vault.record_evidence(
            auth_context=verifier,
            evidence_kind="qa_log",
            task_id=task_id,
            run_id=run_id,
            artifact_id=qa_log_art.artifact_id,
            evidence_id=ev_id,
            summary="Independent QA executed pytest on live-generated invoice_calc.py (2 passed, exit=0).",
            payload={"pytest_exit_code": proc.returncode, "source_sha256": hashlib.sha256(src_disk_path.read_bytes()).hexdigest()},
            timestamp=now_utc(),
        )

        # Verify QA + Master Vault readback & byte integrity
        qa = container.read_service.get_qa_result(GetQaResultQuery(task_id=task_id, auth_context=auth))
        assert qa.overall_verdict == "VERIFIED_PASS"
        _, verified_bytes = container.artifact_vault.read_verified_bytes(
            qa_log_art.artifact_id, auth_context=auth, timestamp=now_utc()
        )
        assert b"2 passed" in verified_bytes

        log_live_metric(
            "P16.01",
            {
                "task_id": task_id,
                "run_id": run_id,
                "total_tokens": res.telemetry.total_tokens if res.telemetry else None,
                "telemetry_status": res.telemetry.telemetry_status if res.telemetry else None,
                "source_artifact_id": src_art.artifact_id,
                "source_sha256": src_art.sha256,
                "qa_log_artifact_id": qa_log_art.artifact_id,
                "qa_log_sha256": qa_log_art.blob_sha256,
                "evidence_id": ev.evidence_id,
                "pytest_exit_code": proc.returncode,
            },
        )
    finally:
        shutdown_application(container)
        env.cleanup()
