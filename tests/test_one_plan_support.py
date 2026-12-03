"""One Plan result-file support: status vocabulary, boolean passes, QA checks, discharges."""

from __future__ import annotations

import sys
import warnings
from dataclasses import replace
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

import stplot as stp  # noqa: E402
from stplot.transform import (  # noqa: E402
    audit_status_vocabulary,
    build_data_sufficiency_table,
    build_site_period_presence,
    classify_data_status,
    disambiguate_labels,
    filter_consistent_sites,
    find_data_issues,
    infer_indicator_directions,
    mask_insufficient_results,
    split_by_data_status,
    split_full_and_preliminary,
    summarise_data_issues,
    summarise_pass_rate,
)

WEBAPP = Path(__file__).resolve().parents[1] / "webapp"
if str(WEBAPP) not in sys.path:
    sys.path.insert(0, str(WEBAPP))
import sample_data  # noqa: E402

FMU = "Freshwater.Management.Unit.FMU"


@pytest.fixture(scope="module")
def cfg() -> stp.Config:
    base = stp.config.load_config("horizons_one_plan")
    return replace(base, columns={**base.columns, "period": "Period"})


@pytest.fixture(scope="module")
def bundle() -> dict:
    return sample_data.make_one_plan_example()


@pytest.fixture()
def op(bundle) -> pd.DataFrame:
    return bundle["state_df"].copy()


def test_classify_data_status_vocabularies(cfg) -> None:
    raw = pd.Series(["Final", " interim ", "Insufficient", "OK", "Insufficient data", None, "??"])
    assert classify_data_status(raw, config=cfg).tolist() == [
        "Final",
        "Interim",
        "Insufficient",
        "Final",
        "Insufficient",
        "Insufficient",
        "Insufficient",
    ]
    assert classify_data_status(pd.Series([True, False])).tolist() == ["Final", "Insufficient"]
    # Built-in vocabulary (NPS-FM preset) also knows the new One Plan labels.
    assert classify_data_status(pd.Series(["Final", "Interim"])).tolist() == ["Final", "Interim"]


def test_split_and_sufficiency_use_final(op, cfg) -> None:
    full, prelim = split_full_and_preliminary(op, config=cfg)
    assert len(full) == (op["nOK"] == "Final").sum() and len(full) > 0
    parts = split_by_data_status(op, config=cfg)
    assert sum(len(v) for v in parts.values()) == len(op)
    tbl = build_data_sufficiency_table(op, config=cfg)
    whole = tbl[tbl["Group"] == "Whole Region"].iloc[0]
    assert whole["Final"] == len(full) and "Flow-limited" in tbl.columns


def test_mask_insufficient_and_pass_rate(op, cfg) -> None:
    masked = mask_insufficient_results(op, config=cfg)
    insuff = op["nOK"] == "Insufficient"
    assert masked.loc[insuff, "SitePasses"].isna().all()
    assert op.loc[insuff, "SitePasses"].notna().all()  # input untouched
    rate = summarise_pass_rate(op, pass_values=["Pass"], config=cfg)
    final = op[op["nOK"] == "Final"]
    assert rate["n"].sum() == len(final)
    assert rate["n_pass"].sum() == int(final["SitePasses"].sum())
    assert rate["n_interim"].sum() == int((op["nOK"] == "Interim").sum())


def test_boolean_sitepasses_plots(op, cfg, tmp_path) -> None:
    cur = op[op["Period"] == "2020-2025"]
    fig, ax = stp.plots.state_band_bar(cur, config=cfg)
    assert [t.get_text() for t in ax.get_legend().get_texts()] == ["Pass", "Fail"]
    stp.plots.save_figure(fig, tmp_path / "bar.png", config=cfg)
    plt.close(fig)
    fig, _ = stp.plots.pass_fail_bar(cur, config=cfg)
    plt.close(fig)
    fig, ax = stp.plots.compliance_dot_matrix(cur, config=cfg)
    labels = [t.get_text() for t in ax.get_legend().get_texts()]
    assert "Insufficient data" in labels and "Pass (Final)" in labels
    plt.close(fig)


def test_audit_counts_and_no_false_duplicates(op, cfg) -> None:
    rep = stp.transform.audit_results_data(op, config=cfg)
    assert rep.n_duplicates == 0  # several criteria per VarName are not duplicates
    assert rep.status_counts["Final"] == (op["nOK"] == "Final").sum()
    assert rep.unmapped_directions == []
    assert "out_of_range" in rep.issue_counts
    # One Plan accepts E. coli MPN limits, DO 0 % and clarity 0 m as real results.
    assert "sentinel_value" not in rep.issue_counts
    assert "Final / Interim / Insufficient" in rep.to_dataframe()["Check"].tolist()


def test_accepted_values_and_opt_in_sentinels(op, cfg) -> None:
    zeros = op.copy()
    for code in ("DO_Sat", "CLAR"):
        zeros.loc[zeros.index[zeros["VarName"] == code][:1], "TestStat"] = 0.0
    kinds = set(find_data_issues(zeros, config=cfg)["Issue"])
    assert not {"zero_value", "sentinel_value"} & kinds
    strict = replace(
        cfg,
        sentinel_values={"Ecoli": [241960]},
        valid_ranges={**cfg.valid_ranges, "CLAR": {"min": 0, "allow_zero": False}},
    )
    kinds = set(find_data_issues(zeros, config=strict)["Issue"])
    assert {"zero_value", "sentinel_value"} <= kinds


def test_find_data_issues_checks(op, cfg) -> None:
    bad = op.copy()
    i0 = bad.index[(bad["nOK"] == "Final") & (bad["CriteriaName"] == "DRP")][0]
    bad.loc[i0, "SitePasses"] = not bad.loc[i0, "SitePasses"]
    bad.loc[bad.index[1], "n_years"] = 9
    bad.loc[bad.index[2], "Site.Name"] = bad.loc[bad.index[2], "Site.Name"] + " "
    issues = find_data_issues(bad, config=cfg)
    kinds = set(issues["Issue"])
    assert {
        "pass_flag_mismatch",
        "years_exceed_window",
        "untrimmed_text",
        "insufficient_with_result",
        "out_of_range",
    } <= kinds
    assert (issues["Row"] == i0).any()
    summary = summarise_data_issues(issues)
    assert summary["Rows"].sum() == len(issues)
    # Clean data with no criteria columns: nothing to flag, no crash.
    assert find_data_issues(pd.DataFrame({"x": [1]}), config=cfg).empty


def test_directions_labels_and_presence(op, cfg) -> None:
    dirs = infer_indicator_directions(op, config=cfg)
    assert dirs["CLAR"] == "higher_is_better" and dirs["DRP"] == "lower_is_better"
    shared = op.copy()
    shared.loc[shared["CriteriaName"] == "SIN", "Nice_CriteriaName"] = (
        "Dissolved Reactive Phosphorous"
    )
    out = disambiguate_labels(shared, config=cfg)
    assert out.groupby("Nice_CriteriaName")["CriteriaName"].nunique().max() == 1
    assert "Ammoniacal-N (Mean)" in set(out["Nice_CriteriaName"])  # trailing space trimmed
    pres = build_site_period_presence(op, config=cfg)
    assert (pres["Periods (n)"] == 1).sum() == 1
    both = filter_consistent_sites(op, periods=["2015-2020", "2020-2025"], config=cfg)
    assert both["Site.Name"].nunique() == op["Site.Name"].nunique() - 1
    with pytest.raises(ValueError, match="not found"):
        filter_consistent_sites(op, periods=["1999-2004"], config=cfg)


def test_grade_shift_strip_consistent_sites(op, cfg) -> None:
    drp = op[op["CriteriaName"] == "DRP"]
    fig, _ = stp.plots.grade_shift_strip(
        drp,
        from_period="2015-2020",
        to_period="2020-2025",
        good_bands=["Pass"],
        consistent_sites=True,
        config=cfg,
    )
    plt.close(fig)


def test_criteria_ratio_plot_modes(op, cfg, tmp_path) -> None:
    cur = op[op["Period"] == "2020-2025"]
    fig, ax = stp.plots.criteria_ratio_plot(cur[cur["CriteriaName"] == "DRP"], config=cfg)
    assert "result vs limit" in ax.get_title(loc="left")
    stp.plots.save_figure(fig, tmp_path / "ratio.png", config=cfg)
    plt.close(fig)
    fig, ax = stp.plots.criteria_ratio_plot(cur, config=cfg)
    assert len(ax.get_yticks()) == cur["CriteriaName"].nunique()
    plt.close(fig)
    with pytest.raises(KeyError):
        stp.plots.criteria_ratio_plot(cur.drop(columns="CriteriaValue"), config=cfg)


def test_discharges_and_summary_stats(bundle, cfg, tmp_path) -> None:
    dis = bundle["discharge_df"]
    cur = dis[dis["Period"] == "2020-2025"]
    fig, axes = stp.plots.discharge_effect_chart(cur, config=cfg)
    assert sum(a.get_visible() for a in axes.ravel()) == cur["CriteriaName"].nunique()
    stp.plots.save_figure(fig, tmp_path / "dis.png", config=cfg)
    plt.close(fig)
    with pytest.raises(ValueError, match="several periods"):
        stp.plots.discharge_effect_chart(dis, config=cfg)

    tmpl = stp.transform.discharge_lookup_template(dis, config=cfg)
    assert len(tmpl) == dis["Site.Name"].nunique()
    lk = tmpl.iloc[:-1].assign(**{FMU: "Manawatu"})
    with pytest.warns(UserWarning, match="not in the lookup"):
        linked = stp.transform.link_discharges(dis, lk, config=cfg)
    assert linked[FMU].notna().sum() < len(dis)
    with pytest.raises(ValueError, match="not in the lookup"):
        stp.transform.link_discharges(dis, lk, on_missing="raise", config=cfg)

    issues = find_data_issues(dis, value_col="Stat", criteria_col="Criteria", config=cfg)
    assert "result_without_statistic" in set(issues["Issue"])

    stats = bundle["stats_df"]
    wide = stp.transform.pivot_summary_stats(stats, config=cfg)
    assert {"median", "mean", "p05", "p95"} <= set(wide.columns)
    assert len(wide) == len(stats) // 4
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        stp.transform.pivot_summary_stats(stats, config=cfg)

    vocab = audit_status_vocabulary(
        {"main": bundle["state_df"], "discharge": dis, "stats": stats}, config=cfg
    )
    assert set(vocab["Vocabulary"]) == {"Final/Interim", "OK/Insufficient data"}
    assert vocab["Recognised"].all()
