"""Example 57: Interactive multi-site rolling-period state comparison over time (Plotly)."""

from pathlib import Path

import pandas as pd

import stplot as stp

periods = [f"{y} - {y + 4}" for y in range(1992, 2022)]
whirokino_vals = [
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
hopelands_vals = [
    0.020,
    0.022,
    0.022,
    0.024,
    0.025,
    0.026,
    0.027,
    0.029,
    0.028,
    0.029,
    0.028,
    0.026,
    0.025,
    0.025,
    0.026,
    0.022,
    0.022,
    0.023,
    0.023,
    0.023,
    0.023,
    0.024,
    0.024,
    0.024,
    0.027,
    0.028,
    0.029,
    0.029,
    0.029,
    0.026,
]

rows = []
for p, vw, vh in zip(periods, whirokino_vals, hopelands_vals, strict=True):
    rows.append(
        {
            "sID": "Manawatū at Whirokino",
            "yearz": p,
            "Median": vw,
            "NOF_Grade": "C" if vw <= 0.018 else "D",
        }
    )
    rows.append(
        {
            "sID": "Manawatū at Hopelands",
            "yearz": p,
            "Median": vh,
            "NOF_Grade": "C" if vh <= 0.018 else "D",
        }
    )

df = pd.DataFrame(rows)

thresholds = [
    ("A", 0.0, 0.006),
    ("B", 0.006, 0.010),
    ("C", 0.010, 0.018),
    ("D", 0.018, 0.040),
]

fig = stp.plots.state_over_time_comparison(
    df,
    sites=["Manawatū at Whirokino", "Manawatū at Hopelands"],
    thresholds=thresholds,
    period_order=periods,
    ylabel="DRP (Median, mg/L)",
    title="Manawatū at Whirokino (DRP Median)  -- and --  Manawatū at Hopelands (DRP Median)",
)

out_html = Path(__file__).parent / "state_over_time_comparison.html"
stp.save_figure(fig, out_html)
print(f"Saved {out_html}")
