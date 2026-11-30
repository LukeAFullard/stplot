"""Example 55: Self-contained interactive HTML Companion Pack (tabs + Plotly + Folium + QA)."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp

here = Path(__file__).parent
tmp_img = here / "_tmp_flower.png"

# 1. Build a static infographic (base64-inlined into the HTML)
fig_flower, _ = stp.plots.ecosystem_flower_plot(
    pd.DataFrame(
        {
            "npID": ["ECOLI", "DRP", "NO3", "MCI", "CLAR"],
            "Score": [54, 72, 91, 61, 78],
            "NOF_Grade": ["C", "B", "A", "C", "B"],
        }
    ),
    score_col="Score",
    center_label="B",
    center_sublabel="Manawatū FMU",
    title="Manawatū FMU — Ecosystem Health Flower",
)
stp.save_figure(fig_flower, tmp_img)
plt.close(fig_flower)

# 2. Build interactive Plotly lollipop & Folium map
df_sites = pd.DataFrame(
    {
        "sID": [
            "Rangitīkei at Mangaweka",
            "Whanganui at Te Maire",
            "Manawatū at Hopelands",
            "Manawatū at Opiki",
            "Ōroua at Awahuri",
        ],
        "npID": ["DRP"] * 5,
        "Median": [0.004, 0.008, 0.015, 0.019, 0.029],
        "NOF_Grade": ["A", "B", "C", "D", "D"],
        "FilterOK": [True, True, True, True, False],
        "NZTM.X": [1838000, 1812000, 1846000, 1811000, 1817000],
        "NZTM.Y": [5592000, 5652000, 5532000, 5518000, 5535000],
    }
)

audit = stp.transform.audit_results_data(df_sites)
full_df, prelim_df = stp.transform.split_full_and_preliminary(df_sites)

fig_plotly = stp.plots.state_lollipop(
    full_df,
    title="DRP 5-Year Median — Full Results (FilterOK = True)",
)
fmap = stp.plots.fmu_state_map(full_df, title="Regional DRP State Map (Full Results)")

# 3. Assemble self-contained HTML Companion Pack
out_html = stp.reporting.build_html_companion(
    here / "companion_pack.html",
    title="Regional State & Trends — Interactive Companion Pack",
    subtitle="Self-contained interactive companion to the NPS-FM Word Report (2021–2025)",
    region_name="Manawatū-Whanganui",
    reporting_period="2021–2025",
    author="Freshwater Science & Monitoring Team",
    kpis=[
        {
            "label": "Full Results (OK)",
            "value": f"{audit.pct_full:.0f}%",
            "delta": f"{audit.n_full} sites",
        },
        {
            "label": "Preliminary Results",
            "value": f"{audit.n_preliminary}",
            "delta": "Reported separately",
        },
        {"label": "Overall FMU Grade", "value": "Band B", "delta": "Manawatū FMU"},
    ],
    sections=[
        {
            "title": "Regional Overview",
            "summary": (
                "Interactive spatial view and sorted DRP medians for full (sufficient) sites."
            ),
            "items": [
                {"type": "folium", "title": "Interactive Site Map", "map": fmap, "height": 460},
                {"type": "plotly", "title": "Interactive DRP State Lollipop", "figure": fig_plotly},
            ],
        },
        {
            "title": "Manawatū FMU",
            "summary": "Catchment-level ecological summary.",
            "items": [
                {
                    "type": "image",
                    "title": "Manawatū Ecosystem Health Flower",
                    "path": tmp_img,
                    "caption": "Petal length = % sites in Band A/B; colour = modal NOF Grade.",
                }
            ],
        },
        {
            "title": "Data QA & Preliminary",
            "summary": (
                "Pre-flight QA checks and sites with insufficient data separated from full results."
            ),
            "items": [
                {
                    "type": "callout",
                    "title": "Pre-Flight Audit Summary",
                    "tone": "warn" if audit.has_warnings else "good",
                    "bullets": audit.warnings or ["All QA checks passed."],
                },
                {"type": "table", "title": "QA Audit Table", "df": audit.to_dataframe()},
                {
                    "type": "table",
                    "title": "Preliminary Results (FilterOK = False)",
                    "df": prelim_df[["sID", "npID", "Median", "NOF_Grade", "FilterOK"]],
                },
            ],
        },
    ],
)

tmp_img.unlink(missing_ok=True)
print(f"Saved Interactive HTML Companion Pack: {out_html}")
