"""Tests for stplot.transform.ordering and its use in plots."""

from __future__ import annotations

from dataclasses import replace

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import pytest

import stplot as stp
from stplot.transform import (
    apply_category_orders,
    apply_site_order,
    infer_order_kind,
    ordered_levels,
    reorder_index,
    site_order_template,
    summarise_by_group,
)


@pytest.fixture
def cfg():
    return stp.load_config("npsfm_lawa")


def test_default_appearance_and_sorted(cfg):
    vals = ["b", "a", None, "c", "a"]
    assert ordered_levels(vals, config=cfg) == ["b", "a", "c"]
    assert ordered_levels(vals, default="sorted", config=cfg) == ["a", "b", "c"]


def test_explicit_order_beats_config_and_partial_lists(cfg):
    c = replace(cfg, category_orders={**cfg.category_orders, "groups": ["c"]})
    zone = c.columns["zone"]
    assert infer_order_kind(zone, c) == "groups"
    # config kind order: listed first, rest follow default
    assert ordered_levels(["a", "b", "c"], col=zone, config=c) == ["c", "a", "b"]
    # explicit order wins
    assert ordered_levels(["a", "b", "c"], col=zone, order=["b"], config=c) == ["b", "a", "c"]
    # column-specific order beats kind order; whitespace differences still match
    c2 = replace(c, category_orders={**c.category_orders, zone: ["a  ", "b"]})
    assert ordered_levels(["c", "b", "a"], col=zone, config=c2) == ["a", "b", "c"]


def test_site_order_column(cfg):
    c = replace(cfg, columns={**cfg.columns, "site_order": "Rank"})
    site = c.columns["site_id"]
    df = pd.DataFrame({site: ["Down", "Up", "Mid", "NoRank"], "Rank": [3, 1, 2, None]})
    assert ordered_levels(df[site], col=site, data=df, config=c) == ["Up", "Mid", "Down", "NoRank"]
    # an explicit config list overrides the rank column
    c2 = replace(c, category_orders={**c.category_orders, "sites": ["Down"]})
    got = ordered_levels(df[site], col=site, data=df, config=c2)
    assert got[0] == "Down"


def test_one_plan_preset_maps_site_order():
    cfg = stp.load_config("horizons_one_plan")
    assert cfg.columns["site_order"] == "Site.Order.in.catchment..Report."


def test_apply_category_orders_and_reorder_index(cfg):
    c = replace(cfg, category_orders={**cfg.category_orders, "groups": ["Z", "A"]})
    zone = c.columns["zone"]
    df = pd.DataFrame({zone: ["A", "M", "Z"], "x": [1, 2, 3]})
    out = apply_category_orders(df, config=c)
    assert list(out[zone].cat.categories) == ["Z", "A", "M"]
    assert not isinstance(df[zone].dtype, pd.CategoricalDtype)  # not mutated
    t = pd.Series([1, 2, 3], index=["A", "M", "Z"])
    assert list(reorder_index(t, col=zone, config=c).index) == ["Z", "A", "M"]


def test_summarise_by_group_follows_config(cfg):
    c = replace(cfg, category_orders={**cfg.category_orders, "groups": ["West", "East"]})
    zone, band = c.columns["zone"], c.columns["state_band"]
    df = pd.DataFrame({zone: ["East", "West", "North"], band: ["A", "B", "C"]})
    assert list(summarise_by_group(df, config=c).index) == ["West", "East", "North"]
    # default stays alphabetical
    assert list(summarise_by_group(df, config=cfg).index) == ["East", "North", "West"]


def test_plot_uses_config_order(cfg, tmp_path):
    c = replace(cfg, category_orders={**cfg.category_orders, "indicators": ["Nitrate", "Ammonia"]})
    ind, site, period, band = (
        c.columns[k] for k in ("indicator", "site_id", "period", "state_band")
    )
    df = pd.DataFrame(
        {
            ind: ["Ammonia", "Nitrate", "E. coli"] * 2,
            site: ["S1"] * 3 + ["S2"] * 3,
            period: ["2020"] * 6,
            band: ["A", "B", "C", "A", "B", "D"],
        }
    )
    fig, _axes = stp.plots.small_multiples(
        df, "state_band_bar", facet_col=ind, group_col=site, config=c
    )
    titles = [a.get_title() for a in fig.axes if a.get_title()]
    assert titles[:3] == ["Nitrate", "Ammonia", "E. coli"]
    fig.savefig(tmp_path / "facets.png")
    plt.close(fig)


def test_site_order_sorts_by_catchment_then_rank(cfg):
    c = replace(cfg, columns={**cfg.columns, "site_order": "Rank"})
    site, cat = c.columns["site_id"], c.columns["catchment"]
    df = pd.DataFrame(
        {site: ["B1", "A2", "B2", "A1"], cat: ["Bee", "Ay", "Bee", "Ay"], "Rank": [1, 2, 2, 1]}
    )
    assert ordered_levels(df[site], col=site, data=df, config=c) == ["A1", "A2", "B1", "B2"]
    c2 = replace(c, category_orders={**c.category_orders, cat: ["Bee"]})
    assert ordered_levels(df[site], col=site, data=df, config=c2) == ["B1", "B2", "A1", "A2"]


def _sites_df(cfg):
    site, cat = cfg.columns["site_id"], cfg.columns["catchment"]
    return pd.DataFrame(
        {site: ["Down", "Up ", "Mid", "Down"], cat: ["X", "X", "X", "X"], "v": [1, 2, 3, 4]}
    )


@pytest.mark.parametrize(
    "lookup",
    [["Up", "Mid", "Down"], {"Up": 1, "Mid": 2, "Down": 3}, "csv"],
)
def test_apply_site_order_lookup_kinds(cfg, tmp_path, lookup):
    df = _sites_df(cfg)
    site = cfg.columns["site_id"]
    if lookup == "csv":
        path = tmp_path / "order.csv"
        pd.DataFrame({site: ["Mid", "Down", "Up"], "SiteOrder": [2, 3, 1]}).to_csv(path)
        lookup = path
    out = apply_site_order(df, lookup, config=cfg)
    assert "SiteOrder" not in df.columns  # not mutated
    assert out["SiteOrder"].tolist() == [3, 1, 2, 3]  # "Up " matched despite the space
    # no site_order mapping in this preset: the default "SiteOrder" column is used
    assert ordered_levels(out[site], col=site, data=out, config=cfg) == ["Up ", "Mid", "Down"]


def test_apply_site_order_target_and_unmatched(cfg):
    c = replace(cfg, columns={**cfg.columns, "site_order": "Rank"})
    df = _sites_df(c).assign(Rank=[None, None, 9, None])
    with pytest.warns(UserWarning, match="1 site"):
        out = apply_site_order(df, {"Up": 1, "Mid": 2}, config=c)
    assert out["Rank"].tolist()[1:3] == [1, 2]  # lookup wins where it has a value
    with pytest.raises(ValueError, match="no order"):
        apply_site_order(df, ["Up"], on_missing="raise", config=c)
    out = apply_site_order(df, ["Up"], on_missing="keep", target_col="Other", config=c)
    assert out["Other"].notna().sum() == 1
    with pytest.raises(KeyError, match="lookup needs"):
        apply_site_order(df, pd.DataFrame({"a": [1]}), lookup_order_col="Nope", config=c)
    with pytest.raises(KeyError):
        apply_site_order(df, ["Up"], site_col="Missing", config=c)


def test_site_order_template_round_trip(cfg, tmp_path):
    df = _sites_df(cfg)
    site, cat = cfg.columns["site_id"], cfg.columns["catchment"]
    tpl = site_order_template(df, config=cfg)
    assert list(tpl.columns) == [site, cat, "SiteOrder"]
    assert tpl[site].tolist() == ["Down", "Up ", "Mid"]
    tpl["SiteOrder"] = [3, 1, 2]
    path = tmp_path / "order.xlsx"
    pytest.importorskip("openpyxl")
    tpl.to_excel(path, index=False)
    out = apply_site_order(df, path, config=cfg)
    assert site_order_template(out, config=cfg)[site].tolist() == ["Up ", "Mid", "Down"]
