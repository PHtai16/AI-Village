"""Phase 16 / P16.02 Live Business Acceptance: Large Excel -> Code Compute -> Excel/Word -> Independent QA Verification."""

from __future__ import annotations

import json
from pathlib import Path

import openpyxl
import pytest

from api.bootstrap import shutdown_application
from core.contracts import new_evidence_id
from core.tools.models import ToolInvocationRequest
from core.runtime import (
    GetArtifactQuery,
    GetQaResultQuery,
    GetTaskQuery,
    PipelineExecutionRequest,
    SubmitTaskCommand,
)
from tests.acceptance._live_env import (
    LiveScenarioEnv,
    build_live_container,
    log_live_metric,
    now_utc,
    op_auth,
    qa_auth,
    register_ephemeral_worker_with_tools,
    require_live_mark,
    worker_auth,
)

pytestmark = require_live_mark


def test_p16_02_live_office_large_excel_compute_word_excel_and_qa_audit() -> None:
    """P16.02: Generate 300-row XLSX, compute totals via code tools, summarize via agy.exe, export XLSX+DOCX, verify independently."""
    env = LiveScenarioEnv("p16_02_office")
    container = build_live_container(env)
    auth = op_auth()
    verifier = qa_auth()

    office_tools = [
        "tools.office.read_excel",
        "tools.office.compute_table",
        "tools.office.write_excel",
        "tools.office.write_docx",
        "tools.office.read_docx",
    ]
    register_ephemeral_worker_with_tools(
        container,
        agent_id="service.office_analyst",
        department="service",
        tool_ids=office_tools,
        skills=["office_reporting"],
    )

    register_ephemeral_worker_with_tools(
        container,
        agent_id="qa.office_verifier",
        department="qa",
        tool_ids=["tools.office.read_excel", "tools.office.read_docx"],
        skills=["independent_qa_verification"],
    )

    try:
        submitted = container.command_service.submit_task(
            SubmitTaskCommand(
                prompt="Analyze 300 sales transactions by region via code tools, export summary XLSX and DOCX, and verify totals independently.",
                title="P16.02 Office Regional Ledger Report",
                auth_context=auth,
                timestamp=now_utc(),
            )
        )
        task_id = submitted.task_id
        w_auth = worker_auth(
            "service.office_analyst",
            allowed_tools=office_tools,
            assigned_task_ids=[task_id],
        )

        # 1. Create deterministic 300-row Excel input inside workspace
        input_rel = f"workspace/{task_id}/inputs/sales_300_rows.xlsx"
        input_abs = env.ws_base / input_rel
        input_abs.parent.mkdir(parents=True, exist_ok=True)
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Transactions"
        ws.append(["row_id", "region", "category", "units", "unit_price", "revenue", "tax_amount"])
        regions = ["North", "South", "Central", "Highlands"]
        categories = ["SaaS", "Hardware", "Training", "Support"]
        for i in range(1, 301):
            reg = regions[i % 4]
            cat = categories[(i // 4) % 4]
            units = (i % 9) + 1
            price = float(100 + (i % 7) * 25)
            rev = round(units * price, 2)
            tax = round(rev * 0.1, 2)
            ws.append([i, reg, cat, units, price, rev, tax])
        wb.save(str(input_abs))
        wb.close()

        # 2. Worker reads XLSX via real ToolRuntime tools.office.read_excel
        read_res = container.tool_runtime.invoke(
            ToolInvocationRequest(
                tool_id="tools.office.read_excel",
                parameters={"path": input_rel, "sheet_name": "Transactions", "max_rows": 400},
                auth_context=w_auth,
                task_id=task_id,
                workspace_root=str(env.ws_base),
                target_path=input_rel,
                timestamp=now_utc(),
            )
        )
        assert read_res.status == "SUCCESS"
        sheet_rows = read_res.data["sheets"]["Transactions"]
        assert len(sheet_rows) == 301  # header + 300 rows

        headers = [str(col) for col in sheet_rows[0]]
        row_dicts = [dict(zip(headers, r, strict=True)) for r in sheet_rows[1:]]

        # 3. Code computes regional sums deterministically via tools.office.compute_table
        calc_res = container.tool_runtime.invoke(
            ToolInvocationRequest(
                tool_id="tools.office.compute_table",
                parameters={
                    "rows": row_dicts,
                    "group_by": "region",
                    "metrics": [
                        {"column": "units", "op": "sum", "alias": "total_units"},
                        {"column": "revenue", "op": "sum", "alias": "total_revenue"},
                        {"column": "tax_amount", "op": "sum", "alias": "total_tax"},
                        {"column": "category", "op": "count", "alias": "tx_count"},
                    ],
                },
                auth_context=w_auth,
                task_id=task_id,
                workspace_root=str(env.ws_base),
                timestamp=now_utc(),
            )
        )
        assert calc_res.status == "SUCCESS"
        aggregates: dict[str, dict[str, float]] = calc_res.data["aggregates"]
        assert len(aggregates) == 4

        # 4. Run real live agy.exe step via ApplicationCoordinator to author narrative analysis grounded on code stats
        narrative_rel = f"workspace/{task_id}/outputs/office_narrative.md"
        pipe_res = container.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                task_id=task_id,
                prompt=(
                    "Reply directly with a concise Vietnamese executive summary (mentioning North, South, Central, "
                    "and Highlands) strictly based on these code-computed regional aggregates without changing any numbers: "
                    f"{json.dumps(aggregates)}"
                ),
                required_outputs=[narrative_rel],
                acceptance_criteria=["Commentary mentions North and South based on code aggregates"],
                auth_context=auth,
                timestamp=now_utc(),
                timeout_seconds=120,
            )
        )
        assert pipe_res.task_status == "COMPLETED"
        narrative_text = (env.ws_base / narrative_rel).read_text(encoding="utf-8")

        # 5. Export real XLSX and DOCX deliverables through ToolRuntime
        grand_units = sum(int(v["total_units"]) for v in aggregates.values())
        grand_rev = round(sum(float(v["total_revenue"]) for v in aggregates.values()), 2)
        grand_tax = round(sum(float(v["total_tax"]) for v in aggregates.values()), 2)

        table_rows: list[list[object]] = [["Region", "Transactions", "Total Units", "Total Revenue", "Total Tax"]]
        for reg_name in sorted(aggregates.keys()):
            row_stats = aggregates[reg_name]
            table_rows.append(
                [
                    reg_name,
                    int(row_stats["tx_count"]),
                    int(row_stats["total_units"]),
                    round(float(row_stats["total_revenue"]), 2),
                    round(float(row_stats["total_tax"]), 2),
                ]
            )
        table_rows.append(["GRAND_TOTAL", 300, grand_units, grand_rev, grand_tax])

        out_xlsx_rel = f"workspace/{task_id}/outputs/summary_report.xlsx"
        out_docx_rel = f"workspace/{task_id}/outputs/summary_report.docx"

        w_xlsx = container.tool_runtime.invoke(
            ToolInvocationRequest(
                tool_id="tools.office.write_excel",
                parameters={"path": out_xlsx_rel, "sheets": {"RegionalSummary": table_rows}, "overwrite": True},
                auth_context=w_auth,
                task_id=task_id,
                workspace_root=str(env.ws_base),
                target_path=out_xlsx_rel,
                timestamp=now_utc(),
            )
        )
        assert w_xlsx.status == "SUCCESS"

        w_docx = container.tool_runtime.invoke(
            ToolInvocationRequest(
                tool_id="tools.office.write_docx",
                parameters={
                    "path": out_docx_rel,
                    "title": "Báo cáo Tổng hợp Doanh số 300 Giao dịch",
                    "paragraphs": [narrative_text[:1500]],
                    "tables": [table_rows],
                    "overwrite": True,
                },
                auth_context=w_auth,
                task_id=task_id,
                workspace_root=str(env.ws_base),
                target_path=out_docx_rel,
                timestamp=now_utc(),
            )
        )
        assert w_docx.status == "SUCCESS"

        # Register XLSX & DOCX deliverables into ArtifactVault & verify previews
        run_id = pipe_res.run_id
        assert run_id is not None
        ev_id = new_evidence_id()
        xlsx_art = container.artifact_vault.register_artifact(
            auth_context=verifier,
            task_id=task_id,
            run_id=run_id,
            owner_agent_id="service.office_analyst",
            logical_key="office_summary_xlsx",
            relative_path=out_xlsx_rel,
            content_bytes=(env.ws_base / out_xlsx_rel).read_bytes(),
            version="1.0.0",
            verification_status="VERIFIED_PASS",
            evidence_reference=ev_id,
            timestamp=now_utc(),
        )
        docx_art = container.artifact_vault.register_artifact(
            auth_context=verifier,
            task_id=task_id,
            run_id=run_id,
            owner_agent_id="service.office_analyst",
            logical_key="office_summary_docx",
            relative_path=out_docx_rel,
            content_bytes=(env.ws_base / out_docx_rel).read_bytes(),
            version="1.0.0",
            verification_status="VERIFIED_PASS",
            evidence_reference=ev_id,
            timestamp=now_utc(),
        )
        assert container.artifact_vault.preview_artifact(xlsx_art.artifact_id, auth_context=auth, timestamp=now_utc()).preview_kind == "XLSX"
        assert container.artifact_vault.preview_artifact(docx_art.artifact_id, auth_context=auth, timestamp=now_utc()).preview_kind == "DOCX"

        # 6. Independent QA recomputes directly from source sales_300_rows.xlsx and cross-checks exported XLSX & DOCX
        qa_wb = openpyxl.load_workbook(str(input_abs), data_only=True)
        qa_ws = qa_wb["Transactions"]
        expected_by_region: dict[str, list[float]] = {r: [0.0, 0.0, 0.0, 0.0] for r in regions}
        for row in qa_ws.iter_rows(min_row=2, values_only=True):
            _, r_name, _, u, _, rev, tax = row
            expected_by_region[str(r_name)][0] += 1
            expected_by_region[str(r_name)][1] += float(u)
            expected_by_region[str(r_name)][2] += float(rev)
            expected_by_region[str(r_name)][3] += float(tax)
        qa_wb.close()

        qa_worker = worker_auth(
            "qa.office_verifier",
            allowed_tools=["tools.office.read_excel", "tools.office.read_docx"],
            assigned_task_ids=[task_id],
        )
        qa_read_xlsx = container.tool_runtime.invoke(
            ToolInvocationRequest(
                tool_id="tools.office.read_excel",
                parameters={"path": out_xlsx_rel, "sheet_name": "RegionalSummary"},
                auth_context=qa_worker,
                task_id=task_id,
                workspace_root=str(env.ws_base),
                target_path=out_xlsx_rel,
                timestamp=now_utc(),
            )
        )
        qa_read_docx = container.tool_runtime.invoke(
            ToolInvocationRequest(
                tool_id="tools.office.read_docx",
                parameters={"path": out_docx_rel},
                auth_context=qa_worker,
                task_id=task_id,
                workspace_root=str(env.ws_base),
                target_path=out_docx_rel,
                timestamp=now_utc(),
            )
        )
        assert qa_read_xlsx.status == "SUCCESS"
        assert qa_read_docx.status == "SUCCESS"

        xlsx_out_rows = {str(r[0]): r for r in qa_read_xlsx.data["sheets"]["RegionalSummary"][1:]}
        docx_out_rows = {str(r[0]): r for r in qa_read_docx.data["tables"][0][1:]}
        for reg_name, (cnt, u_sum, rev_sum, tax_sum) in expected_by_region.items():
            assert int(xlsx_out_rows[reg_name][1]) == int(cnt)
            assert abs(float(xlsx_out_rows[reg_name][3]) - round(rev_sum, 2)) < 1e-6
            assert abs(float(xlsx_out_rows[reg_name][4]) - round(tax_sum, 2)) < 1e-6
            assert int(docx_out_rows[reg_name][1]) == int(cnt)
            assert abs(float(docx_out_rows[reg_name][2]) - u_sum) < 1e-6
            assert abs(float(docx_out_rows[reg_name][3]) - round(rev_sum, 2)) < 1e-6

        assert abs(float(xlsx_out_rows["GRAND_TOTAL"][3]) - grand_rev) < 1e-6
        assert abs(float(docx_out_rows["GRAND_TOTAL"][3]) - grand_rev) < 1e-6

        ev = container.evidence_vault.record_evidence(
            auth_context=verifier,
            evidence_kind="qa_log",
            task_id=task_id,
            run_id=run_id,
            artifact_id=xlsx_art.artifact_id,
            evidence_id=ev_id,
            summary="Independent QA verified all 300 source rows against RegionalSummary XLSX and DOCX tables (exact match).",
            payload={"grand_revenue": grand_rev, "grand_units": grand_units, "docx_sha256": docx_art.blob_sha256},
            timestamp=now_utc(),
        )
        qa_bundle = container.read_service.get_qa_result(GetQaResultQuery(task_id=task_id, auth_context=auth))
        assert qa_bundle.overall_verdict == "VERIFIED_PASS"
        detail = container.read_service.get_task(GetTaskQuery(task_id=task_id, auth_context=auth))
        assert len(detail.artifact_ids) >= 2

        log_live_metric(
            "P16.02",
            {
                "task_id": task_id,
                "run_id": run_id,
                "source_rows": 300,
                "grand_revenue": grand_rev,
                "xlsx_sha256": xlsx_art.blob_sha256,
                "docx_sha256": docx_art.blob_sha256,
                "evidence_id": ev.evidence_id,
            },
        )
    finally:
        shutdown_application(container)
        env.cleanup()
