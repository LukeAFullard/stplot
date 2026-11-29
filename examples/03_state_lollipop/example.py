"""Example 03: Interactive Plotly state lollipop chart colored by NOF Grade."""

from pathlib import Path

import pandas as pd

import stplot as stp

# Synthetic E. coli 95th percentile results for Manawatu FMU sites
df = pd.DataFrame(
    {
        "sID": [
            "Oroua at Apiti Gorge Bridge",
            "Pohangina at Piripiri",
            "Tamaki at Tamaki Reserve",
            "Mangatainoka at Putara",
            "Kahuterawa at Johnstons Rata",
            "Whitebait Creek at Edinburgh Tce",
            "Oroua at Almadale Slackline",
            "Manawatu at Hopelands",
            "Manawatu at Opiki Bridge",
            "Mangatainoka at Pahiatua Bridge",
            "Manawatu at Teachers College",
            "Manawatu at Upper Gorge",
            "Tiraumea at Ngaturi",
            "Ngatahaka Stream at Makakahi Confl",
        ],
        "Q95": [110, 145, 210, 420, 510, 880, 1450, 3200, 4100, 5800, 7400, 11800, 15200, 29500],
        "NOF_Grade": ["A", "A", "A", "B", "B", "C", "D", "E", "E", "E", "E", "E", "E", "E"],
    }
)

fig = stp.plots.state_lollipop(
    df,
    value_col="Q95",
    title="E. coli — 95th Percentile by Site (Manawatu FMU)",
    xlabel="Recorded Value (95th percentile) [E. coli / 100 mL]",
    legend_title="NOF Grade",
)

out_path = Path(__file__).parent / "state_lollipop.html"
stp.save_figure(fig, out_path)
print(f"Saved {out_path}")
