"""Tests for One Plan compliance views, compliance summaries, count checks and the
whole-workbook reader."""

from __future__ import annotations

import sys
import warnings
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

import stplot as stp  # noqa: E402
from stplot.transform import (  # noqa: E402
    find_data_issues,
    summarise_criteria_failures,
    summarise_site_compliance,
)

WEBAPP = Path(__file__).resolve().parents[1] / "webapp"
if str(WEBAPP) not in sys.path:
    sys.path.insert(0, str(WEBAPP))
import sample_data  # noqa: E402


@pytest.fixture(scope="module")
def cfg() -> stp.Config:
    return stp.load_config("horizons_one_plan")


@pytest.fixture(scope="module")
def bundle() -> dict:
    return sample_data.make_one_plan_example()


@pytest.fixture()
def op(bundle) -> pd.DataFrame:
    return bundle["state_df"].copy()


def _tiny() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Site.Name": ["S1", "S1", "S2", "S2", "S3"],
            "CriteriaName": ["DRP", "SIN", "DRP", "SIN", "DRP"],
            "Nice_CriteriaName": ["DRP", "SIN", "DRP", "SIN", "DRP"],
            "SitePasses": [True, False, False, False, True],
            "nOK": ["Final", "Final", "Final", "Interim", "Insufficient"],
        }
    )


def test_summaries_count_final_only(cfg) -> None:
    t = summarise_criteria_failures(_tiny(), config=cfg)
    drp = t.set_index("CriteriaName").loc["DRP"]
    assert (drp["n_final"], drp["n_met"], drp["n_failed"], drp["n_insufficient"]) == (2, 1, 1, 1)
    sin = t.set_index("CriteriaName").loc["SIN"]
    assert (sin["n_final"], sin["n_interim_failed"], sin["pct_failed"]) == (1, 1, 100.0)
    s = summarise_site_compliance(_tiny(), config=cfg).set_index("Site.Name")
    assert s.loc["S3", "n_final"] == 0 and pd.isna(s.loc["S3", "pct_met"])
    assert s.loc["S1", "pct_met"] == 50.0
    # explicit column overrides
    renamed = _tiny().rename(columns={"SitePasses": "Res", "Site.Name": "Where"})
    s2 = summarise_site_compliance(renamed, site_col="Where", result_col="Res", config=cfg)
    assert set(s2["Where"]) == {"S1", "S2", "S3"}
    with pytest.raises(KeyError, match="Nope"):
        summarise_criteria_failures(_tiny(), result_col="Nope", config=cfg)


def test_criteria_failure_ranking(op, cfg, tmp_path) -> None:
    fig, ax = stp.plots.criteria_failure_ranking(op, config=cfg)
    assert ax.get_yticklabels()
    stp.save_figure(fig, tmp_path / "rank.png", config=cfg)
    plt.close(fig)
    fig, _ = stp.plots.criteria_failure_ranking(op, measure="percent", top_n=5, config=cfg)
    plt.close(fig)
    with pytest.raises(ValueError, match="measure"):
        stp.plots.criteria_failure_ranking(op, measure="x", config=cfg)


def test_site_compliance_map(op, cfg, tmp_path) -> None:
    bad = op.copy()
    bad.loc[bad["Site.Name"] == bad["Site.Name"].iloc[0], "NZTM.X"] = None
    fig, ax = stp.plots.site_compliance_map(bad, label_sites=True, config=cfg)
    assert any("without coordinates" in t.get_text() for t in ax.texts)
    stp.save_figure(fig, tmp_path / "map.png", config=cfg)
    plt.close(fig)


def test_longitudinal_profile(op, cfg, tmp_path) -> None:
    cat = op["CatName"].value_counts().index[0]
    sub = op[(op["CatName"] == cat) & (op["SiteType"] == "River")]
    order = sorted(sub["Site.Name"].unique(), reverse=True)
    fig, ax = stp.plots.longitudinal_profile_plot(sub, catchment=cat, site_order=order, config=cfg)
    assert [t.get_text() for t in ax.get_xticklabels()] == order
    stp.save_figure(fig, tmp_path / "long.png", config=cfg)
    plt.close(fig)
    unranked = sub.drop(columns="Site.Order.in.catchment..Report.", errors="ignore")
    with pytest.warns(UserWarning, match="upstream-to-downstream"):
        fig, _ = stp.plots.longitudinal_profile_plot(unranked, config=cfg)
    plt.close(fig)
    # site_order column in the data drives the order without a warning
    ranked = sub.assign(
        **{
            "Site.Order.in.catchment..Report.": sub["Site.Name"].rank(
                method="dense", ascending=False
            )
        }
    )
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        fig, ax = stp.plots.longitudinal_profile_plot(ranked, config=cfg)
    assert [t.get_text() for t in ax.get_xticklabels()] == order
    plt.close(fig)
    with pytest.raises(ValueError, match="catchment"):
        stp.plots.longitudinal_profile_plot(op, catchment="Nowhere", config=cfg)


def test_longitudinal_profile_line_colours(op, cfg) -> None:
    from matplotlib.colors import to_hex

    cat = op["CatName"].value_counts().index[0]
    sub = op[(op["CatName"] == cat) & (op["SiteType"] == "River")]
    fig, ax = stp.plots.longitudinal_profile_plot(sub, catchment=cat, max_attributes=2, config=cfg)
    lines = [ln for ln in ax.get_lines() if not ln.get_label().startswith("_")]
    theme = list(cfg.palettes["criteria_lines"].values())
    assert [to_hex(ln.get_color()) for ln in lines[:2]] == [c.lower() for c in theme[:2]]
    plt.close(fig)
    first = sub[cfg.columns["attribute"]].value_counts().index[0]
    fig, ax = stp.plots.longitudinal_profile_plot(
        sub, catchment=cat, attributes=[first], palette={first: "#123456"}, config=cfg
    )
    lines = [ln for ln in ax.get_lines() if not ln.get_label().startswith("_")]
    assert to_hex(lines[0].get_color()) == "#123456"
    plt.close(fig)


def test_summary_stats_range(bundle, cfg, tmp_path) -> None:
    stats = bundle["stats_df"]
    analyte = stats["analyte"].dropna().iloc[0]
    sub = stats[stats["Period"] == stats["Period"].iloc[0]]
    fig, ax = stp.plots.summary_stats_range_plot(sub, analyte=analyte, limit=1.0, config=cfg)
    assert ax.get_yticklabels()
    stp.save_figure(fig, tmp_path / "range.png", config=cfg)
    plt.close(fig)
    sites = sub["sID"].unique()[:2]
    fig, _ = stp.plots.summary_stats_range_plot(
        sub, analyte=analyte, limit={s: 1.0 for s in sites}, sort="order", config=cfg
    )
    plt.close(fig)
    with pytest.raises(ValueError, match="analyte"):
        stp.plots.summary_stats_range_plot(sub, config=cfg)
    with pytest.raises(ValueError, match="statistics"):
        stp.plots.summary_stats_range_plot(sub, analyte=analyte, lower="p01", config=cfg)


def test_fmu_card(op, cfg, tmp_path) -> None:
    fmu = op["Freshwater.Management.Unit.FMU"].dropna().iloc[0]
    fig, ax = stp.plots.one_plan_fmu_card(op, fmu, config=cfg)
    texts = " ".join(t.get_text() for t in ax.texts)
    assert "Final results" in texts and "Interim" in texts
    if op["Period"].nunique() > 1:
        assert "since" in texts
    stp.save_figure(fig, tmp_path / "card.png", config=cfg)
    plt.close(fig)
    with pytest.raises(ValueError, match="not found"):
        stp.plots.one_plan_fmu_card(op, "Atlantis", config=cfg)


def test_count_consistency_checks(cfg) -> None:
    df = pd.DataFrame(
        {
            "Site.Name": ["A", "B", "C"],
            "n_samples": [10, 6, 12],
            "n_months": [12, 6, 4],
            "n_years": [3, 7, 2],
        }
    )
    issues = find_data_issues(df, config=cfg)
    kinds = issues.groupby("Issue")["Site"].apply(list).to_dict()
    assert kinds["months_exceed_samples"] == ["A"]
    assert kinds["years_exceed_months"] == ["B"]
    renamed = df.rename(columns={"n_months": "Months"})
    assert "months_exceed_samples" in set(
        find_data_issues(renamed, n_months_col="Months", config=cfg)["Issue"]
    )


def test_read_one_plan_workbook(bundle, cfg, tmp_path) -> None:
    pytest.importorskip("openpyxl")
    paths = []
    for period in ("2015-2020", "2020-2025"):
        p = tmp_path / f"HorizonsState_Full_audit{period.replace('-', '_')}.xlsx"
        with pd.ExcelWriter(p) as xw:
            bundle["state_df"].drop(columns="Period").head(20).to_excel(
                xw, sheet_name="One Plan", index=False
            )
            bundle["discharge_df"].drop(columns="Period").head(5).to_excel(
                xw, sheet_name="One Plan - Discharge", index=False
            )
            pd.DataFrame(columns=["Site.Name"]).to_excel(xw, sheet_name="NOF", index=False)
        paths.append(p)
    with pytest.warns(UserWarning, match="Summary Stats"):
        wb = stp.io.read_one_plan_workbook(paths, config=cfg)
    # The NOF sheet is for NPS-FM and is not read for One Plan unless asked for.
    assert set(wb) == {"state", "discharge"}
    assert sorted(wb["state"]["Period"].astype(str).unique()) == ["2015–2020", "2020–2025"]
    assert len(wb["state"]) == 40
    with_nof = stp.io.read_one_plan_workbook(
        paths, sheets={"nof": "NOF", "summary_stats": "One Plan"}, config=cfg
    )
    assert with_nof["nof"].empty
    one = stp.io.read_one_plan_workbook(
        {"P1": paths[0]}, sheets={"summary_stats": "One Plan"}, period_col="Per", config=cfg
    )
    assert set(one["summary_stats"]["Per"].astype(str)) == {"P1"}
    with pytest.raises(FileNotFoundError):
        stp.io.read_one_plan_workbook(tmp_path / "missing_2001_2002.xlsx", config=cfg)


def test_read_one_plan_workbook_manual_periods(bundle, cfg, tmp_path) -> None:
    pytest.importorskip("openpyxl")

    def write(name: str, period_values: list | None = None) -> Path:
        p = tmp_path / name
        state = bundle["state_df"].drop(columns="Period").head(4).copy()
        if period_values is not None:
            state["Period"] = period_values
        with pd.ExcelWriter(p) as xw:
            state.to_excel(xw, sheet_name="One Plan", index=False)
        return p

    named = write("State_2015_2020.xlsx")
    latest = write("State_latest.xlsx")
    quiet = {"sheets": {"discharge": "One Plan", "summary_stats": "One Plan"}}

    # No period in the file name: clear error, then set it manually.
    with pytest.raises(ValueError, match="no period in the file name"):
        stp.io.read_one_plan_workbook(latest, config=cfg, **quiet)
    one = stp.io.read_one_plan_workbook(latest, periods="2020–2025", config=cfg, **quiet)
    assert set(one["state"]["Period"].astype(str)) == {"2020–2025"}

    # Dict keyed by file name overrides only that file; others keep the name-derived label.
    wb = stp.io.read_one_plan_workbook(
        [named, latest], periods={"State_latest.xlsx": "2020–2025"}, config=cfg, **quiet
    )
    assert sorted(wb["state"]["Period"].astype(str).unique()) == ["2015–2020", "2020–2025"]

    # List in the same order overrides the name-derived label too.
    wb = stp.io.read_one_plan_workbook([named, latest], periods=["Old", "New"], config=cfg, **quiet)
    assert sorted(wb["state"]["Period"].astype(str).unique()) == ["New", "Old"]

    with pytest.raises(ValueError, match="2 period labels for 1"):
        stp.io.read_one_plan_workbook(latest, periods=["a", "b"], config=cfg, **quiet)
    with pytest.raises(ValueError, match="unknown files"):
        stp.io.read_one_plan_workbook(latest, periods={"other.xlsx": "x"}, config=cfg, **quiet)
    with pytest.raises(ValueError, match="two workbooks have period"):
        stp.io.read_one_plan_workbook(
            [named, latest], periods=["Same", "Same"], config=cfg, **quiet
        )

    # Existing period column: replaced by default, kept (blanks filled) with overwrite off.
    has_col = write("State_2010_2015.xlsx", ["P-a", "P-b", None, "P-a"])
    over = stp.io.read_one_plan_workbook(has_col, config=cfg, **quiet)["state"]
    assert set(over["Period"].astype(str)) == {"2010–2015"}
    kept = stp.io.read_one_plan_workbook(has_col, overwrite_period=False, config=cfg, **quiet)
    assert kept["state"]["Period"].astype(str).tolist() == ["P-a", "P-b", "2010–2015", "P-a"]


def test_criteria_failure_ranking_plotly(op, cfg, tmp_path) -> None:
    pytest.importorskip("plotly")
    fig = stp.plots.criteria_failure_ranking_plotly(op, top_n=5, config=cfg)
    assert [t.name for t in fig.data] == ["Final: not met", "Interim (not counted): not met"]
    assert len(fig.data[0].y) <= 5
    # the most-failed criterion is drawn at the top (last row)
    table = summarise_criteria_failures(op, config=cfg)
    assert fig.data[0].x[-1] == table["n_failed"].iloc[0]
    fig = stp.plots.criteria_failure_ranking_plotly(
        op, measure="percent", title="Custom", config=cfg
    )
    assert fig.layout.title.text == "Custom" and len(fig.data) == 1
    stp.save_figure(fig, tmp_path / "rank.html", config=cfg)
    assert (tmp_path / "rank.html").stat().st_size > 1000
    with pytest.raises(ValueError, match="measure"):
        stp.plots.criteria_failure_ranking_plotly(op, measure="bad", config=cfg)
    passing = op.assign(**{cfg.columns["state_band"]: True})
    with pytest.raises(ValueError, match="no failed"):
        stp.plots.criteria_failure_ranking_plotly(passing, config=cfg)


def test_site_compliance_map_plotly(op, cfg, tmp_path) -> None:
    pytest.importorskip("plotly")
    fig = stp.plots.site_compliance_map_plotly(op, basemap=False, config=cfg)
    final = [t for t in fig.data if t.name == "Final results"][0]
    sites = summarise_site_compliance(op, config=cfg)
    assert len(final.x) == int((sites["n_final"] > 0).sum())
    assert "criteria met" in final.customdata[0]
    some = op[cfg.columns["site_id"]].dropna().unique()[:3].tolist()
    fig = stp.plots.site_compliance_map_plotly(
        op, basemap=False, highlight_sites=some, title="", config=cfg
    )
    final = [t for t in fig.data if t.name == "Final results"][0]
    assert len(final.x) <= 3
    stp.save_figure(fig, tmp_path / "map.html", config=cfg)
    pytest.importorskip("pyproj")
    fig = stp.plots.site_compliance_map_plotly(op, config=cfg)
    assert any(t.name == "Final results" for t in fig.data)
    with pytest.raises(KeyError):
        stp.plots.site_compliance_map_plotly(op.drop(columns=cfg.columns["x"]), config=cfg)


def test_numeric_pass_flags_read_as_pass_fail(cfg, tmp_path) -> None:
    """pandas reads True/False cells with some blanks as 1.0 / 0.0 (new discharge sheets)."""
    from stplot.transform.filters import _to_pass_bool

    assert [_to_pass_bool(v) for v in (1.0, 0.0, 1, 0, True)] == [True, False, True, False, True]
    assert _to_pass_bool(2.0) is pd.NA and _to_pass_bool(float("nan")) is pd.NA
    pytest.importorskip("openpyxl")
    p = tmp_path / "State_2020_2025.xlsx"
    dis = pd.DataFrame({"Site.Name": ["A", "B", "C"], "SitePasses": [1.0, 0.0, None]})
    st = pd.DataFrame({"Site.Name": ["A", "B"], "SitePasses": [True, False], "n": [0, 1]})
    with pd.ExcelWriter(p) as xw:
        st.to_excel(xw, sheet_name="One Plan", index=False)
        dis.to_excel(xw, sheet_name="One Plan - Discharge", index=False)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        wb = stp.io.read_one_plan_workbook(p, config=cfg)
    flags = wb["discharge"]["SitePasses"]
    assert flags.tolist()[:2] == [True, False] and pd.isna(flags.iloc[2])
    assert stp.transform.is_pass_fail_like(flags)
    assert pd.api.types.is_numeric_dtype(wb["state"]["n"])  # other 0/1 columns untouched


def _bbox(fig, artist):
    fig.canvas.draw()
    return artist.get_window_extent(renderer=fig.canvas.get_renderer())


def test_ranking_legend_sits_below_the_bars(op, cfg) -> None:
    for kwargs in ({}, {"split_by": "site_status"}):
        fig, ax = stp.plots.criteria_failure_ranking(op, config=cfg, **kwargs)
        legend = ax.get_legend()
        assert legend is not None
        # the legend is clear of the plotting area, so it cannot cover a bar
        assert _bbox(fig, legend).y1 <= _bbox(fig, ax.patch).y0
        # counts of sites: whole-number ticks only
        ticks = [t for t in ax.get_xticks() if t >= 0]
        assert all(float(t).is_integer() for t in ticks)
        plt.close(fig)


def test_fmu_card_says_site_for_one(op, cfg) -> None:
    fmu_col = "Freshwater.Management.Unit.FMU"
    fmu = op[fmu_col].dropna().iloc[0]
    sub = op[op[fmu_col] == fmu]
    one = sub[sub["Site.Name"] == sub["Site.Name"].iloc[0]]
    fig, ax = stp.plots.one_plan_fmu_card(one, fmu, config=cfg)
    texts = [t.get_text() for t in ax.figure.findobj(lambda a: hasattr(a, "get_text"))]
    assert any(t.endswith(" of 1 site") for t in texts)
    assert not any(t.endswith(" of 1 sites") for t in texts)
    plt.close(fig)


def test_longitudinal_profile_reads_as_multiples(op, cfg) -> None:
    cat = op["CatName"].value_counts().index[0]
    sub = op[(op["CatName"] == cat) & (op["SiteType"] == "River")]
    fig, ax = stp.plots.longitudinal_profile_plot(sub, catchment=cat, config=cfg)
    fig.canvas.draw()
    labels = [t.get_text() for t in ax.get_yticklabels() if t.get_text()]
    assert labels and all(lab.endswith("×") for lab in labels)
    assert not any("10^" in lab or "times10" in lab for lab in labels)
    plt.close(fig)


def test_ratio_note_clears_the_axis_title(op, cfg) -> None:
    cur = op[op["Period"] == "2020-2025"]
    fig, ax = stp.plots.criteria_ratio_plot(cur, config=cfg)
    notes = [t for t in ax.texts if "not shown" in t.get_text()]
    assert notes, [t.get_text() for t in ax.texts]
    assert _bbox(fig, notes[0]).y1 <= _bbox(fig, ax.xaxis.label).y0
    plt.close(fig)
