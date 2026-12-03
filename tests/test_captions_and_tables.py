"""Tests for automated figure/table captions and monitoring network summary tables."""

from __future__ import annotations

import pandas as pd

from stplot.reporting import CaptionTracker, generate_figure_caption
from stplot.transform import (
    build_data_sufficiency_table,
    build_indicator_coverage_table,
    build_network_summary_table,
)


def _sample_network_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Site.Name": ["S1", "S1", "S2", "S2", "S3", "S4"],
            "Freshwater.Management.Unit.FMU": [
                "Manawatu",
                "Manawatu",
                "Manawatu",
                "Manawatu",
                "Rangitikei",
                "Rangitikei",
            ],
            "VarName": ["DRP", "CLAR", "DRP", "Ecoli", "DRP", "CLAR"],
            "nOK": [
                "OK",
                "OK",
                "OK",
                "Insufficient data",
                "OK",
                "Insufficient FLOW data",
            ],
            "nObs": [60, 58, 55, 22, 60, 18],
        }
    )


def test_generate_figure_caption_and_tracker() -> None:
    df = _sample_network_df()

    cap = generate_figure_caption(
        "NPS-FM State Band distribution by FMU",
        df=df,
        indicator="DRP",
        scope="Manawatu",
        period="2021–2025",
        figure_number=1,
        config="horizons_one_plan",
    )
    assert cap.startswith("Figure 1: Manawatū — Dissolved Reactive Phosphorus:")
    assert "2021–2025" in cap
    assert "full sites" in cap
    assert "preliminary" in cap

    tracker = CaptionTracker(chapter=2, config="horizons_one_plan")
    c1 = tracker.next_figure("Ecosystem Health Flower", scope="Rangitikei", period="2021–2025")
    c2 = tracker.next_figure("DRP Site Distribution", indicator="DRP", df=df)
    t1 = tracker.next_table("Monitoring network summary", df=df)
    assert c1.startswith("Figure 2.1: Rangitīkei:")
    assert c2.startswith("Figure 2.2: Dissolved Reactive Phosphorus:")
    assert t1.startswith("Table 2.1:")


def test_build_network_sufficiency_and_coverage_tables() -> None:
    df = _sample_network_df()

    net_tbl = build_network_summary_table(
        df,
        sample_col="nObs",
        config="horizons_one_plan",
    )
    assert net_tbl["Group"].tolist() == ["Manawatū", "Rangitīkei", "Whole Region"]
    whole = net_tbl[net_tbl["Group"] == "Whole Region"].iloc[0]
    assert whole["Sites (n)"] == 4
    assert whole["Indicators (n)"] == 3
    assert whole["Full (OK)"] == 4
    assert whole["Preliminary"] == 2
    assert whole["Total Samples"] == 273

    suff_tbl = build_data_sufficiency_table(df, config="horizons_one_plan")
    # Legacy OK / Insufficient data / Insufficient FLOW data map to canonical classes.
    assert {"Final", "Interim", "Insufficient"} <= set(suff_tbl.columns)
    whole_s = suff_tbl[suff_tbl["Group"] == "Whole Region"].iloc[0]
    assert whole_s["Final"] == 4 and whole_s["Insufficient"] == 2
    assert suff_tbl[suff_tbl["Group"] == "Whole Region"]["Total"].iloc[0] == 6

    cov_tbl = build_indicator_coverage_table(df, full_only=True, config="horizons_one_plan")
    assert "Dissolved Reactive Phosphorus" in cov_tbl.columns
    assert "Any Indicator (n)" in cov_tbl.columns
    assert cov_tbl[cov_tbl["Group"] == "Total Sites"]["Any Indicator (n)"].iloc[0] == 3
