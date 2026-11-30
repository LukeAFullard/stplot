"""Example 42: Paired State (left) + Diverging Trend (right) butterfly chart by FMU."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import stplot as stp

rng = np.random.default_rng(12)

rows = []
profiles = [
    ("Rangitīkei", [0.45, 0.35, 0.12, 0.06, 0.02], [0.55, 0.30, 0.15], 24),
    ("Whanganui", [0.30, 0.36, 0.20, 0.10, 0.04], [0.44, 0.34, 0.22], 22),
    ("Tararua", [0.18, 0.32, 0.26, 0.16, 0.08], [0.38, 0.32, 0.30], 18),
    ("Manawatū", [0.12, 0.24, 0.28, 0.22, 0.14], [0.46, 0.26, 0.28], 32),
    ("Horowhenua", [0.06, 0.14, 0.26, 0.30, 0.24], [0.22, 0.28, 0.50], 16),
]

for fmu, s_probs, t_probs, n in profiles:
    bands = rng.choice(["A", "B", "C", "D", "E"], size=n, p=s_probs)
    trends = rng.choice(["Improving", "Indeterminate", "Degrading"], size=n, p=t_probs)
    for b, t in zip(bands, trends, strict=True):
        rows.append(
            {
                "Freshwater.Management.Unit.FMU": fmu,
                "NOF_Grade": str(b),
                "TrendDirection": str(t),
            }
        )

df = pd.DataFrame(rows)

fig, _ = stp.plots.state_trend_butterfly(
    df,
    group_order=[p[0] for p in profiles],
    title="Regional State & 10-Year Trends by FMU",
    subtitle="Left: Current NPS-FM State Band distribution • Right: 10-year Trend trajectory",
)

out_path = Path(__file__).parent / "state_trend_butterfly.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
