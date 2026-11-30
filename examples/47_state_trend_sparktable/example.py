"""Example 47: Economist / FT-style State badge + 10-year trend sparkline table."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp

summary = pd.DataFrame(
    {
        "sID": [
            "Rangitīkei at Mangaweka",
            "Whanganui at Paetawa",
            "Manawatū at Opiki",
            "Manawatū at Hopelands",
            "Oroua at Awahuri",
            "Hokio at Lake Horowhenua",
        ],
        "NOF_Grade": ["A", "B", "B", "C", "D", "E"],
        "Median": [0.004, 0.008, 0.011, 0.016, 0.029, 0.044],
        "Percent.annual.change": [-2.1, -0.4, -6.4, -3.2, 4.8, 6.2],
        "TrendDirection": [
            "Improving",
            "Indeterminate",
            "Improving",
            "Improving",
            "Degrading",
            "Degrading",
        ],
    }
)

trajectories = {
    "Rangitīkei at Mangaweka": [0.006, 0.006, 0.005, 0.005, 0.005, 0.004, 0.004, 0.004],
    "Whanganui at Paetawa": [0.008, 0.009, 0.007, 0.008, 0.009, 0.008, 0.007, 0.008],
    "Manawatū at Opiki": [0.035, 0.032, 0.028, 0.022, 0.017, 0.014, 0.012, 0.011],
    "Manawatū at Hopelands": [0.023, 0.022, 0.020, 0.019, 0.018, 0.017, 0.016, 0.016],
    "Oroua at Awahuri": [0.018, 0.019, 0.021, 0.023, 0.025, 0.026, 0.028, 0.029],
    "Hokio at Lake Horowhenua": [0.026, 0.028, 0.031, 0.033, 0.036, 0.039, 0.042, 0.044],
}

ts_rows = []
for site, vals in trajectories.items():
    for yr, v in zip(range(2018, 2026), vals, strict=True):
        ts_rows.append({"sID": site, "yearz": str(yr), "Median": v})
ts = pd.DataFrame(ts_rows)

fig, _ = stp.plots.state_trend_sparktable(
    summary,
    ts,
    unit="mg/L",
    title="Dissolved Reactive Phosphorus — State & 8-Year Trend Table",
    subtitle="Current NOF Grade badge paired with annual median sparkline and Sen slope",
)

out_path = Path(__file__).parent / "state_trend_sparktable.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
