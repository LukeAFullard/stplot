"""Example 43: State lollipop with directional 5-year trend velocity arrows."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp

df = pd.DataFrame(
    {
        "sID": [
            "Rangitīkei at Mangaweka",
            "Pohangina at Mais Reach",
            "Whanganui at Te Maire",
            "Manawatū at Weber Rd",
            "Mangahao at Ballance",
            "Manawatū at Hopelands",
            "Manawatū at Opiki",
            "Oroua at Awahuri",
            "Mangatainoka at Pahiatua",
            "Hokio at Lake Horowhenua",
        ],
        "Median": [0.004, 0.0055, 0.0075, 0.0095, 0.012, 0.0155, 0.019, 0.024, 0.029, 0.036],
        "NOF_Grade": ["A", "A", "B", "B", "C", "C", "D", "D", "D", "D"],
        "Percent.annual.change": [-2.8, -1.5, 3.2, -4.1, 4.6, -5.8, -6.5, 4.2, -3.5, 5.4],
        "TrendDirection": [
            "Improving",
            "Improving",
            "Degrading",
            "Improving",
            "Degrading",
            "Improving",
            "Improving",
            "Degrading",
            "Improving",
            "Degrading",
        ],
    }
)

thresholds = [
    ("A", 0.0, 0.006),
    ("B", 0.006, 0.010),
    ("C", 0.010, 0.018),
    ("D", 0.018, 0.048),
]

fig, _ = stp.plots.state_trend_lollipop(
    df,
    thresholds=thresholds,
    nbl_value=0.018,
    nbl_label="Band C/D Threshold (0.018 mg/L)",
    horizon_years=5.0,
    title="DRP — Current State & Projected 5-Year Trajectory",
    subtitle=(
        "Dot = current 5-yr median & NOF Grade • Arrow = 5-yr trajectory at current %/yr slope"
    ),
    xlabel="Dissolved Reactive Phosphorus (mg/L)",
)

out_path = Path(__file__).parent / "state_trend_lollipop.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
