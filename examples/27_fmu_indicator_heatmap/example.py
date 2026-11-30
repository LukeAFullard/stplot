"""Example 27: Regional FMU x Indicator scorecard heatmap."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp

data = {
    "Whanganui": [96, 78, 72, 68, 54, 82],
    "Rangitikei/Turakina": [94, 65, 61, 58, 46, 75],
    "Waiopehu": [92, 58, 52, 55, 38, 71],
    "Manawatu": [95, 42, 48, 44, 15, 68],
    "Whangaehu": [88, 50, 44, 49, 28, 62],
    "Horowhenua": [82, 24, 22, 31, 10, 48],
}
indicators = ["Ammoniacal-N", "DRP", "Nitrate-N", "MCI", "E. coli", "Visual Clarity"]

records = [
    {"Freshwater.Management.Unit.FMU": fmu, "npID": ind, "PctGood": float(val)}
    for fmu, vals in data.items()
    for ind, val in zip(indicators, vals, strict=True)
]
df = pd.DataFrame(records)

cfg = stp.load_config("horizons_one_plan")
fig, _ = stp.plots.fmu_indicator_heatmap(
    df,
    indicator_col="npID",
    title="Regional Freshwater Scorecard — % Sites Achieving Band A or B",
    colorbar_label="Sites achieving Band A/B (%)",
    config=cfg,
)

out_path = Path(__file__).parent / "fmu_indicator_heatmap.png"
stp.save_figure(fig, out_path, config=cfg)
plt.close(fig)
print(f"Saved {out_path}")
