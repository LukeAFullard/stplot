"""Tests for stplot.transform helpers."""

from __future__ import annotations

import pandas as pd
import pytest

from stplot.transform import (
    assign_zones,
    order_categories,
    standardize_columns,
    summarise_by_group,
    validate_columns,
)


def test_validate_columns_raises_descriptive_error(sample_state_df: pd.DataFrame) -> None:
    validate_columns(sample_state_df, ["sID", "NOF_Grade"])
    with pytest.raises(KeyError, match="Missing required column"):
        validate_columns(sample_state_df, ["sID", "DoesNotExist"], context="test_fn")


def test_standardize_columns_does_not_mutate(sample_state_df: pd.DataFrame) -> None:
    original_cols = list(sample_state_df.columns)
    renamed = standardize_columns(sample_state_df, {"sID": "SiteID"})
    assert "SiteID" in renamed.columns
    assert list(sample_state_df.columns) == original_cols


def test_order_categories_preserves_canonical_order_and_extras(
    sample_state_df: pd.DataFrame,
) -> None:
    df = sample_state_df.copy()
    df.loc[0, "NOF_Grade"] = "fixme"
    ordered = order_categories(df)
    assert isinstance(ordered["NOF_Grade"].dtype, pd.CategoricalDtype)
    cats = list(ordered["NOF_Grade"].cat.categories)
    assert cats[:4] == ["A", "B", "C", "D"]
    assert "fixme" in cats
    # Original DataFrame unchanged
    assert not isinstance(df["NOF_Grade"].dtype, pd.CategoricalDtype)


def test_assign_zones_keep_warn_raise(
    sample_state_df: pd.DataFrame,
    sample_zone_lookup: pd.DataFrame,
) -> None:
    base = sample_state_df.drop(columns=["Freshwater.Management.Unit.FMU"])

    # Default: keep unmatched as "Unassigned"
    assigned = assign_zones(base, sample_zone_lookup)
    assert "Freshwater.Management.Unit.FMU" not in base.columns  # pure function
    unmatched_zone = assigned.loc[
        assigned["sID"] == "Whanganui at Te Maire", "Freshwater.Management.Unit.FMU"
    ].iloc[0]
    assert unmatched_zone == "Unassigned"

    # Warn on unmatched
    with pytest.warns(UserWarning, match="not matched in zone lookup"):
        assign_zones(base, sample_zone_lookup, on_missing="warn", unmatched="Other")

    # Raise on unmatched
    with pytest.raises(ValueError, match="not matched in zone lookup"):
        assign_zones(base, sample_zone_lookup, on_missing="raise")


def test_assign_zones_custom_column_overrides() -> None:
    df = pd.DataFrame({"SiteCode": ["S1", "S2"], "Band": ["A", "B"]})
    lookup = pd.DataFrame({"Code": ["S1", "S2"], "Region": ["North", "South"]})
    out = assign_zones(
        df,
        lookup,
        site_col="SiteCode",
        zone_col="CustomZone",
        lookup_site_col="Code",
        lookup_zone_col="Region",
    )
    assert list(out["CustomZone"]) == ["North", "South"]


def test_summarise_by_group_counts_and_percentages(sample_state_df: pd.DataFrame) -> None:
    counts = summarise_by_group(sample_state_df, normalize=False)
    assert counts.loc["Manawatu"].sum() == 3

    pcts = summarise_by_group(sample_state_df, normalize=True)
    assert pcts.loc["Manawatu"].sum() == pytest.approx(100.0)
