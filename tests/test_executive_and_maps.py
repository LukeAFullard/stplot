"""Tests for publication_map and executive graphics (KPI cards, Sankey, heatmap, fact sheet)."""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd
from shapely.geometry import LineString, Polygon

from stplot.plots import (
    fmu_factsheet_panel,
    fmu_indicator_heatmap,
    grade_transition_sankey,
    kpi_summary_cards,
    publication_map,
    save_figure,
)


def _synthetic_region() -> tuple[
    gpd.GeoDataFrame, gpd.GeoDataFrame, gpd.GeoDataFrame, pd.DataFrame
]:
    ctx = gpd.GeoDataFrame(
        {"Region": ["Surrounding"]},
        geometry=[
            Polygon(
                [(1740000, 5460000), (1920000, 5460000), (1920000, 5740000), (1740000, 5740000)]
            )
        ],
        crs="EPSG:2193",
    )
    fmus = gpd.GeoDataFrame(
        {"FMU": ["Whanganui", "Rangitikei", "Manawatu"]},
        geometry=[
            Polygon(
                [(1775000, 5600000), (1835000, 5600000), (1835000, 5710000), (1775000, 5710000)]
            ),
            Polygon(
                [(1795000, 5545000), (1865000, 5545000), (1865000, 5625000), (1795000, 5625000)]
            ),
            Polygon(
                [(1785000, 5485000), (1880000, 5485000), (1880000, 5560000), (1785000, 5560000)]
            ),
        ],
        crs="EPSG:2193",
    )
    rivers = gpd.GeoDataFrame(
        {"River": ["MainStem"]},
        geometry=[LineString([(1860000, 5545000), (1835000, 5525000), (1795000, 5510000)])],
        crs="EPSG:2193",
    )
    towns = pd.DataFrame(
        {
            "Name": ["Taumarunui", "Taihape", "Palmerston North"],
            "NZTM.X": [1802000, 1842000, 1824000],
            "NZTM.Y": [5688000, 5605000, 5528000],
        }
    )
    return ctx, fmus, rivers, towns


def test_publication_map_and_save(tmp_path: Path) -> None:
    ctx, fmus, rivers, towns = _synthetic_region()
    sites = pd.DataFrame(
        {
            "sID": ["S1", "S2", "S3"],
            "NZTM.X": [1805000, 1835000, 1850000],
            "NZTM.Y": [5650000, 5580000, 5515000],
            "NOF_Grade": ["A", "C", "E"],
        }
    )
    fig, _ = publication_map(
        fmus,
        context_polygons=ctx,
        rivers=rivers,
        towns=towns,
        sites_df=sites,
        fmu_name_col="FMU",
        highlight_fmu="Manawatu",
        title="Horizons Regional Overview",
    )
    try:
        out = save_figure(fig, tmp_path / "pub_map.png")
        assert out.exists() and out.stat().st_size > 0
    finally:
        plt.close(fig)


def test_kpi_summary_cards_and_save(tmp_path: Path) -> None:
    cards = [
        {"value": "53", "label": "Sites Monitored", "subtitle": "Manawatu FMU"},
        {"value": "73%", "label": "Band D or E", "color": "#ff6666"},
        {"value": "84%", "label": "Passing One Plan", "color": "#2e8b57"},
    ]
    fig, axes = kpi_summary_cards(cards, title="Executive Snapshot")
    try:
        assert len(axes) == 3
        assert save_figure(fig, tmp_path / "kpi.png").exists()
    finally:
        plt.close(fig)


def test_grade_transition_sankey_and_save_html(tmp_path: Path) -> None:
    df = pd.DataFrame(
        {
            "BaselineGrade": ["A", "B", "B", "C", "C", "D", "D", "E"],
            "CurrentGrade": ["A", "A", "B", "B", "D", "C", "D", "D"],
        }
    )
    fig = grade_transition_sankey(
        df,
        from_label="2015–2019",
        to_label="2021–2025",
        title="NOF Grade Transitions",
    )
    out = save_figure(fig, tmp_path / "sankey.html")
    assert out.exists() and out.stat().st_size > 0


def test_fmu_indicator_heatmap_and_save(tmp_path: Path) -> None:
    df = pd.DataFrame(
        {
            "Freshwater.Management.Unit.FMU": ["Manawatu", "Manawatu", "Whanganui", "Whanganui"],
            "npID": ["DRP", "ECOLI", "DRP", "ECOLI"],
            "PctGood": [42.0, 15.0, 78.0, 54.0],
        }
    )
    fig, _ = fmu_indicator_heatmap(df, title="Regional Scorecard")
    try:
        assert save_figure(fig, tmp_path / "heatmap.png").exists()
    finally:
        plt.close(fig)


def test_fmu_factsheet_panel_and_save(tmp_path: Path) -> None:
    ctx, fmus, rivers, towns = _synthetic_region()
    state_df = pd.DataFrame(
        {
            "sID": ["S1", "S2", "S3", "S4"],
            "npID": ["DRP", "DRP", "ECOLI", "ECOLI"],
            "NOF_Grade": ["A", "C", "D", "E"],
            "NZTM.X": [1805000, 1835000, 1850000, 1820000],
            "NZTM.Y": [5650000, 5580000, 5515000, 5530000],
        }
    )
    trend_df = pd.DataFrame(
        {
            "npID": ["DRP", "DRP", "ECOLI", "ECOLI"],
            "DirectionConf": ["Very likely", "As likely as not", "Unlikely", "Very likely"],
        }
    )
    fig, axes = fmu_factsheet_panel(
        state_df,
        trend_df,
        fmus,
        context_polygons=ctx,
        rivers=rivers,
        towns=towns,
        fmu_name_col="FMU",
        highlight_fmu="Manawatu",
        title="Manawatu FMU Fact Sheet",
        subtitle="2021–2025 State & 10-Year Trends",
    )
    try:
        assert set(axes.keys()) == {"map", "state", "trend"}
        assert save_figure(fig, tmp_path / "factsheet.png").exists()
    finally:
        plt.close(fig)
