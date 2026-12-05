"""Tests for binary deliverable rendering, export prompt detection, and HTTP on-demand exports."""

from __future__ import annotations

import csv
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import threading
from typing import Callable

from docx import Document as DocxDocument
from fastapi.testclient import TestClient
import openpyxl
from pptx import Presentation
import pymupdf

from api.app import create_api_app
from api.auth import LocalPolicyAuthResolver
from api.bootstrap import ApplicationOverrides, build_application_container, shutdown_application
from core.governance.models import TrustedAuthContext
from core.orchestration.planning import ensure_requested_outputs_on_final_step, extract_requested_output_paths
from core.orchestration.planning_models import PlanStepSpec
from core.runtime.container_contracts import ApplicationConfig
from core.runtime.pipeline import PipelineExecutionRequest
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
from tools.office.deliverable_renderer import (
    SUPPORTED_EXPORT_FORMATS,
    is_valid_binary_for_extension,
    render_deliverable_bytes,
    safe_export_filename,
)

SAMPLE_VIETNAMESE_MARKDOWN = """# Báo cáo Kiểm định Năng lực AI Village

Đánh giá đầy đủ tiếng Việt có dấu: ă, â, đ, ê, ô, ơ, ư, ệ, ủ, ỹ.

## Tổng quan chỉ số

| Hạng mục | Trạng thái | Mã số | Tỷ lệ |
| --- | --- | --- | --- |
| Độ chính xác | Đạt chuẩn | 0912345678 | 98.5 |
| Khả năng mở rộng | Tốt | 0042 | 95 |

- Hỗ trợ xuất **Word** (`.docx`), *Excel* (`.xlsx`), `PDF`, PowerPoint, CSV và HTML.
- Giữ nguyên cấu trúc bảng và tiêu đề tiếng Việt.
"""


class _DeliverableTestEngineAdapter(EngineAdapter):
    """Fake EngineAdapter emitting rich Vietnamese Markdown without touching live CLI."""

    def __init__(self, response_text: str = SAMPLE_VIETNAMESE_MARKDOWN) -> None:
        self._response_text = response_text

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
        on_event: Callable[[EngineEvent], None] | None = None,
        cancel_event: threading.Event | None = None,
        on_cancel_controller: Any = None,
    ) -> EngineResult:
        now = datetime.now(timezone.utc)
        text = "{}" if request.metadata.get("stage") == "master_planning" else self._response_text
        return EngineResult(
            request_id=request.request_id,
            provider_id="antigravity",
            adapter_id="antigravity_cli",
            connection_id=connection.connection_id if connection else "default_antigravity",
            platform_kind="agent_execution_platform",
            status="SUCCEEDED",
            response_text=text,
            started_at=now,
            finished_at=now,
            duration_ms=5,
            telemetry=EngineTelemetry(
                duration_ms=5,
                telemetry_status="UNAVAILABLE_FROM_PROVIDER",
                telemetry_source="unavailable",
            ),
        )

    def execute(
        self,
        request: EngineRequest,
        *,
        connection: EngineConnectionRef | None = None,
        on_event: Callable[[EngineEvent], None] | None = None,
    ) -> EngineResult:
        return self.execute_cancellable(request, connection=connection, on_event=on_event)


def _op_auth() -> TrustedAuthContext:
    return TrustedAuthContext(
        actor_id="operator.alice",
        actor_kind="human_operator",
        auth_source="operator_session",
        authenticated=True,
        allowed_actions=["*"],
        allowed_tools=["*"],
    )


def _make_cfg(root: Path) -> ApplicationConfig:
    return ApplicationConfig(
        db_path=root / "village.db",
        workspace_root=root / "workspace",
        output_root=root / "outputs",
        managed_temp_root=root / "managed_temp",
        runtime_dir=root / "runtime",
        agents_dir=Path(__file__).resolve().parents[2] / "agents",
    )


def test_render_all_7_formats_and_roundtrip_vietnamese_utf8() -> None:
    """Every supported format renders valid, parseable bytes preserving Vietnamese diacritics."""
    dirty_text = SAMPLE_VIETNAMESE_MARKDOWN + "\x00\x07\x0b"

    # 1. DOCX
    docx_res = render_deliverable_bytes("outputs/report.docx", dirty_text, title="Bao cao")
    assert docx_res.rendered_from_text is True
    assert is_valid_binary_for_extension(".docx", docx_res.content_bytes)
    docx_doc = DocxDocument(io.BytesIO(docx_res.content_bytes))
    docx_full = "\n".join(p.text for p in docx_doc.paragraphs)
    assert "Đánh giá đầy đủ tiếng Việt có dấu" in docx_full
    assert len(docx_doc.tables) == 1
    assert docx_doc.tables[0].cell(1, 0).text == "Độ chính xác"

    # 2. XLSX (preserves leading-zero phone/id string as text)
    xlsx_res = render_deliverable_bytes("outputs/data.xlsx", dirty_text, title="Bang")
    assert is_valid_binary_for_extension(".xlsx", xlsx_res.content_bytes)
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_res.content_bytes))
    ws = wb.active
    assert ws.cell(row=1, column=1).value == "Hạng mục"
    assert ws.cell(row=2, column=1).value == "Độ chính xác"
    assert ws.cell(row=2, column=3).value == "0912345678"
    assert ws.cell(row=2, column=4).value == 98.5

    # 3. PPTX
    pptx_res = render_deliverable_bytes("outputs/deck.pptx", dirty_text, title="Slide Deck")
    assert is_valid_binary_for_extension(".pptx", pptx_res.content_bytes)
    prs = Presentation(io.BytesIO(pptx_res.content_bytes))
    assert len(prs.slides) >= 2

    # 4. PDF
    pdf_res = render_deliverable_bytes("outputs/report.pdf", dirty_text, title="PDF Report")
    assert is_valid_binary_for_extension(".pdf", pdf_res.content_bytes)
    pdf_doc = pymupdf.open(stream=pdf_res.content_bytes, filetype="pdf")
    pdf_txt = "\n".join(page.get_text() for page in pdf_doc).replace("\xa0", " ")
    pdf_doc.close()
    assert "Báo cáo Kiểm định" in pdf_txt
    assert "Độ chính xác" in pdf_txt

    # 5. CSV (UTF-8 BOM)
    csv_res = render_deliverable_bytes("outputs/data.csv", dirty_text)
    assert csv_res.content_bytes.startswith(b"\xef\xbb\xbf")
    rows = list(csv.reader(io.StringIO(csv_res.content_bytes.decode("utf-8-sig"))))
    assert rows[0][0] == "Hạng mục"
    assert rows[1][2] == "0912345678"

    # 6. HTML & JSON
    html_res = render_deliverable_bytes("outputs/page.html", dirty_text, title="Web Report")
    assert b"<html" in html_res.content_bytes.lower()
    assert "Độ chính xác".encode("utf-8") in html_res.content_bytes

    json_res = render_deliverable_bytes("outputs/data.json", dirty_text, title="JSON Report")
    parsed_json = json.loads(json_res.content_bytes.decode("utf-8"))
    assert parsed_json["title"] == "JSON Report"

    # Corrupt plain text masquerading as .docx gets repaired automatically
    repaired = render_deliverable_bytes(
        "outputs/broken.docx",
        "fallback",
        title="Repaired",
        existing_bytes=b"# Raw text accidentally saved to docx",
    )
    assert repaired.rendered_from_text is True
    assert is_valid_binary_for_extension(".docx", repaired.content_bytes)

    # Valid binary passes through untouched
    passthrough = render_deliverable_bytes(
        "outputs/ready.docx",
        "ignored",
        existing_bytes=docx_res.content_bytes,
    )
    assert passthrough.rendered_from_text is False
    assert passthrough.content_bytes == docx_res.content_bytes

    assert safe_export_filename("Báo cáo Đối thủ AI?", "task_123", "docx") == "Bao_cao_Doi_thu_AI.docx"


def test_extract_requested_output_paths_and_final_step_injection() -> None:
    """Capability questions return [], while explicit export directives map cleanly to outputs/."""
    assert (
        extract_requested_output_paths(
            "ủa village của t có thể xuất file docx các thứ được mà phải không nhỉ?",
            "task_q1",
        )
        == []
    )
    assert extract_requested_output_paths("Hỏi: hệ thống có hỗ trợ pdf không?", "task_q2") == []

    detected = extract_requested_output_paths(
        "Lập báo cáo thị trường AI, tạo bang_gia.xlsx rồi xuất ra file docx, pdf và slide powerpoint",
        "task_x1",
    )
    assert detected == [
        "workspace/task_x1/outputs/bang_gia.xlsx",
        "workspace/task_x1/outputs/report.docx",
        "workspace/task_x1/outputs/slides.pptx",
        "workspace/task_x1/outputs/report.pdf",
    ]

    steps = [
        PlanStepSpec(
            step_id="step_01_main",
            order=0,
            title="Research & draft",
            description="Write report",
            required_capabilities=["workspace_artifact_authoring"],
            expected_outputs=["workspace/task_x1/outputs/result.md"],
            allowed_write_paths=["workspace/task_x1/outputs/result.md"],
            acceptance_criteria=["Done"],
        )
    ]
    merged = ensure_requested_outputs_on_final_step(steps, detected)
    assert len(merged) == 1
    assert "workspace/task_x1/outputs/report.docx" in merged[0].expected_outputs
    assert "workspace/task_x1/outputs/bang_gia.xlsx" in merged[0].allowed_write_paths


def test_e2e_pipeline_exports_office_pdf_and_on_demand_export_endpoint(tmp_path: Path) -> None:
    """Running an export prompt archives valid Office/PDF bytes and supports /tasks/{id}/export."""
    reg = EngineRegistry()
    reg.register_adapter(_DeliverableTestEngineAdapter(), set_default_for_provider=True)
    container = build_application_container(
        _make_cfg(tmp_path),
        overrides=ApplicationOverrides(engine_registry=reg),
        now=datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc),
    )
    app = create_api_app(
        container,
        auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.alice"),
        owns_container=False,
    )
    client = TestClient(app)
    try:
        # 1. Pipeline task explicitly requesting docx, xlsx, pdf, pptx
        res = container.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt="Lập báo cáo kiểm định thị trường AI và xuất ra file docx, xlsx, pdf, pptx",
                title="Bao cao Thi truong AI",
                auto_plan=True,
                auto_meeting=False,
                auth_context=_op_auth(),
                timestamp=datetime(2026, 12, 5, 10, 1, tzinfo=timezone.utc),
            )
        )
        assert res.task_status == "COMPLETED", f"{res.error_code}: {res.error_message}"

        bundle = client.get(f"/api/v1/tasks/{res.task_id}/deliverables").json()
        by_ext = {Path(a["relative_path"]).suffix.lower(): a for a in bundle["artifacts"]}
        for ext in (".md", ".docx", ".xlsx", ".pdf", ".pptx"):
            assert ext in by_ext, f"Missing {ext} in {list(by_ext)}"

        # Download Vault artifacts and confirm binary validity + MIME headers
        dl_docx = client.get(by_ext[".docx"]["download_url"])
        assert dl_docx.status_code == 200
        assert is_valid_binary_for_extension(".docx", dl_docx.content)
        assert "wordprocessingml" in dl_docx.headers["content-type"]

        dl_pdf = client.get(by_ext[".pdf"]["download_url"])
        assert dl_pdf.status_code == 200
        assert is_valid_binary_for_extension(".pdf", dl_pdf.content)
        assert dl_pdf.headers["content-type"].startswith("application/pdf")

        # 2. Markdown-only task still converts cleanly on demand via GET /tasks/{id}/export
        md_only = container.coordinator.execute_pipeline(
            PipelineExecutionRequest(
                prompt="Tổng hợp nhanh kết quả nghiên cứu thị trường AI",
                title="Tong hop Markdown",
                auto_plan=False,
                auto_meeting=False,
                auth_context=_op_auth(),
                timestamp=datetime(2026, 12, 5, 10, 5, tzinfo=timezone.utc),
            )
        )
        assert md_only.task_status == "COMPLETED"
        for fmt in SUPPORTED_EXPORT_FORMATS:
            exp = client.get(f"/api/v1/tasks/{md_only.task_id}/export?fmt={fmt}")
            assert exp.status_code == 200, f"Export failed for {fmt}: {exp.text}"
            assert is_valid_binary_for_extension(f".{fmt}", exp.content)

        bad_fmt = client.get(f"/api/v1/tasks/{md_only.task_id}/export?fmt=exe")
        assert bad_fmt.status_code == 422
        missing_task = client.get("/api/v1/tasks/task_missing_999/export?fmt=docx")
        assert missing_task.status_code == 404
    finally:
        shutdown_application(container)
