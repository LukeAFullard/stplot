"""Regression tests for bugs found during the package / web-app audit."""

from __future__ import annotations

from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
import pytest

import stplot as stp
from stplot.transform.columns import validate_unique_keys

matplotlib.use("Agg")

_IPCC = [
    "Virtually certain improving",
    "Very likely improving",
    "Likely improving",
    "As likely as not",
    "Likely degrading",
    "Very likely degrading",
]


def _raw_ipcc_df() -> pd.DataFrame:
    """State + trend rows whose trend column holds raw IPCC labels (the common real input)."""
    n = 12
    return pd.DataFrame(
        {
            "sID": [f"S{i:02d}" for i in range(n)],
            "Freshwater.Management.Unit.FMU": ["North", "South", "East"] * 4,
            "npID": ["DRP"] * n,
            "NOF_Grade": ["A", "B", "C", "D"] * 3,
            "Median": [0.004, 0.01, 0.02, 0.05] * 3,
            "DirectionConf": (_IPCC * 2),
            "Percent.annual.change": [-3.0, -2.0, -1.0, 0.1, 1.5, 3.0] * 2,
        }
    )


@pytest.mark.parametrize(
    "fn_name",
    [
        "state_trend_butterfly",
        "state_trend_lollipop",
        "state_trend_risk_matrix",
        "state_trend_heatmap",
    ],
)
def test_combined_state_trend_plots_accept_raw_ipcc_labels(fn_name: str, tmp_path: Path) -> None:
    """_normalize_trend_3level used to pass output_col= (TypeError) for raw IPCC labels."""
    fn = getattr(stp.plots, fn_name)
    fig, _ = fn(_raw_ipcc_df(), trend_col="DirectionConf", config="npsfm_lawa")
    out = tmp_path / f"{fn_name}.png"
    stp.plots.save_figure(fig, out)
    plt.close(fig)
    assert out.stat().st_size > 0


def test_validate_unique_keys_raises_clear_error() -> None:
    df = pd.DataFrame({"site": ["a", "a", "b"], "period": ["p1", "p1", "p1"]})
    with pytest.raises(ValueError, match="one row per combination"):
        validate_unique_keys(df, ["site", "period"], context="demo")
    validate_unique_keys(df.drop_duplicates(), ["site", "period"])


def _multi_indicator_df() -> pd.DataFrame:
    rows = []
    for site in ("S1", "S2"):
        for period in ("2015-2020", "2020-2025"):
            for ind, val in (("DRP", 0.01), ("ECOLI", 120.0)):
                rows.append(
                    {"sID": site, "Period": period, "npID": ind, "Median": val, "NOF_Grade": "B"}
                )
    return pd.DataFrame(rows)


def test_multi_node_barbell_duplicate_rows_raise_clear_error() -> None:
    kw = {"label_col": "sID", "period_col": "Period", "value_col": "Median"}
    with pytest.raises(ValueError, match="single indicator"):
        stp.plots.multi_node_barbell(_multi_indicator_df(), **kw)
    fig, _ = stp.plots.multi_node_barbell(_multi_indicator_df().query("npID == 'DRP'"), **kw)
    plt.close(fig)


def test_state_over_time_duplicate_rows_raise_clear_error() -> None:
    pytest.importorskip("plotly")
    kw = {"site_col": "sID", "period_col": "Period", "value_col": "Median", "band_col": "NOF_Grade"}
    with pytest.raises(ValueError, match="single indicator"):
        stp.plots.state_over_time(_multi_indicator_df(), **kw)
    fig = stp.plots.state_over_time(_multi_indicator_df().query("npID == 'DRP'"), **kw)
    assert len(fig.data) > 0


def _one_plan_object_bool_df() -> pd.DataFrame:
    """SitePasses with a blank cell loads as object dtype (True/False/None)."""
    return pd.DataFrame(
        {
            "Attr": ["DRP", "DRP", "DRP", "SIN", "SIN", "SIN"],
            "SitePasses": pd.Series([True, False, None, True, True, False], dtype=object),
        }
    )


@pytest.mark.parametrize("fn_name", ["pass_fail_bar", "pass_fail_donuts"])
def test_pass_fail_plots_accept_object_dtype_booleans(fn_name: str) -> None:
    df = _one_plan_object_bool_df()
    assert not pd.api.types.is_bool_dtype(df["SitePasses"])
    fn = getattr(stp.plots, fn_name)
    fig, _ = fn(df, group_col="Attr", result_col="SitePasses")
    # Previously this silently rendered an empty chart; now real bars/wedges are drawn.
    n_artists = sum(len(a.patches) for a in fig.axes)
    plt.close(fig)
    assert n_artists > 0


@pytest.mark.parametrize("fn_name", ["pass_fail_bar", "pass_fail_donuts"])
def test_pass_fail_plots_raise_clear_error_without_pass_fail_values(fn_name: str) -> None:
    df = pd.DataFrame({"Attr": ["DRP", "SIN"], "NOF_Grade": ["A", "B"]})
    fn = getattr(stp.plots, fn_name)
    with pytest.raises(ValueError, match="derive_pass_fail"):
        fn(df, group_col="Attr", result_col="NOF_Grade")


def test_trend_diverging_bar_derives_explicit_raw_ipcc_column() -> None:
    """An explicit direction_col of raw IPCC labels used to yield an empty chart."""
    df = _raw_ipcc_df()
    fig, ax = stp.plots.trend_diverging_bar(
        df, group_col="Freshwater.Management.Unit.FMU", direction_col="DirectionConf"
    )
    drawn = [p for p in ax.patches if abs(p.get_width()) > 0]
    plt.close(fig)
    assert drawn


def test_trend_diverging_bar_raises_when_no_directions() -> None:
    df = pd.DataFrame({"g": ["a", "b"], "dir": ["foo", "bar"]})
    with pytest.raises(ValueError, match="Improving/Indeterminate/Degrading"):
        stp.plots.trend_diverging_bar(
            df, group_col="g", direction_col="dir", auto_derive_direction=False
        )


def test_trend_lollipop_derives_explicit_raw_ipcc_column() -> None:
    pytest.importorskip("plotly")
    fig = stp.plots.trend_lollipop(
        _raw_ipcc_df(),
        site_col="sID",
        value_col="Percent.annual.change",
        direction_col="DirectionConf",
    )
    names = {t.name for t in fig.data if t.name}
    assert names <= {"Improving", "Indeterminate", "Degrading"} and names


def test_horizontal_proportion_bar_uses_palette_matching_categories() -> None:
    import matplotlib.colors as mcolors

    df = _raw_ipcc_df()
    fig, ax = stp.plots.horizontal_proportion_bar(
        df, group_col="Freshwater.Management.Unit.FMU", category_col="NOF_Grade"
    )
    colors = {mcolors.to_hex(p.get_facecolor()) for p in ax.patches}
    plt.close(fig)
    assert "#999999" not in colors  # grey fallback means the palette did not match
    assert len(colors) == 4


def test_fmu_indicator_heatmap_requires_pass_values_for_grades() -> None:
    df = _raw_ipcc_df()
    kw = {"fmu_col": "Freshwater.Management.Unit.FMU", "indicator_col": "npID"}
    with pytest.raises(ValueError, match="pass_values"):
        stp.plots.fmu_indicator_heatmap(df, value_col="NOF_Grade", **kw)
    fig, ax = stp.plots.fmu_indicator_heatmap(
        df, value_col="NOF_Grade", pass_values=["A", "B"], **kw
    )
    texts = {t.get_text() for t in ax.texts}
    plt.close(fig)
    assert any(t not in ("0%", "") for t in texts)


def test_barbell_small_values_are_readable() -> None:
    df = pd.DataFrame({"site": ["a", "b"], "Baseline": [0.011, 0.008], "Current": [0.024, 0.013]})
    fig, ax = stp.plots.barbell_plot(df, label_col="site")
    labels = [t.get_text() for t in ax.texts]
    xmax = ax.get_xlim()[1]
    plt.close(fig)
    assert "+0.013" in labels and "+0.005" in labels
    assert xmax < 0.1  # no absolute 0.5 padding squashing the data


def test_site_report_card_rejects_multiple_sites() -> None:
    df = pd.DataFrame({"npID": ["DRP", "DRP"], "NOF_Grade": ["A", "B"]})
    with pytest.raises(ValueError, match="single site"):
        stp.plots.site_report_card(df, site_name="X", config="npsfm_lawa")
