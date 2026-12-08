"""Templated Word (.docx) report assembly with pre-filled figures and styled summary tables."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from stplot.config import Config, ensure_config, resolve_palette


def _import_docx() -> tuple[Any, Any, Any, Any]:
    try:
        from docx import Document
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        from docx.shared import Mm, RGBColor
    except ImportError as exc:
        raise ImportError(
            "Word report assembly requires python-docx and docxtpl. "
            'Install with: pip install "stplot[report]"'
        ) from exc
    return Document, (OxmlElement, qn), Mm, RGBColor


def _import_docxtpl() -> tuple[Any, Any]:
    try:
        from docxtpl import DocxTemplate, InlineImage
    except ImportError as exc:
        raise ImportError(
            "Templated Word (.docx) rendering requires docxtpl. "
            'Install with: pip install "stplot[report]"'
        ) from exc
    return DocxTemplate, InlineImage


def _contrast_rgb(hex_color: str) -> tuple[int, int, int]:
    from stplot.theme.colors import contrast_text_color

    text = contrast_text_color(hex_color, fallback="#222222")
    return tuple(int(text[i : i + 2], 16) for i in (1, 3, 5))  # type: ignore[return-value]


def _set_cell_shading(cell: Any, hex_color: str, xml_helpers: tuple[Any, Any]) -> None:
    oxml_element, qn = xml_helpers
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = oxml_element("w:shd")
    shd.set(qn("w:fill"), hex_color.lstrip("#").upper())
    tc_pr.append(shd)


def add_styled_table(
    doc: Any,
    table: pd.DataFrame,
    *,
    palette_key: str = "state_bands",
    palette: dict[str, str] | None = None,
    index_name: str | None = None,
    caption: str | None = None,
    config: str | Path | Config | None = None,
) -> Any:
    """Append a color-coded summary table (e.g., FMU vs Whole Region) to a Word document.

    Args:
        doc: An open ``python-docx`` ``Document`` instance.
        table: Summary DataFrame whose columns correspond to semantic palette keys
            (such as ``A``–``E`` or ``Improving`` / ``Indeterminate`` / ``Degrading``).
        palette_key: Key in ``config.palettes`` (default ``"state_bands"``).
        palette: Optional explicit category-to-hex color mapping override.
        index_name: Top-left corner header label (defaults to ``table.index.name`` or ``""``).
        caption: Optional paragraph heading/caption inserted above the table.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Created ``python-docx`` ``Table`` object.
    """
    _, xml_helpers, _, rgb_color = _import_docx()
    cfg = ensure_config(config)
    resolved_palette = resolve_palette(palette, cfg, palette_key)

    if caption:
        p = doc.add_paragraph()
        run = p.add_run(caption)
        run.bold = True

    n_rows = len(table) + 1
    n_cols = len(table.columns) + 1
    word_table = doc.add_table(rows=n_rows, cols=n_cols)

    # Header row
    corner_label = index_name if index_name is not None else (str(table.index.name or ""))
    hdr_cells = word_table.rows[0].cells
    hdr_cells[0].text = corner_label
    _set_cell_shading(hdr_cells[0], "#f3f5f7", xml_helpers)
    for run in hdr_cells[0].paragraphs[0].runs:
        run.bold = True

    for col_idx, col_name in enumerate(table.columns, start=1):
        cell = hdr_cells[col_idx]
        cell.text = str(col_name)
        bg = resolved_palette.get(str(col_name), "#f3f5f7")
        _set_cell_shading(cell, bg, xml_helpers)
        r, g, b = _contrast_rgb(bg)
        for run in cell.paragraphs[0].runs:
            run.bold = True
            run.font.color.rgb = rgb_color(r, g, b)

    # Data rows
    for row_idx, (idx_label, row) in enumerate(table.iterrows(), start=1):
        row_cells = word_table.rows[row_idx].cells
        row_cells[0].text = str(idx_label)
        _set_cell_shading(row_cells[0], "#f7f7f7", xml_helpers)
        for col_idx, col_name in enumerate(table.columns, start=1):
            cell = row_cells[col_idx]
            cell.text = str(row[col_name])
            bg = resolved_palette.get(str(col_name), "#ffffff")
            _set_cell_shading(cell, bg, xml_helpers)
            r, g, b = _contrast_rgb(bg)
            for run in cell.paragraphs[0].runs:
                run.font.color.rgb = rgb_color(r, g, b)

    return word_table


def add_report_table(
    doc: Any,
    table: pd.DataFrame,
    *,
    caption: str | None = None,
    header_hex: str = "#1b365d",
    font_size: float = 8.5,
    index: bool = False,
) -> Any:
    """Append a plain report table (shaded header row, small text) to a Word document.

    Lighter than :func:`add_styled_table` (no per-cell colours), so long appendix tables
    stay quick to write.

    Args:
        doc: ``python-docx`` Document to add to.
        table: Rows to write; missing values are left blank, floats get up to 3 decimals.
        caption: Optional bold caption paragraph above the table.
        header_hex: Header row fill colour.
        font_size: Body text size in points.
        index: Also write the DataFrame index as the first column.

    Returns:
        The created ``python-docx`` ``Table``.
    """
    import contextlib

    _, xml_helpers, _, rgb_color = _import_docx()
    from docx.shared import Pt

    data = table.reset_index() if index else table
    if caption:
        run = doc.add_paragraph().add_run(caption)
        run.bold = True
        run.font.size = Pt(9.5)

    def _txt(v: Any) -> str:
        if v is None or (not isinstance(v, str) and pd.isna(v)):
            return ""
        if isinstance(v, float):
            return f"{v:,.3f}".rstrip("0").rstrip(".") if abs(v) < 1e6 else f"{v:,.0f}"
        return str(v)

    word_table = doc.add_table(rows=1, cols=len(data.columns))
    with contextlib.suppress(Exception):  # style missing from a custom template
        word_table.style = "Table Grid"
    r, g, b = _contrast_rgb(header_hex)
    for cell, name in zip(word_table.rows[0].cells, data.columns, strict=True):
        cell.text = str(name)
        _set_cell_shading(cell, header_hex, xml_helpers)
        for run in cell.paragraphs[0].runs:
            run.bold = True
            run.font.size = Pt(font_size)
            run.font.color.rgb = rgb_color(r, g, b)
    for values in data.itertuples(index=False, name=None):
        cells = word_table.add_row().cells
        for cell, v in zip(cells, values, strict=True):
            cell.text = _txt(v)
            for run in cell.paragraphs[0].runs:
                run.font.size = Pt(font_size)
    return word_table


def _place_tables(document_cls: Any, path: Path, pending: dict[str, dict[str, Any]]) -> None:
    """Swap each table marker paragraph in the saved report for its table."""
    doc = document_cls(str(path))
    for para in list(doc.paragraphs):
        spec = pending.get(para.text.strip())
        if spec is None:
            continue
        table = add_report_table(doc, spec["df"], index=spec.get("index", False))
        para._p.addnext(table._tbl)
        if spec.get("caption"):
            cap = doc.add_paragraph()
            run = cap.add_run(str(spec["caption"]))
            run.bold = True
            para._p.addnext(cap._p)
        para._p.getparent().remove(para._p)
    doc.save(str(path))


def render_docx_report(
    template_path: str | Path,
    output_path: str | Path,
    *,
    context: dict[str, Any] | None = None,
    figures: dict[str, str | Path] | None = None,
    figure_widths_mm: dict[str, float] | None = None,
    default_figure_width_mm: float = 155.0,
    tables: list[dict[str, Any]] | None = None,
    config: str | Path | Config | None = None,
) -> Path:
    """Populate a Word (``.docx``) report template with text, pre-generated figures, and tables.

    Uses ``docxtpl`` Jinja2 placeholders inside ``template_path`` (e.g., ``{{ report_title }}``
    for text and ``{{ state_bar_fig }}`` for inline images from ``figures``). Optional
    styled summary tables (e.g., from :func:`stplot.transform.build_fmu_vs_region_table`)
    can also be appended cleanly with semantic cell shading.

    Args:
        template_path: Path to the input ``.docx`` template file.
        output_path: Destination path for the rendered ``.docx`` report.
        context: Dictionary of template variables (strings, numbers, lists, etc.). A
            ``pandas.DataFrame`` (or ``{"df": ..., "caption": ...}``) under a key ending
            in ``_table`` is written as a table where the template has ``{{ key }}`` alone
            in a paragraph (see :func:`add_report_table`).
        figures: Mapping of ``{placeholder_name: image_file_path}`` inserted as inline images.
        figure_widths_mm: Optional per-figure width overrides in millimetres.
        default_figure_width_mm: Default inline image width in millimetres (default ``155.0``).
        tables: Optional list of table specification dicts passed to :func:`add_styled_table`
            (each dict must include ``"df"`` and may include ``"caption"``, ``"palette_key"``,
            ``"index_name"``, and ``"palette"``).
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Resolved :class:`pathlib.Path` to the generated ``.docx`` file.
    """
    Document, _, Mm, _ = _import_docx()
    DocxTemplate, InlineImage = _import_docxtpl()

    tpl_path = Path(template_path)
    if not tpl_path.exists():
        raise FileNotFoundError(f"Word report template not found: {tpl_path}")

    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    tpl = DocxTemplate(str(tpl_path))
    widths = figure_widths_mm or {}

    def _resolve_inline_images(obj: Any, key_hint: str = "") -> Any:
        if isinstance(obj, Path):
            if not obj.exists():
                raise FileNotFoundError(f"Figure image for '{key_hint}' not found: {obj}")
            w_mm = float(widths.get(key_hint, default_figure_width_mm))
            return InlineImage(tpl, str(obj), width=Mm(w_mm))
        if isinstance(obj, dict):
            resolved: dict[str, Any] = {}
            for k, v in obj.items():
                if isinstance(v, (str, Path)) and str(k).endswith("_fig") and str(v).strip():
                    img_p = Path(v)
                    if not img_p.exists():
                        raise FileNotFoundError(
                            f"Figure image for placeholder '{k}' not found: {img_p}"
                        )
                    w_mm = float(widths.get(k, default_figure_width_mm))
                    resolved[k] = InlineImage(tpl, str(img_p), width=Mm(w_mm))
                else:
                    resolved[k] = _resolve_inline_images(v, key_hint=str(k))
            return resolved
        if isinstance(obj, list):
            return [_resolve_inline_images(item, key_hint=key_hint) for item in obj]
        return obj

    render_ctx: dict[str, Any] = _resolve_inline_images(dict(context or {}))

    # Tables placed inside the template: a DataFrame (or {"df": ..., "caption": ...})
    # under a key ending in "_table", used as {{ key }} alone in a paragraph. The
    # paragraph renders as a marker that is swapped for the table after rendering.
    pending: dict[str, dict[str, Any]] = {}
    for key, val in list(render_ctx.items()):
        if not str(key).endswith("_table"):
            continue
        spec = val if isinstance(val, dict) else {"df": val}
        if not isinstance(spec.get("df"), pd.DataFrame):
            continue
        marker = f"[[stplot-table:{key}]]"
        pending[marker] = spec
        render_ctx[key] = marker

    for key, img_path in (figures or {}).items():
        img_file = Path(img_path)
        if not img_file.exists():
            raise FileNotFoundError(f"Figure image for placeholder '{key}' not found: {img_file}")
        width_mm = float(widths.get(key, default_figure_width_mm))
        render_ctx[key] = InlineImage(tpl, str(img_file), width=Mm(width_mm))

    tpl.render(render_ctx, autoescape=True)
    tpl.save(str(out_path))
    if pending:
        _place_tables(Document, out_path, pending)

    if tables:
        cfg = ensure_config(config)
        doc = Document(str(out_path))
        for spec in tables:
            add_styled_table(
                doc,
                spec["df"],
                palette_key=spec.get("palette_key", "state_bands"),
                palette=spec.get("palette"),
                index_name=spec.get("index_name"),
                caption=spec.get("caption"),
                config=cfg,
            )
        doc.save(str(out_path))

    return out_path


def create_starter_docx_template(
    output_path: str | Path,
    *,
    config: str | Path | Config | None = None,
) -> Path:
    """Generate a clean, ready-to-customize A4 Word (``.docx``) report template.

    The created template contains Jinja2 placeholders compatible with
    :func:`render_docx_report`:

    - **Cover / Header**: ``{{ report_title }}``, ``{{ subtitle }}``,
      ``{{ reporting_period }}``, ``{{ author }}``
    - **Executive Summary**: ``{{ executive_summary }}``
    - **Spatial Overview**: ``{{ fmu_map_fig }}``, ``{{ fmu_map_caption }}``
    - **State Results**: ``{{ state_bar_fig }}``, ``{{ state_bar_caption }}``,
      ``{{ state_commentary }}``
    - **Trend Evaluation**: ``{{ trend_bar_fig }}``, ``{{ trend_bar_caption }}``,
      ``{{ trend_commentary }}``
    - **One Plan Compliance**: ``{{ one_plan_fig }}``, ``{{ one_plan_caption }}``

    Open the generated ``.docx`` in Microsoft Word to apply your council's logo, fonts,
    and brand styles while keeping the ``{{ ... }}`` placeholders intact.

    Args:
        output_path: Destination path for the starter ``.docx`` template.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Resolved :class:`pathlib.Path` to the written template file.
    """
    Document, _, Mm, rgb_color = _import_docx()
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt

    cfg = ensure_config(config)
    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    doc = Document()

    # Configure A4 page with clean 22 mm margins
    for section in doc.sections:
        section.page_width = Mm(210)
        section.page_height = Mm(297)
        section.top_margin = Mm(22)
        section.bottom_margin = Mm(22)
        section.left_margin = Mm(22)
        section.right_margin = Mm(22)

        header_p = section.header.paragraphs[0]
        header_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        h_run = header_p.add_run("{{ report_title }} | {{ reporting_period }}")
        h_run.font.size = Pt(8.5)
        h_run.font.color.rgb = rgb_color(100, 110, 120)

        footer_p = section.footer.paragraphs[0]
        footer_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        f_run = footer_p.add_run("Generated with stplot — {{ author }}")
        f_run.font.size = Pt(8.5)
        f_run.font.color.rgb = rgb_color(120, 130, 140)

    # Parse accent & text colors from active preset theme
    accent_hex = cfg.theme.accent_color.lstrip("#")
    accent_rgb = rgb_color(
        int(accent_hex[0:2], 16),
        int(accent_hex[2:4], 16),
        int(accent_hex[4:6], 16),
    )
    text_hex = cfg.theme.text_color.lstrip("#")
    text_rgb = rgb_color(
        int(text_hex[0:2], 16),
        int(text_hex[2:4], 16),
        int(text_hex[4:6], 16),
    )

    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Calibri"
    normal_style.font.size = Pt(10.5)
    normal_style.font.color.rgb = text_rgb

    def _add_section_heading(text: str) -> None:
        h = doc.add_heading(text, level=1)
        for run in h.runs:
            run.font.color.rgb = accent_rgb

    def _add_figure_block(fig_placeholder: str, caption_placeholder: str) -> None:
        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.add_run(fig_placeholder)
        p_cap = doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap_run = p_cap.add_run(caption_placeholder)
        cap_run.italic = True
        cap_run.font.size = Pt(9.5)
        cap_run.font.color.rgb = rgb_color(90, 100, 110)

    # Title block
    title_p = doc.add_paragraph()
    t_run = title_p.add_run("{{ report_title }}")
    t_run.bold = True
    t_run.font.size = Pt(22)
    t_run.font.color.rgb = accent_rgb

    sub_p = doc.add_paragraph()
    s_run = sub_p.add_run("{{ subtitle }}")
    s_run.font.size = Pt(13)
    s_run.font.color.rgb = text_rgb

    meta_p = doc.add_paragraph()
    m_run = meta_p.add_run(
        "Reporting Period: {{ reporting_period }}   |   Prepared by: {{ author }}"
    )
    m_run.font.size = Pt(9.5)
    m_run.font.color.rgb = rgb_color(95, 105, 115)

    # Section 1: Executive Summary
    _add_section_heading("1. Executive Summary")
    doc.add_paragraph("{{ executive_summary }}")

    # Section 2: Spatial Overview
    _add_section_heading("2. Spatial Overview")
    _add_figure_block("{{ fmu_map_fig }}", "{{ fmu_map_caption }}")

    # Section 3: State Results
    _add_section_heading("3. State Results")
    doc.add_paragraph("{{ state_commentary }}")
    _add_figure_block("{{ state_bar_fig }}", "{{ state_bar_caption }}")

    # Section 4: Trend Evaluation
    _add_section_heading("4. Trend Evaluation")
    doc.add_paragraph("{{ trend_commentary }}")
    _add_figure_block("{{ trend_bar_fig }}", "{{ trend_bar_caption }}")

    # Section 5: One Plan Compliance
    _add_section_heading("5. One Plan Compliance")
    _add_figure_block("{{ one_plan_fig }}", "{{ one_plan_caption }}")

    # Section 6: Summary Tables (appended dynamically via render_docx_report(..., tables=[...]))
    _add_section_heading("6. Summary Tables")

    doc.save(str(out_path))
    return out_path
