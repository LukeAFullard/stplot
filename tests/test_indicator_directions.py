"""Tests for config-driven indicator polarity (higher_is_better vs lower_is_better)."""

from __future__ import annotations

from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
import pytest

from stplot.config import is_lower_better, load_config, resolve_indicator_direction
from stplot.plots import (
    intervention_spotlight_card,
    state_trend_lollipop,
    state_trend_quadrant,
)
from stplot.transform import derive_trend_direction_3level

matplotlib.use("Agg")


def test_default_indicator_directions_and_case_insensitivity() -> None:
    cfg = load_config()
    assert resolve_indicator_direction("CLAR", cfg) == "higher_is_better"
    assert resolve_indicator_direction("clarity", cfg) == "higher_is_better"
    assert resolve_indicator_direction("MCI", cfg) == "higher_is_better"
    assert resolve_indicator_direction("DRP", cfg) == "lower_is_better"
    assert resolve_indicator_direction("ECOLI", cfg) == "lower_is_better"
    assert is_lower_better("CLAR", cfg) is False
    assert is_lower_better("DRP", cfg) is True


def test_user_can_update_via_yaml_config_or_overrides(tmp_path: Path) -> None:
    custom_yaml = tmp_path / "custom.yaml"
    custom_yaml.write_text(
        "indicator_directions:\n"
        "  MY_CUSTOM_INDEX: higher_is_better\n"
        "  DRP: higher_is_better\n",
        encoding="utf-8",
    )
    cfg = load_config(custom_yaml)
    # Custom addition & override take effect, while defaults (CLAR, ECOLI) are inherited
    assert resolve_indicator_direction("MY_CUSTOM_INDEX", cfg) == "higher_is_better"
    assert resolve_indicator_direction("DRP", cfg) == "higher_is_better"
    assert resolve_indicator_direction("CLAR", cfg) == "higher_is_better"
    assert resolve_indicator_direction("ECOLI", cfg) == "lower_is_better"

    # Per-call dict override beats config
    assert (
        resolve_indicator_direction(
            "MY_CUSTOM_INDEX",
            cfg,
            overrides={"MY_CUSTOM_INDEX": "lower_is_better"},
        )
        == "lower_is_better"
    )
    # Explicit boolean override beats everything
    assert is_lower_better("CLAR", cfg, lower_is_better=True) is True

    # Invalid direction raises clear ValueError
    with pytest.raises(ValueError, match="Invalid indicator direction"):
        resolve_indicator_direction("CLAR", cfg, override="sideways")


def test_derive_trend_direction_3level_handles_increasing_decreasing_by_indicator() -> None:
    df = pd.DataFrame(
        {
            "npID": ["CLAR", "CLAR", "DRP", "DRP", "MY_GOOD_METRIC"],
            "DirectionConf": [
                "Very likely increasing",
                "Likely decreasing",
                "Very likely increasing",
                "Likely decreasing",
                "Very likely increasing",
            ],
        }
    )
    out = derive_trend_direction_3level(
        df,
        indicator_directions={"MY_GOOD_METRIC": "higher_is_better"},
    )
    assert out["TrendSummary"].tolist() == [
        "Improving",
        "Degrading",
        "Degrading",
        "Improving",
        "Improving",
    ]


def test_plots_auto_detect_clarity_higher_is_better() -> None:
    df = pd.DataFrame(
        {
            "sID": ["Site A", "Site B", "Site C"],
            "npID": ["CLAR", "CLAR", "CLAR"],
            "Median": [1.1, 2.4, 3.8],
            "NOF_Grade": ["C", "B", "A"],
            "Percent.annual.change": [-3.0, 2.5, 4.0],
        }
    )
    fig1, ax1 = state_trend_quadrant(df)
    texts = [t.get_text() for t in ax1.texts]
    # Top-right should be "Good & Improving" for Clarity (higher is better)
    assert any("Good & Improving" in txt for txt in texts)
    plt.close(fig1)

    fig2, _ = state_trend_lollipop(df)
    plt.close(fig2)

    fig3, _ = intervention_spotlight_card(
        site_name="Manawatū at Opiki",
        intervention_title="Catchment Sediment Control",
        indicator_label="Visual Clarity",
        before_grade="D",
        after_grade="B",
        before_value=1.1,
        after_value=2.4,
        unit="m",
    )
    plt.close(fig3)
