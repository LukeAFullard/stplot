"""Production Word (.docx) report templates for NPS-FM and Horizons One Plan reporting."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from stplot.config import Config, ensure_config
from stplot.reporting.word import (
    _contrast_rgb,
    _import_docx,
    _rgb,
    _set_cell_shading,
    apply_document_styles,
)


def _add_page_field(paragraph: Any, size: Any, color: Any) -> None:
    """Append a Word PAGE field (the page number) to ``paragraph``."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    for tag, attrs, text in (
        ("w:fldChar", {"w:fldCharType": "begin"}, None),
        ("w:instrText", {"xml:space": "preserve"}, "PAGE"),
        ("w:fldChar", {"w:fldCharType": "separate"}, None),
        ("w:t", {}, "1"),
        ("w:fldChar", {"w:fldCharType": "end"}, None),
    ):
        run = paragraph.add_run()
        run.font.size = size
        run.font.color.rgb = color
        el = OxmlElement(tag)
        for k, v in attrs.items():
            el.set(qn(k), v)
        if text is not None:
            el.text = text
        run._r.append(el)


def _set_cell_margins(
    cell: Any,
    xml_helpers: tuple[Any, Any],
    *,
    top_mm: float,
    bottom_mm: float,
    left_mm: float,
    right_mm: float,
) -> None:
    """Inner padding of one table cell (``w:tcMar``, in twentieths of a point)."""
    oxml_element, qn = xml_helpers
    tc_pr = cell._tc.get_or_add_tcPr()
    mar = oxml_element("w:tcMar")
    for side, mm in (
        ("top", top_mm),
        ("bottom", bottom_mm),
        ("left", left_mm),
        ("right", right_mm),
    ):
        el = oxml_element(f"w:{side}")
        el.set(qn("w:w"), str(round(mm / 25.4 * 1440)))
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    tc_pr.append(mar)


def _setup_a4_document(
    cfg: Config,
    header_text: str,
    footer_text: str,
) -> tuple[Any, Any]:
    """A4 python-docx Document: margins, header / footer (with page number when
    ``document.page_numbers``) and the built-in styles from ``config.document``."""
    Document, xml_helpers, Mm, _ = _import_docx()
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt

    d = cfg.document
    doc = Document()
    apply_document_styles(doc, cfg)
    size = Pt(d.header_footer_size)
    color = _rgb(d.caption_color)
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
        h_run.font.size = size
        h_run.font.color.rgb = color

        ftr_p = section.footer.paragraphs[0]
        ftr_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        f_run = ftr_p.add_run(footer_text)
        f_run.font.size = size
        f_run.font.color.rgb = color
        if d.page_numbers:
            sep = ftr_p.add_run("   |   Page ")
            sep.font.size = size
            sep.font.color.rgb = color
            _add_page_field(ftr_p, size, color)
    return doc, xml_helpers


def _add_cover_page(
    doc: Any,
    cfg: Config,
    *,
    badge_text: str,
    xml_helpers: tuple[Any, Any],
    banner_hex: str | None = None,
) -> None:
    """Cover page from ``config.document.cover_style``.

    ``"banner"``: a coloured title banner (``banner_hex`` or ``document.cover_color``)
    and a metadata table. ``"plain"``: logo, title, purpose, reporting period and author
    on white. Both start with an optional logo (``cover_logo_fig`` in the context, which
    :func:`build_one_plan_report` fills from ``document.logo_path``), on a band of
    ``document.logo_background`` when both are set (no empty band without a logo).
    """
    from docx.shared import Pt

    d = cfg.document
    if d.logo_background and str(d.logo_path or "").strip():
        # Logo on a full-width band (for a logo made for dark backgrounds), with
        # clear space around it.
        band = doc.add_table(rows=1, cols=1)
        cell = band.rows[0].cells[0]
        _set_cell_shading(cell, d.logo_background, xml_helpers)
        _set_cell_margins(cell, xml_helpers, top_mm=9, bottom_mm=9, left_mm=9, right_mm=9)
        cell.paragraphs[0].add_run("{% if cover_logo_fig %}{{ cover_logo_fig }}{% endif %}")
    else:
        doc.add_paragraph("{%p if cover_logo_fig %}")
        doc.add_paragraph().add_run("{{ cover_logo_fig }}")
        doc.add_paragraph("{%p endif %}")

    if str(d.cover_style).lower() == "plain":
        badge = doc.add_paragraph()
        badge.paragraph_format.space_before = Pt(36)
        r_badge = badge.add_run(badge_text)
        r_badge.font.size = Pt(d.intro_size)
        r_badge.font.color.rgb = _rgb(d.heading_color)
        title = doc.add_paragraph("{{ report_title }}", style="Title")
        title.paragraph_format.space_before = Pt(18)
        doc.add_paragraph("{{ subtitle }}", style="Subtitle")
        meta_rows = [
            ("Region", "{{ region_name }}"),
            ("Reporting period", "{{ reporting_period }}"),
            ("Domains covered", "{{ domains_covered }}"),
            ("Prepared by", "{{ author }}"),
        ]
        first = True
        for k, v in meta_rows:
            p = doc.add_paragraph()
            if first:
                p.paragraph_format.space_before = Pt(24)
                first = False
            rk = p.add_run(f"{k}: ")
            rk.bold = True
            rk.font.color.rgb = _rgb(d.heading_color)
            p.add_run(v)
    else:
        banner_tbl = doc.add_table(rows=1, cols=1)
        banner_cell = banner_tbl.rows[0].cells[0]
        fill = banner_hex or d.cover_color
        _set_cell_shading(banner_cell, fill, xml_helpers)
        on_fill = "#{:02x}{:02x}{:02x}".format(*_contrast_rgb(fill))

        bp1 = banner_cell.paragraphs[0]
        bp1.paragraph_format.space_before = Pt(14)
        bp1.paragraph_format.space_after = Pt(4)
        r_badge = bp1.add_run(badge_text.upper())
        r_badge.bold = True
        r_badge.font.size = Pt(9.5)
        r_badge.font.color.rgb = _rgb(on_fill)

        bp2 = banner_cell.add_paragraph()
        bp2.paragraph_format.space_before = Pt(4)
        bp2.paragraph_format.space_after = Pt(6)
        r_title = bp2.add_run("{{ report_title }}")
        r_title.bold = True
        r_title.font.size = Pt(d.title_size)
        r_title.font.color.rgb = _rgb(on_fill)

        bp3 = banner_cell.add_paragraph()
        bp3.paragraph_format.space_before = Pt(0)
        bp3.paragraph_format.space_after = Pt(14)
        r_sub = bp3.add_run("{{ subtitle }}")
        r_sub.font.size = Pt(d.intro_size)
        r_sub.font.color.rgb = _rgb(on_fill)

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
                run.font.color.rgb = _rgb(d.heading_color)

    p_cov = doc.add_paragraph()
    p_cov.paragraph_format.space_before = Pt(18)
    p_cov.add_run("{% if cover_fig %}{{ cover_fig }}{% endif %}")

    doc.add_page_break()


def _add_h1(doc: Any, text: str) -> None:
    doc.add_heading(text, level=1)


def _add_h2(doc: Any, text: str) -> None:
    doc.add_heading(text, level=2)


def _add_h3(doc: Any, text: str) -> None:
    doc.add_heading(text, level=3)


def _add_fig(doc: Any, fig_expr: str, cap_expr: str) -> None:
    """Picture paragraph, then its caption in the Word ``Caption`` style."""
    from docx.shared import Pt

    p_img = doc.add_paragraph()
    p_img.alignment = doc.styles["Caption"].paragraph_format.alignment
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run(fig_expr)
    doc.add_paragraph(cap_expr, style="Caption")


def _add_opt_fig(doc: Any, var_name: str, cap_var: str) -> None:
    """Insert a figure + caption block only when ``var_name`` is truthy in the render context."""
    doc.add_paragraph(f"{{%p if {var_name} %}}")
    _add_fig(doc, f"{{{{ {var_name} }}}}", f"{{{{ {cap_var} }}}}")
    doc.add_paragraph("{%p endif %}")


_FMU_DOMAINS: list[tuple[str, str]] = [
    ("rivers_soe", "Rivers — State of Environment (SoE / RepSite)"),
    ("rivers_impact", "Rivers — Impact Sites"),
    ("lakes", "Lakes"),
    ("estuaries", "Estuaries"),
    ("coastal", "Coastal & Recreational Bathing"),
    ("discharges", "Consented Point-Source Discharges"),
]


def _add_fmu_domain_subsections(doc: Any) -> None:
    """Add conditional per-domain subsections inside an FMU loop (omitted if not present)."""
    for key, label in _FMU_DOMAINS:
        doc.add_paragraph(f"{{%p if fmu.{key} %}}")
        _add_h3(doc, label)
        doc.add_paragraph(f"{{%p if fmu.{key}.commentary %}}")
        doc.add_paragraph(f"{{{{ fmu.{key}.commentary }}}}")
        doc.add_paragraph("{%p endif %}")
        _add_opt_fig(doc, f"fmu.{key}.main_fig", f"fmu.{key}.caption")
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

    doc, xml_helpers = _setup_a4_document(
        cfg,
        header_text="{{ report_title }} | {{ reporting_period }}",
        footer_text="NPS-FM State & Trends Report — {{ region_name }} | {{ author }}",
    )

    _add_cover_page(
        doc,
        cfg,
        banner_hex="#005f83",
        badge_text="National Policy Statement for Freshwater Management (NPS-FM)",
        xml_helpers=xml_helpers,
    )

    # Executive Summary
    _add_h1(doc, "Executive Summary")
    doc.add_paragraph("{{ executive_summary }}")
    _add_opt_fig(doc, "kpi_fig", "kpi_caption")
    _add_opt_fig(doc, "domain_strip_fig", "domain_strip_caption")

    _add_h2(doc, "Key Regional Findings")
    doc.add_paragraph("{%p for item in key_findings %}")
    p_b = doc.add_paragraph(style="List Bullet")
    p_b.add_run("{{ item }}")
    doc.add_paragraph("{%p endfor %}")
    doc.add_page_break()

    # Section 1: Regional Overview split cleanly by Domain
    _add_h1(doc, "1. Regional Overview — By Environmental Domain")
    doc.add_paragraph("{{ regional_overview_intro }}")

    _add_h2(doc, "1.1 Rivers — State of Environment (SoE / RepSite)")
    doc.add_paragraph("{{ rivers_soe_commentary or rivers_commentary }}")
    _add_opt_fig(doc, "regional_map_fig", "regional_map_caption")
    _add_opt_fig(doc, "state_trend_butterfly_fig", "state_trend_butterfly_caption")
    _add_opt_fig(doc, "regional_heatmap_fig", "regional_heatmap_caption")
    _add_opt_fig(doc, "risk_matrix_fig", "risk_matrix_caption")

    doc.add_paragraph("{%p if rivers_impact_commentary or rivers_impact_fig %}")
    _add_h2(doc, "1.2 Rivers — Impact Sites")
    doc.add_paragraph("{{ rivers_impact_commentary }}")
    _add_opt_fig(doc, "rivers_impact_fig", "rivers_impact_caption")
    doc.add_paragraph("{%p endif %}")

    _add_h2(doc, "1.3 Lakes — Trophic Status & Attribute Grades")
    doc.add_paragraph("{{ lakes_commentary }}")
    _add_opt_fig(doc, "lakes_fig", "lakes_caption")

    _add_h2(doc, "1.4 Estuaries")
    doc.add_paragraph("{{ estuaries_commentary or estuaries_coastal_commentary }}")
    _add_opt_fig(doc, "estuary_coastal_fig", "estuary_coastal_caption")

    _add_h2(doc, "1.5 Coastal & Recreational Bathing")
    doc.add_paragraph("{{ coastal_commentary }}")
    _add_opt_fig(doc, "swim_calendar_fig", "swim_calendar_caption")

    _add_h2(doc, "1.6 Consented Point-Source Discharges")
    doc.add_paragraph("{{ discharges_commentary }}")
    _add_opt_fig(doc, "discharges_fig", "discharges_caption")

    # Section 2: FMU-by-FMU Chapters with Conditional Domain Subsections
    doc.add_page_break()
    _add_h1(doc, "2. Freshwater Management Unit (FMU) Results")
    doc.add_paragraph("{{ fmu_section_intro }}")

    doc.add_paragraph("{%p for fmu in fmus %}")
    _add_h2(doc, "2.{{ loop.index }} {{ fmu.name }} FMU")
    doc.add_paragraph("{{ fmu.summary }}")
    _add_opt_fig(doc, "fmu.overview_fig", "fmu.overview_caption")

    # Conditional per-domain subsections inside this FMU
    _add_fmu_domain_subsections(doc)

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
            run.font.color.rgb = _rgb("#ffffff")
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
    _add_h1(doc, "Appendix — Methods, Preliminary Results & Summary Tables")
    doc.add_paragraph("{{ appendix_methods }}")

    doc.save(str(out_path))
    return out_path


def _add_text_slot(doc: Any, var: str, hint: str) -> None:
    """Paragraph showing ``var`` from the context, or a bracketed note of what to write."""
    doc.add_paragraph(f"{{{{ {var} or '[{hint}]' }}}}")


def _add_table_slot(
    doc: Any, var: str, caption_var: str | None = None, *, title_row: bool = False
) -> None:
    """A table from the context (DataFrame under ``var``; see ``render_docx_report``).
    With ``title_row`` the caption is written as the table's first row instead of a
    paragraph above it (``render_docx_report`` takes it from ``<name>_caption``)."""
    doc.add_paragraph(f"{{%p if {var} %}}")
    if caption_var and not title_row:
        p = doc.add_paragraph()
        r = p.add_run(f"{{{{ {caption_var} }}}}")
        r.bold = True
    doc.add_paragraph(f"{{{{ {var} }}}}")
    doc.add_paragraph("{%p endif %}")


def _add_fig_list(doc: Any, var: str) -> None:
    """Every figure in a list of ``{"image_fig": path, "caption": text}`` dicts."""
    doc.add_paragraph(f"{{%p for f in {var} %}}")
    _add_fig(doc, "{{ f.image_fig }}", "{{ f.caption }}")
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
        (``executive_summary``, ``key_findings``, ``headline_table``, ``change_table``:
        the change since the previous period on the same sites and criteria).
      - **1 Methods**: ``methods_network``, ``methods_targets``, ``methods_data``,
        ``methods_sufficiency`` (+ ``data_sufficiency_notes``), ``methods_fmu``,
        ``methods_limitations``; 1.7 the assumptions and data rules: a plain summary
        (``data_rules_summary``, a list of sentences) when ``data_rules_in_appendix`` is
        true and the full list (``data_rules``: ``{"heading": ..., "bullets": [...]}``,
        see :func:`stplot.reporting.one_plan_data_rules`) in Appendix F, else the full
        list here; left out when both are empty.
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
      - **8 Above and Below Discharges**: ``stp_text``; ``stp_pairs_text``,
        ``stp_sites_table`` (the sites above and below each discharge),
        ``stp_matrix_fig``, ``stp_summary_table``; ``discharges_text``;
        ``discharge_card_fig``.
      - **9 Conclusions** (``conclusions``, ``recommendations``), **References**
        (``references``), **Glossary** (``glossary_table``, ``glossary_text``; left out
        without a table).
      - **Appendices**: A sites (``appendix_sites_table``), B criteria
        (``appendix_criteria_table``), C results (``appendix_results_heading``,
        ``appendix_results_text``; figures by FMU in ``appendix_results_groups``: a list
        of ``{"name": ..., "figs": [...]}``, each FMU on a new page, and / or
        ``appendix_results_table``), D above / below discharge results
        (``appendix_pairs_figs`` / ``appendix_pairs_table``), E discharge consent
        results (``appendix_discharge_figs`` / ``appendix_discharge_table``), F every
        assumption and data rule (with ``data_rules_in_appendix``), G data checks
        (``appendix_qa_table``; only when it or ``appendix_qa_text`` is given; F when there
        is no data rules appendix).
        Each FMU chapter in section 7 starts on a new page.

    Returns:
        Resolved :class:`pathlib.Path` to the written ``.docx`` template.
    """
    cfg = ensure_config(config or "horizons_one_plan")
    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    doc, xml_helpers = _setup_a4_document(
        cfg,
        header_text="{{ report_title }} | {{ reporting_period }}",
        footer_text="One Plan Water Quality Report — {{ region_name }} | {{ author }}",
    )
    _add_cover_page(
        doc,
        cfg,
        badge_text="Horizons Regional Council — One Plan (Schedule E) Water Quality",
        xml_helpers=xml_helpers,
    )
    fig = _add_opt_fig
    title_row = bool(cfg.document.table_title_row)

    # Front matter
    _add_h1(doc, "Contents")
    _add_toc(doc)
    doc.add_page_break()
    _add_h1(doc, "Abstract")
    _add_text_slot(doc, "abstract", "Abstract: a short summary of purpose, methods and results")
    _add_h1(doc, "Executive Summary")
    _add_text_slot(doc, "executive_summary", "Executive summary")
    _add_h2(doc, "Key Findings")
    doc.add_paragraph("{%p for item in key_findings %}")
    doc.add_paragraph(style="List Bullet").add_run("{{ item }}")
    doc.add_paragraph("{%p endfor %}")
    _add_table_slot(doc, "headline_table", "headline_caption", title_row=title_row)
    _add_table_slot(doc, "change_table", "change_caption", title_row=title_row)
    doc.add_page_break()

    # 1 Methods
    _add_h1(doc, "1. Methods")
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
        _add_h2(doc, f"{num} {heading}")
        _add_text_slot(doc, var, hint)
        if var == "methods_sufficiency":
            doc.add_paragraph("{{ data_sufficiency_notes }}")
    # 1.7 the assumptions and data rules (stplot.reporting.one_plan_data_rules)
    from docx.shared import Pt

    def _rules_list() -> None:
        """Every data rule: a bold heading and its bullets (``data_rules``)."""
        doc.add_paragraph("{%p for rule in data_rules %}")
        para = doc.add_paragraph()
        para.add_run("{{ rule.heading }}").bold = True
        para.paragraph_format.space_before = Pt(6)
        para.paragraph_format.keep_with_next = True
        doc.add_paragraph("{%p for item in rule.bullets %}")
        doc.add_paragraph(style="List Bullet").add_run("{{ item }}")
        doc.add_paragraph("{%p endfor %}")
        doc.add_paragraph("{%p endfor %}")

    rules_intro = (
        "{{ data_rules_intro or 'Every assumption and data rule used in this assessment, so "
        "the results can be checked or repeated. Quoted names are columns or sheets in the "
        "source workbooks.' }}"
    )
    # A plain summary here and the full list in Appendix F (``data_rules_in_appendix``), or
    # the full list here.
    doc.add_paragraph("{%p if data_rules_summary or data_rules %}")
    _add_h2(doc, "1.7 Assumptions and Data Rules")
    doc.add_paragraph("{%p if data_rules_in_appendix and data_rules_summary %}")
    doc.add_paragraph("{%p for item in data_rules_summary %}")
    doc.add_paragraph(style="List Bullet").add_run("{{ item }}")
    doc.add_paragraph("{%p endfor %}")
    doc.add_paragraph("{%p else %}")
    doc.add_paragraph(rules_intro)
    _rules_list()
    doc.add_paragraph("{%p endif %}")
    doc.add_paragraph("{%p endif %}")
    doc.add_page_break()

    # 2 Data summary
    _add_h1(doc, "2. Data Summary")
    _add_text_slot(doc, "data_summary_text", "Data summary: sites, criteria and results assessed")
    _add_table_slot(doc, "network_table", "network_caption", title_row=title_row)
    _add_table_slot(doc, "sites_by_fmu_table", "sites_by_fmu_caption", title_row=title_row)
    _add_table_slot(doc, "sites_by_period_table", "sites_by_period_caption", title_row=title_row)
    fig(doc, "network_map_fig", "network_map_caption")
    fig(doc, "data_status_fig", "data_status_caption")
    doc.add_page_break()

    # 3 Regional results
    _add_h1(doc, "3. Regional Results")
    _add_text_slot(doc, "regional_text", "Regional results: the main patterns across the region")
    fig(doc, "domain_overview_fig", "domain_overview_caption")
    fig(doc, "domain_change_fig", "domain_change_caption")
    fig(doc, "ranking_fig", "ranking_caption")
    fig(doc, "site_map_fig", "site_map_caption")
    doc.add_page_break()

    # 4-6 Lakes, estuaries, coastal (region-wide, not by FMU)
    for num, key, heading, what in ONE_PLAN_WATER_BODY_SECTIONS:
        _add_h1(doc, f"{num}. {heading}")
        _add_text_slot(doc, f"{key}_text", f"Results for {what} sites")
        for slot in ("fig", "matrix_fig", "change_fig"):
            base = f"{key}_{slot}"
            fig(doc, base, base.replace("_fig", "") + "_caption")
        doc.add_page_break()

    # 7 Rivers, by FMU, SoE and impact sites within each
    _add_h1(doc, "7. Rivers")
    _add_text_slot(
        doc,
        "rivers_text",
        "River results across the region: State of Environment (SoE) and impact sites",
    )
    for base in ("rivers", "rivers_fmu", "rivers_ranking", "rivers_change"):
        fig(doc, f"{base}_fig", f"{base}_caption")
    doc.add_paragraph("{%p for fmu in fmus %}")
    _add_h2(doc, "7.{{ loop.index }} {{ fmu.name }} FMU")
    doc.paragraphs[-1].paragraph_format.page_break_before = True  # each FMU on a new page
    doc.add_paragraph("{%p if fmu.summary %}")
    doc.add_paragraph("{{ fmu.summary }}")
    doc.add_paragraph("{%p endif %}")
    doc.add_paragraph("{{ fmu.commentary or '[River results for this FMU]' }}")
    for key in ("card", "bar", "ranking", "map"):
        fig(doc, f"fmu.{key}_fig", f"fmu.{key}_caption")
    _add_fig_list(doc, "fmu.site_figs or []")
    for sub, label, hint in (
        ("soe", "State of Environment (SoE) Sites", "Results at SoE sites in this FMU"),
        ("impact", "Impact Sites", "Results at impact sites below discharges in this FMU"),
    ):
        doc.add_paragraph(f"{{%p if fmu.{sub}_figs or fmu.{sub}_text %}}")
        _add_h3(doc, f"7.{{{{ loop.index }}}}.{1 if sub == 'soe' else 2} {label}")
        doc.add_paragraph(f"{{{{ fmu.{sub}_text or '[{hint}]' }}}}")
        _add_fig_list(doc, f"fmu.{sub}_figs or []")
        doc.add_paragraph("{%p endif %}")
    doc.add_paragraph("{%p endfor %}")
    doc.add_page_break()

    # 8 Above and below discharges
    _add_h1(doc, "8. Above and Below Discharges")
    _add_text_slot(
        doc, "stp_text", "Sites above and below wastewater treatment plants and other discharges"
    )
    _add_h2(doc, "8.1 Upstream and Downstream Sites")
    _add_text_slot(doc, "stp_pairs_text", "How results change from above to below each discharge")
    _add_table_slot(doc, "stp_sites_table", "stp_sites_caption", title_row=title_row)
    fig(doc, "stp_matrix_fig", "stp_matrix_caption")
    _add_table_slot(doc, "stp_summary_table", "stp_summary_caption", title_row=title_row)
    _add_h2(doc, "8.2 Discharge Consent Conditions")
    _add_text_slot(
        doc, "discharges_text", "Results against the consent conditions for each discharge"
    )
    fig(doc, "discharge_card_fig", "discharge_card_caption")
    doc.add_page_break()

    # 9 Conclusions
    _add_h1(doc, "9. Conclusions")
    _add_text_slot(doc, "conclusions", "Conclusions")
    _add_h2(doc, "9.1 Recommendations")
    _add_text_slot(doc, "recommendations", "Recommendations")
    _add_h1(doc, "References")
    _add_text_slot(doc, "references", "References")
    doc.add_paragraph("{%p if glossary_table %}")
    _add_h1(doc, "Glossary")
    doc.paragraphs[-1].paragraph_format.page_break_before = True
    _add_text_slot(doc, "glossary_text", "Terms and abbreviations used in this report")
    _add_table_slot(doc, "glossary_table")
    doc.add_paragraph("{%p endif %}")
    doc.add_page_break()

    # Appendices
    for letter, key, heading, hint in [
        ("A", "appendix_sites", "Monitoring Sites", "Sites, their type, status and FMU"),
        ("B", "appendix_criteria", "One Plan Criteria Assessed", "Criteria and their limits"),
    ]:
        _add_h1(doc, f"Appendix {letter}: {heading}")
        _add_text_slot(doc, f"{key}_text", hint)
        _add_table_slot(doc, f"{key}_table")
        doc.add_page_break()
    # C: figures by FMU (``appendix_results_groups``: ``name`` + ``figs``) or a table.
    _add_h1(
        doc,
        "Appendix C: {{ appendix_results_heading or 'Results by FMU and Water Quality Variable' }}",
    )
    _add_text_slot(doc, "appendix_results_text", "Every result against its limit")
    _add_table_slot(doc, "appendix_results_table")
    doc.add_paragraph("{%p for group in appendix_results_groups or [] %}")
    doc.add_paragraph("{%p if loop.first %}")
    _add_h2(doc, "{{ group.name }}")
    doc.add_paragraph("{%p else %}")
    _add_h2(doc, "{{ group.name }}")
    doc.paragraphs[-1].paragraph_format.page_break_before = True  # each FMU on a new page
    doc.add_paragraph("{%p endif %}")
    _add_fig_list(doc, "group.figs")
    doc.add_paragraph("{%p endfor %}")
    # D, E: one figure per variable / consent condition, or a table.
    for letter, key, heading, hint in [
        ("D", "appendix_pairs", "Results Above and Below Discharges", "Paired results"),
        ("E", "appendix_discharge", "Discharge Consent Results", "Consent condition results"),
    ]:
        _add_h1(doc, f"Appendix {letter}: {heading}")
        doc.paragraphs[-1].paragraph_format.page_break_before = True
        _add_text_slot(doc, f"{key}_text", hint)
        _add_table_slot(doc, f"{key}_table")
        _add_fig_list(doc, f"{key}_figs or []")
    # F: every assumption and data rule, when 1.7 gives only the summary.
    doc.add_paragraph("{%p if data_rules_in_appendix and data_rules and data_rules_summary %}")
    _add_h1(doc, "Appendix F: Assumptions and Data Rules")
    doc.paragraphs[-1].paragraph_format.page_break_before = True
    doc.add_paragraph(rules_intro)
    _rules_list()
    doc.add_paragraph("{%p endif %}")
    # G (F without the data rules appendix): data checks, only when filled in.
    doc.add_paragraph("{%p if appendix_qa_table or appendix_qa_text %}")
    _add_h1(
        doc,
        "Appendix {{ 'G' if data_rules_in_appendix and data_rules and data_rules_summary "
        "else 'F' }}: Data Checks",
    )
    doc.paragraphs[-1].paragraph_format.page_break_before = True
    _add_text_slot(doc, "appendix_qa_text", "Data checks and notes")
    _add_table_slot(doc, "appendix_qa_table")
    doc.add_paragraph("{{ data_sufficiency_notes }}")
    doc.add_paragraph("{%p endif %}")

    doc.save(str(out_path))
    return out_path
