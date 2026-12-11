"""Tests for the % met by period table and the period dot chart."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

import stplot as stp  # noqa: E402
from stplot.transform import summarise_compliance_by_period  # noqa: E402


@pytest.fixture(scope="module")
def cfg() -> stp.Config:
    return stp.load_config("horizons_one_plan")


@pytest.fixture()
def df() -> pd.DataFrame:
    """DRP: 1 of 2 met in P1, 2 of 2 in P2; SIN: only in P2 (0 of 1, plus one Interim)."""
    return pd.DataFrame(
        {
            "Site.Name": ["a", "b", "a", "b", "a", "b"],
            "CriteriaName": ["DRP", "DRP", "DRP", "DRP", "SIN", "SIN"],
            "Nice_CriteriaName": ["Phos  P", "Phos P", "Phos P", "Phos P", "Nitro", "Nitro"],
            "Period": ["P1", "P1", "P2", "P2", "P2", "P2"],
            "SitePasses": [True, False, True, True, False, True],
            "nOK": ["Final", "Final", "Final", "Final", "Final", "Interim"],
        }
    )


def test_table_defaults(df, cfg) -> None:
    t = summarise_compliance_by_period(df, config=cfg)
    # Labels are tidied (double space) and only counted (Final) results are scored.
    assert set(t["Nice_CriteriaName"]) == {"Phos P", "Nitro"}
    drp = t[t["Nice_CriteriaName"] == "Phos P"].set_index("Period")
    assert drp.loc["P1", "pct_met"] == 50.0 and drp.loc["P2", "pct_met"] == 100.0
    nitro = t[t["Nice_CriteriaName"] == "Nitro"].iloc[0]
    assert nitro["n_counted"] == 1 and nitro["pct_met"] == 0.0


def test_table_overrides(df, cfg) -> None:
    t = summarise_compliance_by_period(
        df, group_col="CriteriaName", count_statuses=["Final", "Interim"], config=cfg
    )
    sin = t[t["CriteriaName"] == "SIN"].iloc[0]
    assert sin["n_counted"] == 2 and sin["n_interim_met"] == 1 and sin["pct_met"] == 50.0
    with pytest.raises(KeyError):
        summarise_compliance_by_period(df.drop(columns="Period"), config=cfg)


def test_plot_rows_latest_and_change(df, cfg, tmp_path) -> None:
    fig, ax = stp.plots.compliance_period_dots(df, config=cfg)
    labels = [t.get_text() for t in ax.get_yticklabels()]
    assert labels == ["Nitro", "Phos P"]  # worst first in the latest period
    texts = " ".join(t.get_text() for t in ax.texts)
    assert "+50 pts since P1" in texts and "100% of 2" in texts
    # The latest period's dots are larger than the older ones.
    sizes = {
        tuple(c.get_facecolor()[0]): c.get_sizes()[0] for c in ax.collections if len(c.get_sizes())
    }
    assert max(sizes.values()) > min(sizes.values())
    out = tmp_path / "dots.png"
    stp.plots.save_figure(fig, out)
    plt.close(fig)
    assert out.stat().st_size > 0


def test_plot_options(df, cfg) -> None:
    fig, ax = stp.plots.compliance_period_dots(
        df,
        periods=["P1", "P2"],
        group_order=["Phos P", "Nitro"],
        palette={"P1": "#aaaaaa", "P2": "#000000"},
        latest_scale=1.0,
        show_change=False,
        title="Custom",
        config=cfg,
    )
    assert [t.get_text() for t in ax.get_yticklabels()] == ["Phos P", "Nitro"]
    assert not ax.texts and ax.get_title() == "Custom"
    sizes = {c.get_sizes()[0] for c in ax.collections if len(c.get_sizes())}
    assert len(sizes) == 1
    plt.close(fig)
    with pytest.raises(ValueError, match="none of the periods"):
        stp.plots.compliance_period_dots(df, periods=["P9"], config=cfg)
    with pytest.raises(ValueError, match="no counted results"):
        stp.plots.compliance_period_dots(df.assign(nOK="Insufficient"), config=cfg)


def test_spelling_variants_merge(df, cfg) -> None:
    # "Phosphorous" and "Phosphorus" show the same label, so they make one row.
    df = df.assign(
        Nice_CriteriaName=[
            "Lake Total Phosphorous",
            "Lake Total Phosphorus",
            "Lake Total Phosphorus",
            "Lake Total Phosphorous",
            "Nitro",
            "Nitro",
        ]
    )
    t = summarise_compliance_by_period(df, config=cfg)
    lake = t[t["Nice_CriteriaName"].str.startswith("Lake")]
    assert len(lake) == 2 and set(lake["n_counted"]) == {2}
    fig, ax = stp.plots.compliance_period_dots(df, config=cfg)
    labels = [t.get_text() for t in ax.get_yticklabels()]
    assert labels.count("Lake Total Phosphorus") == 1
    plt.close(fig)


def test_site_types_filter_kept(df, cfg) -> None:
    # The table takes site_types= like the chart (the site_type_filter decorator).
    t = summarise_compliance_by_period(df, site_types="all", config=cfg)
    assert not t.empty
