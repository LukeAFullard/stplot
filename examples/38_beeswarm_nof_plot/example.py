"""Example 38: Beeswarm site distribution across NPS-FM band zones with focal highlights."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import stplot as stp

rng = np.random.default_rng(42)

def _grade_drp(v: float) -> str:
    if v <= 0.006:
        return "A"
    if v <= 0.010:
        return "B"
    if v <= 0.018:
        return "C"
    return "D"

rows = []
for fmu, mean, sd, n in [
    ("Rangitīkei", 0.007, 0.004, 18),
    ("Whanganui", 0.010, 0.005, 16),
    ("Manawatū", 0.018, 0.010, 22),
    ("Horowhenua", 0.025, 0.011, 14),
]:
    vals = np.clip(rng.normal(mean, sd, size=n), 0.002, 0.046)
    for i, v in enumerate(vals, start=1):
        rows.append(
            {
                "sID": f"{fmu[:4]} Site {i:02d}",
                "FMU": fmu,
                "Median": float(v),
                "NOF_Grade": _grade_drp(float(v)),
            }
        )

df = pd.DataFrame(rows)
# Name two focal sites explicitly
df.loc[df["FMU"] == "Manawatū", "sID"] = [
    "Manawatū at Opiki" if i == 0 else f"Mana Site {i:02d}"
    for i in range((df["FMU"] == "Manawatū").sum())
]
df.loc[df["FMU"] == "Rangitīkei", "sID"] = [
    "Rangitīkei at Mangaweka" if i == 0 else f"Rang Site {i:02d}"
    for i in range((df["FMU"] == "Rangitīkei").sum())
]

thresholds = [
    ("A", 0.0, 0.006),
    ("B", 0.006, 0.010),
    ("C", 0.010, 0.018),
    ("D", 0.018, 0.050),
]

fig, _ = stp.plots.beeswarm_nof_plot(
    df,
    group_col="FMU",
    thresholds=thresholds,
    nbl_value=0.018,
    nbl_label="Band C/D Threshold (0.018 mg/L)",
    highlight_sites=["Manawatū at Opiki", "Rangitīkei at Mangaweka"],
    ylabel="DRP 5-Year Median (mg/L)",
    title="Dissolved Reactive Phosphorus (DRP) — Site Distribution by FMU",
    subtitle="Every dot is one monitoring site • Dark horizontal bar = FMU median",
)

out_path = Path(__file__).parent / "beeswarm_nof_plot.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
