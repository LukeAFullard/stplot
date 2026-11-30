"""Example 56: Interactive single-site rolling-period state over time with NOF band zones."""

from pathlib import Path

import pandas as pd

import stplot as stp

periods = [f"{y} - {y + 4}" for y in range(1992, 2022)]
vals = [
    0.038,
    0.038,
    0.037,
    0.033,
    0.034,
    0.033,
    0.032,
    0.034,
    0.035,
    0.035,
    0.035,
    0.033,
    0.033,
    0.032,
    0.027,
    0.023,
    0.022,
    0.022,
    0.020,
    0.018,
    0.017,
    0.020,
    0.020,
    0.021,
    0.021,
    0.021,
    0.021,
    0.023,
    0.022,
    0.022,
]

df = pd.DataFrame(
    {
        "sID": ["Manawatū at Whirokino"] * len(periods),
        "yearz": periods,
        "Median": vals,
        "NOF_Grade": ["C" if v <= 0.018 else "D" for v in vals],
    }
)

thresholds = [
    ("A", 0.0, 0.006),
    ("B", 0.006, 0.010),
    ("C", 0.010, 0.018),
    ("D", 0.018, 0.040),
]

fig = stp.plots.state_over_time(
    df,
    thresholds=thresholds,
    period_order=periods,
    ylabel="DRP (Median, mg/L)",
    title="Manawatū at Whirokino",
)

out_html = Path(__file__).parent / "state_over_time.html"
stp.save_figure(fig, out_html)
print(f"Saved {out_html}")
