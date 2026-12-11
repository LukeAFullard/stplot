"""River SoE (RepSite) vs Impact sites side by side, and "Coastal" shared names."""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

import stplot as stp  # noqa: E402
from stplot.transform.status import _split_levels  # noqa: E402

WEBAPP = Path(__file__).resolve().parents[1] / "webapp"
if str(WEBAPP) not in sys.path:
    sys.path.insert(0, str(WEBAPP))
import sample_data  # noqa: E402


@pytest.fixture(scope="module")
def cfg() -> stp.Config:
    return stp.load_config("horizons_one_plan")


@pytest.fixture(scope="module")
def df(cfg) -> pd.DataFrame:
    raw = sample_data.make_one_plan_example()["state_df"]
    return stp.transform.disambiguate_labels(raw, config=cfg)


@pytest.fixture(scope="module")
def rivers(df) -> pd.DataFrame:
    return df[df["SiteType"] == "River"]


def _legend(ax) -> list[str]:
    return [t.get_text() for t in ax.get_legend().get_texts()]


# --- "Coastal" instead of "Beach" in shared names ------------------------------------
def test_demo_status_matches_site_type_for_non_rivers(df) -> None:
    other = df[df["SiteType"] != "River"]
    assert (other["Status"] == other["SiteType"]).all()
    assert set(df.loc[df["SiteType"] == "River", "Status"]) == {"RepSite", "Impact"}


def test_shared_beach_name_uses_coastal(df) -> None:
    labels = set(df["Nice_CriteriaName"])
    assert "Coastal Ammoniacal-N (Mean)" in labels
    assert not any(lab.startswith("Beach ") for lab in labels)
    # Rivers are the most common context and keep the plain name.
    river_nh4 = df[(df["SiteType"] == "River") & df["Nice_CriteriaName"].str.contains("Ammon")]
    assert set(river_nh4["Nice_CriteriaName"]) == {"Ammoniacal-N (Mean)"}


def test_context_names_override_and_suffix(cfg) -> None:
    data = pd.DataFrame(
        {
            "CriteriaName": ["NH4", "NH4", "Cst.NH4"],
            "Nice_CriteriaName": ["Ammonia", "Ammonia", "Ammonia"],
            "SiteType": ["River", "River", "Beach"],
        }
    )
    out = stp.transform.disambiguate_labels(data, context_names={"Beach": "Sea"}, config=cfg)
    assert out["Nice_CriteriaName"].tolist() == ["Ammonia", "Ammonia", "Sea Ammonia"]
    out = stp.transform.disambiguate_labels(data, position="suffix", config=cfg)
    assert out["Nice_CriteriaName"].iloc[2] == "Ammonia (Coastal)"
    # Without the One Plan labels the raw site type is used.
    out = stp.transform.disambiguate_labels(
        data,
        label_col="Nice_CriteriaName",
        key_col="CriteriaName",
        context_col="SiteType",
        config="default",
    )
    assert out["Nice_CriteriaName"].iloc[2] == "Beach Ammonia"


# --- split helper ----------------------------------------------------------------------
def test_split_levels_order_and_missing(cfg) -> None:
    data = pd.DataFrame({"Status": ["Impact", "RepSite", None, " Impact ", "Lake"]})
    groups, levels = _split_levels(data, "site_status", cfg, context="t")
    assert levels == ["RepSite", "Impact", "Lake", "Other"]
    assert groups.tolist() == ["Impact", "RepSite", "Other", "Impact", "Lake"]
    # A plain column name works too.
    _, levels = _split_levels(data, "Status", cfg, context="t")
    assert levels[0] == "RepSite"
    with pytest.raises(ValueError, match="split_by='Nope'"):
        _split_levels(data, "Nope", cfg, context="t")


# --- pass_fail_bar ----------------------------------------------------------------------
def test_pass_fail_bar_default_unchanged(rivers, cfg) -> None:
    fig, ax = stp.plots.pass_fail_bar(rivers, config=cfg)
    n_crit = len(ax.get_xticklabels())
    assert len(ax.patches) == 2 * n_crit
    assert _legend(ax) == ["Pass", "Fail"]
    plt.close(fig)


def test_pass_fail_bar_split_side_by_side(rivers, cfg, tmp_path) -> None:
    fig, ax = stp.plots.pass_fail_bar(rivers, split_by="site_status", config=cfg)
    n_crit = len(ax.get_xticklabels())
    assert len(ax.patches) == 2 * 2 * n_crit  # pass + fail, SoE + Impact, per criterion
    assert _legend(ax) == ["Pass", "Fail", "SoE", "Impact"]
    # Impact bars are hatched, SoE bars are plain; the two are never stacked together.
    hatches = {p.get_hatch() for p in ax.patches}
    assert hatches == {None, "//"}
    out = tmp_path / "split.png"
    fig.savefig(out)
    assert out.stat().st_size > 0
    plt.close(fig)


def test_pass_fail_bar_split_counts_match_subsets(rivers, cfg) -> None:
    fig, ax = stp.plots.pass_fail_bar(rivers, split_by="Status", show_n=True, config=cfg)
    n_texts = sorted(int(t.get_text()) for t in ax.texts if t.get_text().isdigit())
    soe = stp.transform.filter_sites(rivers, status="RepSite", config=cfg)
    impact = stp.transform.filter_sites(rivers, status="Impact", config=cfg)
    expected = []
    for sub in (soe, impact):
        f2, a2 = stp.plots.pass_fail_bar(sub, config=cfg)
        expected += [int(t.get_text().replace("n = ", "")) for t in a2.texts if "n" in t.get_text()]
        plt.close(f2)
    assert n_texts == sorted(expected)
    plt.close(fig)


def test_pass_fail_bar_split_bad_column(rivers, cfg) -> None:
    with pytest.raises(ValueError, match="split_by"):
        stp.plots.pass_fail_bar(rivers, split_by="NoSuchColumn", config=cfg)


# --- criteria_failure_ranking -----------------------------------------------------------
def test_ranking_split_count_and_percent(df, cfg, tmp_path) -> None:
    # Default: every group in the fail colours (Interim lighter), the group named in the
    # bar label ("SoE: 12 of 40").
    fig, ax = stp.plots.criteria_failure_ranking(
        df, split_by="site_status", site_types="River", config=cfg
    )
    assert _legend(ax)[0] == "Not met (Final)"
    assert set(_legend(ax)) <= {"Not met (Final)", "Not met (Interim)"}
    texts = [t.get_text().strip() for t in ax.texts]
    assert any(t.startswith("SoE: ") for t in texts)
    assert any(t.startswith("Impact: ") for t in texts)
    fig.savefig(tmp_path / "rank.png")
    plt.close(fig)

    fig, ax = stp.plots.criteria_failure_ranking(
        df, split_by="site_status", measure="percent", config=cfg
    )
    texts = [t.get_text().strip() for t in ax.texts]
    assert any(t.startswith("Lake: ") for t in texts)
    assert "% of" in ax.get_xlabel()
    # Lake-only criteria get one (centred) bar, not empty SoE / Impact slots.
    ticks = [t.get_text() for t in ax.get_yticklabels()]
    i = ticks.index("Lake Clarity")
    centred = {
        round(p.get_y() + p.get_height() / 2, 6)
        for p in ax.patches
        if abs(p.get_y() + p.get_height() / 2 - i) < 0.45 and p.get_width() > 0
    }
    assert centred == {float(i)}
    plt.close(fig)


def test_ranking_interim_shading(df, cfg) -> None:
    sel = {"count_statuses": ["Final", "Interim"]}
    t = stp.transform.summarise_criteria_failures(df, config=cfg, **sel)
    assert (t["n_interim_counted"] - t["n_interim_met"]).sum() > 0, "fixture has Interim fails"
    fig, ax = stp.plots.criteria_failure_ranking(df, config=cfg, **sel)
    assert _legend(ax) == ["Not met (Final)", "Not met (Interim)"]
    assert any("interim)" in t.get_text() for t in ax.texts)
    plt.close(fig)
    fig, ax = stp.plots.criteria_failure_ranking(df, split_by="site_status", config=cfg, **sel)
    assert _legend(ax) == ["Not met (Final)", "Not met (Interim)"]
    plt.close(fig)


def test_ranking_split_palette_override(rivers, cfg) -> None:
    fig, ax = stp.plots.criteria_failure_ranking(
        rivers, split_by="site_status", palette={"Impact": "#00ff00"}, config=cfg
    )
    colours = {matplotlib.colors.to_hex(p.get_facecolor()) for p in ax.patches}
    assert "#00ff00" in colours
    # SoE has no colour in the override: the fail colour, hatched.
    assert any(p.get_hatch() for p in ax.patches)
    plt.close(fig)


# --- report -----------------------------------------------------------------------------
def test_report_river_sites_modes(df, cfg, tmp_path) -> None:
    pytest.importorskip("docxtpl")
    import docx

    def _run(mode: str) -> tuple[dict, str]:
        res = stp.reporting.build_one_plan_report(
            df, tmp_path / mode, html=False, figures_zip=False, river_sites=mode, config=cfg
        )
        text = "\n".join(p.text for p in docx.Document(res["docx"]).paragraphs)
        return res, text

    res, text = _run("separate")
    assert "shown side by side" in text
    assert "State of Environment (SoE) Sites" in text and "Impact Sites" in text
    assert any(e.get("soe_figs") for e in res["fmus"])
    assert not any(e.get("site_figs") for e in res["fmus"])

    res, text = _run("together")
    assert "shown side by side" in text
    assert any(e.get("site_figs") for e in res["fmus"])
    assert "State of Environment (SoE) Sites" not in text

    res, text = _run("impact")
    assert "State of Environment (SoE) Sites" not in text
    assert "river impact sites" in text
    assert set(res["tables"]["network"]["Water body"]) & {"River SoE"} == set()

    with pytest.raises(ValueError, match="river_sites"):
        stp.reporting.build_one_plan_report(df, tmp_path / "x", river_sites="mixed", config=cfg)
