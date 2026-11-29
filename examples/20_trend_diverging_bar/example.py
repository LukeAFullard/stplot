"""Example 20: LAWA-style diverging trend summary stacked bar chart by indicator."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp

# Synthetic regional 10-year trend counts per indicator
indicator_counts = {
    "Visual Clarity": (28, 12, 8),
    "Ammoniacal-N": (26, 15, 7),
    "DRP": (20, 14, 14),
    "Nitrate-N": (14, 16, 18),
    "E. coli": (16, 11, 21),
    "Turbidity": (22, 13, 13),
}

records = []
for ind, (n_imp, n_ind, n_deg) in indicator_counts.items():
    records.extend({"npID": ind, "DirectionConf": "Very likely"} for _ in range(n_imp))
    records.extend({"npID": ind, "DirectionConf": "As likely as not"} for _ in range(n_ind))
    records.extend({"npID": ind, "DirectionConf": "Very unlikely"} for _ in range(n_deg))

df = pd.DataFrame(records)

fig, _ = stp.plots.trend_diverging_bar(
    df,
    title="Regional 10-Year Water Quality Trends by Indicator",
    xlabel="Percentage of sites (%)",
)

out_path = Path(__file__).parent / "trend_diverging_bar.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
