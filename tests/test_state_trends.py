"""Tests for combined State + Trend visualization templates."""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
import pytest
from shapely.geometry import Polygon

from stplot.plots import (
    save_figure,
    state_trend_butterfly,
    state_trend_heatmap,
    state_trend_lollipop,
    state_trend_map,
    state_trend_risk_matrix,
    state_trend_sparktable,
)

matplotlib.use("Agg")


def _sample_state_trend_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "sID": [f"Site {i:02d}" for i in range(1, 21)],
            "Freshwater.Management.Unit.FMU": (
                ["Rangitīkei"] * 5 + ["Whanganui"] * 5 + ["Manawatū"] * 5 + ["Horowhenua"] * 5
            ),
            "npID": (["DRP", "ECOLI", "NO3", "MCI", "CLAR"] * 4),
            "NOF_Grade": [
                "A",
                "B",
                "A",
                "B",
                "A",
                "B",
                "C",
                "A",
                "B",
                "B",
                "C",
                "D",
                "B",
                "C",
                "D",
                "D",
                "E",
                "C",
                "D",
                "E",
            ],
            "Median": [
                0.005,
                110,
                0.25,
                125,
                2.8,
                0.009,
                260,
                0.40,
                112,
                2.1,
                0.016,
                480,
                0.85,
                98,
                1.4,
                0.028,
                720,
                1.40,
                82,
                0.9,
            ],
            "TrendDirection": [
                "Improving",
                "Improving",
                "Indeterminate",
                "Improving",
                "Improving",
                "Improving",
                "Indeterminate",
                "Improving",
                "Degrading",
                "Indeterminate",
                "Improving",
                "Degrading",
                "Improving",
                "Indeterminate",
                "Degrading",
                "Degrading",
                "Degrading",
                "Indeterminate",
                "Degrading",
                "Improving",
            ],
            "Percent.annual.change": [
                -4.2,
                -3.5,
                0.2,
                2.1,
                3.0,
                -2.8,
                0.5,
                -1.9,
                -2.4,
                0.1,
                -3.1,
                4.8,
                -2.2,
                -0.3,
                -4.5,
                5.2,
                6.1,
                0.4,
                -3.8,
                2.6,
            ],
            "NZTM.X": [1820000 + i * 3500 for i in range(20)],
            "NZTM.Y": [5520000 + (i % 5) * 4000 for i in range(20)],
        }
    )


def test_state_trend_butterfly(tmp_path: Path) -> None:
    df = _sample_state_trend_df()
    fig, (ax_s, ax_t) = state_trend_butterfly(
        df,
        title="State & Trends by FMU",
        subtitle="Paired current NOF state and 10-year trend trajectory",
    )
    out = save_figure(fig, tmp_path / "butterfly.png")
    plt.close(fig)
    assert out.exists() and out.stat().st_size > 1000
    assert ax_s is not None and ax_t is not None

    with pytest.raises(ValueError, match="empty"):
        state_trend_butterfly(df.iloc[0:0])


def test_state_trend_lollipop(tmp_path: Path) -> None:
    df = pd.DataFrame(
        {
            "sID": [f"River Site {i}" for i in range(1, 9)],
            "Median": [0.004, 0.007, 0.009, 0.013, 0.017, 0.022, 0.029, 0.036],
            "NOF_Grade": ["A", "B", "B", "C", "C", "D", "D", "D"],
            "Percent.annual.change": [-4.0, -2.5, 1.8, -5.2, 3.4, -6.0, 4.5, 7.2],
            "TrendDirection": [
                "Improving",
                "Improving",
                "Degrading",
                "Improving",
                "Degrading",
                "Improving",
                "Degrading",
                "Degrading",
            ],
        }
    )
    thresholds = [("A", 0.0, 0.006), ("B", 0.006, 0.010), ("C", 0.010, 0.018), ("D", 0.018, 0.050)]
    fig, _ = state_trend_lollipop(
        df,
        thresholds=thresholds,
        nbl_value=0.018,
        title="DRP State & 5-Year Trajectory",
    )
    out = save_figure(fig, tmp_path / "lollipop.png")
    plt.close(fig)
    assert out.exists() and out.stat().st_size > 1000


def test_state_trend_map(tmp_path: Path) -> None:
    df = _sample_state_trend_df()
    poly1 = Polygon(
        [(1815000, 5515000), (1855000, 5515000), (1855000, 5542000), (1815000, 5542000)]
    )
    poly2 = Polygon(
        [(1855000, 5515000), (1895000, 5515000), (1895000, 5542000), (1855000, 5542000)]
    )
    zones = gpd.GeoDataFrame({"FMU": ["West", "East"]}, geometry=[poly1, poly2], crs="EPSG:2193")

    fig, _ = state_trend_map(
        df,
        zones_gdf=zones,
        magnitude_col="Percent.annual.change",
        title="Regional State & Trends Map",
        subtitle="Colour = NOF Grade • Shape = Trend Direction",
    )
    out = save_figure(fig, tmp_path / "map.png")
    plt.close(fig)
    assert out.exists() and out.stat().st_size > 1000


def test_state_trend_risk_matrix(tmp_path: Path) -> None:
    df = _sample_state_trend_df()
    fig, _ = state_trend_risk_matrix(
        df,
        title="State × Trend Triage Matrix",
        subtitle="Bottom-left corner highlights urgent action sites",
    )
    out = save_figure(fig, tmp_path / "risk_matrix.png")
    plt.close(fig)
    assert out.exists() and out.stat().st_size > 1000


def test_state_trend_heatmap(tmp_path: Path) -> None:
    df = _sample_state_trend_df()
    fig, _ = state_trend_heatmap(
        df,
        title="FMU × Indicator State & Trend Scorecard",
        subtitle="Cell fill = % Band A/B • Glyph = net trend direction",
    )
    out = save_figure(fig, tmp_path / "heatmap.png")
    plt.close(fig)
    assert out.exists() and out.stat().st_size > 1000


def test_state_trend_sparktable(tmp_path: Path) -> None:
    summary = pd.DataFrame(
        {
            "sID": [
                "Manawatū at Opiki",
                "Rangitīkei at Mangaweka",
                "Oroua at Awahuri",
                "Whanganui at Paetawa",
            ],
            "NOF_Grade": ["B", "A", "D", "B"],
            "Median": [0.011, 0.004, 0.032, 0.008],
            "Percent.annual.change": [-6.4, -1.8, 4.9, -0.4],
            "TrendDirection": ["Improving", "Improving", "Degrading", "Indeterminate"],
        }
    )
    ts_rows = []
    trajectories = {
        "Manawatū at Opiki": [0.032, 0.029, 0.025, 0.021, 0.016, 0.013, 0.011],
        "Rangitīkei at Mangaweka": [0.006, 0.006, 0.005, 0.005, 0.004, 0.004, 0.004],
        "Oroua at Awahuri": [0.019, 0.021, 0.023, 0.026, 0.028, 0.030, 0.032],
        "Whanganui at Paetawa": [0.008, 0.009, 0.007, 0.008, 0.009, 0.008, 0.008],
    }
    for site, vals in trajectories.items():
        for yr, v in zip(range(2019, 2026), vals, strict=True):
            ts_rows.append({"sID": site, "yearz": str(yr), "Median": v})
    ts = pd.DataFrame(ts_rows)

    fig, _ = state_trend_sparktable(
        summary,
        ts,
        unit="mg/L",
        title="DRP State & 7-Year Trend Sparktable",
        subtitle="Current NOF Grade paired with annual median trajectory",
    )
    out = save_figure(fig, tmp_path / "sparktable.png")
    plt.close(fig)
    assert out.exists() and out.stat().st_size > 1000
