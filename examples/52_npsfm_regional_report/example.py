"""Example 52: End-to-end NPS-FM Regional State & Trends Word (.docx) report."""
# ruff: noqa: E501

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import stplot as stp

here = Path(__file__).parent
figs_dir = here / "_generated_figs"
figs_dir.mkdir(exist_ok=True)
repo_templates = here.parent.parent / "templates"
repo_templates.mkdir(exist_ok=True)

# 1. Create reusable NPS-FM Word template
tpl_path = stp.reporting.create_npsfm_report_template(
    repo_templates / "npsfm_state_trends_report_template.docx"
)

# 2. Generate synthetic regional + FMU figures across all domains
rng = np.random.default_rng(42)

# KPI summary cards
fig, _ = stp.plots.kpi_summary_cards(
    [
        {
            "label": "Rivers (SoE) Band A/B",
            "value": "74%",
            "delta": "+5% vs 2016–20",
            "status": "good",
        },
        {"label": "Rivers (Impact) Band A/B", "value": "46%", "delta": "+2%", "status": "warn"},
        {"label": "Coastal Swim Suitability", "value": "84%", "delta": "+6%", "status": "good"},
        {
            "label": "Sites Improving (10-yr)",
            "value": "48%",
            "delta": "vs 24% degrading",
            "status": "good",
        },
    ]
)
kpi_png = stp.save_figure(fig, figs_dir / "kpi.png")
plt.close(fig)

# Multi-domain strip
fig, _ = stp.plots.domain_summary_strip(
    [
        {
            "name": "Rivers (SoE)",
            "headline": "74%",
            "headline_label": "Band A/B",
            "n_sites": 68,
            "proportions": {"A": 34, "B": 40, "C": 14, "D": 8, "E": 4},
            "trend": "Improving",
        },
        {
            "name": "Rivers (Impact)",
            "headline": "46%",
            "headline_label": "Band A/B",
            "n_sites": 24,
            "proportions": {"A": 12, "B": 34, "C": 22, "D": 20, "E": 12},
            "trend": "Indeterminate",
        },
        {
            "name": "Lakes",
            "headline": "38%",
            "headline_label": "Band A/B",
            "n_sites": 13,
            "proportions": {"A": 15, "B": 23, "C": 24, "D": 23, "E": 15},
            "trend": "Degrading",
        },
        {
            "name": "Estuaries",
            "headline": "62%",
            "headline_label": "Band A/B",
            "n_sites": 8,
            "proportions": {"A": 25, "B": 37, "C": 25, "D": 13},
            "trend": "Indeterminate",
        },
        {
            "name": "Coastal / Swim",
            "headline": "84%",
            "headline_label": "Suitable",
            "n_sites": 19,
            "proportions": {"A": 52, "B": 32, "C": 11, "D": 5},
            "trend": "Improving",
        },
        {
            "name": "Discharges",
            "headline": "67%",
            "headline_label": "Compliant",
            "n_sites": 18,
            "proportions": {"A": 22, "B": 45, "C": 17, "D": 11, "E": 5},
            "trend": "Improving",
        },
    ]
)
domain_png = stp.save_figure(fig, figs_dir / "domain_strip.png")
plt.close(fig)

# Regional rivers State + Trend dataset
rows = []
for fmu, probs in [
    ("Rangitīkei", [0.42, 0.36, 0.14, 0.06, 0.02]),
    ("Whanganui", [0.30, 0.34, 0.20, 0.12, 0.04]),
    ("Manawatū", [0.16, 0.28, 0.26, 0.20, 0.10]),
    ("Horowhenua", [0.08, 0.16, 0.28, 0.28, 0.20]),
]:
    for ind in ["DRP", "NO3", "ECOLI", "MCI", "CLAR"]:
        for _ in range(8):
            rows.append(
                {
                    "Freshwater.Management.Unit.FMU": fmu,
                    "npID": ind,
                    "NOF_Grade": str(rng.choice(["A", "B", "C", "D", "E"], p=probs)),
                    "TrendDirection": str(
                        rng.choice(
                            ["Improving", "Indeterminate", "Degrading"], p=[0.46, 0.28, 0.26]
                        )
                    ),
                    "NZTM.X": float(rng.uniform(1785000, 1865000)),
                    "NZTM.Y": float(rng.uniform(5505000, 5635000)),
                    "Percent.annual.change": float(rng.uniform(-6.0, 5.5)),
                }
            )
river_df = pd.DataFrame(rows)

fig, _ = stp.plots.state_trend_map(river_df.head(40), magnitude_col="Percent.annual.change")
map_png = stp.save_figure(fig, figs_dir / "regional_map.png")
plt.close(fig)

fig, _ = stp.plots.state_trend_butterfly(river_df)
butterfly_png = stp.save_figure(fig, figs_dir / "butterfly.png")
plt.close(fig)

fig, _ = stp.plots.state_trend_heatmap(river_df)
heatmap_png = stp.save_figure(fig, figs_dir / "heatmap.png")
plt.close(fig)

fig, _ = stp.plots.state_trend_risk_matrix(river_df)
risk_png = stp.save_figure(fig, figs_dir / "risk_matrix.png")
plt.close(fig)

# Lake, Estuary/Coastal, Swim Calendar, Discharge cards
fig, _ = stp.plots.lake_health_card(
    pd.DataFrame(
        {
            "npID": ["ChlA", "TN", "TP", "ECOLI"],
            "NOF_Grade": ["D", "D", "D", "B"],
            "Median": ["24 mg/m³", "1.4 mg/L", "0.068 mg/L", "95 cfu"],
            "Trend": ["Improving", "Indeterminate", "Improving", "Improving"],
        }
    ),
    lake_name="Lake Horowhenua",
    fmu_name="Horowhenua",
    tli_score=5.6,
    value_col="Median",
    trend_col="Trend",
)
lake_png = stp.save_figure(fig, figs_dir / "lake.png")
plt.close(fig)

fig, _ = stp.plots.estuary_coastal_card(
    pd.DataFrame(
        {
            "Metric": ["Mud / Sedimentation", "Macroalgae", "Nutrients", "Dissolved Oxygen"],
            "Score": [62, 74, 58, 86],
            "Grade": ["C", "B", "C", "A"],
        }
    ),
    site_name="Manawatū Estuary (Foxton Beach)",
    overall_grade="B",
    swim_months={
        "Nov": "Suitable",
        "Dec": "Suitable",
        "Jan": "Caution",
        "Feb": "Suitable",
        "Mar": "Suitable",
    },
)
estuary_png = stp.save_figure(fig, figs_dir / "estuary.png")
plt.close(fig)

fig, _ = stp.plots.swim_season_calendar(
    pd.DataFrame(
        [
            {"Season": s, "Month": m, "Status": st}
            for s, r in [
                ("2022–23", ["Green", "Green", "Amber", "Amber", "Green"]),
                ("2023–24", ["Green", "Green", "Green", "Amber", "Green"]),
                ("2024–25", ["Green", "Green", "Green", "Green", "Green"]),
            ]
            for m, st in zip(["Nov", "Dec", "Jan", "Feb", "Mar"], r, strict=True)
        ]
    ),
    month_order=["Nov", "Dec", "Jan", "Feb", "Mar"],
)
swim_png = stp.save_figure(fig, figs_dir / "swim.png")
plt.close(fig)

fig, _ = stp.plots.discharge_impact_card(
    pd.DataFrame(
        {
            "npID": ["DRP", "SIN", "NH4N_adj", "ECOLI"],
            "Upstream_Grade": ["B", "A", "A", "C"],
            "Downstream_Grade": ["C", "B", "A", "D"],
            "Upstream_Value": [0.009, 0.35, 0.008, 220],
            "Downstream_Value": [0.015, 0.58, 0.011, 410],
            "Unit": ["mg/L", "mg/L", "mg/L", "cfu/100mL"],
        }
    ),
    discharge_name="Feilding Wastewater Treatment Plant",
    receiving_water="Ōroua River",
    compliance_status="Partial Compliance",
)
discharge_png = stp.save_figure(fig, figs_dir / "discharge.png")
plt.close(fig)

# Per-FMU ecosystem flowers
fmu_flowers = {}
for fmu, scores, grades, center in [
    ("Manawatū", [54, 72, 91, 61, 78], ["C", "B", "A", "C", "B"], "B"),
    ("Rangitīkei", [82, 88, 95, 79, 90], ["A", "A", "A", "B", "A"], "A"),
]:
    fig, _ = stp.plots.ecosystem_flower_plot(
        pd.DataFrame(
            {"npID": ["ECOLI", "DRP", "NO3", "MCI", "CLAR"], "Score": scores, "NOF_Grade": grades}
        ),
        score_col="Score",
        center_label=center,
        center_sublabel=f"{fmu} FMU",
        title=f"{fmu} FMU — Ecosystem Health Flower",
    )
    fmu_flowers[fmu] = stp.save_figure(fig, figs_dir / f"flower_{stp.plots.slugify(fmu)}.png")
    plt.close(fig)

summary_tbl = stp.transform.build_fmu_vs_region_table(river_df, fmu="Manawatū")

# 3. Render complete multi-page Word report
out_docx = stp.reporting.render_docx_report(
    tpl_path,
    here / "npsfm_regional_report.docx",
    context={
        "report_title": "NPS-FM Regional State & Trends Report",
        "subtitle": "Multi-Domain Assessment: Rivers (SoE & Impact), Lakes, Estuaries, Coastal & Discharges",
        "region_name": "Manawatū-Whanganui (Horizons Region)",
        "reporting_period": "2021–2025",
        "domains_covered": "Rivers (SoE / Impact), Lakes, Estuaries, Coastal Bathing, Consented Discharges",
        "author": "Freshwater Science & Monitoring Team",
        "executive_summary": (
            "This report presents pre-computed NPS-FM state grades and 10-year trend trajectories "
            "across regional and Freshwater Management Unit (FMU) scales."
        ),
        "key_findings": [
            "74% of River SoE (RepSite) monitoring sites achieved NPS-FM Band A or B.",
            "River Impact sites downstream of discharges remain lower (46% Band A/B) but show improving phosphorus trends.",
            "Coastal bathing beaches achieved 84% summer suitability in 2024–25.",
            "Coastal dune lakes remain nutrient-enriched (supertrophic), with early phosphorus recovery.",
        ],
        "regional_overview_intro": "Regional results are grouped below by freshwater and coastal domain.",
        "rivers_commentary": "Upland FMUs (Rangitīkei, Whanganui) lead regional river state; lowland catchments show active recovery.",
        "lakes_commentary": "Dune lakes in Horowhenua and Rangitīkei remain priority restoration targets.",
        "estuaries_coastal_commentary": "Estuarine dissolved oxygen is high while sedimentation remains moderate.",
        "discharges_commentary": "Municipal wastewater upgrades have reduced downstream DRP concentrations.",
        "fmu_section_intro": "The chapters below summarise local performance for each Freshwater Management Unit.",
        "appendix_methods": "All state grades and trend likelihoods are pre-computed upstream (LWP / TimeTrends) and visualised via stplot.",
        "kpi_caption": "Figure 1: Regional NPS-FM headline KPIs (2021–2025).",
        "domain_strip_caption": "Figure 2: Multi-domain snapshot across Rivers, Lakes, Estuaries, Coastal, and Discharges.",
        "regional_map_caption": "Figure 3: Combined State (colour) and Trend (shape) map across regional river sites.",
        "state_trend_butterfly_caption": "Figure 4: Paired Current State and 10-year Trend butterfly chart by FMU.",
        "regional_heatmap_caption": "Figure 5: FMU × Indicator State (% Band A/B) and net trend overlay scorecard.",
        "risk_matrix_caption": "Figure 6: Regional State × Trend management triage matrix.",
        "lakes_caption": "Figure 7: Lake Horowhenua TLI and NPS-FM attribute health card.",
        "estuary_coastal_caption": "Figure 8: Manawatū Estuary ecological health and summer swim suitability.",
        "swim_calendar_caption": "Figure 9: Multi-season summer bathing suitability calendar.",
        "discharges_caption": "Figure 10: Upstream vs downstream discharge impact card.",
        "fmus": [
            {
                "name": "Manawatū",
                "summary": "Manawatū is the region's largest FMU, spanning Tararua headwaters to the Ramsar estuary at Foxton.",
                "overview_fig": fmu_flowers["Manawatū"],
                "overview_caption": "Figure 2.1: Manawatū FMU Ecosystem Health Flower.",
                "rivers_soe": {
                    "commentary": "64% of Representative (SoE) river sites achieved Band A or B across key attributes.",
                },
                "rivers_impact": {
                    "commentary": "Impact sites downstream of urban and industrial discharges achieved 42% Band A/B.",
                },
                "estuaries": {
                    "commentary": "Manawatū Estuary (Foxton Beach) achieved an overall Grade B with high dissolved oxygen.",
                    "main_fig": estuary_png,
                    "caption": "Figure 2.2: Manawatū Estuary ecological and recreational health card.",
                },
                "discharges": {
                    "commentary": "Major municipal STP upgrades are driving measurable downstream DRP reductions.",
                    "main_fig": discharge_png,
                    "caption": "Figure 2.3: Feilding WWTP upstream vs downstream impact summary.",
                },
                "metrics": [
                    {"metric": "Rivers (SoE / RepSite)", "n_sites": 32, "state": "64% Band A/B", "trend": "Improving"},
                    {"metric": "Rivers (Impact)", "n_sites": 12, "state": "42% Band A/B", "trend": "Indeterminate"},
                    {"metric": "Estuaries & Coastal", "n_sites": 4, "state": "Grade B", "trend": "Improving"},
                    {"metric": "Consented Discharges", "n_sites": 8, "state": "63% Compliant", "trend": "Improving"},
                ],
            },
            {
                "name": "Rangitīkei",
                "summary": "Rangitīkei maintains high visual clarity and strong Band A/B compliance across upland and mid-reach sites.",
                "overview_fig": fmu_flowers["Rangitīkei"],
                "overview_caption": "Figure 2.4: Rangitīkei FMU Ecosystem Health Flower.",
                "rivers_soe": {
                    "commentary": "82% of Rangitīkei SoE river sites achieved Band A or B.",
                },
                "lakes": {
                    "commentary": "Coastal dune lakes remain a focus for nutrient reduction and willow control.",
                },
                "coastal": {
                    "commentary": "Coastal bathing beaches achieved 90% summer suitability.",
                },
                "metrics": [
                    {"metric": "Rivers (SoE / RepSite)", "n_sites": 18, "state": "82% Band A/B", "trend": "Improving"},
                    {"metric": "Lakes", "n_sites": 5, "state": "40% Band A/B", "trend": "Indeterminate"},
                    {"metric": "Coastal / Swim", "n_sites": 4, "state": "90% Suitable", "trend": "Improving"},
                ],
            },
        ],
    },
    figures={
        "kpi_fig": kpi_png,
        "domain_strip_fig": domain_png,
        "regional_map_fig": map_png,
        "state_trend_butterfly_fig": butterfly_png,
        "regional_heatmap_fig": heatmap_png,
        "risk_matrix_fig": risk_png,
        "lakes_fig": lake_png,
        "estuary_coastal_fig": estuary_png,
        "swim_calendar_fig": swim_png,
        "discharges_fig": discharge_png,
    },
    tables=[
        {
            "df": summary_tbl,
            "caption": "Table A1: Manawatū FMU vs Whole Region NPS-FM State Distribution",
        }
    ],
)

print(f"Saved template: {tpl_path}")
print(f"Rendered NPS-FM report: {out_docx}")
