"""Tests for spatial zone assignment, manual overrides, u/s-d/s pairing, and static maps."""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd
import pytest
from shapely.geometry import Polygon

from stplot.plots import save_figure, static_fmu_map
from stplot.transform import (
    assign_zones_spatial,
    override_site_zones,
    pair_upstream_downstream,
)


@pytest.fixture
def synthetic_fmu_polygons() -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame(
        {"FMU_Name": ["NorthFMU", "SouthFMU"]},
        geometry=[
            Polygon([(0, 1000), (1000, 1000), (1000, 2000), (0, 2000)]),
            Polygon([(0, 0), (1000, 0), (1000, 1000), (0, 1000)]),
        ],
        crs="EPSG:2193",
    )


def test_override_site_zones_dict_and_table(tmp_path: Path) -> None:
    df = pd.DataFrame(
        {
            "sID": ["SiteA", "SiteB", "SiteC"],
            "Freshwater.Management.Unit.FMU": ["WrongFMU", "SouthFMU", "Unassigned"],
        }
    )
    fixed = override_site_zones(df, {"SiteA": "NorthFMU", "SiteC": "EastCoast"})
    assert list(fixed["Freshwater.Management.Unit.FMU"]) == ["NorthFMU", "SouthFMU", "EastCoast"]
    assert df.loc[0, "Freshwater.Management.Unit.FMU"] == "WrongFMU"  # pure function

    # CSV lookup override + unknown site warning/raise
    ov_csv = tmp_path / "overrides.csv"
    pd.DataFrame({"sID": ["SiteA", "TypoSite"], "FMU": ["CustomFMU", "Other"]}).to_csv(
        ov_csv, index=False
    )
    with pytest.warns(UserWarning, match="not found in df"):
        out = override_site_zones(df, ov_csv, override_zone_col="FMU", on_unknown="warn")
    assert out.loc[0, "Freshwater.Management.Unit.FMU"] == "CustomFMU"

    with pytest.raises(ValueError, match="not found in df"):
        override_site_zones(df, {"NoSuchSite": "NorthFMU"}, on_unknown="raise")


def test_assign_zones_spatial_snap_and_manual_override(
    synthetic_fmu_polygons: gpd.GeoDataFrame,
) -> None:
    df = pd.DataFrame(
        {
            "sID": ["InsideNorth", "SlightlyOutsideSouth", "MisplacedCoord", "FarAway"],
            "NZTM.X": [500.0, 500.0, 500.0, 9500.0],
            "NZTM.Y": [1500.0, -50.0, 1500.0, 9500.0],
        }
    )

    # Without snap: SlightlyOutsideSouth and FarAway are Unassigned
    res_strict = assign_zones_spatial(df, synthetic_fmu_polygons, polygon_zone_col="FMU_Name")
    assert list(res_strict["Freshwater.Management.Unit.FMU"]) == [
        "NorthFMU",
        "Unassigned",
        "NorthFMU",
        "Unassigned",
    ]

    # With 100m snap + manual override for MisplacedCoord
    res_fixed = assign_zones_spatial(
        df,
        synthetic_fmu_polygons,
        polygon_zone_col="FMU_Name",
        nearest_max_distance=100.0,
        manual_overrides={"MisplacedCoord": "SouthFMU"},
    )
    assert list(res_fixed["Freshwater.Management.Unit.FMU"]) == [
        "NorthFMU",
        "SouthFMU",
        "SouthFMU",
        "Unassigned",
    ]


def test_pair_upstream_downstream_auto_and_explicit() -> None:
    long_df = pd.DataFrame(
        {
            "sID": [
                "Mangaatua at u/s Woodville STP",
                "Mangaatua at d/s Woodville STP",
                "Oroua at u/s Feilding STP",
                "Oroua at d/s Feilding STP",
            ],
            "Median": [0.005, 0.035, 0.012, 0.450],
            "NOF_Grade": ["A", "B", "A", "C"],
            "District": ["TDC", "TDC", "MDC", "MDC"],
        }
    )
    paired = pair_upstream_downstream(long_df, group_col="District")
    assert set(paired["DischargeSite"]) == {"Woodville STP", "Feilding STP"}
    wood = paired[paired["DischargeSite"] == "Woodville STP"].iloc[0]
    assert wood["UpstreamValue"] == pytest.approx(0.005)
    assert wood["DownstreamValue"] == pytest.approx(0.035)
    assert wood["UpstreamGrade"] == "A"
    assert wood["DownstreamGrade"] == "B"

    # Explicit pairs table
    pairs_tbl = pd.DataFrame(
        {
            "DischargeSite": ["Woodville STP"],
            "UpstreamSite": ["Mangaatua at u/s Woodville STP"],
            "DownstreamSite": ["Mangaatua at d/s Woodville STP"],
        }
    )
    paired_explicit = pair_upstream_downstream(long_df, pairs=pairs_tbl)
    assert len(paired_explicit) == 1
    assert paired_explicit.iloc[0]["DownstreamGrade"] == "B"


def test_static_fmu_map_state_and_trend(
    synthetic_fmu_polygons: gpd.GeoDataFrame,
    tmp_path: Path,
) -> None:
    df = pd.DataFrame(
        {
            "sID": ["S1", "S2", "S3"],
            "NZTM.X": [300.0, 500.0, 700.0],
            "NZTM.Y": [400.0, 1200.0, 1600.0],
            "NOF_Grade": ["A", "C", "E"],
            "DirectionConf": ["Very likely", "As likely as not", "Extremely unlikely"],
        }
    )
    fig1, _ = static_fmu_map(df, boundary=synthetic_fmu_polygons, mode="state", title="State Map")
    try:
        assert save_figure(fig1, tmp_path / "static_state.png").exists()
    finally:
        plt.close(fig1)

    fig2, _ = static_fmu_map(df, boundary=synthetic_fmu_polygons, mode="trend", title="Trend Map")
    try:
        assert save_figure(fig2, tmp_path / "static_trend.png").exists()
    finally:
        plt.close(fig2)
