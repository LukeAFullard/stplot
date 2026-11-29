"""Tests and smoke checks for stplot.plots templates and export."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import pytest

from stplot.plots import save_figure, state_band_bar


def test_state_band_bar_default_and_save(
    sample_state_df: pd.DataFrame,
    tmp_path: Path,
) -> None:
    fig, ax = state_band_bar(
        sample_state_df,
        title="NPS-FM State by FMU",
    )
    try:
        assert ax.get_title() == "NPS-FM State by FMU"
        out = save_figure(fig, tmp_path / "nested" / "state_bar.png")
        assert out.exists()
        assert out.stat().st_size > 0
    finally:
        plt.close(fig)


def test_state_band_bar_overrides_and_existing_axes(
    sample_state_df: pd.DataFrame,
) -> None:
    custom_df = sample_state_df.rename(
        columns={"Freshwater.Management.Unit.FMU": "MyZone", "NOF_Grade": "MyBand"}
    )
    fig, existing_ax = plt.subplots()
    try:
        returned_fig, returned_ax = state_band_bar(
            custom_df,
            group_col="MyZone",
            band_col="MyBand",
            normalize=False,
            horizontal=True,
            palette={"A": "#111111", "B": "#222222", "C": "#333333", "D": "#444444"},
            ax=existing_ax,
        )
        assert returned_fig is fig
        assert returned_ax is existing_ax
    finally:
        plt.close(fig)


def test_state_band_bar_missing_column_raises(sample_state_df: pd.DataFrame) -> None:
    with pytest.raises(KeyError, match="Missing required column"):
        state_band_bar(sample_state_df, group_col="NonExistentZone")


def test_save_figure_unsupported_type_raises(tmp_path: Path) -> None:
    with pytest.raises(TypeError, match="Unsupported figure type"):
        save_figure(object(), tmp_path / "bad.png")
