"""Tests for the audit §4 plots, infographics and tables."""

from __future__ import annotations

from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

import stplot as stp
from stplot.transform import TREND_LIKELIHOOD_LEVELS

matplotlib.use("Agg")

FMU = "Freshwater.Management.Unit.FMU"
LIKELIHOODS = [
    "Virtually certain improving",
    "Very likely improving",
    "Likely improving",
    "As likely as not",
    "Likely degrading",
    "Very likely degrading",
]


@pytest.fixture
def results() -> pd.DataFrame:
    """Two periods × 3 FMUs × 4 sites × 2 indicators, with trends and slope CIs."""
    rows = []
    for p_idx, period in enumerate(["2015-2020", "2020-2025"]):
        for f_idx, fmu in enumerate(["North", "South", "East"]):
            for s in range(4):
                for ind, base in (("DRP", 0.01), ("NO3", 2.0)):
                    band = "ABCD"[max(0, min(3, s - (1 if p_idx and s in (1, 2) else 0)))]
                    slope = (s - 1.5) * 0.001 * (f_idx + 1)
                    rows.append(
                        {
                            "sID": f"{fmu}-{s}",
                            FMU: fmu,
                            "npID": ind,
                            "Period": period,
                            "NOF_Grade": band,
                            "Median": base * (1 + s) * (1 + 0.1 * f_idx),
                            "FilterOK": not (fmu == "East" and s == 3),
                            "DirectionConf": LIKELIHOODS[(s + f_idx) % 6],
                            "AnnualSenSlope": slope,
                            "Sen_Lci": slope - 0.0008,
                            "Sen_Uci": slope + 0.0008,
                        }
                    )
    return pd.DataFrame(rows)


@pytest.fixture
def cfg() -> stp.Config:
    c = stp.load_config("npsfm_lawa")
    c.columns["period"] = "Period"
    return c


def _boundary():
    gpd = pytest.importorskip("geopandas")
    from shapely.geometry import box

    return gpd.GeoDataFrame(
        {"FMU": ["North", "South", "East", "West"]},
        geometry=[box(0, 0, 10, 10), box(10, 0, 20, 10), box(0, 10, 10, 20), box(10, 10, 20, 20)],
        crs="EPSG:2193",
    )


def _save(fig, tmp_path: Path, name: str) -> None:
    out = tmp_path / f"{name}.png"
    stp.plots.save_figure(fig, out)
    plt.close(fig)
    assert out.stat().st_size > 0


# --- Transforms / tables ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "higher", "expected"),
    [
        ("Very likely improving", False, "Very likely improving"),
        ("Unlikely improving", False, "Likely degrading"),
        ("Unlikely degrading", False, "Likely improving"),
        ("Very likely", False, "Very likely improving"),  # bare confidence of improvement
        ("Very likely increasing", False, "Very likely degrading"),  # lower is better
        ("Very likely increasing", True, "Very likely improving"),  # higher is better
        ("As likely as not", False, "As likely as not"),
        (None, False, "Not Analysed"),
        ("gibberish", False, "Not Analysed"),
    ],
)
def test_normalize_trend_likelihood(raw, higher, expected, cfg) -> None:
    df = pd.DataFrame({"npID": ["MCI" if higher else "DRP"], "DirectionConf": [raw]})
    cfg.indicator_directions["MCI"] = "higher_is_better"
    out = stp.transform.normalize_trend_likelihood(df, config=cfg)
    assert out["TrendLikelihood"].iloc[0] == expected
    assert "TrendLikelihood" not in df.columns  # input not mutated


def test_trend_likelihood_table(results, cfg) -> None:
    tbl = stp.transform.build_trend_likelihood_table(results, config=cfg)
    assert tbl["Indicator"].iloc[-1] == "All indicators"
    level_cols = [c for c in tbl.columns if c in TREND_LIKELIHOOD_LEVELS]
    assert level_cols == [lv for lv in TREND_LIKELIHOOD_LEVELS if lv in level_cols]
    assert (tbl[level_cols].sum(axis=1) == tbl["n"]).all()
    assert tbl["% Improving"].between(0, 100).all()
    with pytest.raises(KeyError):
        stp.transform.build_trend_likelihood_table(results, likelihood_col="nope", config=cfg)


def test_attribute_band_table(results, cfg) -> None:
    cur = results[results.Period == "2020-2025"]
    tbl = stp.transform.build_attribute_band_table(cur, config=cfg)
    assert {"Group", "Attribute", "A", "B", "D", "n", "% A/B"} <= set(tbl.columns)
    assert "C" not in tbl.columns  # only bands present become columns
    region = tbl[tbl.Group == "Whole Region"]
    assert len(region) == 2 and (region["n"] == 12).all()
    custom = stp.transform.build_attribute_band_table(
        cur, group_col="npID", indicator_col=FMU, good_bands=["A"], include_total=False, config=cfg
    )
    assert "% A" in custom.columns and "Whole Region" not in set(custom.Group)


def test_grade_transition_matrix(results, cfg) -> None:
    m = stp.transform.build_grade_transition_matrix(
        results, from_period="2015-2020", to_period="2020-2025", config=cfg
    )
    assert list(m.index) == list(m.columns) == ["A", "B", "C", "D"]
    assert m.to_numpy().sum() == 24  # 12 sites × 2 indicators matched
    assert np.tril(m.to_numpy(), -1).sum() == 12  # sites 1 and 2 improved one band
    with pytest.raises(ValueError, match="periods found"):
        stp.transform.build_grade_transition_matrix(
            results, from_period="1999", to_period="2020-2025", config=cfg
        )


def test_summarise_pass_rate_and_coverage(results, cfg) -> None:
    cur = results[(results.Period == "2020-2025") & (results.npID == "DRP")]
    rate = stp.transform.summarise_pass_rate(cur, config=cfg)
    assert {FMU, "n", "n_pass", "pct_pass"} <= set(rate.columns)
    assert rate["n"].sum() == 11  # the FilterOK=False row is not counted
    cov = stp.transform.build_monitoring_coverage(
        results[results.Period == "2020-2025"].iloc[1:], config=cfg
    )
    counts = cov.Coverage.value_counts()
    assert counts["Missing"] == 1 and counts["Preliminary"] == 2 and len(cov) == 24


def test_excel_report_pack(results, cfg, tmp_path: Path) -> None:
    openpyxl = pytest.importorskip("openpyxl")
    tables = {
        "Attribute bands": stp.transform.build_attribute_band_table(results, config=cfg),
        "Transitions [DRP]": stp.transform.build_grade_transition_matrix(
            results, from_period="2015-2020", to_period="2020-2025", config=cfg
        ),
        "A" * 40: pd.DataFrame({"x": [1]}),
    }
    out = stp.reporting.export_excel_report_pack(
        tables, tmp_path / "pack" / "report.xlsx", readme={"Period": "2020-2025"}, config=cfg
    )
    wb = openpyxl.load_workbook(out)
    assert wb.sheetnames[0] == "README"
    assert "Transitions -DRP-" in wb.sheetnames and all(len(n) <= 31 for n in wb.sheetnames)
    readme_text = " ".join(str(c.value) for row in wb["README"].iter_rows() for c in row)
    assert "2020-2025" in readme_text and "npsfm_lawa" in readme_text
    assert wb["Transitions -DRP-"]["A1"].value == "2015-2020"  # matrix index kept
    with pytest.raises(ValueError, match="no tables"):
        stp.reporting.export_excel_report_pack({}, tmp_path / "x.xlsx")


# --- Plots ----------------------------------------------------------------------------------


def test_trend_forest_plot(results, cfg, tmp_path: Path) -> None:
    d = results[(results.Period == "2020-2025") & (results.npID == "DRP")]
    fig, ax = stp.plots.trend_forest_plot(d, config=cfg)
    assert len(ax.get_yticklabels()) == 12
    assert ax.get_legend() is not None
    _save(fig, tmp_path, "forest")
    fig, ax = stp.plots.trend_forest_plot(d, max_rows=5, likelihood_col="missing", config=cfg)
    assert len(ax.get_yticklabels()) == 5 and ax.get_legend() is None
    plt.close(fig)
    with pytest.raises(ValueError, match="repeated sites"):
        stp.plots.trend_forest_plot(results, config=cfg)
    with pytest.raises(KeyError):
        stp.plots.trend_forest_plot(d.drop(columns="Sen_Lci"), config=cfg)


def test_trend_likelihood_bar(results, cfg, tmp_path: Path) -> None:
    fig, ax = stp.plots.trend_likelihood_bar(results, config=cfg)
    labels = [t.get_text() for t in ax.get_legend().get_texts()]
    assert labels == [lv for lv in TREND_LIKELIHOOD_LEVELS if lv in labels]
    assert ax.get_xlim()[0] < 0 < ax.get_xlim()[1]
    _save(fig, tmp_path, "likebar")
    bad = results.assign(DirectionConf="nonsense")
    with pytest.raises(ValueError, match="no recognised"):
        stp.plots.trend_likelihood_bar(bad, config=cfg)


def test_distance_to_threshold_plot(results, cfg, tmp_path: Path) -> None:
    d = results[(results.Period == "2020-2025") & (results.npID == "NO3")]
    with pytest.raises(ValueError, match="band thresholds"):
        stp.plots.distance_to_threshold_plot(d, config=cfg)
    cfg.band_thresholds["NO3"] = {
        "A": [float("nan"), 2.5],
        "B": [2.5, 4.5],
        "C": [4.5, 6.9],
        "D": [6.9, float("nan")],
    }
    cfg.bottom_lines["NO3"] = 6.9
    fig, ax = stp.plots.distance_to_threshold_plot(d, margin_pct=10, config=cfg)
    notes = [t.get_text() for t in ax.texts]
    assert any("from next band" in n for n in notes)
    assert any(line.get_linestyle() == "--" for line in ax.get_lines())  # bottom line
    _save(fig, tmp_path, "thr")
    fig, _ = stp.plots.distance_to_threshold_plot(
        d, band_thresholds={"A": (None, 100.0)}, bottom_line=None, indicator="X", config=cfg
    )
    plt.close(fig)
    with pytest.raises(ValueError, match="filter to one indicator"):
        stp.plots.distance_to_threshold_plot(results[results.Period == "2020-2025"], config=cfg)


def test_distance_to_threshold_higher_is_better(cfg) -> None:
    from stplot.plots.thresholds import classify_band

    th = {"A": (3.0, float("nan")), "B": (1.5, 3.0), "C": (float("nan"), 1.5)}
    assert classify_band(5, th) == "A" and classify_band(2, th) == "B"
    assert classify_band(0.1, th) == "C"
    df = pd.DataFrame({"sID": ["a", "b"], "npID": ["CLAR"] * 2, "Median": [3.1, 2.0]})
    cfg.indicator_directions["CLAR"] = "higher_is_better"
    fig, ax = stp.plots.distance_to_threshold_plot(df, band_thresholds=th, config=cfg)
    flagged = [t.get_text() for t in ax.texts]
    plt.close(fig)
    assert flagged == ["3% from next band"]  # 3.1 is 3% above the A/B edge at 3.0


def test_grade_transition_heatmap(results, cfg, tmp_path: Path) -> None:
    fig, ax = stp.plots.grade_transition_heatmap(
        results, from_period="2015-2020", to_period="2020-2025", config=cfg
    )
    cells = [t.get_text() for t in ax.texts if "\n" in t.get_text()]
    assert len(cells) >= 4
    assert "improved 12" in " ".join(t.get_text() for t in ax.texts)
    _save(fig, tmp_path, "transition")


def test_monitoring_coverage_heatmap(results, cfg, tmp_path: Path) -> None:
    cur = results[results.Period == "2020-2025"].iloc[1:]
    fig, ax = stp.plots.monitoring_coverage_heatmap(cur, config=cfg)
    labels = [t.get_text() for t in ax.get_legend().get_texts()]
    assert labels == ["Full (21)", "Preliminary (2)", "Missing (1)"]
    _save(fig, tmp_path, "coverage")
    with pytest.raises(ValueError, match="max_sites"):
        stp.plots.monitoring_coverage_heatmap(cur, max_sites=3, config=cfg)


def test_fmu_choropleth_map(results, cfg, tmp_path: Path) -> None:
    bnd = _boundary()
    d = results[(results.Period == "2020-2025") & (results.npID == "DRP")]
    fig, ax = stp.plots.fmu_choropleth_map(d, bnd, boundary_name_col="FMU", config=cfg)
    texts = " ".join(t.get_text() for t in ax.texts)
    assert "no data" in texts  # West has no sites
    assert "(n=4)" in texts
    _save(fig, tmp_path, "choropleth")
    geojson = {"type": "FeatureCollection", **bnd.__geo_interface__}
    geojson["crs"] = {"type": "name", "properties": {"name": "EPSG:2193"}}
    fig, _ = stp.plots.fmu_choropleth_map(d, geojson, boundary_name_col="FMU", config=cfg)
    plt.close(fig)
    with pytest.raises(ValueError, match="no FMU names match"):
        stp.plots.fmu_choropleth_map(
            d.assign(**{FMU: "Elsewhere"}), bnd, boundary_name_col="FMU", config=cfg
        )
    with pytest.raises(ValueError, match="boundary_name_col"):
        stp.plots.fmu_choropleth_map(d, bnd, boundary_name_col="Missing", config=cfg)


def test_small_multiple_maps(results, cfg, tmp_path: Path) -> None:
    bnd = _boundary()
    d = results[results.Period == "2020-2025"].assign(
        **{"NZTM.X": lambda x: np.arange(len(x)) % 20, "NZTM.Y": lambda x: np.arange(len(x)) % 17}
    )
    fig, axes = stp.plots.small_multiple_maps(d, boundary=bnd, config=cfg)
    visible = [a for a in axes.ravel() if a.get_visible()]
    assert len(visible) == 2 and len(fig.legends) == 1
    assert visible[0].get_xlim() == visible[1].get_xlim()
    _save(fig, tmp_path, "smmaps")


def test_fmu_icon_array_card(results, cfg, tmp_path: Path) -> None:
    d = results[(results.Period == "2020-2025") & (results.npID == "DRP")]
    fig, axes = stp.plots.fmu_icon_array_card(d, config=cfg)
    texts = [t.get_text() for a in axes.ravel() for t in a.texts]
    assert texts.count("3 of 4") == 3 and "sites in band A/B" in texts
    _save(fig, tmp_path, "icons")
    fig, _ = stp.plots.fmu_icon_array_card(d, icon="circle", pass_values=["A"], config=cfg)
    plt.close(fig)
    with pytest.raises(ValueError, match="several rows per site"):
        stp.plots.fmu_icon_array_card(results, config=cfg)
    with pytest.raises(ValueError, match="icon"):
        stp.plots.fmu_icon_array_card(d, icon="star", config=cfg)


def test_grade_shift_strip(results, cfg, tmp_path: Path) -> None:
    d = results[results.npID == "DRP"]
    fig, ax = stp.plots.grade_shift_strip(
        d, from_period="2015-2020", to_period="2020-2025", config=cfg
    )
    deltas = [t.get_text() for t in ax.texts if "pts" in t.get_text()]
    assert deltas == ["▲ +25 pts"] * 3
    _save(fig, tmp_path, "shift")
    with pytest.raises(ValueError, match="no rows for period"):
        stp.plots.grade_shift_strip(d, from_period="1990", to_period="2020-2025", config=cfg)
