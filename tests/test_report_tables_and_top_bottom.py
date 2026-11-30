"""Tests for exceedance watchlist, site master, grade change, top movers, and top/bottom sites."""

from __future__ import annotations

from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd

from stplot.plots import save_figure, top_bottom_sites_plot
from stplot.transform import (
    build_exceedance_watchlist_table,
    build_grade_change_table,
    build_site_master_table,
    build_top_movers_table,
    select_top_bottom_sites,
)

matplotlib.use("Agg")


def test_report_summary_tables() -> None:
    df = pd.DataFrame(
        {
            "sID": ["S1", "S1", "S2", "S2", "S3", "S3", "S4", "S4"],
            "Freshwater.Management.Unit.FMU": [
                "Manawatu",
                "Manawatu",
                "Manawatu",
                "Manawatu",
                "Rangitikei",
                "Rangitikei",
                "Rangitikei",
                "Rangitikei",
            ],
            "Status": [
                "RepSite",
                "RepSite",
                "Impact",
                "Impact",
                "RepSite",
                "RepSite",
                "RepSite",
                "RepSite",
            ],
            "npID": ["DRP", "CLAR", "DRP", "CLAR", "DRP", "CLAR", "DRP", "CLAR"],
            "NOF_Grade": ["D", "C", "E", "D", "A", "A", "B", "B"],
            "Median": [0.022, 1.4, 0.041, 0.8, 0.004, 3.8, 0.008, 2.5],
            "TrendDirection": [
                "Improving",
                "Indeterminate",
                "Degrading",
                "Degrading",
                "Improving",
                "Improving",
                "Degrading",
                "Improving",
            ],
            "Percent.annual.change": [-4.5, 0.4, 6.2, -5.0, -3.2, 4.1, 2.8, 2.2],
            "DirectionConf": [
                "Very likely",
                "As likely as not",
                "Exceptionally unlikely",
                "Very unlikely",
                "Likely",
                "Very likely",
                "Unlikely",
                "Likely",
            ],
        }
    )

    # 1. Exceedance watchlist: Degrading Band E should be #1 Urgent Action
    watch = build_exceedance_watchlist_table(df)
    assert len(watch) == 3
    assert watch.iloc[0]["Site"] == "S2"
    assert watch.iloc[0]["Priority"] == "Urgent Action"
    assert watch.iloc[-1]["Priority"] == "Monitor"

    # 2. Site master table
    master = build_site_master_table(df)
    assert len(master) == 4
    assert "Dissolved Reactive Phosphorus" in master.columns
    assert "Visual Clarity" in master.columns
    assert any("↗" in str(v) for v in master["Dissolved Reactive Phosphorus"])

    # 3. Top movers for CLAR (higher_is_better -> positive %/yr is Top Improving!)
    clar_df = df[df["npID"] == "CLAR"]
    movers = build_top_movers_table(clar_df, n=2)
    top_imp = movers[movers["Category"] == "Top Improving"]
    top_deg = movers[movers["Category"] == "Top Degrading"]
    assert top_imp.iloc[0]["Site"] == "S3"
    assert top_deg.iloc[0]["Site"] == "S2"

    # 4. Grade change table
    df_periods = pd.DataFrame(
        {
            "sID": ["S1", "S2", "S3", "S1", "S2", "S3"],
            "Freshwater.Management.Unit.FMU": ["Manawatu", "Manawatu", "Rangitikei"] * 2,
            "yearz": ["2016-2020"] * 3 + ["2021-2025"] * 3,
            "NOF_Grade": ["D", "C", "B", "B", "D", "A"],
        }
    )
    chg = build_grade_change_table(df_periods, from_period="2016-2020", to_period="2021-2025")
    whole = chg[chg["Group"] == "Whole Region"].iloc[0]
    assert whole["Matched (n)"] == 3
    assert whole["Net Shift"] == "+1"


def test_select_top_bottom_and_plot(tmp_path: Path) -> None:
    # Lower is better (DRP)
    df_drp = pd.DataFrame(
        {
            "sID": [f"River Site {i:02d}" for i in range(1, 15)],
            "npID": ["DRP"] * 14,
            "Median": [
                0.003,
                0.004,
                0.005,
                0.007,
                0.009,
                0.011,
                0.014,
                0.016,
                0.019,
                0.022,
                0.027,
                0.032,
                0.038,
                0.045,
            ],
            "NOF_Grade": ["A", "A", "A", "B", "B", "C", "C", "C", "D", "D", "D", "D", "D", "D"],
            "TrendDirection": ["Improving"] * 7 + ["Degrading"] * 7,
        }
    )
    sel_drp = select_top_bottom_sites(df_drp, n=3)
    assert len(sel_drp) == 6
    assert sel_drp.iloc[0]["sID"] == "River Site 01"  # lowest DRP = best
    assert sel_drp.iloc[-1]["sID"] == "River Site 14"  # highest DRP = worst

    # Higher is better (CLAR)
    df_clar = df_drp.assign(npID="CLAR")
    sel_clar = select_top_bottom_sites(df_clar, n=3)
    assert sel_clar.iloc[0]["sID"] == "River Site 14"  # highest Clarity = best
    assert sel_clar.iloc[-1]["sID"] == "River Site 01"  # lowest Clarity = worst

    # Plot smoke test
    fig, (ax_top, ax_bot) = top_bottom_sites_plot(
        df_drp,
        n=5,
        unit="mg/L",
        title="Regional DRP — Best 5 & Worst 5 Sites",
        subtitle="Compared against Regional Median (n = 14 sites)",
    )
    out = save_figure(fig, tmp_path / "top_bottom.png")
    plt.close(fig)
    assert out.exists() and out.stat().st_size > 1000
    assert ax_top is not None and ax_bot is not None
