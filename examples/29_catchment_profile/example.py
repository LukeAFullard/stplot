"""Example 29: Mountains-to-Sea catchment profile infographic."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp

df = pd.DataFrame(
    {
        "sID": [
            "Upper Manawatū at Weber Rd",
            "Tamaki at Reserve",
            "Manawatū at Hopelands",
            "Mangatainoka at Pahiatua",
            "Manawatū at Upper Gorge",
            "Manawatū at Teachers College",
            "Manawatū at Opiki Bridge",
            "Manawatū at Whirokino",
        ],
        "Site.Order.in.catchment.(Report)": [1, 2, 3, 4, 5, 6, 7, 8],
        "NOF_Grade": ["A", "A", "B", "C", "C", "D", "D", "E"],
        "Median": [0.004, 0.005, 0.009, 0.015, 0.017, 0.022, 0.026, 0.035],
    }
)

fig, _ = stp.plots.catchment_profile_infographic(
    df,
    value_col="Median",
    value_unit="mg/L",
    title="Manawatū River — Mountains-to-Sea DRP Profile",
    subtitle="Ordered downstream from headwaters to coast (2021–2025 median)",
)

out_path = Path(__file__).parent / "catchment_profile.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
