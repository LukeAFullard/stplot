"""Whole region vs one FMU: ``stplot.transform.select_area``."""

from __future__ import annotations

import pandas as pd
import pytest

from stplot.config import load_config
from stplot.transform import select_area

CFG = load_config("horizons_one_plan")
FMU = "Freshwater.Management.Unit.FMU"


@pytest.fixture
def results() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Site.Name": ["A", "B", "C", "D"],
            FMU: ["Manawatū", "Kai Iwi", "Manawatū ", None],
            "SitePasses": [True, False, True, False],
        }
    )


@pytest.mark.parametrize("area", [None, "Whole region", "region", "(All)", "", []])
def test_whole_region_keeps_every_row(results: pd.DataFrame, area: object) -> None:
    out = select_area(results, area, config=CFG)
    assert len(out) == len(results)
    assert out is not results  # a copy


def test_one_fmu_ignores_case_spaces_and_macrons(results: pd.DataFrame) -> None:
    out = select_area(results, "manawatu", config=CFG)
    assert out["Site.Name"].tolist() == ["A", "C"]
    assert len(results) == 4  # caller's frame untouched


def test_several_fmus_and_explicit_column(results: pd.DataFrame) -> None:
    renamed = results.rename(columns={FMU: "Zone"})
    out = select_area(renamed, ["Kai Iwi", "Manawatū"], zone_col="Zone", config=CFG)
    assert out["Site.Name"].tolist() == ["A", "B", "C"]


def test_missing_column_and_unknown_fmu_raise(results: pd.DataFrame) -> None:
    with pytest.raises(KeyError, match="select_area"):
        select_area(results.drop(columns=FMU), "Kai Iwi", config=CFG)
    with pytest.raises(ValueError, match="Available"):
        select_area(results, "Whanganui", config=CFG)


def test_selects_boundary_polygons() -> None:
    gpd = pytest.importorskip("geopandas")
    from shapely.geometry import box

    polys = gpd.GeoDataFrame(
        {"Name": ["Manawatu", "Kai Iwi"]}, geometry=[box(0, 0, 1, 1), box(1, 0, 2, 1)]
    )
    out = select_area(polys, "Manawatū", zone_col="Name", config=CFG)
    assert isinstance(out, gpd.GeoDataFrame)
    assert out["Name"].tolist() == ["Manawatu"]
