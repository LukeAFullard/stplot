"""Tests for clean human-readable logarithmic axis formatting across Matplotlib and Plotly."""

from __future__ import annotations

from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd

from stplot.plots import (
    beeswarm_nof_plot,
    save_figure,
    state_lollipop,
    state_over_time,
    top_bottom_sites_plot,
)
from stplot.theme import build_plotly_log_axis, format_log_axis, format_log_value

matplotlib.use("Agg")


def test_format_log_value_plain_numbers() -> None:
    assert format_log_value(0.001) == "0.001"
    assert format_log_value(0.01) == "0.01"
    assert format_log_value(0.1) == "0.1"
    assert format_log_value(1.0) == "1"
    assert format_log_value(10.0) == "10"
    assert format_log_value(100.0) == "100"
    assert format_log_value(1000.0) == "1,000"
    assert format_log_value(10000.0) == "10,000"
    assert format_log_value(0.0) == ""
    assert format_log_value(-5.0) == ""


def test_format_log_axis_matplotlib_and_plotly_log_axis() -> None:
    fig, ax = plt.subplots()
    ax.plot([1, 2, 3], [0.002, 0.02, 0.5])
    format_log_axis(ax, "y", show_minor_grid=True)
    assert ax.get_yscale() == "log"
    plt.close(fig)

    p_axis = build_plotly_log_axis([15, 120, 850, 4200])
    assert p_axis["type"] == "log"
    assert p_axis["tickmode"] == "array"
    assert "100" in p_axis["ticktext"]
    assert "1,000" in p_axis["ticktext"]


def test_plots_with_clean_log_scale(tmp_path: Path) -> None:
    df_ecoli = pd.DataFrame(
        {
            "sID": [f"Site {i:02d}" for i in range(1, 13)],
            "npID": ["ECOLI"] * 12,
            "FMU": ["Rangitīkei"] * 6 + ["Manawatū"] * 6,
            "yearz": [f"{2014 + i}-{2018 + i}" for i in range(12)],
            "Median": [12, 24, 48, 85, 130, 190, 260, 410, 620, 980, 1850, 3600],
            "NOF_Grade": ["A", "A", "A", "B", "B", "C", "C", "D", "D", "E", "E", "E"],
            "TrendDirection": ["Improving"] * 6 + ["Degrading"] * 6,
        }
    )

    # 1. top_bottom_sites_plot on log scale
    fig1, _ = top_bottom_sites_plot(
        df_ecoli,
        n=4,
        unit="cfu/100mL",
        log_scale=True,
        title="E. coli — Best 4 & Worst 4 Sites (Log Scale)",
    )
    out1 = save_figure(fig1, tmp_path / "top_bottom_log.png")
    plt.close(fig1)
    assert out1.exists()

    # 2. beeswarm_nof_plot on log scale
    fig2, _ = beeswarm_nof_plot(df_ecoli, group_col="FMU", log_scale=True)
    out2 = save_figure(fig2, tmp_path / "beeswarm_log.png")
    plt.close(fig2)
    assert out2.exists()

    # 3. Plotly state_lollipop & state_over_time on log scale
    fig3 = state_lollipop(df_ecoli, log_scale=True, title="E. coli Lollipop (Log)")
    assert fig3.layout.xaxis.type == "log"
    assert "1,000" in fig3.layout.xaxis.ticktext

    fig4 = state_over_time(
        df_ecoli.assign(sID="Manawatū at Opiki"),
        log_y=True,
        ylabel="E. coli (cfu/100mL)",
    )
    assert fig4.layout.yaxis.type == "log"
    assert "1,000" in fig4.layout.yaxis.ticktext
