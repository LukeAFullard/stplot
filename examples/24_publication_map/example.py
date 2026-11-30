"""Example 24: Editorial Horizons-style publication map with dark slate context & haloed towns."""

from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd
from shapely.geometry import LineString, Polygon

import stplot as stp

# Synthetic surrounding landmass (rendered in deep slate navy)
context = gpd.GeoDataFrame(
    {"Name": ["North Island Context"]},
    geometry=[
        Polygon(
            [
                (1745000, 5465000),
                (1920000, 5465000),
                (1920000, 5735000),
                (1760000, 5735000),
                (1745000, 5650000),
                (1778000, 5580000),
                (1792000, 5520000),
            ]
        )
    ],
    crs="EPSG:2193",
)

# Synthetic Horizons-style FMU polygons (crisp white with dark slate boundaries)
fmus = gpd.GeoDataFrame(
    {"FMU": ["Whanganui", "Whangaehu", "Rangitikei/Turakina", "Manawatu", "East Coast"]},
    geometry=[
        Polygon(
            [
                (1772000, 5595000),
                (1800000, 5600000),
                (1828000, 5645000),
                (1838000, 5718000),
                (1802000, 5722000),
                (1770000, 5665000),
            ]
        ),
        Polygon(
            [
                (1795000, 5568000),
                (1815000, 5572000),
                (1842000, 5638000),
                (1828000, 5645000),
                (1800000, 5600000),
            ]
        ),
        Polygon(
            [
                (1795000, 5542000),
                (1825000, 5548000),
                (1872000, 5632000),
                (1862000, 5662000),
                (1842000, 5638000),
                (1815000, 5572000),
            ]
        ),
        Polygon(
            [
                (1790000, 5482000),
                (1848000, 5490000),
                (1882000, 5545000),
                (1860000, 5575000),
                (1825000, 5548000),
                (1795000, 5542000),
            ]
        ),
        Polygon(
            [
                (1848000, 5490000),
                (1895000, 5498000),
                (1898000, 5532000),
                (1882000, 5545000),
            ]
        ),
    ],
    crs="EPSG:2193",
)

# Synthetic river network lines
rivers = gpd.GeoDataFrame(
    {"River": ["Whanganui", "Rangitikei", "Manawatu"]},
    geometry=[
        LineString([(1818000, 5705000), (1805000, 5665000), (1790000, 5610000)]),
        LineString([(1855000, 5645000), (1835000, 5595000), (1810000, 5555000)]),
        LineString(
            [(1868000, 5555000), (1842000, 5530000), (1812000, 5515000), (1794000, 5508000)]
        ),
    ],
    crs="EPSG:2193",
)

# Reference towns (including external context cities like Taupo & Hastings)
towns = pd.DataFrame(
    {
        "Name": [
            "Taumarunui",
            "Taupo",
            "Ohakune",
            "Taihape",
            "Whanganui",
            "Marton",
            "Feilding",
            "Palmerston North",
            "Dannevirke",
            "Levin",
            "Akitio",
            "Hastings",
        ],
        "NZTM.X": [
            1806000,
            1865000,
            1814000,
            1844000,
            1791000,
            1818000,
            1824000,
            1826000,
            1863000,
            1801000,
            1882000,
            1906000,
        ],
        "NZTM.Y": [
            5698000,
            5710000,
            5630000,
            5604000,
            5578000,
            5560000,
            5542000,
            5525000,
            5538000,
            5494000,
            5506000,
            5608000,
        ],
    }
)

# Monitoring sites colored by NOF Grade
sites = pd.DataFrame(
    {
        "sID": [f"Site_{i}" for i in range(1, 10)],
        "NZTM.X": [1808000, 1815000, 1848000, 1838000, 1852000, 1830000, 1812000, 1802000, 1874000],
        "NZTM.Y": [5680000, 5618000, 5622000, 5584000, 5548000, 5532000, 5518000, 5504000, 5515000],
        "NOF_Grade": ["A", "A", "B", "B", "C", "D", "E", "E", "C"],
    }
)

cfg = stp.load_config("npsfm_lawa")
fig, _ = stp.plots.publication_map(
    fmus,
    context_polygons=context,
    rivers=rivers,
    towns=towns,
    sites_df=sites,
    fmu_name_col="FMU",
    highlight_fmu="Manawatu",
    title="Horizons Region — Freshwater Management Units & Monitoring State",
    config=cfg,
)

out_path = Path(__file__).parent / "publication_map.png"
stp.save_figure(fig, out_path, config=cfg)
plt.close(fig)
print(f"Saved {out_path}")
