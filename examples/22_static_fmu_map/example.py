"""Example 22: Static 300-DPI publication FMU map (GeoPandas + Matplotlib)."""

from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd
from shapely.geometry import Polygon

import stplot as stp

# Synthetic Manawatu-like FMU polygon in NZTM (EPSG:2193)
fmu_poly = gpd.GeoDataFrame(
    {"FMU": ["Manawatu"]},
    geometry=[
        Polygon(
            [
                (1790000, 5505000),
                (1805000, 5560000),
                (1845000, 5582000),
                (1878000, 5550000),
                (1860000, 5510000),
                (1820000, 5498000),
            ]
        )
    ],
    crs="EPSG:2193",
)

# Synthetic monitoring sites in NZTM (including one slightly outside boundary)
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
            "Manawatu at Whirokino (Coastal)",
            "Mangatainoka at Pahiatua",
        ],
        "NOF_Grade": ["A", "A", "A", "B", "B", "D", "E", "E", "E", "E"],
        "NZTM.X": [
            1842000,
            1848000,
            1859000,
            1825000,
            1820000,
            1866000,
            1849500,
            1808000,
            1789200,
            1840500,
        ],
        "NZTM.Y": [
            5572000,
            5564000,
            5552000,
            5510000,
            5525000,
            5541000,
            5532000,
            5522000,
            5517000,
            5521000,
        ],
    }
)

# Assign FMU spatially with 2 km nearest-boundary snap + manual override example
df = stp.transform.assign_zones_spatial(
    df,
    fmu_poly,
    polygon_zone_col="FMU",
    nearest_max_distance=2000,
    manual_overrides={"Manawatu at Whirokino (Coastal)": "Manawatu"},
)

fig, _ = stp.plots.static_fmu_map(
    df,
    boundary=fmu_poly,
    mode="state",
    title="Manawatu FMU — E. coli NOF Grade",
    subtitle="300-DPI static map for Word / PDF reports",
)

out_path = Path(__file__).parent / "static_fmu_map.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
