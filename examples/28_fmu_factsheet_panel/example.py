"""Example 28: Multi-panel 1-page FMU Fact Sheet (map + state bar + trend bar)."""

from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd
from shapely.geometry import LineString, Polygon

import stplot as stp

context = gpd.GeoDataFrame(
    {"Name": ["Context"]},
    geometry=[
        Polygon(
            [
                (1760000, 5470000),
                (1910000, 5470000),
                (1910000, 5600000),
                (1760000, 5600000),
            ]
        )
    ],
    crs="EPSG:2193",
)

fmus = gpd.GeoDataFrame(
    {"FMU": ["Manawatu", "East Coast"]},
    geometry=[
        Polygon(
            [
                (1790000, 5485000),
                (1848000, 5492000),
                (1882000, 5545000),
                (1858000, 5575000),
                (1822000, 5552000),
                (1794000, 5540000),
            ]
        ),
        Polygon(
            [
                (1848000, 5492000),
                (1894000, 5500000),
                (1896000, 5534000),
                (1882000, 5545000),
            ]
        ),
    ],
    crs="EPSG:2193",
)

rivers = gpd.GeoDataFrame(
    {"River": ["Manawatu"]},
    geometry=[LineString([(1868000, 5555000), (1842000, 5530000), (1800000, 5510000)])],
    crs="EPSG:2193",
)

towns = pd.DataFrame(
    {
        "Name": ["Feilding", "Palmerston North", "Dannevirke", "Levin"],
        "NZTM.X": [1824000, 1826000, 1863000, 1802000],
        "NZTM.Y": [5542000, 5525000, 5538000, 5495000],
    }
)

state_df = pd.DataFrame(
    {
        "sID": [f"M_{i}" for i in range(1, 13)],
        "npID": ["DRP"] * 4 + ["Nitrate-N"] * 4 + ["E. coli"] * 4,
        "NOF_Grade": ["A", "B", "C", "D", "A", "A", "B", "C", "B", "D", "E", "E"],
        "NZTM.X": [
            1845000,
            1852000,
            1835000,
            1815000,
            1848000,
            1858000,
            1828000,
            1810000,
            1840000,
            1822000,
            1806000,
            1798000,
        ],
        "NZTM.Y": [
            5558000,
            5548000,
            5532000,
            5518000,
            5552000,
            5542000,
            5528000,
            5514000,
            5546000,
            5522000,
            5516000,
            5508000,
        ],
    }
)

trend_df = pd.DataFrame(
    {
        "npID": ["DRP"] * 6 + ["Nitrate-N"] * 6 + ["E. coli"] * 6,
        "DirectionConf": (
            ["Very likely"] * 3
            + ["As likely as not"] * 2
            + ["Unlikely"]
            + ["Very likely"] * 2
            + ["As likely as not"] * 2
            + ["Very unlikely"] * 2
            + ["Likely"] * 2
            + ["As likely as not"]
            + ["Extremely unlikely"] * 3
        ),
    }
)

fig, _ = stp.plots.fmu_factsheet_panel(
    state_df,
    trend_df,
    fmus,
    context_polygons=context,
    rivers=rivers,
    towns=towns,
    fmu_name_col="FMU",
    highlight_fmu="Manawatu",
    title="Manawatu FMU — Water Quality Fact Sheet",
    subtitle="2021–2025 State Grades & 10-Year Trend Evaluation",
)

out_path = Path(__file__).parent / "fmu_factsheet_panel.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
