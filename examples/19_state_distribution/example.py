"""Example 19: Site value distribution by FMU overlaid on pastel NOF band shading."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import stplot as stp

rng = np.random.default_rng(7)
fmu_params = {
    "Whanganui": (0.006, 0.003, 12),
    "Rangitikei": (0.011, 0.005, 14),
    "Manawatu": (0.022, 0.011, 18),
    "Horowhenua": (0.031, 0.012, 10),
}

records = []
for fmu, (mean, sd, n) in fmu_params.items():
    vals = np.clip(rng.normal(mean, sd, size=n), 0.002, 0.055)
    for v in vals:
        if v <= 0.006:
            grade = "A"
        elif v <= 0.010:
            grade = "B"
        elif v <= 0.018:
            grade = "C"
        else:
            grade = "D"
        records.append(
            {
                "Freshwater.Management.Unit.FMU": fmu,
                "Median": float(v),
                "NOF_Grade": grade,
            }
        )

df = pd.DataFrame(records)

fig, _ = stp.plots.state_distribution_plot(
    df,
    band_thresholds={
        "A": (0.0, 0.006),
        "B": (0.006, 0.010),
        "C": (0.010, 0.018),
        "D": (0.018, 0.060),
    },
    title="DRP Median Distribution by FMU (with NPS-FM NOF Bands)",
    xlabel="Freshwater Management Unit (FMU)",
    ylabel="DRP Median (mg/L)",
)

out_path = Path(__file__).parent / "state_distribution.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
