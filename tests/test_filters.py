"""Tests for stplot.transform.filters pre-analysis helpers."""

from __future__ import annotations

import pandas as pd

from stplot.transform import (
    build_fmu_vs_region_table,
    derive_pass_fail,
    derive_trend_direction_3level,
    filter_sites,
    split_by_site_group,
)


def test_filter_sites_npsfm_and_valid_only() -> None:
    df = pd.DataFrame(
        {
            "sID": ["S1", "S2", "S3", "S4"],
            "npID": ["DRP", "DRP", "ECOLI", "DRP"],
            "Status": ["RepSite", "Impact", "RepSite", "RepSite"],
            "Freshwater.Management.Unit.FMU": ["Manawatu", "Manawatu", "Manawatu", "Whanganui"],
            "FilterOK": [True, True, True, False],
        }
    )
    filtered = filter_sites(df, status="RepSite", fmu="Manawatu", indicator="DRP", valid_only=True)
    assert list(filtered["sID"]) == ["S1"]
    assert len(df) == 4  # non-mutating


def test_filter_sites_one_plan_string_nok() -> None:
    df = pd.DataFrame(
        {
            "Site.Name": ["R1", "R2", "L1"],
            "SiteType": ["River", "River", "Lake"],
            "Status": ["RepSite", "RepSite", "Lake"],
            "nOK": ["OK", "Insufficient data", "OK"],
        }
    )
    filtered = filter_sites(df, site_type="River", valid_only=True, config="horizons_one_plan")
    assert list(filtered["Site.Name"]) == ["R1"]


def test_split_by_site_group() -> None:
    df = pd.DataFrame(
        {
            "sID": ["S1", "S2", "S3"],
            "Status": ["RepSite", "Impact", "RepSite"],
        }
    )
    groups = split_by_site_group(df, col_key="site_status")
    assert set(groups.keys()) == {"RepSite", "Impact"}
    assert len(groups["RepSite"]) == 2
    assert len(groups["Impact"]) == 1


def test_derive_pass_fail() -> None:
    df = pd.DataFrame(
        {
            "Site.Name": ["S1", "S2", "S3"],
            "SitePasses": [True, False, False],
            "nOK": ["OK", "OK", "Insufficient data"],
        }
    )
    out = derive_pass_fail(df, config="horizons_one_plan")
    assert list(out["ComplianceResult"]) == ["Pass", "Fail", "Insufficient data"]

    out_na = derive_pass_fail(df, include_insufficient=False, config="horizons_one_plan")
    assert pd.isna(out_na.loc[2, "ComplianceResult"])


def test_derive_trend_direction_3level() -> None:
    df = pd.DataFrame(
        {
            "sID": ["S1", "S2", "S3", "S4", "S5"],
            "DirectionConf": [
                "Virtually certain",
                "Likely",
                "As likely as not",
                "Extremely unlikely",
                "Not Analysed",
            ],
        }
    )
    out = derive_trend_direction_3level(df)
    assert list(out["TrendSummary"]) == [
        "Improving",
        "Improving",
        "Indeterminate",
        "Degrading",
        "Not Analysed",
    ]


def test_build_fmu_vs_region_table(sample_state_df: pd.DataFrame) -> None:
    table = build_fmu_vs_region_table(
        sample_state_df,
        fmu="Manawatu",
        include_empty_categories=False,
    )
    assert list(table.index) == ["Manawatu FMU", "Whole Region"]
    assert list(table.columns) == ["A", "B", "C", "D"]
    assert table.loc["Manawatu FMU", "A"] == "33.3% (1)"
    assert table.loc["Whole Region", "A"] == "33.3% (2)"
