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
