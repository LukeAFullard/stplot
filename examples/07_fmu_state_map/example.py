"""Example 07: Interactive Folium FMU state map with NZTM coordinate reprojection."""

from pathlib import Path

import pandas as pd

import stplot as stp

# Synthetic Manawatu FMU monitoring sites in NZTM (EPSG:2193)
df = pd.DataFrame(
    {
        "sID": [
            "Oroua at Apiti Gorge Bridge",
            "Pohangina at Piripiri",
            "Tamaki at Tamaki Reserve",
            "Mangatainoka at Putara",
            "Kahuterawa at Johnstons Rata",
            "Manawatu at Weber Road",
            "Manawatu at Hopelands",
            "Manawatu at Opiki Bridge",
            "Manawatu at Whirokino",
            "Mangatainoka at Pahiatua Bridge",
            "Mangahao at Ballance",
            "Oroua at Awahuri Bridge",
        ],
        "NOF_Grade": ["A", "A", "A", "B", "B", "D", "E", "E", "E", "E", "E", "E"],
        "NZTM.X": [
            1844200, 1848500, 1859000, 1825500, 1820000, 1872000,
            1849500, 1806500, 1791500, 1840500, 1833500, 1814500,
        ],
        "NZTM.Y": [
            5574500, 5564000, 5556000, 5508500, 5525000, 5541000,
            5532000, 5522000, 5517000, 5521000, 5524500, 5539500,
        ],
    }
)

fmap = stp.plots.fmu_state_map(
    df,
    title="E. coli",
    legend_title="Legend",
    zoom_start=9,
)

out_path = Path(__file__).parent / "fmu_state_map.html"
stp.save_figure(fmap, out_path)
print(f"Saved {out_path}")
