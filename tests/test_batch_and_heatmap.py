"""Tests for batch_export_by_group and One Plan / NPS-FM raw-row fmu_indicator_heatmap."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from stplot.plots import (
    batch_export_by_group,
    fmu_indicator_heatmap,
    save_figure,
    slugify,
    state_band_bar,
    state_lollipop,
)


def test_slugify() -> None:
    assert slugify("E. coli / 100mL") == "E_coli_100mL"
    assert slugify("Rangitikei/Turakina") == "Rangitikei_Turakina"


def test_batch_export_by_group_mpl_and_plotly(tmp_path: Path) -> None:
    df = pd.DataFrame(
        {
            "sID": ["S1", "S2", "S3", "S4", "S5", "S6"],
            "npID": ["DRP", "DRP", "DRP", "E. coli", "E. coli", "E. coli"],
            "Median": [0.005, 0.012, 0.025, 120.0, 450.0, 2100.0],
            "NOF_Grade": ["A", "B", "D", "A", "B", "E"],
            "Freshwater.Management.Unit.FMU": [
                "Manawatu",
                "Manawatu",
                "Whanganui",
                "Manawatu",
                "Whanganui",
                "Whanganui",
            ],
        }
    )

    # Batch Matplotlib PNGs with dynamic title, axis labels, and per-indicator override
    pngs = batch_export_by_group(
        df,
        state_band_bar,
        tmp_path / "state_pngs",
        group_key="indicator",
        filename_template="state_{slug}.png",
        title_template="{group} — State Bands by FMU",
        xlabel_template="FMU ({group})",
        ylabel_template="Sites (%)",
        per_group_kwargs={"E. coli": {"title": "Custom E. coli Title"}},
    )
    assert set(pngs.keys()) == {"DRP", "E. coli"}
    assert (tmp_path / "state_pngs" / "state_DRP.png").exists()
    assert (tmp_path / "state_pngs" / "state_E_coli.png").exists()

    # Batch Plotly HTMLs
    htmls = batch_export_by_group(
        df,
        state_lollipop,
        tmp_path / "lollipops",
        group_key="indicator",
        filename_template="lollipop_{slug}.html",
        title_template="{group} Median by Site",
    )
    assert set(htmls.keys()) == {"DRP", "E. coli"}
    assert (tmp_path / "lollipops" / "lollipop_E_coli.html").exists()


def test_fmu_indicator_heatmap_one_plan_pass_fail_and_raw_nof(tmp_path: Path) -> None:
    # 1. Raw One Plan boolean SitePasses -> automatic % Passing
    one_plan_df = pd.DataFrame(
        {
            "Freshwater.Management.Unit.FMU": ["Manawatu"] * 4 + ["Whanganui"] * 4,
            "Nice_CriteriaName": ["DRP", "DRP", "SIN", "SIN", "DRP", "DRP", "SIN", "SIN"],
            "SitePasses": [True, False, False, False, True, True, True, False],
        }
    )
    fig1, ax1 = fmu_indicator_heatmap(
        one_plan_df,
        title="One Plan Pass Rate by FMU",
        subtitle="River Representative Sites",
        xlabel="One Plan Criteria",
        ylabel="Freshwater Management Unit",
        colorbar_label="Sites Passing (%)",
        config="horizons_one_plan",
    )
    try:
        assert ax1.get_xlabel() == "One Plan Criteria"
        assert ax1.get_ylabel() == "Freshwater Management Unit"
        assert save_figure(fig1, tmp_path / "one_plan_heatmap.png").exists()
    finally:
        plt.close(fig1)

    # 2. Raw NPS-FM NOF_Grade rows with pass_values=["A", "B"]
    npsfm_df = pd.DataFrame(
        {
            "Freshwater.Management.Unit.FMU": ["Manawatu"] * 4 + ["Whanganui"] * 4,
            "npID": ["DRP", "DRP", "ECOLI", "ECOLI", "DRP", "DRP", "ECOLI", "ECOLI"],
            "NOF_Grade": ["A", "D", "E", "E", "A", "B", "B", "C"],
        }
    )
    fig2, _ = fmu_indicator_heatmap(
        npsfm_df,
        pass_values=["A", "B"],
        title="NPS-FM % Sites in Band A or B",
    )
    try:
        assert save_figure(fig2, tmp_path / "npsfm_heatmap.png").exists()
    finally:
        plt.close(fig2)
