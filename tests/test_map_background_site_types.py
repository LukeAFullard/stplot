"""Tests for the bundled NZ map background, site-type selection and unique labels."""

from __future__ import annotations

from dataclasses import replace

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

import stplot as stp  # noqa: E402
from stplot.plots import add_map_background, nz_regions  # noqa: E402
from stplot.transform import (  # noqa: E402
    disambiguate_labels,
    select_site_types,
    summarise_site_compliance,
)


@pytest.fixture(scope="module")
def cfg() -> stp.Config:
    return stp.load_config("horizons_one_plan")


@pytest.fixture()
def df() -> pd.DataFrame:
    """River, estuary and lake sites in the Manawatū (NZTM coordinates)."""
    return pd.DataFrame(
        {
            "Site.Name": ["r1", "r1", "r2", "e1", "e1", "l1"],
            "SiteType": ["River", "River", "River", "Estuary", "Estuary", "Lake"],
            "Freshwater.Management.Unit.FMU": ["A", "A", "A", "A", "A", "B"],
            "CriteriaName": ["DRP", "SIN", "DRP", "Est.DRP", "Est.SIN", "Lk.TP.Average"],
            "Nice_CriteriaName": [
                "Dissolved Reactive Phosphorous",
                "Soluble Inorganic Nitrogen ",
                "Dissolved Reactive Phosphorous",
                "Dissolved Reactive Phosphorous",
                "Soluble Inorganic Nitrogen",
                "Lake Total Phosphorous",
            ],
            "SitePasses": [True, False, True, False, True, True],
            "nOK": ["Final"] * 6,
            "NZTM.X": [1820000, 1820000, 1830000, 1790000, 1790000, 1800000],
            "NZTM.Y": [5530000, 5530000, 5520000, 5525000, 5525000, 5560000],
        }
    )


# ---------------------------------------------------------------------------
# Map background
# ---------------------------------------------------------------------------
def test_nz_regions_bundled() -> None:
    names = nz_regions()
    assert "Manawatū-Whanganui" in names and "Canterbury" in names
    assert len(names) == 16


def test_background_keeps_extent_and_draws_layers(cfg) -> None:
    fig, ax = plt.subplots()
    ax.set_xlim(1.75e6, 1.86e6)
    ax.set_ylim(5.48e6, 5.60e6)
    add_map_background(ax, config=cfg)
    assert ax.get_xlim() == (1.75e6, 1.86e6)
    assert len(ax.collections) == 3  # land, regions, coastline
    fig2, ax2 = plt.subplots()
    add_map_background(ax2, regions=False, config=cfg)
    assert len(ax2.collections) == 2
    plt.close(fig)
    plt.close(fig2)


def test_background_off_and_theme_override(cfg) -> None:
    fig, ax = plt.subplots()
    add_map_background(ax, background="none", config=cfg)
    assert not ax.collections
    off = replace(cfg, theme=replace(cfg.theme, map_background="none"))
    add_map_background(ax, config=off)
    assert not ax.collections
    plt.close(fig)


def test_background_reprojects_to_wgs84(cfg) -> None:
    pytest.importorskip("pyproj")
    fig, ax = plt.subplots()
    ax.set_xlim(174, 177)
    ax.set_ylim(-41, -39)
    add_map_background(ax, crs="EPSG:4326", config=cfg)
    land = ax.collections[0].get_paths()[0].vertices
    assert 165 < land[:, 0].min() < 180 and -48 < land[:, 1].min() < -34
    plt.close(fig)


def test_site_map_has_background(df, cfg, tmp_path) -> None:
    fig, ax = stp.plots.site_compliance_map(df, config=cfg)
    assert any(isinstance(c, matplotlib.collections.PolyCollection) for c in ax.collections)
    fig.savefig(tmp_path / "map.png")
    fig2, ax2 = stp.plots.site_compliance_map(df, background="none", config=cfg)
    assert not any(isinstance(c, matplotlib.collections.PolyCollection) for c in ax2.collections)
    plt.close(fig)
    plt.close(fig2)


# ---------------------------------------------------------------------------
# Site types
# ---------------------------------------------------------------------------
def test_select_site_types(df, cfg) -> None:
    assert set(select_site_types(df, "river", config=cfg)["SiteType"]) == {"River"}
    assert len(select_site_types(df, ["Lake", "Estuary"], config=cfg)) == 3
    assert select_site_types(df, "all", config=cfg) is df
    assert select_site_types(df, [], config=cfg) is df
    assert select_site_types(df, config=cfg) is df  # no default for this chart
    with pytest.raises(ValueError, match="no rows with site type"):
        select_site_types(df, "Beach", config=cfg)
    with pytest.raises(ValueError, match="needs a site-type column"):
        select_site_types(df.drop(columns="SiteType"), "River", config=cfg)


def test_chart_site_type_defaults(df, cfg) -> None:
    # One Plan preset: longitudinal profiles are drawn for rivers only.
    assert cfg.chart_site_types["longitudinal_profile_plot"] == ["River"]
    out = select_site_types(df, chart="longitudinal_profile_plot", config=cfg)
    assert set(out["SiteType"]) == {"River"}
    # A config default is skipped quietly when the data has no site-type column.
    no_type = df.drop(columns="SiteType")
    assert select_site_types(no_type, chart="longitudinal_profile_plot", config=cfg) is no_type
    custom = replace(cfg, chart_site_types={"default": ["Lake"]})
    assert set(select_site_types(df, chart="anything", config=custom)["SiteType"]) == {"Lake"}


def test_site_types_on_plots_and_tables(df, cfg) -> None:
    rows = summarise_site_compliance(df, site_types="River", config=cfg)
    assert set(rows["Site.Name"]) == {"r1", "r2"}
    fig, ax = stp.plots.criteria_failure_ranking(df, site_types=["Estuary"], config=cfg)
    plt.close(fig)
    fig, ax = stp.plots.pass_fail_bar(df, site_types="River", config=cfg)
    labels = {t.get_text().strip() for t in ax.get_xticklabels()}
    assert labels == {"Dissolved Reactive Phosphorous", "Soluble Inorganic Nitrogen"}
    plt.close(fig)


def test_config_round_trip_of_chart_site_types(tmp_path) -> None:
    path = tmp_path / "c.yaml"
    path.write_text("chart_site_types:\n  pass_fail_bar: Lake\n", encoding="utf-8")
    cfg = stp.load_config(path)
    assert cfg.chart_site_types["pass_fail_bar"] == ["Lake"]


# ---------------------------------------------------------------------------
# Unique labels
# ---------------------------------------------------------------------------
def test_disambiguate_prefixes_site_type(df, cfg) -> None:
    out = disambiguate_labels(df, config=cfg)
    pairs = dict(zip(out["CriteriaName"], out["Nice_CriteriaName"], strict=False))
    assert pairs["DRP"] == "Dissolved Reactive Phosphorous"
    assert pairs["Est.DRP"] == "Estuary Dissolved Reactive Phosphorous"
    assert pairs["Est.SIN"] == "Estuary Soluble Inorganic Nitrogen"
    assert pairs["Lk.TP.Average"] == "Lake Total Phosphorous"
    suf = disambiguate_labels(df, position="suffix", config=cfg)
    assert "Dissolved Reactive Phosphorous (Estuary)" in set(suf["Nice_CriteriaName"])
    with pytest.raises(ValueError, match="position"):
        disambiguate_labels(df, position="middle", config=cfg)


def test_workbook_reader_makes_labels_unique(df, cfg, tmp_path) -> None:
    pytest.importorskip("openpyxl")
    path = tmp_path / "State_2020_2025.xlsx"
    df.assign(SitePasses=df["SitePasses"].astype(int)).to_excel(
        path, sheet_name="One Plan", index=False
    )
    with pytest.warns(UserWarning):
        sheets = stp.io.read_one_plan_workbook(path, config=cfg)
    st = sheets["state"]
    assert st.groupby("Nice_CriteriaName")["CriteriaName"].nunique().max() == 1
    with pytest.warns(UserWarning):
        raw = stp.io.read_one_plan_workbook(path, unique_labels=False, config=cfg)["state"]
    assert raw.groupby("Nice_CriteriaName")["CriteriaName"].nunique().max() == 2
