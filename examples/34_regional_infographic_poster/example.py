"""Example 34: Vertical A4 1-page Regional 'At-a-Glance' Infographic Poster."""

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

fmus = gpd.GeoDataFrame(
    {"FMU": ["Whanganui", "Rangitīkei", "Manawatū"]},
    geometry=[
        Polygon([(1772000, 5595000), (1832000, 5600000), (1838000, 5718000), (1770000, 5665000)]),
        Polygon([(1795000, 5545000), (1868000, 5555000), (1862000, 5655000), (1798000, 5598000)]),
        Polygon([(1790000, 5482000), (1882000, 5495000), (1872000, 5565000), (1795000, 5545000)]),
    ],
    crs="EPSG:2193",
)

rivers = gpd.GeoDataFrame(
    {"River": ["Main"]},
    geometry=[LineString([(1868000, 5555000), (1835000, 5528000), (1796000, 5508000)])],
    crs="EPSG:2193",
)

towns = pd.DataFrame(
    {
        "Name": ["Taumarunui", "Taihape", "Palmerston North", "Levin"],
        "NZTM.X": [1806000, 1844000, 1826000, 1801000],
        "NZTM.Y": [5698000, 5604000, 5525000, 5494000],
    }
)

sites = pd.DataFrame(
    {
        "sID": [f"S{i}" for i in range(1, 7)],
        "NZTM.X": [1808000, 1846000, 1852000, 1830000, 1812000, 1802000],
        "NZTM.Y": [5665000, 5620000, 5548000, 5532000, 5518000, 5504000],
        "NOF_Grade": ["A", "B", "C", "D", "E", "E"],
    }
)

fig, _ = stp.plots.regional_infographic_poster(
    title="Horizons Region — Freshwater State & Trends Snapshot",
    subtitle="2021–2025 NPS-FM & One Plan Reporting Summary",
    kpis=[
        {"value": "104", "label": "Sites Monitored", "color": "#009ec2"},
        {"value": "95%", "label": "Ammoniacal-N Pass", "color": "#2e8b57"},
        {"value": "41%", "label": "E. coli Improving", "color": "#29b6f6"},
        {"value": "73%", "label": "E. coli Band E", "color": "#ff6666"},
    ],
    fmu_polygons=fmus,
    context_polygons=context,
    rivers=rivers,
    towns=towns,
    sites_df=sites,
    fmu_name_col="FMU",
    highlight_fmu="Manawatū",
    waffle_counts={"A": 14, "B": 8, "C": 3, "D": 2, "E": 73},
    waffle_title="Regional E. coli Grades",
    waffle_headline="73%",
    waffle_label="of sites in Band E",
    takeaways=[
        (
            "Ammoniacal-N and Dissolved Oxygen meet One Plan targets across "
            ">84% of representative sites."
        ),
        (
            "41% of monitored sites show improving 15-year E. coli trends, "
            "led by hill-country catchments."
        ),
        (
            "Nutrient (DRP/SIN) and E. coli concentrations remain elevated "
            "in lowland intensive catchments."
        ),
    ],
    footer="Horizons Regional Council — Synthetic demonstration generated with stplot",
)

out_path = Path(__file__).parent / "regional_infographic_poster.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
