"""Example 17: Multi-node horizontal barbell showing trajectory across 4 rolling periods."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp

# Synthetic DRP median progression across 4 rolling 5-year periods per site
periods = ["2009 - 2013", "2013 - 2017", "2017 - 2021", "2021 - 2025"]
site_series = {
    "Oroua at Apiti Gorge Bridge": [0.0052, 0.0049, 0.0046, 0.0041],
    "Rangitikei at Mangaweka": [0.0095, 0.0088, 0.0079, 0.0071],
    "Whanganui at Te Maire": [0.0110, 0.0125, 0.0140, 0.0155],
    "Manawatu at Hopelands": [0.0185, 0.0165, 0.0145, 0.0128],
    "Mangatainoka at Pahiatua": [0.0240, 0.0210, 0.0190, 0.0172],
    "Manawatu at Opiki Bridge": [0.0290, 0.0275, 0.0240, 0.0215],
    "Manawatu at Whirokino": [0.0360, 0.0330, 0.0305, 0.0260],
}

records = [
    {"sID": site, "yearz": p, "Median": val}
    for site, vals in site_series.items()
    for p, val in zip(periods, vals, strict=True)
]
df = pd.DataFrame(records)

fig, _ = stp.plots.multi_node_barbell(
    df,
    period_order=periods,
    title="DRP Median Trajectory Across Rolling 5-Year Periods",
    xlabel="DRP Median (mg/L)",
    legend_title="Rolling Period",
)

out_path = Path(__file__).parent / "multi_node_barbell.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
