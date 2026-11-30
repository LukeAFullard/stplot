"""Example 23: Generate a starter Word (.docx) template and populate it with figures & tables."""

from pathlib import Path

import pandas as pd

import stplot as stp

REPO_ROOT = Path(__file__).resolve().parents[2]
TEMPLATE_PATH = REPO_ROOT / "templates" / "state_trends_report_template.docx"
OUTPUT_DOCX = Path(__file__).parent / "sample_state_trends_report.docx"

# 1. Create the starter .docx template if it does not already exist
if not TEMPLATE_PATH.exists():
    stp.reporting.create_starter_docx_template(TEMPLATE_PATH, config="horizons_one_plan")
    print(f"Created starter template: {TEMPLATE_PATH}")

# 2. Build a synthetic FMU vs Whole Region summary table
state_df = pd.DataFrame(
    {
        "Freshwater.Management.Unit.FMU": ["Manawatu"] * 10 + ["Whanganui"] * 10,
        "NOF_Grade": [
            "A",
            "A",
            "B",
            "D",
            "E",
            "E",
            "E",
            "E",
            "E",
            "E",
            "A",
            "A",
            "A",
            "B",
            "B",
            "C",
            "C",
            "D",
            "E",
            "E",
        ],
    }
)
summary_tbl = stp.transform.build_fmu_vs_region_table(
    state_df,
    fmu="Manawatu",
    order=["A", "B", "C", "D", "E"],
    include_empty_categories=True,
)

# 3. Populate the Word template with pre-generated figures and styled table
examples_dir = REPO_ROOT / "examples"
stp.reporting.render_docx_report(
    TEMPLATE_PATH,
    OUTPUT_DOCX,
    context={
        "report_title": "Manawatu FMU — State and Trends Summary",
        "subtitle": "Automated draft populated by stplot",
        "reporting_period": "2021 – 2025",
        "author": "Science & Monitoring Team",
        "executive_summary": (
            "This draft report was assembled automatically from pre-computed state and "
            "trends results using stplot's standard templates."
        ),
        "fmu_map_caption": (
            "Figure 1: Spatial distribution of E. coli NOF grades across Manawatu FMU."
        ),
        "state_commentary": (
            "State grades summarize the proportion of monitoring sites in each NPS-FM band "
            "across Freshwater Management Units."
        ),
        "state_bar_caption": "Figure 2: NPS-FM DRP state band distribution by FMU.",
        "trend_commentary": (
            "Ten-year trend evaluations highlight the balance of improving, indeterminate, "
            "and degrading sites across key indicators."
        ),
        "trend_bar_caption": "Figure 3: Regional 10-year water quality trends by indicator.",
        "one_plan_caption": (
            "Figure 4: Proportion of river sites passing and failing One Plan targets."
        ),
    },
    figures={
        "fmu_map_fig": examples_dir / "22_static_fmu_map" / "static_fmu_map.png",
        "state_bar_fig": examples_dir / "01_state_band_bar" / "state_band_bar.png",
        "trend_bar_fig": examples_dir / "20_trend_diverging_bar" / "trend_diverging_bar.png",
        "one_plan_fig": examples_dir / "02_pass_fail_bar" / "pass_fail_bar.png",
    },
    figure_widths_mm={"fmu_map_fig": 125.0},
    tables=[
        {
            "df": summary_tbl,
            "caption": "Table 1: E. coli NOF Grade summary — Manawatu FMU vs Whole Region",
            "index_name": "E. coli",
            "palette_key": "state_bands",
        }
    ],
)
print(f"Saved populated Word report: {OUTPUT_DOCX}")
