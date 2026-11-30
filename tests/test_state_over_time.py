"""Tests for interactive Plotly state_over_time and state_over_time_comparison templates."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from stplot.plots import save_figure, state_over_time, state_over_time_comparison


def _sample_rolling_df() -> pd.DataFrame:
    periods = [f"{y} - {y + 4}" for y in range(2012, 2022)]
    rows = []
    whirokino = [0.029, 0.025, 0.022, 0.019, 0.017, 0.020, 0.021, 0.022, 0.023, 0.021]
    hopelands = [0.024, 0.023, 0.022, 0.023, 0.024, 0.024, 0.027, 0.028, 0.029, 0.026]
    for p, v1, v2 in zip(periods, whirokino, hopelands, strict=True):
        rows.append(
            {
                "sID": "Manawatū at Whirokino",
                "yearz": p,
                "Median": v1,
                "NOF_Grade": "C" if v1 <= 0.018 else "D",
            }
        )
        rows.append(
            {
                "sID": "Manawatū at Hopelands",
                "yearz": p,
                "Median": v2,
                "NOF_Grade": "C" if v2 <= 0.018 else "D",
            }
        )
    return pd.DataFrame(rows)


def test_state_over_time_single_and_comparison(tmp_path: Path) -> None:
    df = _sample_rolling_df()
    thresholds = [
        ("A", 0.0, 0.006),
        ("B", 0.006, 0.010),
        ("C", 0.010, 0.018),
        ("D", 0.018, 0.040),
    ]

    # Single site
    single_df = df[df["sID"] == "Manawatū at Whirokino"]
    fig1 = state_over_time(
        single_df,
        thresholds=thresholds,
        ylabel="DRP (Median, mg/L)",
    )
    out1 = save_figure(fig1, tmp_path / "single.html")
    assert out1.exists() and out1.stat().st_size > 2000

    # Two-site comparison
    fig2 = state_over_time_comparison(
        df,
        sites=["Manawatū at Whirokino", "Manawatū at Hopelands"],
        thresholds=thresholds,
        ylabel="DRP (Median, mg/L)",
    )
    out2 = save_figure(fig2, tmp_path / "compare.html")
    assert out2.exists() and out2.stat().st_size > 2000

    # Requiring 2+ sites in state_over_time_comparison
    with pytest.raises(ValueError, match="at least 2 distinct sites"):
        state_over_time_comparison(single_df, thresholds=thresholds)
