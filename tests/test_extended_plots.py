"""Tests and smoke checks for the extended report, barbell, distribution, and trend templates."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from stplot.plots import (
    barbell_plot,
    compliance_dot_matrix,
    horizontal_proportion_bar,
    multi_node_barbell,
    pass_fail_donuts,
    save_figure,
    slopegraph,
    state_distribution_plot,
    state_trend_quadrant,
    trend_diverging_bar,
)


def test_pass_fail_donuts_and_save(tmp_path: Path) -> None:
    df = pd.DataFrame(
        {
            "Nice_CriteriaName": ["DRP"] * 4 + ["SIN"] * 4 + ["Visual Clarity"] * 3,
            "SitePasses": [
                True,
                False,
                False,
                False,
                True,
                True,
                False,
                False,
                False,
                False,
                False,
            ],
            "nOK": ["OK"] * 11,
        }
    )
    fig, axes = pass_fail_donuts(df, title="One Plan Targets", caption="Figure 6: Synthetic")
    try:
        assert len(axes) >= 3
        out = save_figure(fig, tmp_path / "donuts.png", config="horizons_one_plan")
        assert out.exists() and out.stat().st_size > 0
    finally:
        plt.close(fig)


def test_compliance_dot_matrix_and_save(tmp_path: Path) -> None:
    df = pd.DataFrame(
        {
            "Site.Name": ["Estuary A", "Estuary A", "Estuary B", "Estuary B"],
            "Nice_CriteriaName": ["DRP", "SIN", "DRP", "SIN"],
            "SitePasses": [True, True, False, False],
            "nOK": ["OK", "Insufficient data", "OK", "OK"],
        }
    )
    fig, _ = compliance_dot_matrix(df, title="Estuary Compliance")
    try:
        out = save_figure(fig, tmp_path / "dot_matrix.png", config="horizons_one_plan")
        assert out.exists() and out.stat().st_size > 0
    finally:
        plt.close(fig)


def test_horizontal_proportion_bar_and_save(tmp_path: Path) -> None:
    df = pd.DataFrame(
        {
            "sID": ["Spot A"] * 5 + ["Spot B"] * 5,
            "Category": [
                "Green",
                "Green",
                "Green",
                "Amber",
                "Red",
                "Green",
                "Amber",
                "Red",
                "Red",
                "Red",
            ],
        }
    )
    fig, _ = horizontal_proportion_bar(df, category_col="Category", title="Swim Suitability")
    try:
        out = save_figure(fig, tmp_path / "horiz_prop.png")
        assert out.exists() and out.stat().st_size > 0
    finally:
        plt.close(fig)


def test_state_distribution_plot_and_save(tmp_path: Path) -> None:
    df = pd.DataFrame(
        {
            "Freshwater.Management.Unit.FMU": ["Manawatu"] * 4 + ["Whanganui"] * 4,
            "Median": [0.008, 0.015, 0.025, 0.045, 0.004, 0.009, 0.012, 0.018],
            "NOF_Grade": ["B", "C", "D", "D", "A", "B", "C", "C"],
        }
    )
    fig, _ = state_distribution_plot(
        df,
        band_thresholds={
            "A": (0.0, 0.006),
            "B": (0.006, 0.010),
            "C": (0.010, 0.018),
            "D": (0.018, 0.06),
        },
        title="DRP Median Distribution by FMU",
    )
    try:
        out = save_figure(fig, tmp_path / "dist.png")
        assert out.exists() and out.stat().st_size > 0
    finally:
        plt.close(fig)


def test_barbell_multi_node_and_slopegraph(tmp_path: Path) -> None:
    wide_df = pd.DataFrame(
        {
            "sID": ["Site 1", "Site 2", "Site 3"],
            "Freshwater.Management.Unit.FMU": ["Manawatu", "Rangitikei", "Whanganui"],
            "2015 - 2019": [42.0, 65.0, 58.0],
            "2021 - 2025": [55.0, 61.0, 72.0],
        }
    )
    fig1, _ = barbell_plot(wide_df, start_col="2015 - 2019", end_col="2021 - 2025", title="2-Node")
    try:
        assert save_figure(fig1, tmp_path / "barbell.png").exists()
    finally:
        plt.close(fig1)

    long_df = pd.DataFrame(
        {
            "sID": ["Site 1", "Site 1", "Site 1", "Site 2", "Site 2", "Site 2"],
            "yearz": ["2011 - 2015", "2016 - 2020", "2021 - 2025"] * 2,
            "Median": [0.032, 0.024, 0.015, 0.011, 0.014, 0.021],
        }
    )
    fig2, _ = multi_node_barbell(long_df, title="Multi-Node Over Time")
    try:
        assert save_figure(fig2, tmp_path / "multi_barbell.png").exists()
    finally:
        plt.close(fig2)

    fig3, _ = slopegraph(wide_df, start_col="2015 - 2019", end_col="2021 - 2025", title="Slope")
    try:
        assert save_figure(fig3, tmp_path / "slopegraph.png").exists()
    finally:
        plt.close(fig3)


def test_trend_diverging_bar_and_quadrant(tmp_path: Path) -> None:
    tr_df = pd.DataFrame(
        {
            "sID": [f"S{i}" for i in range(1, 9)],
            "npID": ["DRP"] * 4 + ["ECOLI"] * 4,
            "Median": [0.005, 0.012, 0.025, 0.04, 100.0, 350.0, 900.0, 2200.0],
            "NOF_Grade": ["A", "B", "C", "D", "A", "B", "C", "E"],
            "Percent.annual.change": [-4.2, -1.5, 0.3, 3.8, -3.0, 0.1, 2.5, 6.0],
            "DirectionConf": [
                "Very likely",
                "Likely",
                "As likely as not",
                "Extremely unlikely",
                "Virtually certain",
                "As likely as not",
                "Unlikely",
                "Exceptionally unlikely",
            ],
        }
    )
    fig1, _ = trend_diverging_bar(tr_df, title="Regional Trend Summary")
    try:
        assert save_figure(fig1, tmp_path / "div_bar.png").exists()
    finally:
        plt.close(fig1)

    fig2, _ = state_trend_quadrant(tr_df[tr_df["npID"] == "DRP"], title="DRP State vs Trend")
    try:
        assert save_figure(fig2, tmp_path / "quadrant.png").exists()
    finally:
        plt.close(fig2)
