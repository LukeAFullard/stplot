"""Charts ported from the approved One Plan assessment report."""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

import stplot as stp  # noqa: E402

WEBAPP = Path(__file__).resolve().parents[1] / "webapp"
if str(WEBAPP) not in sys.path:
    sys.path.insert(0, str(WEBAPP))
import sample_data  # noqa: E402

SEL = {"count_statuses": ["Final", "Interim"], "flow_limited": "interim"}


@pytest.fixture(scope="module")
def cfg() -> stp.Config:
    return stp.load_config("horizons_one_plan")


@pytest.fixture(scope="module")
def demo() -> dict:
    return sample_data.make_one_plan_example()


@pytest.fixture(scope="module")
def df(demo, cfg) -> pd.DataFrame:
    return stp.transform.disambiguate_labels(demo["state_df"], config=cfg)


def _texts(fig) -> list[str]:
    return [t.get_text() for ax in fig.axes for t in ax.texts] + [t.get_text() for t in fig.texts]


# --- criteria_met_donuts ---------------------------------------------------------------
def test_met_donuts_grid_with_total(df, cfg, tmp_path) -> None:
    fig, axes = stp.plots.criteria_met_donuts(df, title="Met", config=cfg, **SEL)
    titles = [ax.get_title() for ax in axes]
    assert titles[0] == "River SoE" and titles[-1] == "All results"
    t = stp.transform.summarise_met_by_status(
        df.assign(_a="a"), group_col="_a", site_types="all", config=cfg, **SEL
    ).iloc[0]
    assert f"{100 * t['n_met'] / t['n_counted']:.0f}%" in [x.get_text() for x in axes[-1].texts]
    assert any("interim" in s for s in _texts(fig))
    legend = [t.get_text() for t in fig.legends[0].get_texts()]
    assert legend == ["Met (Final)", "Met (Interim)", "Not met (Interim)", "Not met (Final)"]
    stp.plots.save_figure(fig, tmp_path / "donuts.png", config=cfg)
    assert (tmp_path / "donuts.png").stat().st_size > 0
    plt.close(fig)


def test_met_donuts_matrix_and_overrides(df, cfg) -> None:
    fig, axes = stp.plots.criteria_met_donuts(
        df,
        column_col="period",
        order=["Lake", "River SoE"],
        total=None,
        palette={"Pass": "#00ff00", "Fail": "#ff0000"},
        config=cfg,
    )
    periods = sorted(df["Period"].astype(str).unique())
    assert len(axes) == 2 * len(periods)
    assert [ax.get_title() for ax in axes[: len(periods)]] == periods
    rows = [t.get_text() for t in fig.texts]
    assert rows.index("Lake") < rows.index("River SoE")
    # Final only by default: two legend entries, the custom colours.
    legend = fig.legends[0]
    assert [t.get_text() for t in legend.get_texts()] == ["Met", "Not met"]
    assert matplotlib.colors.to_hex(legend.legend_handles[0].get_facecolor()) == "#00ff00"
    plt.close(fig)


def test_met_donuts_errors(df, cfg) -> None:
    with pytest.raises(ValueError, match="no counted results"):
        stp.plots.criteria_met_donuts(df.assign(SitePasses=None, State=None), config=cfg)
    with pytest.raises(KeyError):
        stp.plots.criteria_met_donuts(df, group_col="nope", config=cfg)


# --- discharge_pair_matrix (effect grid) ------------------------------------------------
@pytest.fixture(scope="module")
def latest(df) -> pd.DataFrame:
    return df[df["Period"] == "2020-2025"]


def test_pair_matrix_effect_grid(latest, cfg) -> None:
    paired = stp.transform.pair_discharge_sites(latest, config=cfg, **SEL)
    fig, ax = stp.plots.discharge_pair_matrix(paired, pattern_cues=False, config=cfg)
    rows = [t.get_text() for t in ax.get_yticklabels()]
    assert rows == sorted(rows, key=str.casefold)
    cols = [t.get_text().replace("\n", " ") for t in ax.get_xticklabels()]
    bad = paired["Effect"].isin(["Not met below only", "Not met above and below"])
    worst = paired.assign(_b=bad).groupby("Label")["_b"].sum().max()
    first = paired[paired["Label"].map(lambda v: stp.config.resolve_label(v, cfg)) == cols[0]]
    assert first["Effect"].isin(["Not met below only", "Not met above and below"]).sum() == worst
    legend = [t.get_text() for t in fig.legends[0].get_texts()]
    assert legend[0] == "Met above, not met below" and legend[-1] == "Not measured at both sites"
    # One coloured cell per discharge and criterion; key cells in the fail colour.
    fail = matplotlib.colors.to_rgba(cfg.palettes["state_bands"]["Fail"])
    n_fail = sum(p.get_facecolor() == fail for p in ax.patches)
    assert (
        n_fail
        == (paired.drop_duplicates(["Discharge", "Label"])["Effect"] == "Not met below only").sum()
    )
    assert not ax.collections  # no cue crosses
    plt.close(fig)
    fig, ax = stp.plots.discharge_pair_matrix(paired, pattern_cues=True, config=cfg)
    assert len(ax.collections) == n_fail
    plt.close(fig)


def test_pair_matrix_on_given_axes(latest, cfg) -> None:
    fig, ax = plt.subplots()
    out_fig, out_ax = stp.plots.discharge_pair_matrix(
        latest, ax=ax, title="Pairs", max_criteria=3, config=cfg
    )
    assert out_ax is ax and ax.get_title(loc="left") == "Pairs"
    assert len(ax.get_xticklabels()) == 3
    plt.close(fig)


# --- discharge_effect_chart layouts -----------------------------------------------------
@pytest.fixture(scope="module")
def dis(demo) -> pd.DataFrame:
    d = demo["discharge_df"]
    return d[d["Period"] == d["Period"].max()]


def test_discharge_chart_shared_rows(dis, cfg, tmp_path) -> None:
    fig, axes = stp.plots.discharge_effect_chart(dis, config=cfg)
    crits = sorted(dis["CriteriaName"].astype(str).unique())
    assert axes.shape == (1, len(crits))
    sites = [t.get_text() for t in axes[0][0].get_yticklabels()]
    assert sites == sorted(sites, key=str.casefold)
    assert len(sites) == dis["Site.Name"].nunique()  # every discharge on every panel
    # Panel titles: analyte on top, the statistic below.
    assert all("\n" in ax.get_title(loc="left") for ax in axes[0])
    legend = [t.get_text() for t in fig.legends[0].get_texts()]
    assert legend[:3] == ["Met", "Not met", "Consent limit"]
    stp.plots.save_figure(fig, tmp_path / "dis.png", config=cfg)
    plt.close(fig)


def test_discharge_chart_detail_stacked(dis, cfg) -> None:
    crits = sorted(dis["CriteriaName"].astype(str).unique())[:2]
    fig, axes = stp.plots.discharge_effect_chart(
        dis, criteria=crits, annotate=True, title="Detail", config=cfg
    )
    assert axes.shape == (2, 1)
    for ax in axes[:, 0]:
        assert "below the discharge" in ax.get_xlabel() or ":" in ax.get_xlabel()
        assert any("(limit" in t.get_text() for t in ax.texts)
    assert fig.texts[0].get_text() == "Detail"
    plt.close(fig)


@pytest.mark.parametrize("annotate", [False, True])
def test_discharge_chart_colours_boolean_pass_flags(dis, cfg, annotate) -> None:
    # The One Plan workbook reader gives a nullable boolean pass column with no blanks;
    # each row then holds a numpy bool. Bars must still be coloured met / not met.
    from matplotlib.colors import to_hex

    d = dis.assign(SitePasses=dis["SitePasses"].map({True: True, False: False}).fillna(True))
    d = d.assign(SitePasses=d["SitePasses"].astype("boolean"), nOK="OK")
    fig, axes = stp.plots.discharge_effect_chart(d, annotate=annotate, config=cfg)
    pal = cfg.palettes["state_bands"]
    want = {to_hex(pal["Pass"]), to_hex(pal["Fail"])}
    faces = {to_hex(b.get_facecolor()) for ax in axes.ravel() for b in ax.patches}
    assert want <= faces
    assert to_hex(cfg.theme.spine_color) not in faces
    plt.close(fig)


# --- result_limit_lollipop --------------------------------------------------------------
def test_lollipop_defaults(latest, cfg, tmp_path) -> None:
    var = latest["VarName"].astype(str).value_counts().index[0]
    sub = latest[(latest["VarName"].astype(str) == var) & (latest["SiteType"] == "River")]
    fig, axes = stp.plots.result_limit_lollipop(sub, title="Lolli", config=cfg, **SEL)
    crits = sub["Nice_CriteriaName"].nunique()
    assert axes.shape == (1, crits)
    sites = [t.get_text() for t in axes[0][0].get_yticklabels()]
    expected = stp.transform.order_sites_by_compliance(sub, config=cfg, site_types="all", **SEL)
    assert sites == [stp.config.resolve_label(s, cfg) for s in expected]
    legend = [t.get_text() for t in fig.legends[0].get_texts()]
    assert legend[:2] == ["Met", "Not met"] and legend[-1] == "Limit"
    assert all("met if" in ax.get_title(loc="left") for ax in axes[0])
    stp.plots.save_figure(fig, tmp_path / "lolli.png", config=cfg)
    plt.close(fig)


def test_lollipop_site_order_and_statuses(latest, cfg) -> None:
    sub = latest[latest["SiteType"] == "River"]
    var = sub["VarName"].astype(str).value_counts().index[0]
    sub = sub[sub["VarName"].astype(str) == var].copy()
    keep = sorted(sub["Site.Name"].unique())[:3]
    sub["nOK"] = (
        sub["Site.Name"]
        .map(dict(zip(keep, ["Final", "Interim", "Insufficient"], strict=False)))
        .fillna("Final")
    )
    fig, axes = stp.plots.result_limit_lollipop(sub, site_order=keep[::-1], config=cfg)
    assert [t.get_text() for t in axes[0][0].get_yticklabels()] == [
        stp.config.resolve_label(s, cfg) for s in keep[::-1]
    ]
    # Final only counted: Interim and Insufficient are grey (not counted).
    legend = " ".join(t.get_text() for t in fig.legends[0].get_texts())
    assert "(not counted)" in legend and "Interim" in legend and "hollow" not in legend
    plt.close(fig)
    fig, axes = stp.plots.result_limit_lollipop(
        sub, site_order=keep, count_statuses=["Final", "Interim"], config=cfg
    )
    legend = " ".join(t.get_text() for t in fig.legends[0].get_texts())
    assert "hollow: Interim (counted)" in legend
    plt.close(fig)
    with pytest.raises(ValueError, match="site_order"):
        stp.plots.result_limit_lollipop(sub, site_order=["nowhere"], config=cfg)
    with pytest.raises(KeyError):
        stp.plots.result_limit_lollipop(sub.drop(columns="CriteriaValue"), config=cfg)


# --- one_plan_data_rules ----------------------------------------------------------------
def test_data_rules_from_data(df, cfg) -> None:
    rules = stp.reporting.one_plan_data_rules(df, period="2020-2025", config=cfg, **SEL)
    heads = [h for h, _ in rules]
    assert heads[0] == "Source data" and "Appendix C plots" in heads
    text = " ".join(b for _, bullets in rules for b in bullets)
    assert "compared with 2015-2020" in text  # previous period found from the data
    assert "Final and Interim" in text and "hollow = Interim" in text
    poor = (df["FlowOK"].map(lambda v: str(v).lower() in ("false", "0"))).sum()
    assert f"There are {poor:,} such results" in text
    assert all(isinstance(b, str) and b for _, bullets in rules for b in bullets)


def test_data_rules_final_only_no_flow(df, cfg) -> None:
    rules = stp.reporting.one_plan_data_rules(
        df.drop(columns="FlowOK"),
        period="2020-2025",
        previous_period="2010-2015",
        discharges=False,
        fmu_site_types=["River", "Lake"],
        max_sites_per_figure=20,
        count_statuses=["Final"],
        config=cfg,
    )
    heads = [h for h, _ in rules]
    assert "Results with insufficient flow data" not in heads
    text = " ".join(b for _, bullets in rules for b in bullets)
    assert "hollow" not in text and "Discharge consent" not in text
    assert "compared with 2010-2015" in text and "River, Lake sites" in text
    assert "Lists longer than 20 sites" in text


def test_data_rules_discharges_notes_and_rivers(df, dis, cfg) -> None:
    rules = stp.reporting.one_plan_data_rules(
        df,
        period="2020-2025",
        discharge_df=dis,
        river_sites="soe",
        notes={"Source data": ["My workbook note."], "Extra": ["Something else."]},
        config=cfg,
        **SEL,
    )
    by_head = dict(rules)
    assert by_head["Source data"][-1] == "My workbook note."
    assert list(by_head)[-1] == "Extra" and by_head["Extra"] == ["Something else."]
    text = " ".join(b for _, bullets in rules for b in bullets)
    assert "Discharge results are " in text
    assert "using SoE sites only" in text
    assert "uses river SoE sites only" not in text  # only when SoE and impact are both shown
    # Insufficient is the only status left out, so it is named plainly.
    assert "grey = insufficient data (not counted)" in text


def test_not_counted_text(cfg) -> None:
    from stplot.reporting.data_rules import not_counted_text

    assert not_counted_text(["Final", "Interim"], config=cfg) == "insufficient data (not counted)"
    assert not_counted_text(["Final"], config=cfg) == "not counted (Interim / Insufficient)"
