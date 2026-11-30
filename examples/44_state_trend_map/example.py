"""Example 44: Combined State (color) + Trend (shape) publication map."""

from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from shapely.geometry import Polygon

import stplot as stp

rng = np.random.default_rng(7)

# Synthetic 4-FMU region in NZTM coordinates
zones = gpd.GeoDataFrame(
    {"FMU": ["Whanganui", "Rangitīkei", "Manawatū", "Horowhenua"]},
    geometry=[
        Polygon([(1770000, 5580000), (1825000, 5580000), (1825000, 5650000), (1770000, 5650000)]),
        Polygon([(1825000, 5580000), (1880000, 5580000), (1880000, 5650000), (1825000, 5650000)]),
        Polygon([(1790000, 5525000), (1880000, 5525000), (1880000, 5580000), (1790000, 5580000)]),
        Polygon([(1785000, 5495000), (1835000, 5495000), (1835000, 5525000), (1785000, 5525000)]),
    ],
    crs="EPSG:2193",
)

n = 36
sites = pd.DataFrame(
    {
        "sID": [f"Site {i:02d}" for i in range(1, n + 1)],
        "NZTM.X": rng.uniform(1778000, 1872000, size=n),
        "NZTM.Y": rng.uniform(5502000, 5642000, size=n),
        "NOF_Grade": rng.choice(
            ["A", "B", "C", "D", "E"], size=n, p=[0.22, 0.28, 0.22, 0.18, 0.10]
        ),
        "TrendDirection": rng.choice(
            ["Improving", "Indeterminate", "Degrading"], size=n, p=[0.42, 0.28, 0.30]
        ),
        "Percent.annual.change": rng.uniform(0.5, 7.5, size=n),
    }
)

fig, _ = stp.plots.state_trend_map(
    sites,
    zones_gdf=zones,
    magnitude_col="Percent.annual.change",
    title="Regional DRP — Combined State & Trends Map",
    subtitle="Fill colour = Current NOF Grade • Shape = 10-yr Trend Direction • Size = |%/yr|",
)

out_path = Path(__file__).parent / "state_trend_map.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
