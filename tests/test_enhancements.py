"""Tests for the audit §3 plot / infographic enhancements."""

from __future__ import annotations

from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
import pytest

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


# --- 3. bullet_scorecard row limit ----------------------------------------------------


def test_bullet_scorecard_limits_rows_to_worst(tmp_path: Path) -> None:
    df = pd.DataFrame({"npID": [f"M{i:02d}" for i in range(40)], "Value": list(range(40))})
    fig, ax = stp.plots.bullet_scorecard(df, indicator_col="npID", max_rows=10)
    labels = [t.get_text() for t in ax.get_yticklabels()]
    notes = [t.get_text() for t in ax.texts if t.get_text().startswith("Showing")]
    stp.plots.save_figure(fig, tmp_path / "b.png")
    plt.close(fig)
    assert len(labels) == 10 and "M00" in labels and "M39" not in labels
    assert notes == ["Showing 10 of 40 rows (furthest below target)"]

    fig, ax = stp.plots.bullet_scorecard(df, indicator_col="npID", max_rows=None)
    assert len(ax.get_yticklabels()) == 40
    plt.close(fig)


# --- 4. ecosystem_flower_plot label collisions -----------------------------------------


def test_flower_plot_aggregates_duplicate_indicators() -> None:
    df = pd.DataFrame({"npID": ["DRP"] * 5 + ["NH4"] * 5, "Score": [10, 20, 30, 40, 50] * 2})
    fig, ax = stp.plots.ecosystem_flower_plot(df, indicator_col="npID", score_col="Score")
    petal_labels = [t.get_text() for t in ax.texts if "%" in t.get_text() and "\n" in t.get_text()]
    plt.close(fig)
    assert len(petal_labels) == 2 and all("30%" in t for t in petal_labels)


def test_flower_plot_many_petals_use_radial_labels_and_cap(tmp_path: Path) -> None:
    df = pd.DataFrame({"npID": [f"Indicator {i}" for i in range(20)], "Score": range(0, 100, 5)})
    fig, ax = stp.plots.ecosystem_flower_plot(df, indicator_col="npID", score_col="Score")
    rotated = [t for t in ax.texts if t.get_rotation() not in (0.0,)]
    stp.plots.save_figure(fig, tmp_path / "f.png")
    plt.close(fig)
    assert len(rotated) >= 15
    big = pd.DataFrame({"npID": [f"I{i}" for i in range(50)], "Score": [50] * 50})
    with pytest.raises(ValueError, match="cannot be labelled"):
        stp.plots.ecosystem_flower_plot(big, indicator_col="npID", score_col="Score")
