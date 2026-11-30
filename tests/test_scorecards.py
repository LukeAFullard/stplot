"""Tests for researched infographic templates in stplot.plots.scorecards."""

from __future__ import annotations

from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
import pytest

from stplot.plots import (
    beeswarm_nof_plot,
    bullet_scorecard,
    ecosystem_flower_plot,
    intervention_spotlight_card,
    rank_bump_chart,
    save_figure,
    swim_season_calendar,
    water_quality_stripes,
)

matplotlib.use("Agg")


def test_ecosystem_flower_plot_summarized_and_site_level(tmp_path: Path) -> None:
    # Pre-summarized mode
    df_sum = pd.DataFrame(
        {
            "npID": ["ECOLI", "DRP", "NO3N", "MCI", "CLAR", "PERI"],
            "Score": [62, 74, 88, 55, 79, 48],
            "NOF_Grade": ["C", "B", "A", "C", "B", "D"],
            "n_sites": [18, 20, 20, 15, 18, 12],
        }
    )
    fig, ax = ecosystem_flower_plot(
        df_sum,
        score_col="Score",
        weight_col="n_sites",
        center_label="B",
        center_sublabel="Manawatū FMU",
        title="Manawatū Ecosystem Health Flower",
        subtitle="Petal length = % sites in Band A/B; width = site count",
    )
    out = save_figure(fig, tmp_path / "flower_sum.png")
    plt.close(fig)
    assert out.exists() and out.stat().st_size > 1000

    # Site-level auto-aggregation mode (One Plan pass/fail)
    df_sites = pd.DataFrame(
        {
            "Attr": ["DRP", "DRP", "DRP", "SIN", "SIN", "ECOLI", "ECOLI"],
            "Pass": ["Pass", "Pass", "Fail", "Pass", "Fail", "Fail", "Fail"],
        }
    )
    fig2, _ = ecosystem_flower_plot(
        df_sites,
        indicator_col="Attr",
        grade_col="Pass",
        palette_name="one_plan_report",
        config="horizons_one_plan",
    )
    out2 = save_figure(fig2, tmp_path / "flower_sites.png")
    plt.close(fig2)
    assert out2.exists()

    with pytest.raises(ValueError, match="empty"):
        ecosystem_flower_plot(pd.DataFrame(columns=["npID", "NOF_Grade"]))


def test_water_quality_stripes_multi_and_minimal(tmp_path: Path) -> None:
    periods = [f"{y}-{y + 4}" for y in range(2010, 2022)]
    rows = []
    for fmu, seq in [
        ("Rangitīkei", ["B", "B", "B", "A", "A", "A", "A", "B", "A", "A", "A", "A"]),
        ("Manawatū", ["D", "D", "D", "C", "C", "C", "C", "C", "B", "B", "B", "B"]),
        ("Whanganui", ["C", "C", "B", "B", "B", "B", "B", "A", "A", "A", "A", "A"]),
    ]:
        for p, g in zip(periods, seq, strict=False):
            rows.append({"FMU": fmu, "yearz": p, "NOF_Grade": g})
    df = pd.DataFrame(rows)

    fig, _ = water_quality_stripes(
        df,
        entity_col="FMU",
        title="River Quality Stripes (2010–2025)",
        subtitle="Annual rolling 5-year DRP NOF Grade per FMU",
    )
    out = save_figure(fig, tmp_path / "stripes.png")
    plt.close(fig)
    assert out.exists() and out.stat().st_size > 1000

    # Minimal single-strip poster mode
    fig_min, _ = water_quality_stripes(df[df["FMU"] == "Manawatū"], minimal=True)
    out_min = save_figure(fig_min, tmp_path / "stripes_min.png")
    plt.close(fig_min)
    assert out_min.exists()

    with pytest.raises((KeyError, ValueError), match="Missing required column"):
        water_quality_stripes(pd.DataFrame({"wrong": [1]}))


def test_bullet_scorecard_and_overrides(tmp_path: Path) -> None:
    df = pd.DataFrame(
        {
            "npID": ["NO3N", "NH4N", "DRP", "CLAR", "MCI", "ECOLI"],
            "PctPass": [91, 88, 76, 68, 61, 44],
            "Target": [85, 85, 80, 75, 70, 75],
        }
    )
    fig, _ = bullet_scorecard(
        df,
        value_col="PctPass",
        target_col="Target",
        title="Regional Attribute Scorecard vs One Plan Targets",
        subtitle="Dark bar = % sites passing; vertical marker = target",
    )
    out = save_figure(fig, tmp_path / "bullet.png")
    plt.close(fig)
    assert out.exists() and out.stat().st_size > 1000

    with pytest.raises(ValueError, match="empty"):
        bullet_scorecard(pd.DataFrame(columns=["npID", "Value"]))


def test_beeswarm_nof_plot_with_thresholds_and_highlights(tmp_path: Path) -> None:
    df = pd.DataFrame(
        {
            "sID": [f"Site {i}" for i in range(1, 25)],
            "FMU": ["Manawatū"] * 12 + ["Rangitīkei"] * 12,
            "Median": [
                0.004,
                0.006,
                0.008,
                0.011,
                0.014,
                0.016,
                0.019,
                0.022,
                0.026,
                0.031,
                0.038,
                0.045,
                0.003,
                0.004,
                0.005,
                0.006,
                0.008,
                0.009,
                0.010,
                0.012,
                0.015,
                0.017,
                0.020,
                0.028,
            ],
            "NOF_Grade": [
                "A",
                "A",
                "B",
                "B",
                "C",
                "C",
                "D",
                "D",
                "D",
                "D",
                "D",
                "D",
                "A",
                "A",
                "A",
                "A",
                "B",
                "B",
                "B",
                "C",
                "C",
                "C",
                "D",
                "D",
            ],
        }
    )
    thresholds = [
        ("A", 0.0, 0.006),
        ("B", 0.006, 0.010),
        ("C", 0.010, 0.018),
        ("D", 0.018, 0.050),
    ]
    fig, _ = beeswarm_nof_plot(
        df,
        group_col="FMU",
        thresholds=thresholds,
        nbl_value=0.018,
        highlight_sites=["Site 12", "Site 14"],
        ylabel="DRP Median (mg/L)",
        title="DRP Site Distribution Across NPS-FM Bands",
    )
    out = save_figure(fig, tmp_path / "beeswarm.png")
    plt.close(fig)
    assert out.exists() and out.stat().st_size > 1000


def test_rank_bump_chart(tmp_path: Path) -> None:
    df = pd.DataFrame(
        {
            "FMU": [
                "Rangitīkei",
                "Whanganui",
                "Manawatū",
                "Horowhenua",
                "Tararua",
                "Rangitīkei",
                "Whanganui",
                "Manawatū",
                "Horowhenua",
                "Tararua",
                "Rangitīkei",
                "Whanganui",
                "Manawatū",
                "Horowhenua",
                "Tararua",
            ],
            "yearz": ["2011–2015"] * 5 + ["2016–2020"] * 5 + ["2021–2025"] * 5,
            "PctPass": [
                82,
                75,
                58,
                49,
                66,
                84,
                79,
                65,
                52,
                63,
                86,
                81,
                74,
                55,
                62,
            ],
        }
    )
    fig, _ = rank_bump_chart(
        df,
        entity_col="FMU",
        value_col="PctPass",
        period_order=["2011–2015", "2016–2020", "2021–2025"],
        highlight_entities=["Manawatū", "Rangitīkei"],
        title="FMU Compliance Rank Over Time",
    )
    out = save_figure(fig, tmp_path / "bump.png")
    plt.close(fig)
    assert out.exists() and out.stat().st_size > 1000

    with pytest.raises(ValueError, match="At least 2 periods"):
        rank_bump_chart(df[df["yearz"] == "2021–2025"], entity_col="FMU", value_col="PctPass")


def test_swim_season_calendar(tmp_path: Path) -> None:
    rows = []
    seasons = ["2020–21", "2021–22", "2022–23", "2023–24", "2024–25"]
    months = ["Nov", "Dec", "Jan", "Feb", "Mar"]
    grid = [
        ["Green", "Green", "Amber", "Red", "Green"],
        ["Green", "Amber", "Amber", "Green", "Green"],
        ["Amber", "Red", "Red", "Amber", "Green"],
        ["Green", "Green", "Green", "Amber", "Green"],
        ["Green", "Green", "Green", "Green", "Green"],
    ]
    for s, r in zip(seasons, grid, strict=False):
        for m, st in zip(months, r, strict=False):
            rows.append({"Season": s, "Month": m, "Status": st})
    df = pd.DataFrame(rows)

    fig, _ = swim_season_calendar(
        df,
        month_order=months,
        title="Manawatū at Fitzherbert — Swim Season Calendar",
        subtitle="Monthly recreational suitability (Nov–Mar)",
    )
    out = save_figure(fig, tmp_path / "swim_cal.png")
    plt.close(fig)
    assert out.exists() and out.stat().st_size > 1000


def test_intervention_spotlight_card_with_and_without_ts(tmp_path: Path) -> None:
    ts = pd.DataFrame(
        {
            "yearz": [
                "2015",
                "2016",
                "2017",
                "2018",
                "2019",
                "2020",
                "2021",
                "2022",
                "2023",
                "2024",
            ],
            "Median": [0.036, 0.038, 0.034, 0.035, 0.029, 0.019, 0.015, 0.013, 0.012, 0.011],
        }
    )
    fig, _ = intervention_spotlight_card(
        site_name="Manawatū at Opiki",
        intervention_title="Wastewater Treatment Plant Upgrade",
        indicator_label="Dissolved Reactive Phosphorus (DRP)",
        before_grade="D",
        after_grade="B",
        before_value=0.035,
        after_value=0.012,
        unit="mg/L",
        before_period="2015–2018",
        after_period="2021–2024",
        timeseries_df=ts,
        intervention_index=4.0,
        intervention_label="2019 Upgrade",
        summary_note="Post-upgrade median DRP fell by 66%, lifting the site from Band D to Band B.",
    )
    out = save_figure(fig, tmp_path / "spotlight.png")
    plt.close(fig)
    assert out.exists() and out.stat().st_size > 1000

    # Without timeseries_df (falls back to Before vs After bar)
    fig2, _ = intervention_spotlight_card(
        site_name="Oroua at Awahuri",
        intervention_title="Riparian Exclusion & Planting",
        indicator_label="E. coli (Median)",
        before_grade="E",
        after_grade="C",
        before_value=620,
        after_value=240,
        unit="cfu/100mL",
    )
    out2 = save_figure(fig2, tmp_path / "spotlight_bar.png")
    plt.close(fig2)
    assert out2.exists()
