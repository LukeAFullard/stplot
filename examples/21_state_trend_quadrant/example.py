"""Example 21: State vs Trend 4-quadrant management prioritization scatter plot."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp

df = pd.DataFrame(
    {
        "sID": [
            "Oroua at Apiti Gorge",
            "Pohangina at Piripiri",
            "Tamaki at Reserve",
            "Mangatainoka at Putara",
            "Kahuterawa at Johnstons",
            "Manawatu at Weber Rd",
            "Manawatu at Hopelands",
            "Manawatu at Opiki Bridge",
            "Manawatu at Whirokino",
            "Mangatainoka at Pahiatua",
            "Mangahao at Ballance",
            "Tiraumea at Ngaturi",
        ],
        "Median": [
            0.004,
            0.005,
            0.007,
            0.009,
            0.011,
            0.014,
            0.019,
            0.024,
            0.032,
            0.022,
            0.016,
            0.028,
        ],
        "Percent.annual.change": [-3.2, 2.4, -1.5, 3.6, -0.8, 1.9, -4.5, -2.1, 4.8, 5.2, -1.2, 3.1],
        "NOF_Grade": ["A", "A", "B", "B", "C", "C", "D", "D", "D", "D", "C", "D"],
    }
)

fig, _ = stp.plots.state_trend_quadrant(
    df,
    state_threshold=0.018,
    higher_state_is_worse=True,
    log_x=True,
    annotate_top_n=6,
    title="DRP State vs 10-Year Trend Prioritization (Manawatu FMU)",
    xlabel="DRP Median (mg/L) [Log Scale]",
)

out_path = Path(__file__).parent / "state_trend_quadrant.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
