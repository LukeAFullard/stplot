"""Tests for display labels/macrons, figure_sizes, and all 6 infographic templates."""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd
import pytest
from shapely.geometry import Polygon

from stplot.config import load_config, resolve_label
from stplot.plots import (
    catchment_profile_infographic,
    catchment_report_card,
    regional_infographic_poster,
    save_figure,
    site_report_card,
    target_gauge_strip,
    waffle_infographic,
)
from stplot.transform import apply_display_labels


def test_display_labels_and_macrons() -> None:
    cfg = load_config("npsfm_lawa")
    assert resolve_label("Manawatu", cfg) == "Manawatū"
    assert resolve_label("DRP", cfg) == "Dissolved Reactive Phosphorus"
    assert "a4_poster" in cfg.figure_sizes

    df = pd.DataFrame(
        {
            "npID": ["DRP", "ECOLI", "CLAR"],
            "Freshwater.Management.Unit.FMU": ["Manawatu", "Rangitikei", "Akitio"],
        }
    )
    pretty = apply_display_labels(df, config=cfg)
    assert list(pretty["npID"]) == ["Dissolved Reactive Phosphorus", "E. coli", "Visual Clarity"]
    assert list(pretty["Freshwater.Management.Unit.FMU"]) == ["Manawatū", "Rangitīkei", "Ākitio"]
    assert df.loc[0, "npID"] == "DRP"  # non-mutating


def test_catchment_profile_infographic(tmp_path: Path) -> None:
    df = pd.DataFrame(
        {
            "sID": ["Headwater Site", "Mid Catchment", "Lower River", "Estuary Mouth"],
            "Site.Order.in.catchment.(Report)": [1, 2, 3, 4],
            "NOF_Grade": ["A", "B", "C", "E"],
            "Median": [0.004, 0.009, 0.016, 0.032],
        }
    )
    fig, _ = catchment_profile_infographic(
        df,
        value_col="Median",
        value_unit="mg/L",
        title="Manawatū River — DRP Profile",
    )
    try:
        assert save_figure(fig, tmp_path / "profile.png").exists()
    finally:
        plt.close(fig)


def test_catchment_profile_refuses_too_many_sites() -> None:
    df = pd.DataFrame({"sID": [f"S{i}" for i in range(40)], "NOF_Grade": ["A"] * 40})
    with pytest.raises(ValueError, match="one river"):
        catchment_profile_infographic(df)
    fig, _ = catchment_profile_infographic(df, max_sites=40)
    plt.close(fig)


def test_site_and_catchment_report_cards(tmp_path: Path) -> None:
    site_df = pd.DataFrame(
        {
            "npID": ["ECOLI", "DRP", "NO3", "CLAR", "MCI"],
            "NOF_Grade": ["E", "C", "A", "B", "C"],
            "Median": [620.0, 0.015, 0.42, 2.1, 105.0],
            "TrendSummary": [
                "Improving",
                "Indeterminate",
                "Improving",
                "Degrading",
                "Indeterminate",
            ],
        }
    )
    fig1, _ = site_report_card(
        site_df,
        site_name="Manawatu at Hopelands",
        fmu_name="Manawatu",
        period="2021–2025",
        trend_col="TrendSummary",
        value_col="Median",
    )
    try:
        assert save_figure(fig1, tmp_path / "site_card.png").exists()
    finally:
        plt.close(fig1)

    catch_state = pd.DataFrame(
        {
            "sID": [f"S{i}" for i in range(1, 13)],
            "npID": ["DRP"] * 4 + ["ECOLI"] * 4 + ["CLAR"] * 4,
            "NOF_Grade": ["A", "B", "C", "D", "B", "D", "E", "E", "A", "A", "B", "C"],
        }
    )
    catch_trend = pd.DataFrame(
        {
            "npID": ["DRP"] * 4 + ["ECOLI"] * 4 + ["CLAR"] * 4,
            "DirectionConf": [
                "Very likely",
                "Likely",
                "As likely as not",
                "Unlikely",
                "Very likely",
                "Unlikely",
                "Extremely unlikely",
                "Extremely unlikely",
                "Virtually certain",
                "Likely",
                "As likely as not",
                "Likely",
            ],
        }
    )
    fig2, axes = catchment_report_card(
        catch_state,
        catchment_name="Manawatu",
        trend_df=catch_trend,
    )
    try:
        assert len(axes) == 3
        assert save_figure(fig2, tmp_path / "catchment_card.png").exists()
    finally:
        plt.close(fig2)


def test_waffle_gauges_and_regional_poster(tmp_path: Path) -> None:
    fig1, _ = waffle_infographic(
        {"A": 12, "B": 15, "C": 10, "D": 20, "E": 43},
        headline_value="63%",
        headline_label="of sites in Band D or E",
        title="Regional E. coli Waffle",
    )
    try:
        assert save_figure(fig1, tmp_path / "waffle.png").exists()
    finally:
        plt.close(fig1)

    fig2, axes2 = target_gauge_strip(
        [
            {"label": "Ammoniacal-N", "value": 95},
            {"label": "DRP", "value": 58},
            {"label": "E. coli", "value": 27},
        ],
        target_pct=80.0,
        title="One Plan Target Progress",
    )
    try:
        assert len(axes2) == 3
        assert save_figure(fig2, tmp_path / "gauges.png").exists()
    finally:
        plt.close(fig2)

    poly = gpd.GeoDataFrame(
        {"FMU": ["Manawatu"]},
        geometry=[
            Polygon(
                [(1790000, 5490000), (1870000, 5490000), (1870000, 5570000), (1790000, 5570000)]
            )
        ],
        crs="EPSG:2193",
    )
    fig3, axes3 = regional_infographic_poster(
        title="Horizons Freshwater Snapshot",
        subtitle="2021–2025 State & Trends",
        kpis=[
            {"value": "53", "label": "Sites"},
            {"value": "64%", "label": "One Plan Pass", "color": "#2e8b57"},
        ],
        fmu_polygons=poly,
        waffle_counts={"A": 20, "B": 25, "C": 15, "D": 20, "E": 20},
        takeaways=["Ammoniacal-N meets targets at >90% of sites.", "E. coli remains a key focus."],
    )
    try:
        assert set(axes3.keys()) == {"banner", "kpi", "map", "waffle", "takeaways"}
        assert save_figure(fig3, tmp_path / "poster.png").exists()
    finally:
        plt.close(fig3)
