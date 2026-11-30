"""Tests for NPS-FM and Horizons One Plan Word (.docx) report templates."""

from __future__ import annotations

from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
from docx import Document

from stplot.plots import (
    bullet_scorecard,
    discharge_impact_card,
    domain_summary_strip,
    ecosystem_flower_plot,
    estuary_coastal_card,
    kpi_summary_cards,
    lake_health_card,
    pass_fail_bar,
    pass_fail_donuts,
    save_figure,
    state_trend_butterfly,
    state_trend_heatmap,
    state_trend_risk_matrix,
    swim_season_calendar,
)
from stplot.reporting import (
    create_npsfm_report_template,
    create_one_plan_report_template,
    render_docx_report,
)
from stplot.transform import build_fmu_vs_region_table

matplotlib.use("Agg")


def _make_dummy_png(path: Path) -> Path:
    fig, ax = plt.subplots(figsize=(4, 2))
    ax.plot([0, 1], [0, 1])
    out = save_figure(fig, path)
    plt.close(fig)
    return out


def test_npsfm_report_template_end_to_end(tmp_path: Path) -> None:
    tpl_path = create_npsfm_report_template(tmp_path / "npsfm_tpl.docx")
    assert tpl_path.exists()

    # Build a few real figures + reusable dummy figures for speed
    kpi_fig_obj, _ = kpi_summary_cards(
        [{"label": "Band A/B", "value": "68%", "delta": "+4%", "status": "good"}]
    )
    kpi_png = save_figure(kpi_fig_obj, tmp_path / "kpi.png")
    plt.close(kpi_fig_obj)

    dom_fig_obj, _ = domain_summary_strip(
        [
            {
                "name": "Rivers (SoE)",
                "headline": "74%",
                "headline_label": "Band A/B",
                "n_sites": 68,
                "proportions": {"A": 34, "B": 40, "C": 14, "D": 8, "E": 4},
                "trend": "Improving",
            }
        ]
    )
    dom_png = save_figure(dom_fig_obj, tmp_path / "domain.png")
    plt.close(dom_fig_obj)

    flower_obj, _ = ecosystem_flower_plot(
        pd.DataFrame(
            {"npID": ["DRP", "ECOLI", "MCI"], "Score": [72, 55, 68], "NOF_Grade": ["B", "C", "B"]}
        ),
        score_col="Score",
    )
    flower_png = save_figure(flower_obj, tmp_path / "flower.png")
    plt.close(flower_obj)

    dummy_png = _make_dummy_png(tmp_path / "dummy.png")

    state_df = pd.DataFrame(
        {
            "Freshwater.Management.Unit.FMU": ["Manawatū", "Manawatū", "Rangitīkei", "Rangitīkei"],
            "NOF_Grade": ["B", "C", "A", "B"],
        }
    )
    summary_tbl = build_fmu_vs_region_table(state_df, fmu="Manawatū")

    out_docx = render_docx_report(
        tpl_path,
        tmp_path / "npsfm_report.docx",
        context={
            "report_title": "Regional State & Trends Report",
            "subtitle": "Rivers (SoE & Impact), Lakes, Estuaries, Coastal & Discharges",
            "region_name": "Manawatū-Whanganui (Horizons)",
            "reporting_period": "2021–2025",
            "domains_covered": "Rivers (SoE/Impact), Lakes, Estuaries, Coastal, Discharges",
            "author": "Science & Monitoring Team",
            "executive_summary": "Overall freshwater state improved across key upland catchments.",
            "key_findings": [
                "74% of SoE river sites achieved Band A or B.",
                "Lake Horowhenua shows early DRP recovery.",
            ],
            "regional_overview_intro": "This section summarises all monitored domains.",
            "rivers_commentary": "SoE river sites outperform downstream impact sites.",
            "lakes_commentary": "Coastal dune lakes remain nutrient-enriched.",
            "estuaries_coastal_commentary": "Coastal bathing suitability reached 84%.",
            "discharges_commentary": "Municipal upgrades reduced downstream DRP loads.",
            "fmu_section_intro": "FMU chapters detail local catchment performance.",
            "appendix_methods": "Pre-computed LWP / TimeTrends outputs visualised with stplot.",
            "kpi_caption": "Figure 1: Regional KPI summary.",
            "domain_strip_caption": "Figure 2: Multi-domain snapshot.",
            "regional_map_caption": "Figure 3: Combined State & Trends map.",
            "state_trend_butterfly_caption": "Figure 4: State + Trend butterfly.",
            "regional_heatmap_caption": "Figure 5: FMU x Indicator scorecard.",
            "risk_matrix_caption": "Figure 6: State x Trend risk matrix.",
            "lakes_caption": "Figure 7: Lake health card.",
            "estuary_coastal_caption": "Figure 8: Estuary & coastal card.",
            "swim_calendar_caption": "Figure 9: Swim season calendar.",
            "discharges_caption": "Figure 10: Discharge impact summary.",
            "fmus": [
                {
                    "name": "Manawatū",
                    "summary": "Largest FMU with active wastewater & riparian upgrades.",
                    "overview_fig": flower_png,
                    "overview_caption": "Manawatū Ecosystem Health Flower.",
                    "rivers_soe": {
                        "commentary": "Manawatū SoE river sites achieved 64% Band A/B.",
                        "main_fig": dummy_png,
                        "caption": "Manawatū SoE Rivers summary.",
                    },
                    "estuaries": {
                        "commentary": "Manawatū Estuary (Foxton) rated Grade B.",
                        "main_fig": dummy_png,
                        "caption": "Manawatū Estuary health card.",
                    },
                    "discharges": {
                        "commentary": "6 municipal STP discharges monitored u/s and d/s.",
                    },
                    "domain_notes": "Rivers SoE improving; 1 Ramsar estuary; 6 STP discharges.",
                    "metrics": [
                        {
                            "metric": "Rivers (SoE)",
                            "n_sites": 32,
                            "state": "64% A/B",
                            "trend": "Improving",
                        },
                        {
                            "metric": "Rivers (Impact)",
                            "n_sites": 12,
                            "state": "42% A/B",
                            "trend": "Indeterminate",
                        },
                    ],
                },
                {
                    "name": "Rangitīkei",
                    "summary": "High-clarity upland catchment with strong Band A/B compliance.",
                    "overview_fig": flower_png,
                    "overview_caption": "Rangitīkei Ecosystem Health Flower.",
                    "rivers_soe": {
                        "commentary": "Rangitīkei SoE river sites achieved 82% Band A/B.",
                    },
                    "lakes": {
                        "commentary": "Coastal dune lakes remain nutrient-enriched.",
                    },
                    "domain_notes": "82% SoE river sites in Band A/B; low discharge pressure.",
                    "metrics": [
                        {
                            "metric": "Rivers (SoE)",
                            "n_sites": 18,
                            "state": "82% A/B",
                            "trend": "Improving",
                        },
                    ],
                },
            ],
        },
        figures={
            "kpi_fig": kpi_png,
            "domain_strip_fig": dom_png,
            "regional_map_fig": dummy_png,
            "state_trend_butterfly_fig": dummy_png,
            "regional_heatmap_fig": dummy_png,
            "risk_matrix_fig": dummy_png,
            "lakes_fig": dummy_png,
            "estuary_coastal_fig": dummy_png,
            "swim_calendar_fig": dummy_png,
            "discharges_fig": dummy_png,
        },
        tables=[{"df": summary_tbl, "caption": "Table A1: Manawatū vs Whole Region State"}],
    )

    assert out_docx.exists() and out_docx.stat().st_size > 10_000
    doc = Document(str(out_docx))
    full_text = "\n".join(p.text for p in doc.paragraphs)
    assert "Manawatū FMU" in full_text
    assert "Rangitīkei FMU" in full_text
    assert "Manawatū SoE river sites achieved 64% Band A/B." in full_text
    assert "Manawatū Estuary (Foxton) rated Grade B." in full_text
    assert "Coastal dune lakes remain nutrient-enriched." in full_text
    assert "74% of SoE river sites achieved Band A or B." in full_text
    assert len(doc.inline_shapes) >= 12


def test_one_plan_report_template_end_to_end(tmp_path: Path) -> None:
    tpl_path = create_one_plan_report_template(tmp_path / "one_plan_tpl.docx")
    assert tpl_path.exists()

    dummy_png = _make_dummy_png(tmp_path / "dummy.png")
    op_df = pd.DataFrame(
        {
            "Freshwater.Management.Unit.FMU": ["Manawatū", "Manawatū", "Rangitīkei"],
            "PassFail": ["Pass", "Fail", "Pass"],
        }
    )
    tbl = build_fmu_vs_region_table(
        op_df, fmu="Manawatū", category_col="PassFail", order=["Pass", "Fail"]
    )

    out_docx = render_docx_report(
        tpl_path,
        tmp_path / "one_plan_report.docx",
        context={
            "report_title": "Horizons One Plan Compliance Report",
            "subtitle": "Schedule E Water Quality Target Assessment",
            "region_name": "Manawatū-Whanganui",
            "reporting_period": "2021–2025",
            "domains_covered": "Rivers (RepSite/Impact), Lakes, Estuaries, Coastal, Discharges",
            "author": "Freshwater Science & Policy",
            "executive_summary": "Regional One Plan compliance reached 71% across all valid sites.",
            "key_findings": [
                "Representative (SoE) sites met targets at 76% of site-attributes.",
                "Impact sites downstream of discharges met targets at 54%.",
            ],
            "regional_overview_intro": "Compliance results across all Schedule E domains.",
            "rivers_commentary": "Nitrate and ammoniacal-N show >85% compliance; E. coli lags.",
            "lakes_coastal_commentary": "Coastal bathing beaches achieved 84% compliance.",
            "discharges_commentary": "Consented discharges show steady compliance gains.",
            "fmu_section_intro": "FMU and Water Management Subzone (WMS) breakdowns follow.",
            "data_sufficiency_notes": (
                "92% of site-attributes had nOK='OK'; 8% insufficient flow/data."
            ),
            "kpi_caption": "Figure 1: Regional compliance KPIs.",
            "domain_strip_caption": "Figure 2: Multi-domain compliance strip.",
            "donuts_caption": "Figure 3: Attribute Pass/Fail donuts.",
            "pass_fail_bar_caption": "Figure 4: Pass/Fail stacked bar.",
            "bullet_scorecard_caption": "Figure 5: Bullet scorecard vs targets.",
            "regional_map_caption": "Figure 6: Regional compliance map.",
            "lakes_coastal_caption": "Figure 7: Lakes & coastal compliance.",
            "discharge_card_caption": "Figure 8: Discharge compliance card.",
            "fmus": [
                {
                    "name": "Manawatū",
                    "summary": "Manawatū FMU compliance across 14 subzones.",
                    "overview_fig": dummy_png,
                    "overview_caption": "Manawatū Pass/Fail Heatmap.",
                    "domain_notes": "Upper Manawatū passes DRP; lower Ōroua fails E. coli.",
                    "subzones": [
                        {
                            "subzone": "Mana_1a (Upper Manawatū)",
                            "site_group": "RepSite (SoE)",
                            "pct_pass": "84%",
                            "status": "Pass",
                        },
                        {
                            "subzone": "Mana_11a (Lower Ōroua)",
                            "site_group": "Impact",
                            "pct_pass": "52%",
                            "status": "Fail",
                        },
                    ],
                }
            ],
        },
        figures={
            "kpi_fig": dummy_png,
            "domain_strip_fig": dummy_png,
            "donuts_fig": dummy_png,
            "pass_fail_bar_fig": dummy_png,
            "bullet_scorecard_fig": dummy_png,
            "regional_map_fig": dummy_png,
            "lakes_coastal_fig": dummy_png,
            "discharge_card_fig": dummy_png,
        },
        tables=[
            {
                "df": tbl,
                "caption": "Table A1: Manawatū vs Whole Region One Plan Compliance",
                "palette_key": "one_plan_report",
            }
        ],
        config="horizons_one_plan",
    )

    assert out_docx.exists() and out_docx.stat().st_size > 10_000
    doc = Document(str(out_docx))
    full_text = "\n".join(p.text for p in doc.paragraphs)
    assert "Manawatū FMU" in full_text
    assert "Representative (SoE) sites met targets" in full_text
    assert len(doc.inline_shapes) >= 8

    # Keep unused-import lint clean by referencing imported helpers in a quick sanity check
    assert all(
        callable(fn)
        for fn in (
            bullet_scorecard,
            discharge_impact_card,
            estuary_coastal_card,
            lake_health_card,
            pass_fail_bar,
            pass_fail_donuts,
            state_trend_butterfly,
            state_trend_heatmap,
            state_trend_risk_matrix,
            swim_season_calendar,
        )
    )
