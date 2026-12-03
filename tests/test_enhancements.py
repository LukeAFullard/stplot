"""Tests for the audit §3 plot / infographic enhancements."""

from __future__ import annotations

from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp
from stplot.config import column_display_label

matplotlib.use("Agg")


def _demo() -> pd.DataFrame:
    rows = []
    for i in range(24):
        rows.append(
            {
                "sID": f"S{i:02d}",
                "Freshwater.Management.Unit.FMU": ["North", "South", "East"][i % 3],
                "npID": ["DRP", "ECOLI"][i % 2],
                "NOF_Grade": ["A", "B", "C", "D"][i % 4],
                "Median": 0.01 * (i + 1),
            }
        )
    return pd.DataFrame(rows)


# --- 1. Readable axis / legend titles -------------------------------------------------


def test_column_display_label_maps_roles_and_cleans_names() -> None:
    cfg = stp.load_config("npsfm_lawa")
    assert column_display_label("Freshwater.Management.Unit.FMU", cfg) == "FMU"
    assert column_display_label("NOF_Grade", cfg) == "State Band"
    assert column_display_label("my_custom.col", cfg) == "my custom col"
    assert column_display_label("Percentage of sites (%)", cfg) == "Percentage of sites (%)"


def test_column_display_label_respects_config_labels() -> None:
    cfg = stp.load_config("npsfm_lawa")
    cfg.labels["NOF_Grade"] = "NOF attribute band"
    assert column_display_label("NOF_Grade", cfg) == "NOF attribute band"


def test_state_band_bar_axis_titles_are_readable(tmp_path: Path) -> None:
    fig, ax = stp.plots.state_band_bar(_demo(), config="npsfm_lawa")
    legend = ax.get_legend()
    assert "Freshwater." not in ax.get_xlabel()
    assert legend is None or legend.get_title().get_text() != "NOF_Grade"
    stp.plots.save_figure(fig, tmp_path / "s.png")
    plt.close(fig)
