"""Tests for interactive Plotly map templates (fmu_state_map_plotly & state_trend_map_plotly)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

import stplot as stp


@pytest.fixture
def nztm_state_trend_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "sID": ["Site A", "Site B", "Site C", "Site D"],
            "NOF_Grade": ["A", "B", "C", "D"],
            "Median": [0.005, 0.012, 0.025, 0.055],
            "DirectionConf": [
                "Very likely improving",
                "As likely as not",
                "Likely degrading",
                "Virtually certain degrading",
            ],
            "NZTM.X": [1815000.0, 1805000.0, 1775000.0, 1790000.0],
            "NZTM.Y": [5525000.0, 5565000.0, 5580000.0, 5495000.0],
        }
    )


def test_fmu_state_map_plotly_basemap_and_offline(
    nztm_state_trend_df: pd.DataFrame, tmp_path: Path
) -> None:
    fig = stp.plots.fmu_state_map_plotly(
        nztm_state_trend_df, basemap=True, title="Interactive State Map"
    )
    assert len(fig.data) == 4
    out = tmp_path / "state_map.html"
    stp.plots.save_figure(fig, out)
    assert out.exists() and out.stat().st_size > 0

    fig_offline = stp.plots.fmu_state_map_plotly(
        nztm_state_trend_df, basemap=False, title="Offline State Map"
    )
    assert len(fig_offline.data) == 4


def test_state_trend_map_plotly_basemap_and_offline(
    nztm_state_trend_df: pd.DataFrame, tmp_path: Path
) -> None:
    fig = stp.plots.state_trend_map_plotly(nztm_state_trend_df, basemap=True)
    assert len(fig.data) == 4
    out = tmp_path / "state_trend_map.html"
    stp.plots.save_figure(fig, out)
    assert out.exists() and out.stat().st_size > 0

    fig_offline = stp.plots.state_trend_map_plotly(nztm_state_trend_df, basemap=False)
    assert len(fig_offline.data) == 4


def test_plotly_maps_missing_column_raises(nztm_state_trend_df: pd.DataFrame) -> None:
    bad = nztm_state_trend_df.drop(columns=["NZTM.X"])
    with pytest.raises((ValueError, KeyError)):
        stp.plots.fmu_state_map_plotly(bad)
    with pytest.raises((ValueError, KeyError)):
        stp.plots.state_trend_map_plotly(bad)
