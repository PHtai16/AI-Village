"""Binary and structured deliverable renderers with Vietnamese UTF-8 support."""

from __future__ import annotations

import csv
import html
import io
import json
import logging
from pathlib import Path
import re
from typing import Any
import unicodedata
import zipfile

from docx import Document as DocxDocument
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Pt, RGBColor
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from pptx import Presentation
from pptx.util import Inches, Pt as PptxPt
from pydantic import BaseModel, ConfigDict
import pymupdf

logger = logging.getLogger(__name__)

SUPPORTED_EXPORT_FORMATS: tuple[str, ...] = ("docx", "xlsx", "pptx", "pdf", "csv", "html", "json")

CONTENT_TYPES_BY_EXT: dict[str, str] = {
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".pdf": "application/pdf",
    ".csv": "text/csv; charset=utf-8",
    ".html": "text/html; charset=utf-8",
    ".htm": "text/html; charset=utf-8",
    ".json": "application/json",
    ".md": "text/markdown; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
    ".yaml": "application/x-yaml",
    ".yml": "application/x-yaml",
}

_XML_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_INLINE_TOKEN_RE = re.compile(r"(\*\*[^*\n]+\*\*|`[^`\n]+`|\*[^*\n]+\*)")
_HEADING_RE = re.compile(r"^(#{1,4})\s+(.+?)\s*$")
_ORDERED_RE = re.compile(r"^\s*\d+[.)]\s+(.+?)\s*$")
_BULLET_RE = re.compile(r"^\s*[-*•]\s+(.+?)\s*$")
_HR_RE = re.compile(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$")
_SHEET_INVALID_RE = re.compile(r"[\[\]:*?/\\]")
_NUMBER_RE = re.compile(r"^-?\d+(?:\.\d+)?$")


class RenderedDeliverable(BaseModel):
    """Rendered output payload paired with MIME content type and repair metadata."""

    model_config = ConfigDict(extra="forbid")

    content_bytes: bytes
    content_type: str
    rendered_from_text: bool
    format_ext: str


def _xml_safe(text: str) -> str:
    """Strip illegal XML 1.0 control bytes while preserving whitespace."""
    return _XML_CONTROL_RE.sub("", text or "")


def _split_inline_runs(text: str) -> list[tuple[str, bool, bool, bool]]:
    """Parse ``**bold**``, ``*italic*``, and `` `code` `` inline spans."""
    cleaned = _xml_safe(text)
    runs: list[tuple[str, bool, bool, bool]] = []
    pos = 0
    for match in _INLINE_TOKEN_RE.finditer(cleaned):
        if match.start() > pos:
            runs.append((cleaned[pos : match.start()], False, False, False))
        token = match.group(0)
        if token.startswith("**") and token.endswith("**"):
            runs.append((token[2:-2], True, False, False))
        elif token.startswith("`") and token.endswith("`"):
            runs.append((token[1:-1], False, False, True))
        elif token.startswith("*") and token.endswith("*"):
            runs.append((token[1:-1], False, True, False))
        pos = match.end()
    if pos < len(cleaned):
        runs.append((cleaned[pos:], False, False, False))
    return runs or [("", False, False, False)]


def _parse_pipe_row(line: str) -> list[str]:
    """Split a Markdown pipe-table row into trimmed cells."""
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [_xml_safe(cell.strip()) for cell in stripped.split("|")]


def _is_separator_row(line: str) -> bool:
    """Return True when a line is a Markdown table separator row like ``|---|---|``."""
    cells = _parse_pipe_row(line)
    if not cells:
        return False
    return all(bool(re.fullmatch(r":?-{2,}:?", c.replace(" ", ""))) for c in cells if c or len(cells) == 1)


def _parse_markdown_blocks(text_content: str) -> list[dict[str, Any]]:
    """Parse lightweight Markdown into structured blocks without extra dependencies."""
    lines = _xml_safe(text_content).replace("\r\n", "\n").replace("\r", "\n").split("\n")
    blocks: list[dict[str, Any]] = []
    i = 0
    total = len(lines)

    while i < total:
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            i += 1
            continue

        if stripped.startswith("```"):
            lang = stripped[3:].strip()
            code_lines: list[str] = []
            i += 1
            while i < total and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            if i < total:
                i += 1
            blocks.append({"type": "code", "lang": lang, "text": "\n".join(code_lines)})
            continue

        heading_match = _HEADING_RE.match(stripped)
        if heading_match:
            blocks.append(
                {
                    "type": "heading",
                    "level": len(heading_match.group(1)),
                    "text": heading_match.group(2).strip(),
                }
            )
            i += 1
            continue

        if _HR_RE.match(stripped):
            blocks.append({"type": "hr"})
            i += 1
            continue

        if "|" in stripped and i + 1 < total and _is_separator_row(lines[i + 1]):
            headers = _parse_pipe_row(stripped)
            col_count = len(headers)
            rows: list[list[str]] = [headers]
            i += 2
            while i < total:
                row_line = lines[i].strip()
                if not row_line or "|" not in row_line:
                    break
                cells = _parse_pipe_row(row_line)
                if len(cells) < col_count:
                    cells.extend([""] * (col_count - len(cells)))
                rows.append(cells[:col_count])
                i += 1
            blocks.append({"type": "table", "rows": rows})
            continue

        bullet_match = _BULLET_RE.match(line)
        if bullet_match:
            items: list[str] = []
            while i < total:
                bm = _BULLET_RE.match(lines[i])
                if not bm:
                    break
                items.append(bm.group(1).strip())
                i += 1
            blocks.append({"type": "list", "ordered": False, "items": items})
            continue

        ordered_match = _ORDERED_RE.match(line)
        if ordered_match:
            items = []
            while i < total:
                om = _ORDERED_RE.match(lines[i])
                if not om:
                    break
                items.append(om.group(1).strip())
                i += 1
            blocks.append({"type": "list", "ordered": True, "items": items})
            continue

        para_lines: list[str] = [stripped]
        i += 1
        while i < total:
            nxt = lines[i].strip()
            if (
                not nxt
                or nxt.startswith("```")
                or _HEADING_RE.match(nxt)
                or _HR_RE.match(nxt)
                or _BULLET_RE.match(lines[i])
                or _ORDERED_RE.match(lines[i])
                or ("|" in nxt and i + 1 < total and _is_separator_row(lines[i + 1]))
            ):
                break
            para_lines.append(nxt)
            i += 1
        blocks.append({"type": "paragraph", "text": " ".join(para_lines)})

    return blocks


def is_valid_binary_for_extension(ext: str, data: bytes) -> bool:
    """Validate real container headers so raw text saved under binary filenames gets repaired."""
    norm = (ext or "").strip().lower()
    if not data:
        return False
    if norm in {".docx", ".xlsx", ".pptx"}:
        required_member = {
            ".docx": "word/document.xml",
            ".xlsx": "xl/workbook.xml",
            ".pptx": "ppt/presentation.xml",
        }[norm]
        try:
            with zipfile.ZipFile(io.BytesIO(data), "r") as zf:
                return required_member in zf.namelist()
        except (zipfile.BadZipFile, OSError):
            return False
    if norm == ".pdf":
        return len(data) >= 100 and data.lstrip()[:5] == b"%PDF-"
    return True


def _add_formatted_runs(paragraph: Any, text: str, *, base_font: str = "Arial") -> None:
    """Append styled runs with bold/italic/code formatting to a python-docx paragraph."""
    for chunk, bold, italic, is_code in _split_inline_runs(text):
        run = paragraph.add_run(chunk)
        run.bold = bold
        run.italic = italic
        run.font.name = "Consolas" if is_code else base_font
        if is_code:
            run.font.color.rgb = RGBColor(0x1E, 0x29, 0x3B)


def _shade_docx_cell(cell: Any, fill_hex: str = "E2E8F0") -> None:
    """Apply clean XML shading background to a Word table cell."""
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def render_docx_bytes(text_content: str, *, title: str = "") -> bytes:
    """Render Markdown or structured text into valid Word ``.docx`` bytes."""
    doc = DocxDocument()
    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Arial"
    normal_style.font.size = Pt(11)

    blocks = _parse_markdown_blocks(text_content)
    has_top_h1 = any(b["type"] == "heading" and b["level"] == 1 for b in blocks[:2])
    clean_title = _xml_safe(title).strip()
    if clean_title and not has_top_h1:
        heading = doc.add_heading(clean_title, level=1)
        for run in heading.runs:
            run.font.name = "Arial"

    for blk in blocks:
        btype = blk["type"]
        if btype == "heading":
            lvl = min(4, max(1, int(blk["level"])))
            h = doc.add_heading(blk["text"], level=lvl)
            for run in h.runs:
                run.font.name = "Arial"
        elif btype == "paragraph":
            p = doc.add_paragraph()
            _add_formatted_runs(p, blk["text"])
        elif btype == "list":
            style_name = "List Number" if blk["ordered"] else "List Bullet"
            for item in blk["items"]:
                p = doc.add_paragraph(style=style_name)
                _add_formatted_runs(p, item)
        elif btype == "code":
            p = doc.add_paragraph()
            run = p.add_run(blk["text"])
            run.font.name = "Consolas"
            run.font.size = Pt(9.5)
        elif btype == "table":
            rows = blk["rows"]
            if not rows or not rows[0]:
                continue
            table = doc.add_table(rows=len(rows), cols=len(rows[0]))
            table.style = "Table Grid"
            for r_idx, row_vals in enumerate(rows):
                for c_idx, cell_val in enumerate(row_vals):
                    cell = table.cell(r_idx, c_idx)
                    cell.text = ""
                    p = cell.paragraphs[0]
                    _add_formatted_runs(p, cell_val)
                    if r_idx == 0:
                        _shade_docx_cell(cell, "E2E8F0")
                        for r in p.runs:
                            r.bold = True
        elif btype == "hr":
            doc.add_paragraph("_" * 40)

    if not doc.paragraphs and not doc.tables:
        doc.add_paragraph(_xml_safe(text_content) or clean_title or "Empty document")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _coerce_excel_cell(raw: str) -> Any:
    """Coerce plain numeric strings while keeping leading-zero codes as text."""
    text = _xml_safe(raw).strip()
    if not text:
        return ""
    if len(text) > 1 and text[0] == "0" and text[1].isdigit():
        return text
    if text.startswith("-0") and len(text) > 2 and text[2].isdigit():
        return text
    if _NUMBER_RE.fullmatch(text):
        try:
            return float(text) if "." in text else int(text)
        except ValueError:
            return text
    return text


def _safe_sheet_name(candidate: str, used: set[str], fallback_idx: int) -> str:
    """Sanitize Excel sheet names to <=31 chars without invalid characters."""
    cleaned = _SHEET_INVALID_RE.sub("_", _xml_safe(candidate)).strip()[:31] or f"Sheet_{fallback_idx}"
    base = cleaned
    suffix = 2
    while cleaned.lower() in used:
        tag = f"_{suffix}"
        cleaned = f"{base[: 31 - len(tag)]}{tag}"
        suffix += 1
    used.add(cleaned.lower())
    return cleaned


def _extract_tables_from_text(text_content: str, title: str = "") -> list[tuple[str, list[list[str]]]]:
    """Extract tabular datasets from Markdown tables or JSON arrays, or synthesize summary rows."""
    tables: list[tuple[str, list[list[str]]]] = []
    stripped = (text_content or "").strip()
    if stripped.startswith(("[", "{")):
        try:
            parsed = json.loads(stripped)
            if isinstance(parsed, dict) and isinstance(parsed.get("rows"), list):
                parsed = parsed["rows"]
            if isinstance(parsed, list) and parsed and all(isinstance(r, dict) for r in parsed):
                headers: list[str] = []
                for row_dict in parsed:
                    for k in row_dict.keys():
                        ks = _xml_safe(str(k))
                        if ks not in headers:
                            headers.append(ks)
                rows_out: list[list[str]] = [headers]
                for row_dict in parsed:
                    rows_out.append([_xml_safe(str(row_dict.get(h, ""))) for h in headers])
                tables.append((title or "Du_lieu", rows_out))
                return tables
        except (ValueError, TypeError):
            pass

    blocks = _parse_markdown_blocks(text_content)
    last_heading = title or "Bang"
    for blk in blocks:
        if blk["type"] == "heading":
            last_heading = blk["text"]
        elif blk["type"] == "table" and blk["rows"]:
            tables.append((last_heading, blk["rows"]))

    if not tables:
        summary_rows: list[list[str]] = [["Mục", "Nội dung"]]
        cur_section = title or "Nội dung"
        for blk in blocks:
            btype = blk["type"]
            if btype == "heading":
                cur_section = blk["text"]
            elif btype == "paragraph":
                summary_rows.append([cur_section, blk["text"]])
            elif btype == "list":
                for item in blk["items"]:
                    summary_rows.append([cur_section, item])
            elif btype == "code":
                summary_rows.append([cur_section, blk["text"]])
        if len(summary_rows) == 1:
            summary_rows.append([cur_section, _xml_safe(text_content).strip() or "Trống"])
        tables.append(("Tong_hop", summary_rows))

    return tables


def render_xlsx_bytes(text_content: str, *, title: str = "") -> bytes:
    """Render Markdown tables, JSON records, or sections into styled ``.xlsx`` bytes."""
    wb = openpyxl.Workbook()
    default_ws = wb.active
    datasets = _extract_tables_from_text(text_content, title=title)
    used_names: set[str] = set()
    header_fill = PatternFill(start_color="E2E8F0", end_color="E2E8F0", fill_type="solid")
    header_font = Font(name="Arial", size=11, bold=True)
    body_font = Font(name="Arial", size=10)

    for idx, (sheet_label, rows) in enumerate(datasets, start=1):
        name = _safe_sheet_name(sheet_label, used_names, idx)
        ws = default_ws if idx == 1 else wb.create_sheet(title=name)
        ws.title = name
        max_cols = max((len(r) for r in rows), default=1)
        col_widths = [12] * max_cols
        for r_idx, row_vals in enumerate(rows, start=1):
            for c_idx in range(max_cols):
                raw_val = row_vals[c_idx] if c_idx < len(row_vals) else ""
                val = _xml_safe(str(raw_val)) if r_idx == 1 else _coerce_excel_cell(str(raw_val))
                cell = ws.cell(row=r_idx, column=c_idx + 1, value=val)
                cell.font = header_font if r_idx == 1 else body_font
                cell.alignment = Alignment(vertical="top", wrap_text=True)
                if r_idx == 1:
                    cell.fill = header_fill
                col_widths[c_idx] = max(col_widths[c_idx], min(52, len(str(val)) + 4))
        for c_idx, width in enumerate(col_widths, start=1):
            ws.column_dimensions[get_column_letter(c_idx)].width = width
        ws.freeze_panes = "A2"

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def render_pptx_bytes(text_content: str, *, title: str = "") -> bytes:
    """Render Markdown headings, bullets, and tables into 16:9 PowerPoint ``.pptx`` bytes."""
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    blocks = _parse_markdown_blocks(text_content)
    clean_title = _xml_safe(title).strip() or "AI-Village Presentation"

    # Slide 1: Cover
    cover = prs.slides.add_slide(prs.slide_layouts[0])
    if cover.shapes.title:
        cover.shapes.title.text = clean_title
        for p in cover.shapes.title.text_frame.paragraphs:
            for r in p.runs:
                r.font.name = "Arial"
    if len(cover.placeholders) > 1:
        sub_shape = cover.placeholders[1]
        first_para = next((b["text"] for b in blocks if b["type"] in {"paragraph", "heading"}), "")
        sub_shape.text = first_para[:180]
        for p in sub_shape.text_frame.paragraphs:
            for r in p.runs:
                r.font.name = "Arial"

    sections: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None
    for blk in blocks:
        if blk["type"] == "heading" and blk["level"] <= 2:
            cur = {"title": blk["text"], "bullets": [], "tables": []}
            sections.append(cur)
        elif blk["type"] == "hr":
            cur = None
        else:
            if cur is None:
                cur = {"title": clean_title, "bullets": [], "tables": []}
                sections.append(cur)
            if blk["type"] == "list":
                cur["bullets"].extend(blk["items"])
            elif blk["type"] == "paragraph":
                cur["bullets"].append(blk["text"])
            elif blk["type"] == "code":
                cur["bullets"].append(blk["text"][:300])
            elif blk["type"] == "table":
                cur["tables"].append(blk["rows"])

    for sec in sections:
        bullets: list[str] = sec["bullets"]
        chunks = [bullets[k : k + 7] for k in range(0, len(bullets), 7)] if bullets else [[]]
        for ch_idx, chunk in enumerate(chunks):
            slide = prs.slides.add_slide(prs.slide_layouts[1])
            heading_text = sec["title"] if ch_idx == 0 else f"{sec['title']} (tiếp)"
            if slide.shapes.title:
                slide.shapes.title.text = heading_text
                for p in slide.shapes.title.text_frame.paragraphs:
                    for r in p.runs:
                        r.font.name = "Arial"
            if chunk and len(slide.placeholders) > 1:
                tf = slide.placeholders[1].text_frame
                tf.clear()
                for b_idx, line in enumerate(chunk):
                    p = tf.paragraphs[0] if b_idx == 0 else tf.add_paragraph()
                    p.text = line[:260]
                    p.level = 0
                    for r in p.runs:
                        r.font.name = "Arial"
                        r.font.size = PptxPt(16)
        for tbl_rows in sec["tables"]:
            if not tbl_rows or not tbl_rows[0]:
                continue
            slide = prs.slides.add_slide(prs.slide_layouts[5])
            if slide.shapes.title:
                slide.shapes.title.text = sec["title"]
            r_count = min(12, len(tbl_rows))
            c_count = min(8, len(tbl_rows[0]))
            tbl_shape = slide.shapes.add_table(
                r_count,
                c_count,
                Inches(0.6),
                Inches(1.5),
                Inches(12.1),
                Inches(5.2),
            )
            for r_i in range(r_count):
                for c_i in range(c_count):
                    cell = tbl_shape.table.cell(r_i, c_i)
                    cell.text = tbl_rows[r_i][c_i][:120]
                    for p in cell.text_frame.paragraphs:
                        for r in p.runs:
                            r.font.name = "Arial"
                            r.font.size = PptxPt(12)
                            r.bold = r_i == 0

    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def _inline_to_html(text: str) -> str:
    """Convert inline Markdown spans into HTML-escaped fragments."""
    parts: list[str] = []
    for chunk, bold, italic, is_code in _split_inline_runs(text):
        escaped = html.escape(chunk)
        if is_code:
            parts.append(f"<code>{escaped}</code>")
        elif bold:
            parts.append(f"<strong>{escaped}</strong>")
        elif italic:
            parts.append(f"<em>{escaped}</em>")
        else:
            parts.append(escaped)
    return "".join(parts)


def _markdown_to_html_fragment(text_content: str, *, title: str = "") -> str:
    """Render parsed Markdown blocks into safe semantic HTML fragment."""
    blocks = _parse_markdown_blocks(text_content)
    parts: list[str] = []
    clean_title = html.escape(_xml_safe(title).strip())
    has_h1 = any(b["type"] == "heading" and b["level"] == 1 for b in blocks[:2])
    if clean_title and not has_h1:
        parts.append(f"<h1>{clean_title}</h1>")

    for blk in blocks:
        btype = blk["type"]
        if btype == "heading":
            lvl = min(4, max(1, int(blk["level"])))
            parts.append(f"<h{lvl}>{_inline_to_html(blk['text'])}</h{lvl}>")
        elif btype == "paragraph":
            parts.append(f"<p>{_inline_to_html(blk['text'])}</p>")
        elif btype == "list":
            tag = "ol" if blk["ordered"] else "ul"
            lis = "".join(f"<li>{_inline_to_html(it)}</li>" for it in blk["items"])
            parts.append(f"<{tag}>{lis}</{tag}>")
        elif btype == "code":
            parts.append(f"<pre><code>{html.escape(blk['text'])}</code></pre>")
        elif btype == "table":
            rows = blk["rows"]
            if not rows:
                continue
            head_cells = "".join(f"<th>{_inline_to_html(c)}</th>" for c in rows[0])
            body_rows = "".join(
                "<tr>" + "".join(f"<td>{_inline_to_html(c)}</td>" for c in r) + "</tr>"
                for r in rows[1:]
            )
            parts.append(f"<table><thead><tr>{head_cells}</tr></thead><tbody>{body_rows}</tbody></table>")
        elif btype == "hr":
            parts.append("<hr />")

    if not parts:
        parts.append(f"<p>{html.escape(_xml_safe(text_content))}</p>")
    return "\n".join(parts)


def _resolve_unicode_pdf_font() -> tuple[str | None, str | None]:
    """Locate an installed Unicode font directory and filename for Vietnamese PDF output."""
    candidates = [
        (r"C:\Windows\Fonts", "arial.ttf"),
        (r"C:\Windows\Fonts", "segoeui.ttf"),
        ("/usr/share/fonts/truetype/dejavu", "DejaVuSans.ttf"),
        ("/usr/share/fonts/truetype/liberation", "LiberationSans-Regular.ttf"),
    ]
    for folder, fname in candidates:
        full = Path(folder) / fname
        if full.is_file():
            return folder, fname
    return None, None


def render_pdf_bytes(text_content: str, *, title: str = "") -> bytes:
    """Render Markdown or structured text into multi-page UTF-8 ``.pdf`` bytes via PyMuPDF."""
    body_html = _markdown_to_html_fragment(text_content, title=title)
    font_dir, font_file = _resolve_unicode_pdf_font()
    font_rule = (
        f"@font-face {{ font-family: 'AIVUnicode'; src: url('{font_file}'); }}\n"
        if font_dir and font_file
        else ""
    )
    user_css = (
        f"{font_rule}"
        "body { font-family: 'AIVUnicode', sans-serif; font-size: 10.5pt; line-height: 1.5; color: #1e293b; }\n"
        "h1 { font-size: 17pt; color: #0f172a; margin-bottom: 10pt; }\n"
        "h2 { font-size: 13.5pt; color: #1e293b; margin-top: 12pt; margin-bottom: 6pt; }\n"
        "h3, h4 { font-size: 11.5pt; color: #334155; margin-top: 8pt; margin-bottom: 4pt; }\n"
        "table { border-collapse: collapse; width: 100%; margin: 8pt 0; font-size: 9.5pt; }\n"
        "th, td { border: 0.6pt solid #cbd5e1; padding: 5pt 6pt; text-align: left; }\n"
        "th { background-color: #e2e8f0; font-weight: bold; }\n"
        "pre, code { background-color: #f1f5f9; font-size: 9pt; padding: 2pt 4pt; }\n"
        "pre { padding: 6pt; white-space: pre-wrap; }\n"
    )

    archive = pymupdf.Archive(font_dir) if font_dir else None
    story = pymupdf.Story(html=f"<html><body>{body_html}</body></html>", user_css=user_css, archive=archive)
    writer_buf = io.BytesIO()
    writer = pymupdf.DocumentWriter(writer_buf)
    mediabox = pymupdf.paper_rect("a4")
    content_rect = mediabox + (48, 48, -48, -48)

    more = 1
    pages = 0
    max_pages = 100
    while more and pages < max_pages:
        dev = writer.begin_page(mediabox)
        more, _ = story.place(content_rect)
        story.draw(dev, pymupdf.Identity)
        writer.end_page()
        pages += 1
    writer.close()

    raw_pdf = writer_buf.getvalue()
    doc = pymupdf.open(stream=raw_pdf, filetype="pdf")
    try:
        try:
            doc.subset_fonts()
        except Exception as exc:
            logger.debug("PDF font subsetting skipped: %s", exc)
        return doc.tobytes(deflate=True, garbage=3)
    finally:
        doc.close()


def render_csv_bytes(text_content: str, *, title: str = "") -> bytes:
    """Render first Markdown table or JSON array as UTF-8-BOM CSV bytes."""
    datasets = _extract_tables_from_text(text_content, title=title)
    _, rows = datasets[0]
    buf = io.StringIO(newline="")
    writer = csv.writer(buf)
    for row in rows:
        writer.writerow([_xml_safe(str(c)) for c in row])
    return buf.getvalue().encode("utf-8-sig")


def render_html_bytes(text_content: str, *, title: str = "") -> bytes:
    """Render Markdown into responsive standalone UTF-8 HTML5 bytes."""
    stripped = (text_content or "").lstrip().lower()
    if stripped.startswith(("<!doctype html", "<html")):
        return text_content.encode("utf-8")
    body_html = _markdown_to_html_fragment(text_content, title=title)
    page_title = html.escape(_xml_safe(title).strip() or "AI-Village Deliverable")
    full_html = (
        "<!DOCTYPE html>\n"
        '<html lang="vi"><head><meta charset="utf-8" />'
        f"<title>{page_title}</title>"
        "<style>"
        "body{font-family:system-ui,-apple-system,Segoe UI,Arial,sans-serif;max-width:900px;margin:2rem auto;padding:0 1.2rem;line-height:1.6;color:#1e293b;}"
        "table{border-collapse:collapse;width:100%;margin:1rem 0;}"
        "th,td{border:1px solid #cbd5e1;padding:0.5rem 0.7rem;text-align:left;}"
        "th{background:#f1f5f9;}pre{background:#f8fafc;padding:0.8rem;border-radius:6px;overflow-x:auto;}"
        "</style></head><body>\n"
        f"{body_html}\n</body></html>\n"
    )
    return full_html.encode("utf-8")


def render_json_bytes(text_content: str, *, title: str = "") -> bytes:
    """Extract JSON block if present or wrap content safely as formatted UTF-8 JSON."""
    raw = (text_content or "").strip()
    fenced = re.search(r"```json\s*\n(.*?)```", raw, flags=re.DOTALL | re.IGNORECASE)
    candidate = fenced.group(1).strip() if fenced else raw
    try:
        parsed = json.loads(candidate)
        return json.dumps(parsed, ensure_ascii=False, indent=2).encode("utf-8")
    except (ValueError, TypeError):
        return json.dumps({"title": title, "content": text_content}, ensure_ascii=False, indent=2).encode("utf-8")


def render_deliverable_bytes(
    relative_path: str,
    text_content: str,
    *,
    title: str = "",
    existing_bytes: bytes | None = None,
) -> RenderedDeliverable:
    """Validate or render real deliverable bytes matching the target file extension."""
    ext = Path(relative_path).suffix.lower() or ".md"
    content_type = CONTENT_TYPES_BY_EXT.get(ext, "application/octet-stream")

    if existing_bytes is not None and len(existing_bytes) > 0:
        if is_valid_binary_for_extension(ext, existing_bytes):
            return RenderedDeliverable(
                content_bytes=existing_bytes,
                content_type=content_type,
                rendered_from_text=False,
                format_ext=ext.lstrip("."),
            )
        source_text = existing_bytes.decode("utf-8", errors="replace").strip() or text_content
    else:
        source_text = text_content

    if ext == ".docx":
        payload = render_docx_bytes(source_text, title=title)
    elif ext == ".xlsx":
        payload = render_xlsx_bytes(source_text, title=title)
    elif ext == ".pptx":
        payload = render_pptx_bytes(source_text, title=title)
    elif ext == ".pdf":
        payload = render_pdf_bytes(source_text, title=title)
    elif ext == ".csv":
        payload = render_csv_bytes(source_text, title=title)
    elif ext in {".html", ".htm"}:
        payload = render_html_bytes(source_text, title=title)
    elif ext == ".json":
        payload = render_json_bytes(source_text, title=title)
    else:
        payload = source_text.encode("utf-8")

    return RenderedDeliverable(
        content_bytes=payload,
        content_type=content_type,
        rendered_from_text=True,
        format_ext=ext.lstrip("."),
    )


def safe_export_filename(title: str, task_id: str, fmt: str) -> str:
    """Generate an ASCII-safe HTTP Content-Disposition filename from Vietnamese title."""
    norm = unicodedata.normalize("NFD", (title or "").replace("đ", "d").replace("Đ", "D"))
    ascii_only = "".join(ch for ch in norm if unicodedata.category(ch) != "Mn")
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", ascii_only).strip("_")[:48]
    if not slug:
        slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", task_id).strip("_") or "deliverable"
    clean_fmt = fmt.strip().lower().lstrip(".") or "bin"
    return f"{slug}.{clean_fmt}"


__all__ = [
    "CONTENT_TYPES_BY_EXT",
    "RenderedDeliverable",
    "SUPPORTED_EXPORT_FORMATS",
    "is_valid_binary_for_extension",
    "render_csv_bytes",
    "render_deliverable_bytes",
    "render_docx_bytes",
    "render_html_bytes",
    "render_json_bytes",
    "render_pdf_bytes",
    "render_pptx_bytes",
    "render_xlsx_bytes",
    "safe_export_filename",
]
