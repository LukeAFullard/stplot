"""Matching sites to a supplied FMU boundary layer (current FMU names)."""

from __future__ import annotations

import sys
import warnings
from pathlib import Path

import pandas as pd
import pytest

import stplot as stp

gpd = pytest.importorskip("geopandas")
from shapely.geometry import box  # noqa: E402

WEBAPP = Path(__file__).resolve().parents[1] / "webapp"
if str(WEBAPP) not in sys.path:
    sys.path.insert(0, str(WEBAPP))
import sample_data  # noqa: E402


@pytest.fixture()
def polys() -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame(
        {
            "Id": [1, 2],
            "Name": ["Manawatū", "Puketoi ki Tai"],
            "Link": ["https://a", "https://b"],
        },
        geometry=[box(0, 0, 100, 100), box(100, 0, 200, 100)],
        crs="EPSG:2193",
    )


@pytest.fixture()
def sites() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Site": ["A", "A", "B", "C", "D", "E", "F", "G"],
            "X": [10, 10, 150, 160, 205, None, 50, 120],
            "Y": [10, 10, 50, 50, 50, None, 50, 50],
            "FMU": [
                "Manawatu",
                "Manawatu",
                "East Coast",
                "Split",
                "East Coast",
                "Manawatu",
                "No FMU",
                "Split",
            ],
            "Type": ["River", "River", "River", "River", "River", "Lake", "Beach", "River"],
        }
    )


@pytest.fixture()
def cfg() -> stp.Config:
    return stp.Config.from_dict(
        {
            "columns": {
                "site_id": "Site",
                "x": "X",
                "y": "Y",
                "zone": "FMU",
                "site_type": "Type",
                "crs": "EPSG:2193",
            }
        }
    )


# --- name field ------------------------------------------------------------------------
def test_guess_zone_name_column(polys, cfg) -> None:
    assert stp.transform.guess_zone_name_column(polys, cfg) == "Name"
    other = polys.rename(columns={"Name": "FMU_NAME"})
    assert stp.transform.guess_zone_name_column(other, cfg) == "FMU_NAME"
    # Configured attribute wins.
    cfg2 = stp.Config.from_dict({"columns": {"boundary_name": "Link"}})
    assert stp.transform.guess_zone_name_column(polys, cfg2) == "Link"
    # One Plan preset names the Horizons layer field.
    one_plan = stp.load_config("horizons_one_plan")
    assert one_plan.columns["boundary_name"] == "Name"
    with pytest.raises(ValueError, match="no text attribute"):
        stp.transform.guess_zone_name_column(polys[["Id", "geometry"]], cfg)


# --- assign_zones_spatial ----------------------------------------------------------------
def test_default_overwrites_and_labels_unmatched(sites, polys, cfg) -> None:
    out = stp.transform.assign_zones_spatial(sites, polys, unmatched="No FMU", config=cfg)
    assert out["FMU"].tolist() == [
        "Manawatū",
        "Manawatū",
        "Puketoi ki Tai",
        "Puketoi ki Tai",
        "No FMU",  # outside
        "No FMU",  # no coordinates
        "Manawatū",
        "Puketoi ki Tai",
    ]
    assert sites["FMU"].iloc[0] == "Manawatu"  # caller's frame untouched


def test_keep_existing_translates_and_records(sites, polys, cfg) -> None:
    out = stp.transform.assign_zones_spatial(
        sites,
        polys,
        polygon_zone_col="Name",
        site_types=["River", "Lake"],
        keep_existing=True,
        original_col="FMU (file)",
        match_col="How",
        config=cfg,
    )
    assert out["FMU (file)"].tolist() == sites["FMU"].tolist()
    assert out["How"].tolist() == [
        "inside",
        "inside",
        "inside",
        "inside",
        "outside",
        "no coordinates",
        "not matched (site type)",
        "inside",
    ]
    # D (outside, "East Coast"): every matched East Coast site went to Puketoi ki Tai.
    assert out.loc[4, "FMU"] == "Puketoi ki Tai"
    # E (no coordinates, "Manawatu") gets the new spelling.
    assert out.loc[5, "FMU"] == "Manawatū"
    # Beach rows are left alone.
    assert out.loc[6, "FMU"] == "No FMU"


def test_keep_existing_keeps_names_that_split(polys, cfg) -> None:
    data = pd.DataFrame(
        {
            "Site": ["A", "B", "C"],
            "X": [50, 150, None],
            "Y": [50, 50, None],
            "FMU": ["Old", "Old", "Old"],
            "Type": ["River"] * 3,
        }
    )
    out = stp.transform.assign_zones_spatial(data, polys, keep_existing=True, config=cfg)
    assert out["FMU"].tolist() == ["Manawatū", "Puketoi ki Tai", "Old"]


def test_nearest_snapping_marks_rows(sites, polys, cfg) -> None:
    out = stp.transform.assign_zones_spatial(
        sites, polys, nearest_max_distance=10, match_col="How", config=cfg
    )
    assert out.loc[4, "FMU"] == "Puketoi ki Tai"
    assert out.loc[4, "How"] == "nearest"
    far = stp.transform.assign_zones_spatial(
        sites, polys, nearest_max_distance=1, match_col="How", config=cfg
    )
    assert far.loc[4, "How"] == "outside" and far.loc[4, "FMU"] == "Unassigned"


def test_overrides_and_site_type_errors(sites, polys, cfg) -> None:
    out = stp.transform.assign_zones_spatial(
        sites, polys, manual_overrides={"B": "Manawatū"}, match_col="How", config=cfg
    )
    assert out.loc[2, "FMU"] == "Manawatū" and out.loc[2, "How"] == "override"
    with pytest.raises(ValueError, match="site-type column"):
        stp.transform.assign_zones_spatial(
            sites.drop(columns="Type"), polys, site_types="River", config=cfg
        )
    with pytest.raises(KeyError):
        stp.transform.assign_zones_spatial(sites, polys, polygon_zone_col="Nope", config=cfg)


def test_file_source(sites, polys, cfg, tmp_path) -> None:
    path = tmp_path / "fmu.geojson"
    polys.to_crs(4326).to_file(path, driver="GeoJSON")
    out = stp.transform.assign_zones_spatial(sites, str(path), config=cfg)
    assert out.loc[0, "FMU"] == "Manawatū"


# --- summarise_zone_changes ---------------------------------------------------------------
def test_summarise_zone_changes(sites, polys, cfg) -> None:
    out = stp.transform.assign_zones_spatial(
        sites, polys, keep_existing=True, original_col="Old", match_col="How", config=cfg
    )
    table = stp.transform.summarise_zone_changes(out, before_col="Old", match_col="How", config=cfg)
    assert list(table.columns) == ["Site", "Before", "After", "Changed", "How", "Rows"]
    assert len(table) == sites["Site"].nunique()
    row_a = table.set_index("Site").loc["A"]
    assert (row_a["Before"], row_a["After"], row_a["Rows"]) == ("Manawatu", "Manawatū", 2)
    assert bool(row_a["Changed"])
    changed = stp.transform.summarise_zone_changes(
        out, before_col="Old", changed_only=True, config=cfg
    )
    assert changed["Changed"].all() and "How" not in changed.columns
    with pytest.raises(KeyError):
        stp.transform.summarise_zone_changes(out, before_col="Nope", config=cfg)


# --- workbook reader ------------------------------------------------------------------------
def test_read_one_plan_workbook_with_fmu_boundary(tmp_path) -> None:
    pytest.importorskip("openpyxl")
    df = sample_data.make_one_plan_example()["state_df"]
    df = df[df["Period"] == df["Period"].iloc[-1]].drop(columns="Period")
    path = tmp_path / "State_audit2020_2025.xlsx"
    df.to_excel(path, sheet_name="One Plan", index=False)
    x_mid = df["NZTM.X"].median()
    x0, x1 = df["NZTM.X"].min() - 1e4, df["NZTM.X"].max() + 1e4
    y0, y1 = df["NZTM.Y"].min() - 1e4, df["NZTM.Y"].max() + 1e4
    polys = gpd.GeoDataFrame(
        {"Name": ["West FMU", "East FMU"]},
        geometry=[box(x0, y0, x_mid, y1), box(x_mid, y0, x1, y1)],
        crs="EPSG:2193",
    )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        out = stp.io.read_one_plan_workbook(
            path,
            fmu_boundary=polys,
            fmu_site_types=["River", "Lake", "Estuary"],
            config="horizons_one_plan",
        )["state"]
    fmu = "Freshwater.Management.Unit.FMU"
    assert f"{fmu} (workbook)" in out.columns
    assert set(out.loc[out["SiteType"] != "Beach", fmu]) <= {"West FMU", "East FMU"}
    beach = out[out["SiteType"] == "Beach"]
    assert (beach[fmu] == beach[f"{fmu} (workbook)"]).all()
