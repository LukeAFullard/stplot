"""Example 30: LAWA-style single-site report card with NOF grade badges & trend pills."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp

df = pd.DataFrame(
    {
        "npID": ["ECOLI", "DRP", "NO3", "CLAR", "NH4N_adj", "MCI"],
        "NOF_Grade": ["E", "C", "A", "B", "A", "C"],
        "Median": [580.0, 0.015, 0.42, 2.2, 0.008, 104.0],
        "TrendSummary": [
            "Improving",
            "Indeterminate",
            "Improving",
            "Degrading",
            "Improving",
            "Indeterminate",
        ],
    }
)

fig, _ = stp.plots.site_report_card(
    df,
    site_name="Manawatū at Hopelands",
    fmu_name="Manawatu",
    period="2021–2025",
    trend_col="TrendSummary",
    value_col="Median",
)

out_path = Path(__file__).parent / "site_report_card.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
