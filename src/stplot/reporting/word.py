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
    cleaned = hex_color.lstrip("#")
    if len(cleaned) != 6:
        return (34, 34, 34)
    r, g, b = int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16)
    luminance = 0.299 * r + 0.587 * g + 0.114 * b
    return (17, 17, 17) if luminance > 140 else (255, 255, 255)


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
        context: Dictionary of template variables (strings, numbers, lists, etc.).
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
    render_ctx: dict[str, Any] = dict(context or {})

    widths = figure_widths_mm or {}
    for key, img_path in (figures or {}).items():
        img_file = Path(img_path)
        if not img_file.exists():
            raise FileNotFoundError(f"Figure image for placeholder '{key}' not found: {img_file}")
        width_mm = float(widths.get(key, default_figure_width_mm))
        render_ctx[key] = InlineImage(tpl, str(img_file), width=Mm(width_mm))

    tpl.render(render_ctx)
    tpl.save(str(out_path))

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
