"""Example 45: 2D State Band × Trend Direction management risk / triage matrix."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import stplot as stp

rng = np.random.default_rng(21)
n = 110
df = pd.DataFrame(
    {
        "NOF_Grade": rng.choice(
            ["A", "B", "C", "D", "E"], size=n, p=[0.20, 0.28, 0.22, 0.18, 0.12]
        ),
        "TrendDirection": rng.choice(
            ["Degrading", "Indeterminate", "Improving"], size=n, p=[0.28, 0.30, 0.42]
        ),
    }
)

fig, _ = stp.plots.state_trend_risk_matrix(
    df,
    title="Regional State × Trend Triage Matrix (All River Sites)",
    subtitle="Cell counts & percentages across NPS-FM State Bands and 10-year Trend Direction",
)

out_path = Path(__file__).parent / "state_trend_risk_matrix.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
