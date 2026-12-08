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

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(18)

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


def _add_h3(doc: Any, text: str, rgb_color: Any) -> None:
    h = doc.add_heading(text, level=3)
    for run in h.runs:
        run.font.color.rgb = rgb_color(55, 75, 95)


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


def _add_opt_fig(doc: Any, var_name: str, cap_var: str, rgb_color: Any) -> None:
    """Insert a figure + caption block only when ``var_name`` is truthy in the render context."""
    doc.add_paragraph(f"{{%p if {var_name} %}}")
    _add_fig(doc, f"{{{{ {var_name} }}}}", f"{{{{ {cap_var} }}}}", rgb_color)
    doc.add_paragraph("{%p endif %}")


_FMU_DOMAINS: list[tuple[str, str]] = [
    ("rivers_soe", "Rivers — State of Environment (SoE / RepSite)"),
    ("rivers_impact", "Rivers — Impact Sites"),
    ("lakes", "Lakes"),
    ("estuaries", "Estuaries"),
    ("coastal", "Coastal & Recreational Bathing"),
    ("discharges", "Consented Point-Source Discharges"),
]


def _add_fmu_domain_subsections(doc: Any, rgb_color: Any) -> None:
    """Add conditional per-domain subsections inside an FMU loop (omitted if not present)."""
    for key, label in _FMU_DOMAINS:
        doc.add_paragraph(f"{{%p if fmu.{key} %}}")
        _add_h3(doc, label, rgb_color)
        doc.add_paragraph(f"{{%p if fmu.{key}.commentary %}}")
        doc.add_paragraph(f"{{{{ fmu.{key}.commentary }}}}")
        doc.add_paragraph("{%p endif %}")
        _add_opt_fig(doc, f"fmu.{key}.main_fig", f"fmu.{key}.caption", rgb_color)
        doc.add_paragraph("{%p endif %}")


def create_npsfm_report_template(
    output_path: str | Path,
    *,
    config: str | Path | Config | None = None,
) -> Path:
    """Create a multi-domain NPS-FM Regional State & Trends Word (``.docx``) report template.

    Structured by domain at both Regional and FMU levels:
      - **Cover Page**: Banner, region, reporting period, domains covered, author, hero graphic.
      - **Executive Summary**: Narrative, Regional KPI Cards, Multi-Domain Snapshot Strip,
        and Key Findings bullets (``{%p for item in key_findings %}``).
      - **Section 1 — Regional Overview by Domain**:
        - 1.1 Rivers — State of Environment (SoE / RepSite)
        - 1.2 Rivers — Impact Sites
        - 1.3 Lakes
        - 1.4 Estuaries
        - 1.5 Coastal & Recreational Bathing
        - 1.6 Consented Point-Source Discharges
      - **Section 2 — FMU Chapters** (``{%p for fmu in fmus %}``): Automatic page-broken chapter
        per FMU with overview figure, conditional per-domain subsections (``fmu.rivers_soe``,
        ``fmu.rivers_impact``, ``fmu.lakes``, ``fmu.estuaries``, ``fmu.coastal``,
        ``fmu.discharges``), and FMU metrics summary table.
      - **Appendix**: Methodology, Preliminary Results & appended styled summary tables.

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
    _add_opt_fig(doc, "kpi_fig", "kpi_caption", rgb_color)
    _add_opt_fig(doc, "domain_strip_fig", "domain_strip_caption", rgb_color)

    _add_h2(doc, "Key Regional Findings", rgb_color)
    doc.add_paragraph("{%p for item in key_findings %}")
    p_b = doc.add_paragraph(style="List Bullet")
    p_b.add_run("{{ item }}")
    doc.add_paragraph("{%p endfor %}")
    doc.add_page_break()

    # Section 1: Regional Overview split cleanly by Domain
    _add_h1(doc, "1. Regional Overview — By Environmental Domain", accent_rgb)
    doc.add_paragraph("{{ regional_overview_intro }}")

    _add_h2(doc, "1.1 Rivers — State of Environment (SoE / RepSite)", rgb_color)
    doc.add_paragraph("{{ rivers_soe_commentary or rivers_commentary }}")
    _add_opt_fig(doc, "regional_map_fig", "regional_map_caption", rgb_color)
    _add_opt_fig(doc, "state_trend_butterfly_fig", "state_trend_butterfly_caption", rgb_color)
    _add_opt_fig(doc, "regional_heatmap_fig", "regional_heatmap_caption", rgb_color)
    _add_opt_fig(doc, "risk_matrix_fig", "risk_matrix_caption", rgb_color)

    doc.add_paragraph("{%p if rivers_impact_commentary or rivers_impact_fig %}")
    _add_h2(doc, "1.2 Rivers — Impact Sites", rgb_color)
    doc.add_paragraph("{{ rivers_impact_commentary }}")
    _add_opt_fig(doc, "rivers_impact_fig", "rivers_impact_caption", rgb_color)
    doc.add_paragraph("{%p endif %}")

    _add_h2(doc, "1.3 Lakes — Trophic Status & Attribute Grades", rgb_color)
    doc.add_paragraph("{{ lakes_commentary }}")
    _add_opt_fig(doc, "lakes_fig", "lakes_caption", rgb_color)

    _add_h2(doc, "1.4 Estuaries", rgb_color)
    doc.add_paragraph("{{ estuaries_commentary or estuaries_coastal_commentary }}")
    _add_opt_fig(doc, "estuary_coastal_fig", "estuary_coastal_caption", rgb_color)

    _add_h2(doc, "1.5 Coastal & Recreational Bathing", rgb_color)
    doc.add_paragraph("{{ coastal_commentary }}")
    _add_opt_fig(doc, "swim_calendar_fig", "swim_calendar_caption", rgb_color)

    _add_h2(doc, "1.6 Consented Point-Source Discharges", rgb_color)
    doc.add_paragraph("{{ discharges_commentary }}")
    _add_opt_fig(doc, "discharges_fig", "discharges_caption", rgb_color)

    # Section 2: FMU-by-FMU Chapters with Conditional Domain Subsections
    doc.add_page_break()
    _add_h1(doc, "2. Freshwater Management Unit (FMU) Results", accent_rgb)
    doc.add_paragraph("{{ fmu_section_intro }}")

    doc.add_paragraph("{%p for fmu in fmus %}")
    _add_h2(doc, "2.{{ loop.index }} {{ fmu.name }} FMU", rgb_color)
    doc.add_paragraph("{{ fmu.summary }}")
    _add_opt_fig(doc, "fmu.overview_fig", "fmu.overview_caption", rgb_color)

    # Conditional per-domain subsections inside this FMU
    _add_fmu_domain_subsections(doc, rgb_color)

    doc.add_paragraph("{%p if fmu.domain_notes %}")
    p_dom = doc.add_paragraph()
    r_dom = p_dom.add_run("FMU Domain Summary: ")
    r_dom.bold = True
    p_dom.add_run("{{ fmu.domain_notes }}")
    doc.add_paragraph("{%p endif %}")

    # Per-FMU summary metrics table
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
    _add_h1(doc, "Appendix — Methods, Preliminary Results & Summary Tables", accent_rgb)
    doc.add_paragraph("{{ appendix_methods }}")

    doc.save(str(out_path))
    return out_path


def _add_text_slot(doc: Any, var: str, hint: str) -> None:
    """Paragraph showing ``var`` from the context, or a bracketed note of what to write."""
    doc.add_paragraph(f"{{{{ {var} or '[{hint}]' }}}}")


def _add_table_slot(doc: Any, var: str, caption_var: str | None = None) -> None:
    """A table from the context (DataFrame under ``var``; see ``render_docx_report``)."""
    doc.add_paragraph(f"{{%p if {var} %}}")
    if caption_var:
        p = doc.add_paragraph()
        r = p.add_run(f"{{{{ {caption_var} }}}}")
        r.bold = True
    doc.add_paragraph(f"{{{{ {var} }}}}")
    doc.add_paragraph("{%p endif %}")


def _add_fig_list(doc: Any, var: str, rgb_color: Any) -> None:
    """Every figure in a list of ``{"image_fig": path, "caption": text}`` dicts."""
    doc.add_paragraph(f"{{%p for f in {var} %}}")
    _add_fig(doc, "{{ f.image_fig }}", "{{ f.caption }}", rgb_color)
    doc.add_paragraph("{%p endfor %}")


def _add_toc(doc: Any) -> None:
    """A Word table-of-contents field (Word fills it when fields are updated)."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    run = doc.add_paragraph().add_run()
    parts = [
        ("w:fldChar", {"w:fldCharType": "begin"}, None),
        ("w:instrText", {"xml:space": "preserve"}, 'TOC \\o "1-3" \\h \\z \\u'),
        ("w:fldChar", {"w:fldCharType": "separate"}, None),
        ("w:t", {}, "Right-click and choose Update Field to build the table of contents."),
        ("w:fldChar", {"w:fldCharType": "end"}, None),
    ]
    for tag, attrs, text in parts:
        el = OxmlElement(tag)
        for k, v in attrs.items():
            el.set(qn(k), v)
        if text is not None:
            el.text = text
        run._r.append(el)


# Water-body chapters drawn the same way, not split by FMU: (number, key, heading, what).
ONE_PLAN_WATER_BODY_SECTIONS: list[tuple[int, str, str, str]] = [
    (4, "lakes", "Lakes", "lake"),
    (5, "estuaries", "Estuaries", "estuary"),
    (6, "coastal", "Coastal and Beach Sites", "coastal / beach"),
]


def create_one_plan_report_template(
    output_path: str | Path,
    *,
    config: str | Path | Config | None = None,
) -> Path:
    """Create the Horizons One Plan water quality report Word (``.docx``) template.

    Headings, a bracketed note of what to write wherever text is expected (filled
    instead when the context has that key), and slots for figures (``*_fig`` /
    ``*_caption``) and tables (``*_table``) that :func:`build_one_plan_report` fills.
    Figures and tables that are not supplied are left out.

    Layout:
      - Cover, Contents, **Abstract** (``abstract``), **Executive Summary**
        (``executive_summary``, ``key_findings``, ``headline_table``).
      - **1 Methods**: ``methods_network``, ``methods_targets``, ``methods_data``,
        ``methods_sufficiency`` (+ ``data_sufficiency_notes``), ``methods_fmu``,
        ``methods_limitations``.
      - **2 Data Summary**: ``data_summary_text``; ``network_table``,
        ``sites_by_fmu_table``, ``sites_by_period_table``; ``network_map_fig``,
        ``data_status_fig``.
      - **3 Regional Results**: ``regional_text``; ``domain_overview_fig``,
        ``domain_change_fig``, ``ranking_fig``, ``site_map_fig``.
      - **4 Lakes / 5 Estuaries / 6 Coastal and Beach Sites** (region-wide, not by FMU):
        ``<key>_text``; ``<key>_fig`` (criteria met), ``<key>_matrix_fig`` (site ×
        criterion), ``<key>_change_fig`` (by period); keys ``lakes``, ``estuaries``,
        ``coastal``.
      - **7 Rivers**: ``rivers_text``; ``rivers_fig`` (SoE and impact side by side),
        ``rivers_fmu_fig``, ``rivers_ranking_fig``, ``rivers_change_fig``; then one
        sub-chapter per FMU (``fmus``: ``name``, ``summary``, ``commentary``,
        ``card_fig``, ``bar_fig``, ``ranking_fig``, ``map_fig``, ``site_figs``,
        ``soe_text``, ``soe_figs``, ``impact_text``, ``impact_figs``; ``*_figs`` are
        lists of ``{"image_fig": path, "caption": text}``).
      - **8 Above and Below Discharges**: ``stp_text``; ``stp_matrix_fig``,
        ``stp_summary_table``; ``discharges_text``; ``discharge_card_fig``.
      - **9 Conclusions** (``conclusions``, ``recommendations``), **References**
        (``references``).
      - **Appendices**: A sites (``appendix_sites_table``), B criteria
        (``appendix_criteria_table``), C results by site (``appendix_results_table``),
        D above / below discharge results (``appendix_pairs_table``), E discharge
        consent results (``appendix_discharge_table``), F data checks
        (``appendix_qa_table``, ``data_sufficiency_notes``).

    Returns:
        Resolved :class:`pathlib.Path` to the written ``.docx`` template.
    """
    cfg = ensure_config(config or "horizons_one_plan")
    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    doc, xml_helpers, accent_rgb, _, rgb_color = _setup_a4_document(
        cfg,
        header_text="{{ report_title }} | {{ reporting_period }}",
        footer_text="One Plan Water Quality Report — {{ region_name }} | {{ author }}",
    )
    _add_cover_page(
        doc,
        banner_hex="#1b365d",
        badge_text="Horizons Regional Council — One Plan (Schedule E) Water Quality",
        xml_helpers=xml_helpers,
        accent_rgb=accent_rgb,
        rgb_color=rgb_color,
    )
    fig = _add_opt_fig

    # Front matter
    _add_h1(doc, "Contents", accent_rgb)
    _add_toc(doc)
    doc.add_page_break()
    _add_h1(doc, "Abstract", accent_rgb)
    _add_text_slot(doc, "abstract", "Abstract: a short summary of purpose, methods and results")
    _add_h1(doc, "Executive Summary", accent_rgb)
    _add_text_slot(doc, "executive_summary", "Executive summary")
    _add_h2(doc, "Key Findings", rgb_color)
    doc.add_paragraph("{%p for item in key_findings %}")
    doc.add_paragraph(style="List Bullet").add_run("{{ item }}")
    doc.add_paragraph("{%p endfor %}")
    _add_table_slot(doc, "headline_table", "headline_caption")
    doc.add_page_break()

    # 1 Methods
    _add_h1(doc, "1. Methods", accent_rgb)
    _add_text_slot(doc, "methods_intro", "Methods: overview of how the assessment was done")
    for num, var, heading, hint in [
        (
            "1.1",
            "methods_network",
            "Monitoring Network and Site Types",
            "Monitoring sites: rivers (State of Environment and impact sites), lakes, "
            "estuaries and coastal / beach sites; how sites were chosen",
        ),
        (
            "1.2",
            "methods_targets",
            "One Plan Water Quality Targets",
            "One Plan Schedule E targets: water management subzones, criteria and statistics",
        ),
        (
            "1.3",
            "methods_data",
            "Data and Assessment Periods",
            "Data sources, sampling, laboratory methods and the five-year assessment periods",
        ),
        (
            "1.4",
            "methods_sufficiency",
            "Data Sufficiency and Results Counted",
            "Minimum sample numbers, Final / Interim / Insufficient results and flow records",
        ),
        (
            "1.5",
            "methods_fmu",
            "Freshwater Management Units",
            "FMU boundaries and how sites were assigned to FMUs",
        ),
        ("1.6", "methods_limitations", "Limitations", "Limitations of the assessment"),
    ]:
        _add_h2(doc, f"{num} {heading}", rgb_color)
        _add_text_slot(doc, var, hint)
        if var == "methods_sufficiency":
            doc.add_paragraph("{{ data_sufficiency_notes }}")
    doc.add_page_break()

    # 2 Data summary
    _add_h1(doc, "2. Data Summary", accent_rgb)
    _add_text_slot(doc, "data_summary_text", "Data summary: sites, criteria and results assessed")
    _add_table_slot(doc, "network_table", "network_caption")
    _add_table_slot(doc, "sites_by_fmu_table", "sites_by_fmu_caption")
    _add_table_slot(doc, "sites_by_period_table", "sites_by_period_caption")
    fig(doc, "network_map_fig", "network_map_caption", rgb_color)
    fig(doc, "data_status_fig", "data_status_caption", rgb_color)
    doc.add_page_break()

    # 3 Regional results
    _add_h1(doc, "3. Regional Results", accent_rgb)
    _add_text_slot(doc, "regional_text", "Regional results: the main patterns across the region")
    fig(doc, "domain_overview_fig", "domain_overview_caption", rgb_color)
    fig(doc, "domain_change_fig", "domain_change_caption", rgb_color)
    fig(doc, "ranking_fig", "ranking_caption", rgb_color)
    fig(doc, "site_map_fig", "site_map_caption", rgb_color)
    doc.add_page_break()

    # 4-6 Lakes, estuaries, coastal (region-wide, not by FMU)
    for num, key, heading, what in ONE_PLAN_WATER_BODY_SECTIONS:
        _add_h1(doc, f"{num}. {heading}", accent_rgb)
        _add_text_slot(doc, f"{key}_text", f"Results for {what} sites")
        for slot in ("fig", "matrix_fig", "change_fig"):
            base = f"{key}_{slot}"
            fig(doc, base, base.replace("_fig", "") + "_caption", rgb_color)
        doc.add_page_break()

    # 7 Rivers, by FMU, SoE and impact sites within each
    _add_h1(doc, "7. Rivers", accent_rgb)
    _add_text_slot(
        doc,
        "rivers_text",
        "River results across the region: State of Environment (SoE) and impact sites",
    )
    for base in ("rivers", "rivers_fmu", "rivers_ranking", "rivers_change"):
        fig(doc, f"{base}_fig", f"{base}_caption", rgb_color)
    doc.add_paragraph("{%p for fmu in fmus %}")
    _add_h2(doc, "7.{{ loop.index }} {{ fmu.name }} FMU", rgb_color)
    doc.add_paragraph("{%p if fmu.summary %}")
    doc.add_paragraph("{{ fmu.summary }}")
    doc.add_paragraph("{%p endif %}")
    doc.add_paragraph("{{ fmu.commentary or '[River results for this FMU]' }}")
    for key in ("card", "bar", "ranking", "map"):
        fig(doc, f"fmu.{key}_fig", f"fmu.{key}_caption", rgb_color)
    _add_fig_list(doc, "fmu.site_figs or []", rgb_color)
    for sub, label, hint in (
        ("soe", "State of Environment (SoE) Sites", "Results at SoE sites in this FMU"),
        ("impact", "Impact Sites", "Results at impact sites below discharges in this FMU"),
    ):
        doc.add_paragraph(f"{{%p if fmu.{sub}_figs or fmu.{sub}_text %}}")
        _add_h3(doc, f"7.{{{{ loop.index }}}}.{1 if sub == 'soe' else 2} {label}", rgb_color)
        doc.add_paragraph(f"{{{{ fmu.{sub}_text or '[{hint}]' }}}}")
        _add_fig_list(doc, f"fmu.{sub}_figs or []", rgb_color)
        doc.add_paragraph("{%p endif %}")
    doc.add_paragraph("{%p endfor %}")
    doc.add_page_break()

    # 8 Above and below discharges
    _add_h1(doc, "8. Above and Below Discharges", accent_rgb)
    _add_text_slot(
        doc, "stp_text", "Sites above and below wastewater treatment plants and other discharges"
    )
    _add_h2(doc, "8.1 Upstream and Downstream Sites", rgb_color)
    _add_text_slot(doc, "stp_pairs_text", "How results change from above to below each discharge")
    fig(doc, "stp_matrix_fig", "stp_matrix_caption", rgb_color)
    _add_table_slot(doc, "stp_summary_table", "stp_summary_caption")
    _add_h2(doc, "8.2 Discharge Consent Conditions", rgb_color)
    _add_text_slot(
        doc, "discharges_text", "Results against the consent conditions for each discharge"
    )
    fig(doc, "discharge_card_fig", "discharge_card_caption", rgb_color)
    doc.add_page_break()

    # 9 Conclusions
    _add_h1(doc, "9. Conclusions", accent_rgb)
    _add_text_slot(doc, "conclusions", "Conclusions")
    _add_h2(doc, "9.1 Recommendations", rgb_color)
    _add_text_slot(doc, "recommendations", "Recommendations")
    _add_h1(doc, "References", accent_rgb)
    _add_text_slot(doc, "references", "References")
    doc.add_page_break()

    # Appendices
    for letter, key, heading, hint in [
        ("A", "appendix_sites", "Monitoring Sites", "Sites, their type, status and FMU"),
        ("B", "appendix_criteria", "One Plan Criteria Assessed", "Criteria and their limits"),
        ("C", "appendix_results", "Results by Site", "Every result against its limit"),
        ("D", "appendix_pairs", "Results Above and Below Discharges", "Paired results"),
        ("E", "appendix_discharge", "Discharge Consent Results", "Consent condition results"),
        ("F", "appendix_qa", "Data Checks", "Data checks and notes"),
    ]:
        _add_h1(doc, f"Appendix {letter}: {heading}", accent_rgb)
        _add_text_slot(doc, f"{key}_text", hint)
        _add_table_slot(doc, f"{key}_table")
        if letter == "F":
            doc.add_paragraph("{{ data_sufficiency_notes }}")
        if letter != "F":
            doc.add_page_break()

    doc.save(str(out_path))
    return out_path
