"""Example 35: Ocean Health Index / Waterway Report Card style ecosystem flower plot."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp

df = pd.DataFrame(
    {
        "npID": ["ECOLI", "DRP", "NO3", "MCI", "CLAR", "NH4N_adj"],
        "Score": [54, 72, 91, 61, 78, 94],
        "NOF_Grade": ["C", "B", "A", "C", "B", "A"],
        "n_sites": [22, 24, 24, 18, 22, 24],
    }
)

fig, _ = stp.plots.ecosystem_flower_plot(
    df,
    score_col="Score",
    weight_col="n_sites",
    center_label="B",
    center_sublabel="Manawatū FMU",
    title="Manawatū FMU — Ecosystem Health Flower",
    subtitle=(
        "Petal length = % sites in Band A/B • Petal colour = modal NOF Grade • Width = site count"
    ),
)

out_path = Path(__file__).parent / "ecosystem_flower.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
