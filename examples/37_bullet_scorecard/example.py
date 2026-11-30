"""Example 37: Stephen Few / IBCS-style multi-metric bullet chart scorecard."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp

df = pd.DataFrame(
    {
        "npID": ["NO3", "NH4N_adj", "DRP", "CLAR", "MCI", "ECOLI", "PERI"],
        "PctPass": [92, 89, 77, 71, 64, 46, 58],
        "Target": [85, 85, 80, 75, 70, 75, 70],
    }
)

fig, _ = stp.plots.bullet_scorecard(
    df,
    value_col="PctPass",
    target_col="Target",
    title="Regional Attribute Scorecard vs One Plan Targets",
    subtitle="Bar = % sites meeting target • Vertical marker = Regional Target • Right = gap",
    xlabel="% of Monitored Sites Passing",
)

out_path = Path(__file__).parent / "bullet_scorecard.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
