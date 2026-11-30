"""Tests for pre-flight QA auditing, Full vs Preliminary splitting, and HTML Companion Pack."""

from __future__ import annotations

from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
import pytest

from stplot.plots import fmu_state_map, save_figure, state_lollipop
from stplot.reporting import build_html_companion
from stplot.transform import audit_results_data, split_full_and_preliminary

matplotlib.use("Agg")


def test_split_full_and_preliminary_npsfm_and_one_plan() -> None:
    # NPS-FM boolean FilterOK
    df_nps = pd.DataFrame(
        {
            "sID": ["S1", "S2", "S3", "S4"],
            "npID": ["DRP", "DRP", "CLAR", "CLAR"],
            "FilterOK": [True, False, True, None],
        }
    )
    full_nps, prelim_nps = split_full_and_preliminary(df_nps)
    assert len(full_nps) == 2
    assert len(prelim_nps) == 2
    assert full_nps["sID"].tolist() == ["S1", "S3"]
    assert prelim_nps["sID"].tolist() == ["S2", "S4"]

    # Horizons One Plan nOK ("OK" vs "Insufficient data" / "Insufficient FLOW data")
    df_op = pd.DataFrame(
        {
            "Site.Name": ["Site A", "Site B", "Site C", "Site D"],
            "VarName": ["DRP", "DRP", "SIN", "Ecoli"],
            "nOK": ["OK", "Insufficient data", "OK", "Insufficient FLOW data"],
        }
    )
    full_op, prelim_op = split_full_and_preliminary(df_op, config="horizons_one_plan")
    assert len(full_op) == 2
    assert len(prelim_op) == 2
    assert prelim_op["nOK"].tolist() == ["Insufficient data", "Insufficient FLOW data"]

    with pytest.raises(KeyError, match="not found"):
        split_full_and_preliminary(pd.DataFrame({"wrong": [1]}))


def test_audit_results_data_detects_all_issues() -> None:
    df = pd.DataFrame(
        {
            "Site.Name": ["Site A", "Site A", "Site B", "Site C"],
            "VarName": ["DRP", "DRP", "CLAR", "MY_NEW_METRIC"],
            "yearz": ["2021-2025", "2021-2025", "2021-2025", "2021-2025"],
            "Freshwater.Management.Unit.FMU": ["Manawatū", "Manawatū", None, "Unassigned"],
            "nOK": ["OK", "OK", "Insufficient data", "Insufficient FLOW data"],
            "NZTM.X": [1820000, 1820000, None, 1840000],
            "NZTM.Y": [5520000, 5520000, 5530000, 5540000],
        }
    )
    report = audit_results_data(
        df,
        required_keys=["site_id", "indicator", "missing_col_key"],
        config="horizons_one_plan",
    )
    assert report.has_warnings
    assert report.n_rows == 4
    assert report.n_full == 2
    assert report.n_preliminary == 2
    assert report.pct_full == pytest.approx(50.0)
    assert report.preliminary_reasons["Insufficient data"] == 1
    assert report.preliminary_reasons["Insufficient FLOW data"] == 1
    assert report.n_duplicates == 2
    assert report.n_unassigned_zones == 2
    assert report.n_missing_coords == 1
    assert "MY_NEW_METRIC" in report.unmapped_directions
    assert "missing_col_key" in report.missing_columns

    tbl = report.to_dataframe()
    assert len(tbl) >= 8
    txt = report.summary_text()
    assert "Insufficient FLOW data" in txt
    assert report.to_dict()["n_preliminary"] == 2


def test_build_html_companion_all_item_types(tmp_path: Path) -> None:
    # Static PNG
    fig_mpl, ax = plt.subplots(figsize=(5, 3))
    ax.bar(["A", "B", "C"], [10, 20, 15])
    png_path = save_figure(fig_mpl, tmp_path / "bar.png")
    plt.close(fig_mpl)

    # Interactive Plotly figure
    df_lol = pd.DataFrame(
        {
            "sID": ["Site 1", "Site 2", "Site 3"],
            "Median": [0.005, 0.012, 0.025],
            "NOF_Grade": ["A", "C", "D"],
        }
    )
    fig_plotly = state_lollipop(df_lol, title="Interactive DRP Lollipop")

    # Interactive Folium map
    df_map = pd.DataFrame(
        {
            "sID": ["Site 1", "Site 2"],
            "NOF_Grade": ["A", "C"],
            "NZTM.X": [1820000, 1835000],
            "NZTM.Y": [5520000, 5535000],
        }
    )
    fmap = fmu_state_map(df_map, title="Interactive Sites Map")

    qa_df = pd.DataFrame({"Check": ["Full Results", "Preliminary"], "Result": ["92%", "8%"]})

    out_html = build_html_companion(
        tmp_path / "companion.html",
        title="Regional State & Trends — Interactive Companion",
        subtitle="Explore interactive maps, charts, and QA tables alongside the Word report",
        region_name="Manawatū-Whanganui",
        reporting_period="2021–2025",
        author="Science & Monitoring Team",
        kpis=[
            {"label": "Full Results (OK)", "value": "92%", "delta": "68 sites"},
            {"label": "Preliminary", "value": "8%", "delta": "6 sites"},
        ],
        sections=[
            {
                "title": "Regional Overview",
                "summary": "Interactive map and static chart.",
                "items": [
                    {"type": "folium", "title": "Interactive Site Map", "map": fmap, "height": 420},
                    {
                        "type": "image",
                        "title": "Static Summary",
                        "path": png_path,
                        "caption": "Figure 1",
                    },
                ],
            },
            {
                "title": "Interactive Charts & QA",
                "items": [
                    {"type": "plotly", "title": "DRP Lollipop", "figure": fig_plotly},
                    {"type": "table", "title": "Data QA Summary", "df": qa_df},
                    {
                        "type": "callout",
                        "title": "Preliminary Data Note",
                        "tone": "warn",
                        "text": (
                            "Preliminary sites have <5 years of record and are reported separately."
                        ),
                        "bullets": ["Insufficient data: 4", "Insufficient FLOW data: 2"],
                    },
                ],
            },
        ],
    )

    assert out_html.exists() and out_html.stat().st_size > 15_000
    content = out_html.read_text(encoding="utf-8")
    assert "data:image/png;base64," in content
    assert "Interactive Site Map" in content
    assert "Preliminary Data Note" in content
    assert "tab-btn" in content
