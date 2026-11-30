"""Production Word (.docx) report templates for NPS-FM and Horizons One Plan reporting."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from stplot.config import Config, ensure_config
from stplot.reporting.word import _import_docx, _set_cell_shading


def _hex_to_rgb(hex_color: str, rgb_color: Any) -> Any:
    cleaned = hex_color.lstrip("#")
    if len(cleaned) != 6:
        return rgb_color(0, 119, 163)
    return rgb_color(int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))


def _setup_a4_document(
    cfg: Config,
    header_text: str,
    footer_text: str,
) -> tuple[Any, Any, Any, Any, Any]:
    """Create an A4 python-docx Document with margins, headers, footers, and base font."""
    Document, xml_helpers, Mm, rgb_color = _import_docx()
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt

    doc = Document()
    for section in doc.sections:
        section.page_width = Mm(210)
        section.page_height = Mm(297)
        section.top_margin = Mm(20)
        section.bottom_margin = Mm(20)
        section.left_margin = Mm(20)
        section.right_margin = Mm(20)
        section.different_first_page_header_footer = True

        hdr_p = section.header.paragraphs[0]
        hdr_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        h_run = hdr_p.add_run(header_text)
        h_run.font.size = Pt(8.5)
        h_run.font.color.rgb = rgb_color(100, 112, 125)

        ftr_p = section.footer.paragraphs[0]
        ftr_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        f_run = ftr_p.add_run(footer_text)
        f_run.font.size = Pt(8.5)
        f_run.font.color.rgb = rgb_color(120, 130, 140)

    accent_rgb = _hex_to_rgb(cfg.theme.accent_color, rgb_color)
    text_rgb = _hex_to_rgb(cfg.theme.text_color, rgb_color)

    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = text_rgb

    return doc, xml_helpers, accent_rgb, text_rgb, rgb_color


def _add_cover_page(
    doc: Any,
    *,
    banner_hex: str,
    badge_text: str,
    xml_helpers: tuple[Any, Any],
    accent_rgb: Any,
    rgb_color: Any,
) -> None:
    """Build a crisp, modern A4 cover page with top color banner and metadata table."""
    from docx.shared import Pt

    # Shaded top cover banner table (single cell full width)
    banner_tbl = doc.add_table(rows=1, cols=1)
    banner_cell = banner_tbl.rows[0].cells[0]
    _set_cell_shading(banner_cell, banner_hex, xml_helpers)

    bp1 = banner_cell.paragraphs[0]
    bp1.paragraph_format.space_before = Pt(14)
    bp1.paragraph_format.space_after = Pt(4)
    r_badge = bp1.add_run(badge_text.upper())
    r_badge.bold = True
    r_badge.font.size = Pt(9.5)
    r_badge.font.color.rgb = rgb_color(210, 238, 248)

    bp2 = banner_cell.add_paragraph()
    bp2.paragraph_format.space_before = Pt(4)
    bp2.paragraph_format.space_after = Pt(6)
    r_title = bp2.add_run("{{ report_title }}")
    r_title.bold = True
    r_title.font.size = Pt(24)
    r_title.font.color.rgb = rgb_color(255, 255, 255)

    bp3 = banner_cell.add_paragraph()
    bp3.paragraph_format.space_before = Pt(0)
    bp3.paragraph_format.space_after = Pt(14)
    r_sub = bp3.add_run("{{ subtitle }}")
    r_sub.font.size = Pt(12.5)
    r_sub.font.color.rgb = rgb_color(230, 242, 248)

    # Spacer
    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(18)

    # Metadata box
    meta_tbl = doc.add_table(rows=4, cols=2)
    meta_rows = [
        ("Region / Jurisdiction", "{{ region_name }}"),
        ("Reporting Period", "{{ reporting_period }}"),
        ("Domains Covered", "{{ domains_covered }}"),
        ("Prepared By", "{{ author }}"),
    ]
    for r_idx, (k, v) in enumerate(meta_rows):
        c0, c1 = meta_tbl.rows[r_idx].cells
        _set_cell_shading(c0, "#f1f5f9", xml_helpers)
        _set_cell_shading(c1, "#ffffff", xml_helpers)
        c0.text = k
        c1.text = v
        for run in c0.paragraphs[0].runs:
            run.bold = True
            run.font.size = Pt(10)
            run.font.color.rgb = accent_rgb
        for run in c1.paragraphs[0].runs:
            run.font.size = Pt(10)

    # Optional cover hero figure
    p_cov = doc.add_paragraph()
    p_cov.paragraph_format.space_before = Pt(18)
    p_cov.add_run("{% if cover_fig %}{{ cover_fig }}{% endif %}")

    doc.add_page_break()


def _add_h1(doc: Any, text: str, accent_rgb: Any) -> None:
    h = doc.add_heading(text, level=1)
    for run in h.runs:
        run.font.color.rgb = accent_rgb


def _add_h2(doc: Any, text: str, rgb_color: Any) -> None:
    h = doc.add_heading(text, level=2)
    for run in h.runs:
        run.font.color.rgb = rgb_color(40, 58, 78)


def _add_fig(doc: Any, fig_expr: str, cap_expr: str, rgb_color: Any) -> None:
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt

    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.add_run(fig_expr)

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_after = Pt(10)
    r_cap = p_cap.add_run(cap_expr)
    r_cap.italic = True
    r_cap.font.size = Pt(9.0)
    r_cap.font.color.rgb = rgb_color(95, 105, 118)


def create_npsfm_report_template(
    output_path: str | Path,
    *,
    config: str | Path | Config | None = None,
) -> Path:
    """Create a multi-domain NPS-FM Regional State & Trends Word (``.docx``) report template.

    Structured for regional council reporting:
      - **Cover Page**: Banner, region, reporting period, domains covered, author, hero graphic.
      - **Executive Summary**: Narrative, Regional KPI Cards, Multi-Domain Snapshot Strip,
        and Key Findings bullets (``{%p for bullet in key_findings %}``).
      - **Section 1 — Regional Overview (All Domains)**:
        - 1.1 Rivers — State of Environment (SoE / RepSite) vs Impact Sites
        - 1.2 Lakes (TLI & Lake Attribute Grades)
        - 1.3 Estuaries & Coastal / Recreational Bathing
        - 1.4 Consented Discharges (Upstream vs Downstream)
      - **Section 2 — FMU Chapters** (``{%p for fmu in fmus %}``): Automatic page-broken chapter
        per FMU covering Ecosystem Health Flower / Fact Sheet, Rivers SoE vs Impact, Lakes /
        Estuaries / Discharges notes, and FMU metrics summary table.
      - **Appendix**: Methodology & appended styled summary tables.

    Returns:
        Resolved :class:`pathlib.Path` to the written ``.docx`` template.
    """
    from docx.shared import Pt

    cfg = ensure_config(config or "npsfm_lawa")
    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    doc, xml_helpers, accent_rgb, _, rgb_color = _setup_a4_document(
        cfg,
        header_text="{{ report_title }} | {{ reporting_period }}",
        footer_text="NPS-FM State & Trends Report — {{ region_name }} | {{ author }}",
    )

    _add_cover_page(
        doc,
        banner_hex="#005f83",
        badge_text="National Policy Statement for Freshwater Management (NPS-FM)",
        xml_helpers=xml_helpers,
        accent_rgb=accent_rgb,
        rgb_color=rgb_color,
    )

    # Executive Summary
    _add_h1(doc, "Executive Summary", accent_rgb)
    doc.add_paragraph("{{ executive_summary }}")
    _add_fig(doc, "{{ kpi_fig }}", "{{ kpi_caption }}", rgb_color)
    _add_fig(doc, "{{ domain_strip_fig }}", "{{ domain_strip_caption }}", rgb_color)

    _add_h2(doc, "Key Regional Findings", rgb_color)
    doc.add_paragraph("{%p for item in key_findings %}")
    p_b = doc.add_paragraph(style="List Bullet")
    p_b.add_run("{{ item }}")
    doc.add_paragraph("{%p endfor %}")
    doc.add_page_break()

    # Section 1: Regional Overview by Domain
    _add_h1(doc, "1. Regional Overview — All Freshwater & Coastal Domains", accent_rgb)
    doc.add_paragraph("{{ regional_overview_intro }}")

    _add_h2(doc, "1.1 Rivers — State of Environment (SoE) & Impact Sites", rgb_color)
    doc.add_paragraph("{{ rivers_commentary }}")
    _add_fig(doc, "{{ regional_map_fig }}", "{{ regional_map_caption }}", rgb_color)
    _add_fig(
        doc, "{{ state_trend_butterfly_fig }}", "{{ state_trend_butterfly_caption }}", rgb_color
    )
    _add_fig(doc, "{{ regional_heatmap_fig }}", "{{ regional_heatmap_caption }}", rgb_color)
    _add_fig(doc, "{{ risk_matrix_fig }}", "{{ risk_matrix_caption }}", rgb_color)

    _add_h2(doc, "1.2 Lakes — Trophic Status & Attribute Grades", rgb_color)
    doc.add_paragraph("{{ lakes_commentary }}")
    _add_fig(doc, "{{ lakes_fig }}", "{{ lakes_caption }}", rgb_color)

    _add_h2(doc, "1.3 Estuaries & Coastal / Recreational Bathing", rgb_color)
    doc.add_paragraph("{{ estuaries_coastal_commentary }}")
    _add_fig(doc, "{{ estuary_coastal_fig }}", "{{ estuary_coastal_caption }}", rgb_color)
    _add_fig(doc, "{{ swim_calendar_fig }}", "{{ swim_calendar_caption }}", rgb_color)

    _add_h2(doc, "1.4 Consented Point-Source Discharges", rgb_color)
    doc.add_paragraph("{{ discharges_commentary }}")
    _add_fig(doc, "{{ discharges_fig }}", "{{ discharges_caption }}", rgb_color)

    # Section 2: FMU-by-FMU Chapters
    doc.add_page_break()
    _add_h1(doc, "2. Freshwater Management Unit (FMU) Results", accent_rgb)
    doc.add_paragraph("{{ fmu_section_intro }}")

    doc.add_paragraph("{%p for fmu in fmus %}")
    _add_h2(doc, "2.{{ loop.index }} {{ fmu.name }} FMU", rgb_color)
    doc.add_paragraph("{{ fmu.summary }}")
    _add_fig(doc, "{{ fmu.overview_fig }}", "{{ fmu.overview_caption }}", rgb_color)

    p_dom = doc.add_paragraph()
    r_dom = p_dom.add_run("Domain Highlights (Rivers SoE/Impact, Lakes, Estuaries, Discharges): ")
    r_dom.bold = True
    p_dom.add_run("{{ fmu.domain_notes }}")

    # Per-FMU summary metrics table (docxtpl {%tr ... %} row loop)
    tbl = doc.add_table(rows=4, cols=4)
    headers = ["Domain / Metric", "Sites (n)", "Current State", "10-Yr Trend"]
    for idx, htxt in enumerate(headers):
        cell = tbl.rows[0].cells[idx]
        cell.text = htxt
        _set_cell_shading(cell, "#005f83", xml_helpers)
        for run in cell.paragraphs[0].runs:
            run.bold = True
            run.font.size = Pt(9.5)
            run.font.color.rgb = rgb_color(255, 255, 255)
    tbl.rows[1].cells[0].text = "{%tr for row in fmu.metrics %}"
    tbl.rows[2].cells[0].text = "{{ row.metric }}"
    tbl.rows[2].cells[1].text = "{{ row.n_sites }}"
    tbl.rows[2].cells[2].text = "{{ row.state }}"
    tbl.rows[2].cells[3].text = "{{ row.trend }}"
    tbl.rows[3].cells[0].text = "{%tr endfor %}"

    doc.add_paragraph("{%p if not loop.last %}")
    doc.add_page_break()
    doc.add_paragraph("{%p endif %}")
    doc.add_paragraph("{%p endfor %}")

    # Appendix
    doc.add_page_break()
    _add_h1(doc, "Appendix — Methods & Regional Summary Tables", accent_rgb)
    doc.add_paragraph("{{ appendix_methods }}")

    doc.save(str(out_path))
    return out_path


def create_one_plan_report_template(
    output_path: str | Path,
    *,
    config: str | Path | Config | None = None,
) -> Path:
    """Create a Horizons One Plan Compliance Word (``.docx``) report template.

    Structured for regional One Plan (Schedule E) compliance reporting:
      - **Cover Page**: Horizons navy/teal cover banner, reporting period, domains, author.
      - **Executive Summary**: Narrative, Regional Compliance KPI Cards, Multi-Domain
        Compliance Strip, Pass/Fail Donut Grid, and Key Findings bullets.
      - **Section 1 — Regional One Plan Compliance by Domain**:
        - 1.1 Rivers — Representative (SoE) vs Impact Sites (Pass/Fail Bars, Bullet
          Scorecard vs Targets, Compliance Dot Matrix, Regional Publication Map)
        - 1.2 Lakes, Estuaries & Coastal / Bathing Compliance
        - 1.3 Consented Discharges (Upstream/Downstream Impact Cards)
      - **Section 2 — FMU & Water Management Subzone (WMS) Chapters** (``{%p for fmu in fmus %}``):
        Per-FMU compliance narrative, FMU × Attribute Pass/Fail Heatmap / Fact Sheet,
        WMS subzone compliance table, and multi-domain highlights.
      - **Appendix**: Data Sufficiency (``nOK``: ``OK`` vs ``Insufficient data`` /
        ``Insufficient FLOW data``) & appended FMU vs Whole Region summary tables.

    Returns:
        Resolved :class:`pathlib.Path` to the written ``.docx`` template.
    """
    from docx.shared import Pt

    cfg = ensure_config(config or "horizons_one_plan")
    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    doc, xml_helpers, accent_rgb, _, rgb_color = _setup_a4_document(
        cfg,
        header_text="{{ report_title }} | {{ reporting_period }}",
        footer_text="One Plan Compliance Report — {{ region_name }} | {{ author }}",
    )

    _add_cover_page(
        doc,
        banner_hex="#1b365d",
        badge_text="Horizons Regional Council — One Plan (Schedule E) Compliance",
        xml_helpers=xml_helpers,
        accent_rgb=accent_rgb,
        rgb_color=rgb_color,
    )

    # Executive Summary
    _add_h1(doc, "Executive Summary", accent_rgb)
    doc.add_paragraph("{{ executive_summary }}")
    _add_fig(doc, "{{ kpi_fig }}", "{{ kpi_caption }}", rgb_color)
    _add_fig(doc, "{{ domain_strip_fig }}", "{{ domain_strip_caption }}", rgb_color)
    _add_fig(doc, "{{ donuts_fig }}", "{{ donuts_caption }}", rgb_color)

    _add_h2(doc, "Key Compliance Findings", rgb_color)
    doc.add_paragraph("{%p for item in key_findings %}")
    p_b = doc.add_paragraph(style="List Bullet")
    p_b.add_run("{{ item }}")
    doc.add_paragraph("{%p endfor %}")
    doc.add_page_break()

    # Section 1: Regional Compliance by Domain
    _add_h1(doc, "1. Regional One Plan Compliance — All Domains", accent_rgb)
    doc.add_paragraph("{{ regional_overview_intro }}")

    _add_h2(doc, "1.1 Rivers — Representative (SoE) & Impact Sites", rgb_color)
    doc.add_paragraph("{{ rivers_commentary }}")
    _add_fig(doc, "{{ pass_fail_bar_fig }}", "{{ pass_fail_bar_caption }}", rgb_color)
    _add_fig(doc, "{{ bullet_scorecard_fig }}", "{{ bullet_scorecard_caption }}", rgb_color)
    _add_fig(doc, "{{ regional_map_fig }}", "{{ regional_map_caption }}", rgb_color)

    _add_h2(doc, "1.2 Lakes, Estuaries & Coastal / Bathing", rgb_color)
    doc.add_paragraph("{{ lakes_coastal_commentary }}")
    _add_fig(doc, "{{ lakes_coastal_fig }}", "{{ lakes_coastal_caption }}", rgb_color)

    _add_h2(doc, "1.3 Consented Point-Source Discharges", rgb_color)
    doc.add_paragraph("{{ discharges_commentary }}")
    _add_fig(doc, "{{ discharge_card_fig }}", "{{ discharge_card_caption }}", rgb_color)

    # Section 2: FMU & Water Management Subzone (WMS) Chapters
    doc.add_page_break()
    _add_h1(doc, "2. FMU & Water Management Subzone (WMS) Results", accent_rgb)
    doc.add_paragraph("{{ fmu_section_intro }}")

    doc.add_paragraph("{%p for fmu in fmus %}")
    _add_h2(doc, "2.{{ loop.index }} {{ fmu.name }} FMU", rgb_color)
    doc.add_paragraph("{{ fmu.summary }}")
    _add_fig(doc, "{{ fmu.overview_fig }}", "{{ fmu.overview_caption }}", rgb_color)

    p_dom = doc.add_paragraph()
    r_dom = p_dom.add_run("Domain & Subzone Highlights (Rivers, Lakes, Estuaries, Discharges): ")
    r_dom.bold = True
    p_dom.add_run("{{ fmu.domain_notes }}")

    # Per-FMU WMS Subzone compliance table (docxtpl {%tr ... %} row loop)
    tbl = doc.add_table(rows=4, cols=4)
    headers = ["Water Management Subzone", "Site Group", "% Passing", "Status"]
    for idx, htxt in enumerate(headers):
        cell = tbl.rows[0].cells[idx]
        cell.text = htxt
        _set_cell_shading(cell, "#1b365d", xml_helpers)
        for run in cell.paragraphs[0].runs:
            run.bold = True
            run.font.size = Pt(9.5)
            run.font.color.rgb = rgb_color(255, 255, 255)
    tbl.rows[1].cells[0].text = "{%tr for row in fmu.subzones %}"
    tbl.rows[2].cells[0].text = "{{ row.subzone }}"
    tbl.rows[2].cells[1].text = "{{ row.site_group }}"
    tbl.rows[2].cells[2].text = "{{ row.pct_pass }}"
    tbl.rows[2].cells[3].text = "{{ row.status }}"
    tbl.rows[3].cells[0].text = "{%tr endfor %}"

    doc.add_paragraph("{%p if not loop.last %}")
    doc.add_page_break()
    doc.add_paragraph("{%p endif %}")
    doc.add_paragraph("{%p endfor %}")

    # Appendix
    doc.add_page_break()
    _add_h1(doc, "Appendix — Data Sufficiency (nOK) & Regional Tables", accent_rgb)
    doc.add_paragraph("{{ data_sufficiency_notes }}")

    doc.save(str(out_path))
    return out_path
