"""Tests for multi-domain infographic templates in stplot.plots.domains."""

from __future__ import annotations

from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
import pytest

from stplot.plots import (
    discharge_impact_card,
    domain_summary_strip,
    estuary_coastal_card,
    lake_health_card,
    save_figure,
)

matplotlib.use("Agg")


def test_domain_summary_strip(tmp_path: Path) -> None:
    domains = [
        {
            "name": "Rivers (SoE)",
            "headline": "74%",
            "headline_label": "Band A/B",
            "n_sites": 68,
            "proportions": {"A": 34, "B": 40, "C": 14, "D": 8, "E": 4},
            "trend": "Improving",
        },
        {
            "name": "Rivers (Impact)",
            "headline": "46%",
            "headline_label": "Band A/B",
            "n_sites": 24,
            "proportions": {"A": 12, "B": 34, "C": 22, "D": 20, "E": 12},
            "trend": "Indeterminate",
        },
        {
            "name": "Lakes",
            "headline": "38%",
            "headline_label": "Band A/B",
            "n_sites": 13,
            "proportions": {"A": 15, "B": 23, "C": 24, "D": 23, "E": 15},
            "trend": "Degrading",
        },
    ]
    fig, _ = domain_summary_strip(domains, subtitle="2021–2025 regional snapshot")
    out = save_figure(fig, tmp_path / "domains.png")
    plt.close(fig)
    assert out.exists() and out.stat().st_size > 1000

    with pytest.raises(ValueError, match="empty"):
        domain_summary_strip([])


def test_discharge_impact_card(tmp_path: Path) -> None:
    df = pd.DataFrame(
        {
            "npID": ["DRP", "SIN", "NH4N_adj", "ECOLI"],
            "Upstream_Grade": ["B", "A", "A", "C"],
            "Downstream_Grade": ["C", "B", "A", "D"],
            "Upstream_Value": [0.009, 0.35, 0.008, 220],
            "Downstream_Value": [0.015, 0.58, 0.011, 410],
            "Unit": ["mg/L", "mg/L", "mg/L", "cfu/100mL"],
        }
    )
    fig, _ = discharge_impact_card(
        df,
        discharge_name="Feilding Wastewater Treatment Plant",
        receiving_water="Ōroua River",
        compliance_status="Partial Compliance",
        summary_note="Downstream DRP and E. coli remain elevated; tertiary upgrade scheduled.",
    )
    out = save_figure(fig, tmp_path / "discharge.png")
    plt.close(fig)
    assert out.exists() and out.stat().st_size > 1000


def test_lake_health_card(tmp_path: Path) -> None:
    df = pd.DataFrame(
        {
            "npID": ["ChlA", "TN", "TP", "ECOLI"],
            "NOF_Grade": ["D", "D", "D", "B"],
            "Median": ["24 mg/m³", "1.4 mg/L", "0.068 mg/L", "95 cfu"],
            "Trend": ["Improving", "Indeterminate", "Improving", "Improving"],
        }
    )
    fig, _ = lake_health_card(
        df,
        lake_name="Lake Horowhenua",
        fmu_name="Horowhenua",
        tli_score=5.6,
        value_col="Median",
        trend_col="Trend",
        summary_note="Supertrophic lake showing early phosphorus recovery after catchment works.",
    )
    out = save_figure(fig, tmp_path / "lake.png")
    plt.close(fig)
    assert out.exists() and out.stat().st_size > 1000


def test_estuary_coastal_card(tmp_path: Path) -> None:
    df = pd.DataFrame(
        {
            "Metric": [
                "Mud / Sedimentation",
                "Macroalgae Cover",
                "Nutrient Enrichment",
                "Dissolved Oxygen",
            ],
            "Score": [62, 74, 58, 86],
            "Grade": ["C", "B", "C", "A"],
        }
    )
    fig, _ = estuary_coastal_card(
        df,
        site_name="Manawatū Estuary (Foxton Beach)",
        domain_type="Estuary & Coastal",
        overall_grade="B",
        swim_months={
            "Nov": "Suitable",
            "Dec": "Suitable",
            "Jan": "Caution",
            "Feb": "Suitable",
            "Mar": "Suitable",
        },
        summary_note=(
            "Ramsar wetland estuary with high dissolved oxygen and 80% summer swim suitability."
        ),
    )
    out = save_figure(fig, tmp_path / "estuary.png")
    plt.close(fig)
    assert out.exists() and out.stat().st_size > 1000


def test_cards_refuse_several_rows_per_indicator() -> None:
    many = pd.DataFrame(
        {"Indicator": ["TN", "TN", "TP"], "StateBand": ["A", "B", "C"], "Metric": ["a", "a", "b"],
         "Score": [10, 20, 30]}
    )  # fmt: skip
    with pytest.raises(ValueError, match="one row per 'Indicator'"):
        lake_health_card(
            many, lake_name="L", tli_score=4.0, indicator_col="Indicator", band_col="StateBand"
        )
    with pytest.raises(ValueError, match="one row per 'Metric'"):
        estuary_coastal_card(many, site_name="E")
