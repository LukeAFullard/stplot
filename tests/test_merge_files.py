"""Tests for merging State + Trends tables and multi-period historical State files."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from stplot.io import merge_period_files
from stplot.transform import combine_period_dataframes, merge_state_and_trends


def test_merge_state_and_trends_with_period_filters() -> None:
    state_df = pd.DataFrame(
        {
            "sID": ["S1", "S2", "S3", "S1"],
            "npID": ["DRP", "DRP", "DRP", "DRP"],
            "yearz": ["2021-2025", "2021-2025", "2021-2025", "2016-2020"],
            "NOF_Grade": ["B", "D", "A", "C"],
            "Median": [0.008, 0.028, 0.004, 0.015],
            "Freshwater.Management.Unit.FMU": ["Manawatu", "Manawatu", "Rangitikei", "Manawatu"],
        }
    )
    trend_df = pd.DataFrame(
        {
            "sID": ["S1", "S2", "S1"],
            "npID": ["DRP", "DRP", "DRP"],
            "Trend_Period": ["10 year", "10 year", "20 year"],
            "DirectionConf": ["Very likely", "Very unlikely", "Likely"],
            "Percent.annual.change": [-4.2, 5.1, -2.0],
            "Freshwater.Management.Unit.FMU": ["Manawatu", "Manawatu", "Manawatu"],
        }
    )

    merged = merge_state_and_trends(
        state_df,
        trend_df,
        state_period="2021-2025",
        trend_period="10 year",
    )
    # 3 sites in 2021-2025; S3 has no trend row (preserved via left join), no duplicate FMU col
    assert len(merged) == 3
    assert "Freshwater.Management.Unit.FMU" in merged.columns
    assert "Freshwater.Management.Unit.FMU_state" not in merged.columns
    assert merged.loc[merged["sID"] == "S1", "Percent.annual.change"].iloc[0] == pytest.approx(-4.2)
    assert pd.isna(merged.loc[merged["sID"] == "S3", "Percent.annual.change"].iloc[0])


def test_merge_period_files_dict_excel_and_auto_filename(tmp_path: Path) -> None:
    df_15 = pd.DataFrame(
        {
            "Site.Name": ["Site A", "Site B"],
            "VarName": ["DRP", "DRP"],
            "SitePasses": [False, True],
            "nOK": ["OK", "OK"],
        }
    )
    df_20 = pd.DataFrame(
        {
            "Site.Name": ["Site A", "Site B"],
            "VarName": ["DRP", "DRP"],
            "SitePasses": [True, True],
            "nOK": ["OK", "OK"],
        }
    )

    # 1. Excel files with custom sheet_name via explicit dict
    x1 = tmp_path / "OnePlan_2015_2020.xlsx"
    x2 = tmp_path / "OnePlan_2020_2025.xlsx"
    df_15.to_excel(x1, sheet_name="One Plan", index=False)
    df_20.to_excel(x2, sheet_name="One Plan", index=False)

    combined_xlsx = merge_period_files(
        {"2015–2020": x1, "2020–2025": x2},
        sheet_name="One Plan",
        source_file_col="SourceFile",
        config="horizons_one_plan",
    )
    assert len(combined_xlsx) == 4
    assert list(combined_xlsx["Period"].cat.categories) == ["2015–2020", "2020–2025"]
    assert set(combined_xlsx["SourceFile"]) == {"OnePlan_2015_2020.xlsx", "OnePlan_2020_2025.xlsx"}

    # 2. CSV files with automatic period extraction from filenames
    c1 = tmp_path / "OnePlan_2020-2025.csv"
    c2 = tmp_path / "OnePlan_2015-2020.csv"
    df_20.to_csv(c1, index=False)
    df_15.to_csv(c2, index=False)

    combined_auto = merge_period_files([c1, c2], config="horizons_one_plan")
    assert list(combined_auto["Period"].cat.categories) == ["2015–2020", "2020–2025"]
    assert len(combined_auto) == 4

    # 3. Unparseable filename raises clear ValueError
    bad_csv = tmp_path / "OnePlan_latest.csv"
    df_20.to_csv(bad_csv, index=False)
    with pytest.raises(ValueError, match="Could not infer period label"):
        merge_period_files([bad_csv])


def test_combine_period_dataframes() -> None:
    d1 = pd.DataFrame({"sID": ["S1"], "NOF_Grade": ["D"]})
    d2 = pd.DataFrame({"sID": ["S1"], "NOF_Grade": ["B"]})
    out = combine_period_dataframes({"2020–2025": d2, "2015–2020": d1})
    assert list(out["yearz"].cat.categories) == ["2015–2020", "2020–2025"]
    assert out["NOF_Grade"].tolist() == ["D", "B"]
