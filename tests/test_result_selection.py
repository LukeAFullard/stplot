"""Tests for the shared result selection (statuses counted + FlowOK handling), the
discharge checks, sites with no FMU and pass-flag restoring."""

from __future__ import annotations

import warnings

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

import stplot as stp  # noqa: E402
from stplot.transform import (  # noqa: E402
    describe_result_selection,
    flow_limited_mask,
    resolve_result_selection,
    result_status,
    select_results,
    summarise_criteria_failures,
    summarise_site_compliance,
)


@pytest.fixture(scope="module")
def cfg() -> stp.Config:
    return stp.load_config("horizons_one_plan")


@pytest.fixture()
def df() -> pd.DataFrame:
    """Two FMUs; FMU A has one flow-limited Final result and one Interim result."""
    return pd.DataFrame(
        {
            "Site.Name": ["s1", "s1", "s2", "s2", "s3", "s4"],
            "Freshwater.Management.Unit.FMU": ["A", "A", "A", "A", "B", None],
            "CriteriaName": ["DRP", "SIN", "DRP", "SIN", "DRP", "DRP"],
            "SitePasses": [True, False, True, False, True, False],
            "nOK": ["Final", "Final", "Final", "Interim", "Insufficient", "Final"],
            "FlowOK": [True, False, True, True, True, True],
        }
    )


def test_defaults_follow_config(df, cfg) -> None:
    # One Plan preset: Final only, flow-limited results counted.
    assert resolve_result_selection(config=cfg) == (("Final",), "count")
    assert len(select_results(df, config=cfg)) == 4
    # Default (NPS-FM) preset: nothing filtered, the same object is returned.
    assert select_results(df) is df
    assert resolve_result_selection() == (None, "count")
    assert describe_result_selection(config=cfg, df=df) == "Final results"


def test_flow_rules(df, cfg) -> None:
    assert flow_limited_mask(df, config=cfg).tolist() == [False, True, False, False, False, False]
    st = result_status(df, flow_limited="interim", config=cfg)
    assert st.iloc[1] == "Interim"
    st = result_status(df, flow_limited="exclude", config=cfg)
    assert st.iloc[1] == "Excluded"
    assert len(select_results(df, flow_limited="exclude", config=cfg)) == 3
    assert len(select_results(df, count_statuses=["final", "Interim"], config=cfg)) == 5
    assert "excluded" in describe_result_selection(flow_limited="exclude", config=cfg, df=df)
    with pytest.raises(ValueError, match="flow_limited"):
        resolve_result_selection(flow_limited="drop", config=cfg)
    with pytest.raises(ValueError, match="unknown status"):
        resolve_result_selection(count_statuses=["Done"], config=cfg)


def test_config_result_filter_is_used(df) -> None:
    cfg = stp.Config.from_dict(
        {
            "columns": {"filter_ok": "nOK", "flow_ok": "FlowOK", "site_id": "Site.Name"},
            "result_filter": {"count_statuses": ["Final"], "flow_limited": "exclude"},
        }
    )
    assert len(select_results(df, config=cfg)) == 3
    # explicit arguments win over the config
    assert len(select_results(df, flow_limited="count", config=cfg)) == 4


def test_compliance_counts(df, cfg) -> None:
    site = summarise_site_compliance(df, config=cfg).set_index("Site.Name")
    assert site.loc["s1", ["n_counted", "n_met", "n_flow_limited"]].tolist() == [2, 1, 1]
    assert site.loc["s2", ["n_counted", "n_interim"]].tolist() == [1, 1]
    both = summarise_site_compliance(df, count_statuses=["Final", "Interim"], config=cfg)
    assert both.set_index("Site.Name").loc["s2", ["n_counted", "n_interim"]].tolist() == [2, 0]
    excl = summarise_criteria_failures(df, flow_limited="exclude", config=cfg)
    sin = excl.set_index("CriteriaName").loc["SIN"]
    assert sin["n_counted"] == 0 and sin["n_excluded"] == 1


def test_general_charts_and_tables_match_card(df, cfg) -> None:
    rate = stp.transform.summarise_pass_rate(
        df, band_col="SitePasses", pass_values=["Pass"], config=cfg
    ).set_index("Freshwater.Management.Unit.FMU")
    assert rate.loc["A", "n"] == 3 and rate.loc["A", "n_interim"] == 1
    excl = stp.transform.summarise_pass_rate(
        df, band_col="SitePasses", pass_values=["Pass"], flow_limited="exclude", config=cfg
    ).set_index("Freshwater.Management.Unit.FMU")
    assert excl.loc["A", "n"] == 2 and excl.loc["A", "pct_pass"] == 100.0
    # decorated general plots accept the same arguments
    fig, _ = stp.plots.state_band_bar(
        df, band_col="SitePasses", count_statuses=["Final"], flow_limited="exclude", config=cfg
    )
    plt.close(fig)


def test_views_show_flow_limited(cfg, tmp_path) -> None:
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "webapp"))
    import sample_data

    op = sample_data.make_one_plan_example()["state_df"]
    fmu = op[cfg.columns["zone"]].dropna().iloc[0]
    fig, ax = stp.plots.one_plan_fmu_card(op, fmu, config=cfg)
    texts = " ".join(t.get_text() for t in ax.texts)
    assert "insufficient flow data" in texts
    fig.savefig(tmp_path / "card.png")
    plt.close(fig)
    fig, ax = stp.plots.one_plan_fmu_card(op, fmu, flow_limited="exclude", config=cfg)
    assert "flow-limited" in " ".join(t.get_text() for t in ax.texts)
    plt.close(fig)
    fig, ax = stp.plots.criteria_ratio_plot(op, config=cfg)
    labels = [t.get_text() for t in ax.get_legend().get_texts()]
    assert "Flow data insufficient" in labels
    plt.close(fig)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fig, ax = stp.plots.longitudinal_profile_plot(op, config=cfg)
    assert "Flow data insufficient" in [t.get_text() for t in ax.get_legend().get_texts()]
    plt.close(fig)
    entries = stp.plots.export_one_plan_fmu_figures(
        op, tmp_path / "fmu", figures=["card"], flow_limited="interim", config=cfg
    )
    assert "treated as Interim" in entries[0]["card_caption"]


def test_find_discharge_issues(cfg) -> None:
    dis = pd.DataFrame(
        {
            "Site.Name": ["d1", "d2", "d3"],
            "analyte": ["CLAR", "CLAR", "pH"],
            "CriteriaName": ["Percent.Red:CLAR"] * 2 + ["AbsDiff:pH"],
            "Stat": [10.0, 33.0, 0.2],
            "Criteria": [30.0, 30.0, 0.2],
            "SitePasses": [True, True, True],
            "nOK": ["OK", "OK", "OK"],
        }
    )
    issues = stp.transform.find_discharge_issues(dis, config=cfg)
    bad = issues[issues["Issue"] == "pass_flag_mismatch"]
    # 33 > 30 fails, and 0.2 is not strictly below 0.2
    assert sorted(bad["Site"]) == ["d2", "d3"]
    with pytest.raises((KeyError, ValueError)):
        stp.transform.find_discharge_issues(dis.drop(columns="Stat"), config=cfg)


def test_label_unassigned_sites(df, cfg) -> None:
    with pytest.warns(UserWarning, match="1 site\\(s\\).*No FMU.*s4"):
        out = stp.io.label_unassigned_sites(df, config=cfg)
    assert out["Freshwater.Management.Unit.FMU"].iloc[-1] == "No FMU"
    assert df["Freshwater.Management.Unit.FMU"].isna().iloc[-1]  # not mutated
    with pytest.warns(UserWarning, match="left blank"):
        kept = stp.io.label_unassigned_sites(df, label="", config=cfg)
    assert kept["Freshwater.Management.Unit.FMU"].isna().iloc[-1]
    custom = stp.io.label_unassigned_sites(
        df.fillna({"Freshwater.Management.Unit.FMU": "A"}), config=cfg
    )
    assert (custom["Freshwater.Management.Unit.FMU"] != "No FMU").all()


def test_restore_pass_flags(cfg) -> None:
    raw = pd.DataFrame({"SitePasses": [1.0, 0.0, None], "Value": [1.0, 0.0, 2.0]})
    out = stp.io.restore_pass_flags(raw, config=cfg)
    assert str(out["SitePasses"].dtype) == "boolean"
    assert out["SitePasses"].tolist()[:2] == [True, False] and pd.isna(out["SitePasses"][2])
    assert raw["SitePasses"].dtype == float  # copy
    same = stp.io.restore_pass_flags(raw, cols=["Value"])
    assert same["Value"].dtype == float  # 2.0 is not a pass flag


def test_flow_rule_is_its_own_sentence(df, cfg) -> None:
    from stplot.transform import describe_flow_rule

    both = ["Final", "Interim"]
    basis = describe_result_selection(both, "interim", cfg, df=df, flow_note=False)
    assert basis == "Final and Interim results"
    assert "flow" not in basis
    assert describe_flow_rule(both, "interim", cfg, df=df) == (
        "Final results with insufficient flow data are counted as Interim."
    )
    assert "not counted" in describe_flow_rule(["Final"], "interim", cfg, df=df)
    assert describe_flow_rule(both, "exclude", cfg, df=df).startswith("Results with")
    assert describe_flow_rule(both, "count", cfg, df=df) == ""
    # No flow-limited rows: nothing to say.
    clean = df.assign(FlowOK=True)
    assert describe_flow_rule(both, "interim", cfg, df=clean) == ""
    # The default keeps the old combined wording.
    assert "flow" in describe_result_selection(both, "interim", cfg, df=df)
