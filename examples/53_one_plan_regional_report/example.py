"""Example 53: End-to-end Horizons One Plan Compliance Word (.docx) report."""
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

cfg = stp.load_config("horizons_one_plan")

# 1. Create reusable Horizons One Plan Word template
tpl_path = stp.reporting.create_one_plan_report_template(
    repo_templates / "horizons_one_plan_report_template.docx",
    config=cfg,
)

# 2. Generate synthetic One Plan compliance figures
rng = np.random.default_rng(108)

fig, _ = stp.plots.kpi_summary_cards(
    [
        {
            "label": "Overall Target Compliance",
            "value": "71%",
            "delta": "+4% vs prior",
            "status": "good",
        },
        {"label": "Rivers (RepSite / SoE)", "value": "76%", "delta": "68 sites", "status": "good"},
        {"label": "Rivers (Impact Sites)", "value": "54%", "delta": "24 sites", "status": "warn"},
        {"label": "Data Sufficiency (nOK)", "value": "92%", "delta": "OK", "status": "good"},
    ],
    config=cfg,
)
kpi_png = stp.save_figure(fig, figs_dir / "kpi.png", config=cfg)
plt.close(fig)

fig, _ = stp.plots.domain_summary_strip(
    [
        {
            "name": "Rivers (RepSite)",
            "headline": "76%",
            "headline_label": "Passing",
            "n_sites": 68,
            "proportions": {"Pass": 76, "Fail": 24},
            "trend": "Improving",
            "accent": "#1b365d",
        },
        {
            "name": "Rivers (Impact)",
            "headline": "54%",
            "headline_label": "Passing",
            "n_sites": 24,
            "proportions": {"Pass": 54, "Fail": 46},
            "trend": "Indeterminate",
            "accent": "#2b6cb0",
        },
        {
            "name": "Lakes",
            "headline": "45%",
            "headline_label": "Passing",
            "n_sites": 13,
            "proportions": {"Pass": 45, "Fail": 55},
            "trend": "Degrading",
            "accent": "#005f83",
        },
        {
            "name": "Estuaries & Coastal",
            "headline": "82%",
            "headline_label": "Passing",
            "n_sites": 27,
            "proportions": {"Pass": 82, "Fail": 18},
            "trend": "Improving",
            "accent": "#0d5c63",
        },
        {
            "name": "Discharges",
            "headline": "67%",
            "headline_label": "Compliant",
            "n_sites": 18,
            "proportions": {"Pass": 67, "Fail": 33},
            "trend": "Improving",
            "accent": "#475569",
        },
    ],
    palette_name="one_plan_report",
    title="One Plan Schedule E — Multi-Domain Compliance Snapshot",
    config=cfg,
)
domain_png = stp.save_figure(fig, figs_dir / "domain_strip.png", config=cfg)
plt.close(fig)

# Synthetic One Plan tabular compliance dataset
op_rows = []
for fmu, p_base in [
    ("Rangitīkei", 0.84),
    ("Whanganui", 0.78),
    ("Manawatū", 0.66),
    ("Horowhenua", 0.52),
]:
    for var, adj in [
        ("DRP", 0.0),
        ("SIN", 0.08),
        ("NH4-N_raw", 0.14),
        ("Ecoli", -0.18),
        ("CLAR", 0.04),
    ]:
        p = float(np.clip(p_base + adj, 0.25, 0.96))
        for i in range(12):
            op_rows.append(
                {
                    "Site.Name": f"{fmu[:4]} Site {i + 1:02d}",
                    "Freshwater.Management.Unit.FMU": fmu,
                    "VarName": var,
                    "SitePasses": bool(rng.random() < p),
                    "nOK": "OK",
                    "NZTM.X": float(rng.uniform(1785000, 1865000)),
                    "NZTM.Y": float(rng.uniform(5505000, 5635000)),
                }
            )
op_df = stp.transform.derive_pass_fail(pd.DataFrame(op_rows), config=cfg)

fig, _ = stp.plots.pass_fail_donuts(
    op_df, group_col="VarName", result_col="ComplianceResult", config=cfg
)
donuts_png = stp.save_figure(fig, figs_dir / "donuts.png", config=cfg)
plt.close(fig)

fig, _ = stp.plots.pass_fail_bar(
    op_df, group_col="VarName", result_col="ComplianceResult", config=cfg
)
bar_png = stp.save_figure(fig, figs_dir / "pass_fail_bar.png", config=cfg)
plt.close(fig)

# Bullet scorecard vs regional targets
pct_by_var = (
    op_df.assign(_p=(op_df["ComplianceResult"] == "Pass").astype(float) * 100.0)
    .groupby("VarName", as_index=False)["_p"]
    .mean()
    .rename(columns={"_p": "PctPass"})
)
pct_by_var["Target"] = 80.0
fig, _ = stp.plots.bullet_scorecard(
    pct_by_var,
    indicator_col="VarName",
    value_col="PctPass",
    target_col="Target",
    title="One Plan Attribute Compliance vs 80% Regional Target",
    config=cfg,
)
bullet_png = stp.save_figure(fig, figs_dir / "bullet.png", config=cfg)
plt.close(fig)

fig, _ = stp.plots.static_fmu_map(
    op_df.drop_duplicates("Site.Name"),
    category_col="ComplianceResult",
    palette=cfg.palettes["one_plan_report"],
    title="Regional One Plan Compliance Map (Rivers)",
    config=cfg,
)
map_png = stp.save_figure(fig, figs_dir / "regional_map.png", config=cfg)
plt.close(fig)

fig, _ = stp.plots.estuary_coastal_card(
    pd.DataFrame(
        {
            "Metric": [
                "Bathing Enterococci",
                "Estuary Nutrients",
                "Sedimentation",
                "Dissolved Oxygen",
            ],
            "Score": [86, 68, 64, 88],
            "Grade": ["A", "B", "C", "A"],
        }
    ),
    site_name="Regional Coastal & Estuary Sites",
    domain_type="Coastal & Estuaries",
    overall_grade="B",
    swim_months={
        "Nov": "Suitable",
        "Dec": "Suitable",
        "Jan": "Caution",
        "Feb": "Suitable",
        "Mar": "Suitable",
    },
    config=cfg,
)
coastal_png = stp.save_figure(fig, figs_dir / "lakes_coastal.png", config=cfg)
plt.close(fig)

fig, _ = stp.plots.discharge_impact_card(
    pd.DataFrame(
        {
            "VarName": ["DRP", "SIN", "NH4-N_raw", "Ecoli"],
            "Upstream_Grade": ["Pass", "Pass", "Pass", "Pass"],
            "Downstream_Grade": ["Fail", "Pass", "Pass", "Fail"],
            "Upstream_Value": [0.008, 0.32, 0.007, 190],
            "Downstream_Value": [0.016, 0.54, 0.010, 420],
            "Unit": ["mg/L", "mg/L", "mg/L", "cfu/100mL"],
        }
    ),
    discharge_name="Municipal STP — Consented Discharge",
    receiving_water="Ōroua River (Mana_11a)",
    compliance_status="Partial Compliance",
    indicator_col="VarName",
    palette_name="one_plan_report",
    config=cfg,
)
discharge_png = stp.save_figure(fig, figs_dir / "discharge.png", config=cfg)
plt.close(fig)

# FMU Pass/Fail Heatmap
fig, _ = stp.plots.fmu_indicator_heatmap(
    op_df,
    fmu_col="Freshwater.Management.Unit.FMU",
    indicator_col="VarName",
    value_col="SitePasses",
    title="FMU × Attribute One Plan Compliance (% Passing)",
    config=cfg,
)
fmu_heat_png = stp.save_figure(fig, figs_dir / "fmu_heatmap.png", config=cfg)
plt.close(fig)

summary_tbl = stp.transform.build_fmu_vs_region_table(
    op_df, fmu="Manawatū", category_col="ComplianceResult", order=["Pass", "Fail"], config=cfg
)

# 3. Render complete One Plan Word report
out_docx = stp.reporting.render_docx_report(
    tpl_path,
    here / "horizons_one_plan_report.docx",
    context={
        "report_title": "Horizons One Plan Compliance Report",
        "subtitle": "Schedule E Water Quality Targets — Regional & FMU / WMS Assessment",
        "region_name": "Manawatū-Whanganui (Horizons Region)",
        "reporting_period": "2021–2025",
        "domains_covered": "Rivers (RepSite / Impact), Lakes, Estuaries, Coastal Bathing, Discharges",
        "author": "Freshwater Science & Policy Team",
        "executive_summary": (
            "This report evaluates pre-computed compliance against Horizons One Plan Schedule E "
            "targets across regional, FMU, and Water Management Subzone (WMS) scales."
        ),
        "key_findings": [
            "71% of all valid site-attributes met One Plan Schedule E targets across the region.",
            "Representative (SoE) river sites achieved 76% compliance vs 54% at downstream Impact sites.",
            "Ammoniacal-N and SIN show high compliance (>80%); E. coli remains the primary regional challenge.",
            "92% of site-attributes met minimum sample and flow data sufficiency rules (nOK = 'OK').",
        ],
        "regional_overview_intro": "Regional compliance is presented below across all monitoring domains.",
        "rivers_commentary": "Comparison of Representative (SoE) and Impact river monitoring sites against Schedule E targets.",
        "lakes_coastal_commentary": "Coastal bathing beaches show high summer compliance; dune lakes remain nutrient-pressured.",
        "discharges_commentary": "Point-source discharge compliance continues to improve following municipal plant upgrades.",
        "fmu_section_intro": "Each chapter below details FMU and Water Management Subzone (WMS) compliance.",
        "data_sufficiency_notes": "Of all evaluated records, 92% had nOK='OK', 5% had 'Insufficient data', and 3% had 'Insufficient FLOW data'.",
        "kpi_caption": "Figure 1: Regional One Plan compliance KPIs.",
        "domain_strip_caption": "Figure 2: Multi-domain Schedule E compliance snapshot.",
        "donuts_caption": "Figure 3: Regional Pass/Fail proportions by Schedule E attribute.",
        "pass_fail_bar_caption": "Figure 4: 100% stacked Pass/Fail compliance by variable.",
        "bullet_scorecard_caption": "Figure 5: Attribute compliance vs 80% regional benchmark.",
        "regional_map_caption": "Figure 6: Spatial distribution of One Plan river compliance.",
        "lakes_coastal_caption": "Figure 7: Coastal & estuarine ecological and swim compliance.",
        "discharge_card_caption": "Figure 8: Upstream vs downstream discharge compliance card.",
        "fmus": [
            {
                "name": "Manawatū",
                "summary": "Manawatū FMU achieved 66% overall compliance across 14 Water Management Subzones.",
                "overview_fig": fmu_heat_png,
                "overview_caption": "Figure 2.1: FMU × Attribute One Plan compliance overview.",
                "rivers_soe": {
                    "commentary": "Upper Manawatū Representative (SoE) sites meet DRP, SIN, and Ammoniacal-N targets.",
                },
                "rivers_impact": {
                    "commentary": "Lower Ōroua Impact sites fail Schedule E E. coli targets under elevated flow.",
                },
                "discharges": {
                    "commentary": "Consented municipal discharges show improving phosphorus compliance.",
                    "main_fig": discharge_png,
                    "caption": "Figure 2.2: Municipal STP upstream vs downstream One Plan compliance.",
                },
                "subzones": [
                    {"subzone": "Mana_1a (Upper Manawatū)", "site_group": "RepSite (SoE)", "pct_pass": "84%", "status": "Pass"},
                    {"subzone": "Mana_9b (Manawatū at Opiki)", "site_group": "RepSite (SoE)", "pct_pass": "71%", "status": "Pass"},
                    {"subzone": "Mana_11a (Lower Ōroua)", "site_group": "Impact", "pct_pass": "52%", "status": "Fail"},
                ],
            },
            {
                "name": "Rangitīkei",
                "summary": "Rangitīkei FMU achieved 84% overall compliance across upland and coastal subzones.",
                "overview_fig": fmu_heat_png,
                "overview_caption": "Figure 2.3: Rangitīkei FMU compliance context.",
                "rivers_soe": {
                    "commentary": "Strong river compliance (84%+) across upland and mid-reach RepSites.",
                },
                "lakes": {
                    "commentary": "Coastal dune lakes remain nutrient-pressured under Schedule E.",
                },
                "subzones": [
                    {"subzone": "Rang_2a (Upper Rangitīkei)", "site_group": "RepSite (SoE)", "pct_pass": "92%", "status": "Pass"},
                    {"subzone": "Rang_4a (Lower Rangitīkei)", "site_group": "RepSite (SoE)", "pct_pass": "78%", "status": "Pass"},
                ],
            },
        ],
    },
    figures={
        "kpi_fig": kpi_png,
        "domain_strip_fig": domain_png,
        "donuts_fig": donuts_png,
        "pass_fail_bar_fig": bar_png,
        "bullet_scorecard_fig": bullet_png,
        "regional_map_fig": map_png,
        "lakes_coastal_fig": coastal_png,
        "discharge_card_fig": discharge_png,
    },
    tables=[
        {
            "df": summary_tbl,
            "caption": "Table A1: Manawatū FMU vs Whole Region One Plan Compliance",
            "palette_key": "one_plan_report",
        }
    ],
    config=cfg,
)

print(f"Saved template: {tpl_path}")
print(f"Rendered One Plan report: {out_docx}")
