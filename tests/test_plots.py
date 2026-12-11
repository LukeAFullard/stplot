"""Tests and smoke checks for stplot.plots templates, maps, tables, and export."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import pytest

from stplot.plots import (
    fmu_state_map,
    grade_matrix,
    grade_summary_over_time,
    pass_fail_bar,
    save_figure,
    state_band_bar,
    state_lollipop,
    style_summary_table,
    trend_lollipop,
    trend_timeseries,
    upstream_downstream_comparison,
    upstream_downstream_timeseries,
)
from stplot.transform import build_fmu_vs_region_table


def test_state_band_bar_default_and_save(
    sample_state_df: pd.DataFrame,
    tmp_path: Path,
) -> None:
    fig, ax = state_band_bar(
        sample_state_df,
        title="NPS-FM State by FMU",
    )
    try:
        assert ax.get_title() == "NPS-FM State by FMU"
        out = save_figure(fig, tmp_path / "nested" / "state_bar.png")
        assert out.exists()
        assert out.stat().st_size > 0
    finally:
        plt.close(fig)


def test_state_band_bar_overrides_and_existing_axes(
    sample_state_df: pd.DataFrame,
) -> None:
    custom_df = sample_state_df.rename(
        columns={"Freshwater.Management.Unit.FMU": "MyZone", "NOF_Grade": "MyBand"}
    )
    fig, existing_ax = plt.subplots()
    try:
        returned_fig, returned_ax = state_band_bar(
            custom_df,
            group_col="MyZone",
            band_col="MyBand",
            normalize=False,
            horizontal=True,
            palette={"A": "#111111", "B": "#222222", "C": "#333333", "D": "#444444"},
            ax=existing_ax,
        )
        assert returned_fig is fig
        assert returned_ax is existing_ax
    finally:
        plt.close(fig)


def test_state_band_bar_missing_column_raises(sample_state_df: pd.DataFrame) -> None:
    with pytest.raises(KeyError, match="Missing required column"):
        state_band_bar(sample_state_df, group_col="NonExistentZone")


def test_pass_fail_bar_one_plan_and_save(tmp_path: Path) -> None:
    df = pd.DataFrame(
        {
            "Nice_CriteriaName": [
                "Ammoniacal-N (Mean)",
                "Ammoniacal-N (Mean)",
                "DRP (Mean)",
                "DRP (Mean)",
                "DRP (Mean)",
            ],
            "SitePasses": [True, True, True, False, False],
            "nOK": ["OK", "OK", "OK", "OK", "Insufficient data"],
        }
    )
    fig, ax = pass_fail_bar(
        df,
        title="Proportion of Representative Sites Passing and Failing",
        subtitle="River sites | Manawatu FMU",
        config="horizons_one_plan",
    )
    try:
        out = save_figure(fig, tmp_path / "one_plan_pass_fail.png")
        assert out.exists()
        assert out.stat().st_size > 0
    finally:
        plt.close(fig)


def test_state_and_trend_lollipops_save_html(
    sample_state_df: pd.DataFrame,
    tmp_path: Path,
) -> None:
    df = sample_state_df.copy()
    df["Median"] = [10.0, 25.0, 80.0, 200.0, 40.0, 12.0]
    df["Percent.annual.change"] = [-4.5, -1.2, 0.2, 1.8, 5.1, -0.1]

    fig_state = state_lollipop(df, title="E. coli - 95th Percentile")
    state_html = save_figure(fig_state, tmp_path / "state_lollipop.html")
    assert state_html.exists()
    assert state_html.stat().st_size > 0

    fig_trend = trend_lollipop(
        df,
        title="E. coli Trend Evaluation",
        subtitle="FMU: Manawatu (15-Year Period)",
    )
    trend_html = save_figure(fig_trend, tmp_path / "trend_lollipop.html")
    assert trend_html.exists()
    assert trend_html.stat().st_size > 0


def test_upstream_downstream_templates_and_save(tmp_path: Path) -> None:
    paired_df = pd.DataFrame(
        {
            "DischargeSite": ["Feilding STP", "Halcombe STP", "PNCC STP", "Woodville STP"],
            "District": ["MDC", "MDC", "PNCC", "TDC"],
            "UpstreamValue": [0.04, 0.035, 0.03, 0.036],
            "DownstreamValue": [2.0, 0.9, 0.75, 0.15],
            "UpstreamGrade": ["A", "A", "A", "A"],
            "DownstreamGrade": ["C", "C", "C", "B"],
        }
    )
    fig1, _ = upstream_downstream_comparison(
        paired_df,
        group_col="District",
        title="Ammoniacal-N (95th Percentile) Comparison",
        note="Note: Higher levels are worse, lower are better",
        ylabel="Ammoniacal-N (mg NH4-N/L)",
    )
    try:
        out1 = save_figure(fig1, tmp_path / "paired_comparison.png")
        assert out1.exists()
    finally:
        plt.close(fig1)

    ts_df = pd.DataFrame(
        {
            "yearz": ["2018 - 2022", "2019 - 2023", "2020 - 2024", "2021 - 2025"],
            "UpstreamValue": [0.0055, 0.0056, 0.005, 0.0042],
            "DownstreamValue": [0.032, 0.034, 0.039, 0.037],
            "UpstreamGrade": ["A", "A", "A", "A"],
            "DownstreamGrade": ["B", "B", "B", "B"],
        }
    )
    fig2, _ = upstream_downstream_timeseries(
        ts_df,
        band_thresholds={"A": (0.002, 0.03), "B": (0.03, 0.05)},
        title="Woodville STP — Ammoniacal-N (Median)",
        ylabel="Ammoniacal-N (mg NH4-N/L)",
    )
    try:
        out2 = save_figure(fig2, tmp_path / "paired_timeseries.png")
        assert out2.exists()
    finally:
        plt.close(fig2)


def test_fmu_state_map_nztm_and_save_html(
    sample_state_df: pd.DataFrame,
    tmp_path: Path,
) -> None:
    df = sample_state_df.copy()
    df["NZTM.X"] = [1844000, 1806000, 1852000, 1837000, 1801000, 1791000]
    df["NZTM.Y"] = [5528000, 5521000, 5539000, 5589000, 5571000, 5672000]

    fmap = fmu_state_map(df, title="E. coli")
    map_html = save_figure(fmap, tmp_path / "fmu_map.html")
    assert map_html.exists()
    assert map_html.stat().st_size > 0


def test_style_summary_table(sample_state_df: pd.DataFrame) -> None:
    tbl = build_fmu_vs_region_table(sample_state_df, fmu="Manawatu")
    styler = style_summary_table(tbl, caption="E. coli results in the Manawatu FMU")
    html = styler.to_html()
    assert "Manawatu FMU" in html
    assert "#29b6f6" in html  # Band A sky blue


def test_grade_matrix_single_and_faceted(tmp_path: Path) -> None:
    df = pd.DataFrame(
        {
            "sID": ["Site A"] * 4 + ["Site B"] * 4,
            "yearz": ["2019 - 2023", "2020 - 2024"] * 4,
            "Attr": ["DRP (Median)", "DRP (Median)", "E coli (Median)", "E coli (Median)"] * 2,
            "NOF_Grade": ["B", "C", "A", "A", "C", "D", "E", "D"],
        }
    )
    fig_single = grade_matrix(df[df["sID"] == "Site A"], title="Site A")
    out1 = save_figure(fig_single, tmp_path / "matrix_single.html")
    assert out1.exists() and out1.stat().st_size > 0

    fig_facet = grade_matrix(df, facet_col="sID")
    out2 = save_figure(fig_facet, tmp_path / "matrix_facet.html")
    assert out2.exists() and out2.stat().st_size > 0


def test_grade_matrix_axes_wrap_and_repeated_cells() -> None:
    # Site B has no "A" grade, so its first trace is empty: the axes must still be
    # category axes (Plotly would otherwise guess numeric and hide the tiles).
    rows = []
    for i, site in enumerate(["Site A", "Site B", "Site C", "Site D", "Site E"]):
        for period in ["2015-2020", "2020-2025"]:
            for attr in ["DRP", "NO3"]:
                rows.append({"sID": site, "yearz": period, "Attr": attr, "NOF_Grade": "ABCDE"[i]})
    df = pd.DataFrame(rows)
    fig = grade_matrix(df, facet_col="sID")
    used = ["xaxis", "yaxis"] + [f"{a}axis{i}" for a in "xy" for i in range(2, 6)]
    assert all(fig.layout[k].type == "category" for k in used)
    assert fig.layout["xaxis8"].visible is False  # empty slot in the second row
    # Five sites wrap onto two rows of four by default; facet_wrap overrides.
    assert len([k for k in fig.layout if k.startswith("xaxis")]) == 8
    fig2 = grade_matrix(df, facet_col="sID", facet_wrap=5)
    assert len([k for k in fig2.layout if k.startswith("xaxis")]) == 5
    # Several rows for one tile (no facet): a clear error instead of overlapping text.
    with pytest.raises(ValueError, match="Set facet_col"):
        grade_matrix(df)


def test_trend_timeseries_and_save_html(tmp_path: Path) -> None:
    dates = pd.date_range("2015-01-01", "2024-12-01", freq="MS")
    obs = pd.DataFrame(
        {
            "Date": dates,
            "Value": [120.0 - 0.4 * i for i in range(len(dates))],
            "Censored": ["<" if i == 10 else ">" if i == 50 else "" for i in range(len(dates))],
        }
    )
    fig = trend_timeseries(
        obs,
        censored_col="Censored",
        slope=-5.0,
        slope_lci=-8.0,
        slope_uci=-2.0,
        median=90.0,
        trend_start="2016-01-01",
        trend_end="2024-12-01",
        title="Test Site : with 10 year trend",
        ylabel="E. coli [MPN/100mL]",
    )
    out = save_figure(fig, tmp_path / "trend_ts.html")
    assert out.exists() and out.stat().st_size > 0


def test_grade_summary_over_time_and_save_html(tmp_path: Path) -> None:
    df = pd.DataFrame(
        {
            "yearz": ["2019 - 2023"] * 5 + ["2020 - 2024"] * 5 + ["2021 - 2025"] * 5,
            "NOF_Grade": [
                "A",
                "A",
                "B",
                "C",
                "D",
                "A",
                "B",
                "B",
                "C",
                "D",
                "A",
                "A",
                "A",
                "B",
                "C",
            ],
        }
    )
    fig = grade_summary_over_time(
        df,
        title="NOF Grade summary over time:\nEntire Region - Rivers (SoE sites)",
    )
    out = save_figure(fig, tmp_path / "grade_over_time.html")
    assert out.exists() and out.stat().st_size > 0


def test_save_figure_unsupported_type_raises(tmp_path: Path) -> None:
    with pytest.raises(TypeError, match="Unsupported figure type"):
        save_figure(object(), tmp_path / "bad.png")
