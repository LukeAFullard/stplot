"""Example 04: Interactive Plotly diverging trend lollipop chart."""

from pathlib import Path

import pandas as pd

import stplot as stp

# Synthetic 15-year E. coli trend results (Percent annual change + IPCC confidence)
df = pd.DataFrame(
    {
        "sID": [
            "Mangaatua at u/s Woodville STP",
            "Oroua Trib at u/s Kimbolton STP",
            "Oroua at u/s Feilding STP",
            "Tiraumea u/s Manawatu Confluence",
            "Manawatu at Whirokino",
            "Manawatu at Hopelands",
            "Oroua at Apiti Gorge Bridge",
            "Pohangina at Piripiri",
            "Manawatu at Weber Road",
            "Kahuterawa at Johnstons Rata",
            "Manawatu at Opiki Bridge",
            "Mangahao at Ballance",
            "Manawatu at Teachers College",
            "Mangatainoka at Pahiatua Bridge",
            "Mangatainoka at Scarborough Konini Rd",
        ],
        "Percent.annual.change": [
            -4.1, -3.8, -3.5, -2.2, -1.5, -0.9,
            -0.2, 0.1, 0.4,
            0.9, 1.4, 2.1, 3.3, 4.9, 8.2,
        ],
        "DirectionConf": [
            "Virtually certain", "Extremely likely", "Very likely",
            "Very likely", "Likely", "Likely",
            "As likely as not", "As likely as not", "As likely as not",
            "Unlikely", "Unlikely", "Very unlikely", "Extremely unlikely",
            "Extremely unlikely", "Exceptionally unlikely",
        ],
    }
)

fig = stp.plots.trend_lollipop(
    df,
    title="E. coli Trend Evaluation",
    subtitle="FMU: Manawatu (15-Year Period)",
    xlabel="Percent annual change (%/year)",
)

out_path = Path(__file__).parent / "trend_lollipop.html"
stp.save_figure(fig, out_path)
print(f"Saved {out_path}")
