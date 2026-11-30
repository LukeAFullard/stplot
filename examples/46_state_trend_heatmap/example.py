"""Example 46: FMU × Indicator heatmap combining State (% Band A/B) and Trend glyphs."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import stplot as stp

rng = np.random.default_rng(99)
fmus = ["Rangitīkei", "Whanganui", "Tararua", "Manawatū", "Horowhenua"]
indicators = ["DRP", "NO3", "NH4N_adj", "ECOLI", "CLAR", "MCI"]

rows = []
for f_idx, fmu in enumerate(fmus):
    base_good = max(0.22, 0.85 - 0.14 * f_idx)
    for i_idx, ind in enumerate(indicators):
        p_good = float(
            np.clip(
                base_good
                + (0.12 if ind in {"NO3", "NH4N_adj"} else -0.10 if ind == "ECOLI" else 0.0),
                0.12,
                0.96,
            )
        )
        p_imp = float(
            np.clip(0.55 - 0.07 * f_idx + (0.08 if i_idx % 2 == 0 else -0.05), 0.15, 0.78)
        )
        p_deg = float(np.clip(0.75 - p_imp, 0.08, 0.65))
        p_ind = max(0.05, 1.0 - p_imp - p_deg)
        probs = np.array([p_imp, p_ind, p_deg])
        probs = probs / probs.sum()
        for _ in range(18):
            grade = (
                "A"
                if rng.random() < p_good * 0.5
                else ("B" if rng.random() < p_good else rng.choice(["C", "D", "E"]))
            )
            trend = str(rng.choice(["Improving", "Indeterminate", "Degrading"], p=probs))
            rows.append(
                {
                    "Freshwater.Management.Unit.FMU": fmu,
                    "npID": ind,
                    "NOF_Grade": str(grade),
                    "TrendDirection": trend,
                }
            )

df = pd.DataFrame(rows)

fig, _ = stp.plots.state_trend_heatmap(
    df,
    title="Regional FMU × Indicator — State & Trends Scorecard",
    subtitle="Cell fill = % sites in Band A/B • Glyph = net 10-year trend direction",
)

out_path = Path(__file__).parent / "state_trend_heatmap.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
