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
    from docx.shared import Pt

    cfg = ensure_config(config)
    resolved_palette = resolve_palette(palette, cfg, palette_key)

    if caption:
        p = doc.add_paragraph()
        run = p.add_run(caption)
        run.bold = True

    n_rows = len(table) + 1
    n_cols = len(table.columns) + 1
    word_table = doc.add_table(rows=n_rows, cols=n_cols)
    d = cfg.document
    _table_borders(word_table, d.table_border_color, d.table_border_pt)
    _row_format(word_table.rows[0], height_cm=d.table_header_height_cm, header=True)
    for row in word_table.rows[1:]:
        _row_format(row, height_cm=d.table_row_height_cm)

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

    for r_idx, row in enumerate(word_table.rows):
        size = Pt(d.table_header_size if r_idx == 0 else d.table_body_size)
        for cell in row.cells:
            for run in cell.paragraphs[0].runs:
                run.font.size = size
    return word_table


def _rgb(hex_color: str) -> Any:
    from docx.shared import RGBColor

    h = str(hex_color).lstrip("#")
    if len(h) != 6:
        return RGBColor(0, 0, 0)
    return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _first_font(family: str) -> str:
    """First font of a comma-separated list; Word substitutes its own fallback."""
    return str(family).split(",")[0].strip().strip("'\"") or "Calibri"


def _set_style_font(style: Any, name: str) -> None:
    """Set a style's font everywhere Word looks (theme font attributes win otherwise)."""
    from docx.oxml.ns import qn

    style.font.name = name
    rfonts = style.element.get_or_add_rPr().get_or_add_rFonts()
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        rfonts.attrib.pop(qn(attr), None)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), name)


def apply_document_styles(doc: Any, config: str | Path | Config | None = None) -> None:
    """Set the built-in Word styles (Normal, Title, Subtitle, Heading 1-3, Caption) from
    ``config.document``: font, sizes and colours. Body text is left-aligned with widow /
    orphan control, and headings stay with the text that follows.

    Using the built-in styles (rather than formatting each run) keeps the Word navigation
    pane, table of contents and accessibility checker working.

    Args:
        doc: Open ``python-docx`` Document.
        config: Config object, preset name, or path to a YAML/TOML config.
    """
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt

    d = ensure_config(config).document
    font = _first_font(d.font_family)
    spec = {
        "Normal": (d.body_size, False, d.text_color),
        "Title": (d.title_size, True, d.heading_color),
        "Subtitle": (d.intro_size, False, d.heading_color),
        "Heading 1": (d.heading1_size, True, d.heading_color),
        "Heading 2": (d.heading2_size, True, d.heading_color),
        "Heading 3": (d.heading3_size, True, d.heading_color),
        "Caption": (d.caption_size, False, d.caption_color),
        "List Bullet": (d.body_size, False, d.text_color),
    }
    names = {s.name for s in doc.styles}
    for name, (size, bold, color) in spec.items():
        if name not in names:
            continue
        style = doc.styles[name]
        _set_style_font(style, font)
        style.font.size = Pt(size)
        style.font.bold = bold
        style.font.italic = False
        style.font.color.rgb = _rgb(color)
        pf = style.paragraph_format
        pf.widow_control = True
        if name.startswith("Heading") or name == "Title":
            pf.keep_with_next = True
            pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
        if name == "Caption":
            pf.alignment = (
                WD_ALIGN_PARAGRAPH.LEFT
                if str(d.caption_align).lower() == "left"
                else WD_ALIGN_PARAGRAPH.CENTER
            )
            pf.space_after = Pt(10)
    if "Normal" in names:
        doc.styles["Normal"].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT


def _table_borders(word_table: Any, color: str, width_pt: float) -> None:
    """Single-line borders on every edge and inside line of a table."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    tbl_pr = word_table._tbl.tblPr
    for old in tbl_pr.findall(qn("w:tblBorders")):
        tbl_pr.remove(old)
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), str(max(2, round(float(width_pt) * 8))))  # eighths of a point
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), str(color).lstrip("#").upper())
        borders.append(el)
    tbl_pr.append(borders)


def _row_format(row: Any, *, height_cm: float = 0.0, header: bool = False) -> None:
    """Minimum row height, and repeat the row at the top of each page when ``header``."""
    from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_ROW_HEIGHT_RULE
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm

    if height_cm and height_cm > 0:
        row.height = Cm(height_cm)
        row.height_rule = WD_ROW_HEIGHT_RULE.AT_LEAST
        for cell in row.cells:
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    if header:
        tr_pr = row._tr.get_or_add_trPr()
        el = OxmlElement("w:tblHeader")
        el.set(qn("w:val"), "true")
        tr_pr.append(el)
    # Keep rows whole across page breaks.
    tr_pr = row._tr.get_or_add_trPr()
    if tr_pr.find(qn("w:cantSplit")) is None:
        tr_pr.append(OxmlElement("w:cantSplit"))


def _write_cell(
    cell: Any,
    text: str,
    *,
    size: float,
    bold: bool = False,
    color: str | None = None,
    fill: str | None = None,
    align_right: bool = False,
    xml_helpers: tuple[Any, Any] | None = None,
) -> None:
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt

    cell.text = text
    para = cell.paragraphs[0]
    para.paragraph_format.space_before = Pt(0)
    para.paragraph_format.space_after = Pt(0)
    if align_right:
        para.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    for run in para.runs:
        run.bold = bold
        run.font.size = Pt(size)
        if color:
            run.font.color.rgb = _rgb(color)
    if fill and xml_helpers is not None:
        _set_cell_shading(cell, fill, xml_helpers)


def add_report_table(
    doc: Any,
    table: pd.DataFrame,
    *,
    caption: str | None = None,
    header_hex: str | None = None,
    font_size: float | None = None,
    index: bool = False,
    title_row: bool | None = None,
    config: str | Path | Config | None = None,
) -> Any:
    """Append a report table styled from ``config.document`` to a Word document.

    Header row (fill, text colour and size from ``table_header_*``), body rows at
    ``table_body_size`` with optional banding (``table_band_fill``), thin borders
    (``table_border_color`` / ``table_border_pt``) and minimum row heights. Header rows
    repeat on every page, rows are not split across pages, and numeric columns are
    right-aligned. Lighter than :func:`add_styled_table` (no per-cell colours), so long
    appendix tables stay quick to write.

    Args:
        doc: ``python-docx`` Document to add to.
        table: Rows to write; missing values are left blank, floats get up to 3 decimals.
        caption: Optional table title: a shaded first row when ``title_row`` (default
            ``document.table_title_row``), otherwise a bold paragraph above the table.
        header_hex: Header row fill colour (default ``document.table_header_fill``).
        font_size: Body text size in points (default ``document.table_body_size``).
        index: Also write the DataFrame index as the first column.
        title_row: Override ``document.table_title_row``.
        config: Config object, preset name, or path to a YAML/TOML config.

    Returns:
        The created ``python-docx`` ``Table``.
    """
    import contextlib

    from docx.shared import Pt

    _, xml_helpers, _, _ = _import_docx()
    d = ensure_config(config).document
    header_fill = header_hex or d.table_header_fill
    header_text = (
        d.table_header_text
        if header_hex is None
        else "#{:02x}{:02x}{:02x}".format(*_contrast_rgb(header_hex))
    )
    body_size = float(font_size if font_size is not None else d.table_body_size)
    header_size = float(font_size if font_size is not None else d.table_header_size)
    use_title_row = d.table_title_row if title_row is None else bool(title_row)

    data = table.reset_index() if index else table
    if caption and not use_title_row:
        run = doc.add_paragraph().add_run(caption)
        run.bold = True
        run.font.size = Pt(max(body_size, d.caption_size))

    def _txt(v: Any) -> str:
        if v is None or (not isinstance(v, str) and pd.isna(v)):
            return ""
        if isinstance(v, float):
            return f"{v:,.3f}".rstrip("0").rstrip(".") if abs(v) < 1e6 else f"{v:,.0f}"
        return str(v)

    numeric = [
        pd.api.types.is_numeric_dtype(data[c]) and not pd.api.types.is_bool_dtype(data[c])
        for c in data.columns
    ]
    n_cols = len(data.columns)
    word_table = doc.add_table(rows=0, cols=n_cols)
    with contextlib.suppress(Exception):  # style missing from a custom template
        word_table.style = "Table Grid"
    _table_borders(word_table, d.table_border_color, d.table_border_pt)

    if caption and use_title_row:
        row = word_table.add_row()
        cell = row.cells[0].merge(row.cells[-1]) if n_cols > 1 else row.cells[0]
        _write_cell(
            cell,
            str(caption),
            size=d.table_title_size,
            bold=True,
            color=d.table_title_text,
            fill=d.table_title_fill,
            xml_helpers=xml_helpers,
        )
        _row_format(row, height_cm=d.table_header_height_cm, header=True)

    row = word_table.add_row()
    for cell, name, num in zip(row.cells, data.columns, numeric, strict=True):
        _write_cell(
            cell,
            str(name),
            size=header_size,
            bold=True,
            color=header_text,
            fill=header_fill,
            align_right=num,
            xml_helpers=xml_helpers,
        )
    _row_format(row, height_cm=d.table_header_height_cm, header=True)

    for i, values in enumerate(data.itertuples(index=False, name=None)):
        row = word_table.add_row()
        band = d.table_band_fill if (d.table_band_fill and i % 2 == 1) else None
        for cell, v, num in zip(row.cells, values, numeric, strict=True):
            _write_cell(
                cell, _txt(v), size=body_size, fill=band, align_right=num, xml_helpers=xml_helpers
            )
        _row_format(row, height_cm=d.table_row_height_cm)
    return word_table


def _set_alt_text(doc: Any) -> None:
    """Give each picture the text of the caption under it as alt text (screen readers)."""
    from docx.oxml.ns import qn

    paras = doc.paragraphs
    for i, para in enumerate(paras):
        props = para._p.findall(".//" + qn("wp:docPr"))
        if not props:
            continue
        caption = paras[i + 1].text.strip() if i + 1 < len(paras) else ""
        for pr in props:
            if caption and not pr.get("descr"):
                pr.set("descr", caption)


def _svg_aspect(path: Path) -> float:
    """Height / width of an SVG from its ``viewBox`` (or ``width`` / ``height``)."""
    import re

    head = path.read_text(encoding="utf-8", errors="ignore")[:4000]
    box = re.search(r'viewBox\s*=\s*"([^"]+)"', head)
    if box:
        parts = [float(v) for v in re.split(r"[\s,]+", box.group(1).strip())[:4]]
        if len(parts) == 4 and parts[2] > 0:
            return parts[3] / parts[2]
    w = re.search(r'\swidth\s*=\s*"([\d.]+)', head)
    h = re.search(r'\sheight\s*=\s*"([\d.]+)', head)
    if w and h and float(w.group(1)) > 0:
        return float(h.group(1)) / float(w.group(1))
    return 0.5


def _svg_stand_in(path: Path, n: int) -> Path:
    """The picture placed where an SVG goes: Word (2016 and later) shows the SVG itself
    (:func:`_attach_svgs`); other viewers show this. A PNG of the SVG when ``cairosvg``
    is installed, otherwise a transparent PNG of the same shape. Tagged ``stplot-svg-n``
    so the SVG can be matched to it after rendering."""
    import tempfile

    import matplotlib.pyplot as plt
    from PIL import Image, PngImagePlugin

    out = Path(tempfile.mkdtemp(prefix="stplot_svg_")) / f"stplot-svg-{n}.png"
    try:  # a real picture for viewers without SVG support, when cairosvg is installed
        import cairosvg  # type: ignore[import-not-found]

        cairosvg.svg2png(url=str(path), write_to=str(out), output_width=1600)
    except Exception:
        aspect = _svg_aspect(path)
        fig = plt.figure(figsize=(4.0, 4.0 * aspect))
        fig.savefig(out, dpi=50, transparent=True)
        plt.close(fig)
    info = PngImagePlugin.PngInfo()
    info.add_text("stplot", out.stem)
    with Image.open(out) as im:
        im.load()
        im.save(out, pnginfo=info)
    return out


def _attach_svgs(doc: Any, svgs: dict[str, Path]) -> None:
    """Add each SVG to the pictures drawn with its stand-in, as Word (2016 and later)
    stores SVG images: an ``asvg:svgBlip`` next to the stand-in picture."""
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    from docx.opc.packuri import PackURI
    from docx.opc.part import Part
    from docx.oxml import parse_xml
    from docx.oxml.ns import qn

    images = {
        rid: rel.target_part
        for rid, rel in doc.part.rels.items()
        if rel.reltype == RT.IMAGE and not rel.is_external
    }
    for i, (name, svg) in enumerate(svgs.items()):
        tag = Path(name).stem.encode("ascii")
        rids = {rid for rid, part in images.items() if tag in part.blob}
        if not rids:
            continue
        part = Part(
            PackURI(f"/word/media/stplot_svg{i}.svg"),
            "image/svg+xml",
            svg.read_bytes(),
            doc.part.package,
        )
        svg_rid = doc.part.relate_to(part, RT.IMAGE)
        for blip in doc.element.body.iter(qn("a:blip")):
            if blip.get(qn("r:embed")) not in rids:
                continue
            blip.append(
                parse_xml(
                    '<a:extLst xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
                    '<a:ext uri="{96DAC541-7B7A-43D3-8B79-37D633B846F1}">'
                    '<asvg:svgBlip xmlns:asvg="http://schemas.microsoft.com/office/drawing/'
                    '2016/SVG/main" xmlns:r="http://schemas.openxmlformats.org/'
                    f'officeDocument/2006/relationships" r:embed="{svg_rid}"/></a:ext></a:extLst>'
                )
            )


def _finish_document(
    document_cls: Any,
    path: Path,
    pending: dict[str, dict[str, Any]],
    cfg: Config,
    svgs: dict[str, Path] | None = None,
) -> None:
    """Swap table marker paragraphs for tables, attach SVG images and add figure alt
    text."""
    doc = document_cls(str(path))
    if svgs:
        _attach_svgs(doc, svgs)
    for para in list(doc.paragraphs):
        spec = pending.get(para.text.strip())
        if spec is None:
            continue
        caption = spec.get("caption")
        title_row = cfg.document.table_title_row and bool(caption)
        table = add_report_table(
            doc,
            spec["df"],
            index=spec.get("index", False),
            caption=str(caption) if title_row else None,
            config=cfg,
        )
        para._p.addnext(table._tbl)
        if caption and not title_row:
            cap = doc.add_paragraph()
            run = cap.add_run(str(caption))
            run.bold = True
            para._p.addnext(cap._p)
        para._p.getparent().remove(para._p)
    _set_alt_text(doc)
    doc.save(str(path))


_DRAWING_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"


def _open_document(doc: Any) -> tuple[Any, Path | None]:
    """A python-docx Document and, when given a path, the path to save it back to."""
    if isinstance(doc, (str, Path)):
        Document, _, _, _ = _import_docx()
        return Document(str(doc)), Path(doc)
    return doc, None


def fit_figures_to_page(
    doc: Any,
    max_height_mm: float | None = None,
    *,
    config: str | Path | Config | None = None,
) -> int:
    """Shrink pictures taller than ``max_height_mm`` (keeping their shape) so each fits
    on a page with its caption.

    Args:
        doc: A python-docx ``Document`` or the path of a ``.docx`` file (saved in place).
        max_height_mm: Tallest picture allowed (default
            ``config.document.max_figure_height_mm``; 0 or less = no limit).
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Number of pictures shrunk.
    """
    _, _, Mm, _ = _import_docx()
    if max_height_mm is None:
        max_height_mm = float(ensure_config(config).document.max_figure_height_mm)
    if not max_height_mm or max_height_mm <= 0:
        return 0
    document, path = _open_document(doc)
    limit = Mm(max_height_mm)
    n = 0
    for shape in document.inline_shapes:
        if shape.height <= limit:
            continue
        k = limit / shape.height
        cx, cy = int(shape.width * k), int(limit)
        shape.width, shape.height = cx, cy
        for ext in shape._inline.iter(f"{{{_DRAWING_NS}}}ext"):  # the picture's own size
            if ext.get("cx") is not None:
                ext.set("cx", str(cx))
                ext.set("cy", str(cy))
        n += 1
    if path is not None and n:
        document.save(str(path))
    return n


def compress_docx_images(doc: Any, colours: int = 192, *, max_error: float = 1.5) -> int:
    """Store every PNG picture with a palette of ``colours`` colours.

    Charts use few colours, so they look the same while the file is typically about a
    third of the size. Pictures already stored with a palette, pictures that would
    change visibly (photographs, logos with gradients) and any that would not get
    smaller are left alone.

    Args:
        doc: A python-docx ``Document`` or the path of a ``.docx`` file (saved in place).
        colours: Palette size (2–256).
        max_error: Largest mean change per pixel and channel (0–255 scale) accepted;
            pictures that would change more are kept as they are.

    Returns:
        Bytes saved.
    """
    import io

    import numpy as np
    from PIL import Image

    document, path = _open_document(doc)
    colours = int(min(max(colours, 2), 256))
    saved = 0
    seen: set[int] = set()
    for part in document.part.package.parts:
        if part.content_type != "image/png" or id(part) in seen:
            continue
        seen.add(id(part))
        image = Image.open(io.BytesIO(part.blob))
        if image.mode == "P":
            continue
        has_alpha = image.mode in ("RGBA", "LA") or "transparency" in image.info
        if has_alpha and image.mode in ("RGBA", "LA"):
            # matplotlib saves RGBA even when every pixel is opaque: treat those as RGB
            has_alpha = image.getchannel("A").getextrema()[0] < 255
        if has_alpha:
            quantized = image.convert("RGBA").quantize(
                colors=colours, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE
            )
        else:
            quantized = image.convert("RGB").quantize(
                colors=colours, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE
            )
        before = np.asarray(image.convert("RGBA"), dtype=np.int16)
        after = np.asarray(quantized.convert("RGBA"), dtype=np.int16)
        if float(np.abs(before - after).mean()) > max_error:
            continue
        buf = io.BytesIO()
        quantized.save(buf, "PNG", optimize=True)
        data = buf.getvalue()
        if len(data) < len(part.blob):
            saved += len(part.blob) - len(data)
            part._blob = data
    if path is not None and saved:
        document.save(str(path))
    return saved


def render_docx_report(
    template_path: str | Path,
    output_path: str | Path,
    *,
    context: dict[str, Any] | None = None,
    figures: dict[str, str | Path] | None = None,
    figure_widths_mm: dict[str, float] | None = None,
    default_figure_width_mm: float | None = None,
    tables: list[dict[str, Any]] | None = None,
    max_figure_height_mm: float | None = None,
    compress_images: bool | None = None,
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
            in a paragraph (see :func:`add_report_table`). With
            ``document.table_title_row`` the table's title row is its ``"caption"`` or,
            failing that, the context's ``<name>_caption``.
        figures: Mapping of ``{placeholder_name: image_file_path}`` inserted as inline images.
        figure_widths_mm: Optional per-figure width overrides in millimetres.
        default_figure_width_mm: Default inline image width in millimetres (default
            ``config.document.figure_width_mm``). Pictures get their caption as alt text.
        tables: Optional list of table specification dicts passed to :func:`add_styled_table`
            (each dict must include ``"df"`` and may include ``"caption"``, ``"palette_key"``,
            ``"index_name"``, and ``"palette"``).
        max_figure_height_mm: Shrink taller pictures to fit the page (default
            ``config.document.max_figure_height_mm``; 0 = no limit). See
            :func:`fit_figures_to_page`.
        compress_images: Store PNG pictures with a reduced palette for a smaller file
            (default ``config.document.compress_images``). See
            :func:`compress_docx_images`.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Resolved :class:`pathlib.Path` to the generated ``.docx`` file.
    """
    Document, _, Mm, _ = _import_docx()
    DocxTemplate, InlineImage = _import_docxtpl()
    cfg = ensure_config(config)
    if default_figure_width_mm is None:
        default_figure_width_mm = float(cfg.document.figure_width_mm)

    tpl_path = Path(template_path)
    if not tpl_path.exists():
        raise FileNotFoundError(f"Word report template not found: {tpl_path}")

    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    tpl = DocxTemplate(str(tpl_path))
    widths = figure_widths_mm or {}
    svgs: dict[str, Path] = {}  # stand-in picture name -> SVG file

    def _image(path: Path, w_mm: float) -> Any:
        if path.suffix.lower() == ".svg":  # Word shows the SVG; others the stand-in
            stand_in = _svg_stand_in(path, len(svgs))
            svgs[stand_in.name] = path
            path = stand_in
        return InlineImage(tpl, str(path), width=Mm(w_mm))

    def _resolve_inline_images(obj: Any, key_hint: str = "") -> Any:
        if isinstance(obj, Path):
            if not obj.exists():
                raise FileNotFoundError(f"Figure image for '{key_hint}' not found: {obj}")
            w_mm = float(widths.get(key_hint, default_figure_width_mm))
            return _image(obj, w_mm)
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
                    resolved[k] = _image(img_p, w_mm)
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
        spec = dict(val) if isinstance(val, dict) else {"df": val}
        if not isinstance(spec.get("df"), pd.DataFrame):
            continue
        cap_key = str(key)[: -len("_table")] + "_caption"
        if cfg.document.table_title_row and not spec.get("caption") and render_ctx.get(cap_key):
            spec["caption"] = render_ctx[cap_key]
        marker = f"[[stplot-table:{key}]]"
        pending[marker] = spec
        render_ctx[key] = marker

    for key, img_path in (figures or {}).items():
        img_file = Path(img_path)
        if not img_file.exists():
            raise FileNotFoundError(f"Figure image for placeholder '{key}' not found: {img_file}")
        width_mm = float(widths.get(key, default_figure_width_mm))
        render_ctx[key] = _image(img_file, width_mm)

    tpl.render(render_ctx, autoescape=True)
    tpl.save(str(out_path))
    _finish_document(Document, out_path, pending, cfg, svgs)

    if tables:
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

    if max_figure_height_mm is None:
        max_figure_height_mm = float(cfg.document.max_figure_height_mm)
    if compress_images is None:
        compress_images = bool(cfg.document.compress_images)
    if (max_figure_height_mm and max_figure_height_mm > 0) or compress_images:
        doc = Document(str(out_path))
        fit_figures_to_page(doc, max_figure_height_mm)
        if compress_images:
            compress_docx_images(doc)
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

    apply_document_styles(doc, cfg)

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
