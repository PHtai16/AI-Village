"""Tests for /skill slash picker catalog, live skill projection, and direct image/file uploads."""

from __future__ import annotations

from datetime import datetime, timezone
import io
from pathlib import Path
import threading
from typing import Any, Callable

from fastapi.testclient import TestClient
from PIL import Image

from api.app import create_api_app
from api.auth import LocalPolicyAuthResolver
from api.bootstrap import ApplicationOverrides, build_application_container, shutdown_application
from core.governance.models import TrustedAuthContext
from core.runtime.container_contracts import ApplicationConfig
from engines.antigravity.skill_bridge import (
    SENSITIVE_MCP_DENY_RULES,
    AntigravitySkillBridge,
    extract_slash_skill_names,
)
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
from tools.office.deliverable_renderer import render_docx_bytes


class _CaptureChatEngineAdapter(EngineAdapter):
    """Fake EngineAdapter recording received prompts to verify staged attachments & /skills."""

    def __init__(self) -> None:
        self.prompts_seen: list[str] = []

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
        self.prompts_seen.append(request.prompt)
        now = datetime.now(timezone.utc)
        text = "{}" if request.metadata.get("stage") == "master_planning" else "Đã phân tích ảnh và áp dụng skill."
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


def _make_cfg(root: Path) -> ApplicationConfig:
    return ApplicationConfig(
        db_path=root / "village.db",
        workspace_root=root / "workspace",
        output_root=root / "outputs",
        managed_temp_root=root / "managed_temp",
        runtime_dir=root / "runtime",
        agents_dir=Path(__file__).resolve().parents[2] / "agents",
    )


def _make_png_bytes(width: int = 24, height: int = 16) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (width, height), color=(37, 99, 235))
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_skill_bridge_catalog_slash_extraction_and_extra_skills(tmp_path: Path) -> None:
    """SkillBridge discovers YAML summaries, extracts safe /skills, and projects extra skills securely."""
    roots_dir = tmp_path / "host_skills"
    sk_a = roots_dir / "custom-research"
    sk_a.mkdir(parents=True)
    (sk_a / "SKILL.md").write_text(
        "---\nname: Custom Research\ndescription: \"Deep research & comparison\"\n---\n# Body\n",
        encoding="utf-8",
    )
    sk_b = roots_dir / "docx"
    sk_b.mkdir(parents=True)
    (sk_b / "SKILL.md").write_text("# Docx Builder\nCreates structured Word deliverables.\n", encoding="utf-8")

    bridge = AntigravitySkillBridge(
        host_skill_roots=[roots_dir],
        profiles={"departments": {"it": {"safe_skills": []}}, "sensitive_mcp_servers": ["kling-ai_kling-ai"]},
    )
    all_items = bridge.list_available_skills()
    assert [it["id"] for it in all_items] == ["custom-research", "docx"]
    assert all_items[0]["description"] == "Deep research & comparison"
    filtered = bridge.list_available_skills("comparison")
    assert [it["id"] for it in filtered] == ["custom-research"]

    extracted = extract_slash_skill_names(
        "Dùng /custom-research xem https://example.com/a/b/c và workspace/foo/bar rồi xuất /docx nhé."
    )
    assert extracted == ["custom-research", "docx"]

    slot_dir = tmp_path / "slot"
    prep = bridge.prepare_slot_workspace(
        slot_dir,
        agent_id="it.artifact_worker",
        department="it",
        extra_skills=["custom-research", "../evil-traversal", "docx"],
    )
    assert "custom-research" in prep.projected_skills
    assert "docx" in prep.projected_skills
    assert "../evil-traversal" not in prep.projected_skills
    assert (slot_dir / ".agents" / "skills" / "custom-research" / "SKILL.md").is_file()
    assert (slot_dir / ".agents" / "skills" / "docx" / "SKILL.md").is_file()
    assert len(SENSITIVE_MCP_DENY_RULES) >= 8


def test_uploads_validation_catalog_and_staged_task_execution(tmp_path: Path) -> None:
    """Multipart uploads validate raster images, reject spoofed/forbidden files, and stage into inputs/."""
    adapter = _CaptureChatEngineAdapter()
    reg = EngineRegistry()
    reg.register_adapter(adapter, set_default_for_provider=True)
    container = build_application_container(
        _make_cfg(tmp_path),
        overrides=ApplicationOverrides(engine_registry=reg),
        now=datetime(2026, 12, 5, 11, 0, tzinfo=timezone.utc),
    )
    app = create_api_app(
        container,
        auth_resolver=LocalPolicyAuthResolver(api_token=None, actor_id="operator.alice"),
        owns_container=False,
    )
    client = TestClient(app)
    try:
        # 1. Valid raster PNG upload + inline preview
        png_data = _make_png_bytes(32, 20)
        up_img = client.post(
            "/api/v1/uploads",
            files={"file": ("Ảnh màn hình Lỗi.png", png_data, "image/png")},
        )
        assert up_img.status_code == 201, up_img.text
        img_meta = up_img.json()
        assert img_meta["is_image"] is True
        assert img_meta["width"] == 32 and img_meta["height"] == 20
        assert img_meta["relative_path"].startswith("workspace/uploads/upl_")

        prev_resp = client.get(img_meta["preview_url"])
        assert prev_resp.status_code == 200
        assert prev_resp.content == png_data
        assert prev_resp.headers["x-content-type-options"] == "nosniff"
        assert prev_resp.headers["content-disposition"].startswith("inline;")

        # 2. Valid .docx upload & safe .svg attachment header (no inline XSS)
        docx_bytes = render_docx_bytes("# Tai lieu dinh kem\nNoi dung test")
        up_doc = client.post(
            "/api/v1/uploads",
            files={"file": ("tailieu.docx", docx_bytes, "application/octet-stream")},
        )
        assert up_doc.status_code == 201
        assert up_doc.json()["is_image"] is False

        up_svg = client.post(
            "/api/v1/uploads",
            files={"file": ("icon.svg", b"<svg></svg>", "image/svg+xml")},
        )
        assert up_svg.status_code == 201
        assert up_svg.json()["is_image"] is False
        svg_get = client.get(up_svg.json()["preview_url"])
        assert svg_get.status_code == 200
        assert svg_get.headers["content-disposition"].startswith("attachment;")

        # 3. Spoofed image, forbidden filename, disallowed extension, traversal upload_id
        assert (
            client.post("/api/v1/uploads", files={"file": ("fake.png", b"not-a-png", "image/png")}).status_code
            == 422
        )
        assert (
            client.post("/api/v1/uploads", files={"file": (".env", b"SECRET=1", "text/plain")}).status_code
            == 422
        )
        assert (
            client.post("/api/v1/uploads", files={"file": ("run.exe", b"MZ", "application/octet-stream")}).status_code
            == 422
        )
        assert client.get("/api/v1/uploads/upl_notvalid_..").status_code in (404, 422)

        # 4. Merged skill catalog + preserved /skills endpoint
        assert client.get("/api/v1/skills").status_code == 200
        cat_resp = client.get("/api/v1/skills/catalog")
        assert cat_resp.status_code == 200
        assert isinstance(cat_resp.json(), list)

        # 5. End-to-end fast & normal submit staging uploaded files into workspace/{task_id}/inputs/
        for mode in ("fast", "auto"):
            sub = client.post(
                "/api/v1/tasks",
                json={
                    "prompt": f"Kiểm tra ảnh và tài liệu gửi kèm ({mode})",
                    "execute_mode": "sync",
                    "orchestration_mode": mode,
                    "skills": ["deep-research"],
                    "input_references": [img_meta["relative_path"], up_doc.json()["relative_path"]],
                },
            )
            assert sub.status_code == 201, sub.text
            payload = sub.json()
            assert payload["status"] == "COMPLETED"
            tid = payload["task_id"]
            inputs_dir = tmp_path / "workspace" / "workspace" / tid / "inputs"
            assert inputs_dir.is_dir()
            staged_files = {p.name for p in inputs_dir.iterdir()}
            assert "Anh_man_hinh_Loi.png" in staged_files
            assert "tailieu.docx" in staged_files
            assert any("/deep-research" in pr and "Anh_man_hinh_Loi.png" in pr for pr in adapter.prompts_seen)
    finally:
        shutdown_application(container)
