"""Tests for the helpers moved from the One Plan assessment script into stplot (0.1.10):
Final / Interim met tables and shaded charts, best-to-worst site order, Word picture
clean-up and the discharge pair / detail charts."""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

import stplot as stp  # noqa: E402
from stplot.theme import tint_color  # noqa: E402
from stplot.transform import (  # noqa: E402
    order_sites_by_compliance,
    pair_discharge_sites,
    summarise_met_by_status,
    summarise_site_compliance,
)

WEBAPP = Path(__file__).resolve().parents[1] / "webapp"
if str(WEBAPP) not in sys.path:
    sys.path.insert(0, str(WEBAPP))
import sample_data  # noqa: E402

BOTH = ["Final", "Interim"]


@pytest.fixture(scope="module")
def cfg() -> stp.Config:
    return stp.load_config("horizons_one_plan")


@pytest.fixture(scope="module")
def bundle() -> dict:
    return sample_data.make_one_plan_example()


@pytest.fixture()
def now(bundle) -> pd.DataFrame:
    df = bundle["state_df"]
    return df[df["Period"] == "2020-2025"].copy()


def _legend_texts(obj) -> list[str]:
    legends = [obj.get_legend()] if hasattr(obj, "get_legend") else []
    fig = obj.figure if hasattr(obj, "figure") else obj
    legends += list(fig.legends)
    return [t.get_text() for lg in legends if lg is not None for t in lg.get_texts()]


# ---- Final / Interim met table ------------------------------------------------------


def test_met_by_status_final_only_by_default(now, cfg) -> None:
    t = summarise_met_by_status(now, config=cfg)
    assert {"n_final_counted", "n_final_met", "n_interim_counted", "n_interim_met"} <= set(
        t.columns
    )
    assert t["n_interim_counted"].sum() == 0  # the preset counts Final only
    assert (t["n_final_counted"] == t["n_counted"]).all()


def test_met_by_status_counts_add_up(now, cfg) -> None:
    t = summarise_met_by_status(now, count_statuses=BOTH, config=cfg)
    assert t["n_interim_counted"].sum() > 0
    assert (t["n_final_counted"] + t["n_interim_counted"] == t["n_counted"]).all()
    assert (t["n_final_met"] + t["n_interim_met"] == t["n_met"]).all()
    assert t["pct_met"].between(0, 100).all()
    # one row per criterion label, whitespace variants merged
    assert t.iloc[:, 0].is_unique


def test_met_by_status_group_keys(bundle, cfg) -> None:
    df = bundle["state_df"]
    t = summarise_met_by_status(df, group_col="zone", by="period", config=cfg)
    assert list(t.columns[:2]) == [cfg.columns["zone"], cfg.columns["period"]]
    assert set(t[cfg.columns["period"]]) == {"2015-2020", "2020-2025"}
    with pytest.raises((KeyError, ValueError), match="Nope"):
        summarise_met_by_status(df, group_col="Nope", config=cfg)


def test_met_by_status_repeated_group_column(now, cfg) -> None:
    """The group column given again in ``by`` is grouped on once."""
    lab = cfg.columns["attribute_label"]
    once = summarise_met_by_status(now, config=cfg)
    twice = summarise_met_by_status(now, group_col=lab, by=[lab], config=cfg)
    pd.testing.assert_frame_equal(once, twice)


def test_tint_color() -> None:
    assert tint_color("#000000", 0.0) == "#000000"
    assert tint_color("#000000", 1.0) == "#ffffff"
    assert tint_color("#000000", 0.5) == "#808080"


# ---- four-shade charts ----------------------------------------------------------------


def test_criteria_met_bars(now, cfg, tmp_path) -> None:
    fig, ax = stp.plots.criteria_met_bars(now, count_statuses=BOTH, config=cfg)
    labels = _legend_texts(ax)
    assert "Met (Interim)" in labels and "Not met (Final)" in labels
    pct = summarise_met_by_status(now, count_statuses=BOTH, config=cfg)["pct_met"]
    assert len(ax.get_yticks()) == len(pct)
    texts = [t.get_text() for t in ax.texts]
    assert any("interim)" in t for t in texts)
    stp.save_figure(fig, tmp_path / "met_bars.png", config=cfg)
    plt.close(fig)

    # Final only: two-colour legend, no Interim shading
    fig, ax = stp.plots.criteria_met_bars(now, config=cfg)
    assert _legend_texts(ax) == ["Met", "Not met"]
    plt.close(fig)


def test_criteria_met_bars_percent_not_rounded_twice(now, cfg) -> None:
    """19 of 55 met is 34.55%: the label must say 35%, not 34% (34.55 -> 34.5 -> 34)."""
    c = cfg.columns
    row = now[now[c["filter_ok"]].astype(str) == "Final"].iloc[[0]]
    data = pd.concat([row] * 55, ignore_index=True)
    data[c["state_band"]] = [True] * 19 + [False] * 36
    fig, ax = stp.plots.criteria_met_bars(data, config=cfg)
    labels = [t.get_text() for t in ax.texts]
    plt.close(fig)
    assert any(t.startswith("35% of 55") for t in labels), labels


def test_criteria_met_bars_options(now, cfg) -> None:
    zone = cfg.columns["zone"]
    fig, ax = stp.plots.criteria_met_bars(
        now, group_col="zone", split_by="site_status", site_types="River", config=cfg
    )
    texts = " ".join(t.get_text() for t in ax.texts)
    assert "SoE:" in texts and "Impact:" in texts
    plt.close(fig)
    order = sorted(now[zone].dropna().unique())
    fig, ax = stp.plots.criteria_met_bars(now, group_col="zone", group_order=order, config=cfg)
    shown = [t.get_text() for t in ax.get_yticklabels()]
    assert [stp.config.resolve_label(o, cfg) for o in order] == shown
    plt.close(fig)
    no_pass = now.assign(SitePasses=pd.NA)
    with pytest.raises(ValueError, match="no counted results"):
        stp.plots.criteria_met_bars(no_pass, config=cfg)


def test_pass_fail_charts_count_interim_when_asked(now, cfg) -> None:
    """Interim results that are counted used to be dropped by these two charts."""
    river = now[now["SiteType"] == "River"]
    fig, axes = stp.plots.pass_fail_donuts(river, count_statuses=BOTH, config=cfg)
    plt.close(fig)
    fig, ax = stp.plots.pass_fail_bar(river, count_statuses=BOTH, config=cfg)
    n_shown = sum(int(t.get_text().split()[-1]) for t in ax.texts if "n =" in t.get_text())
    expected = summarise_met_by_status(river, count_statuses=BOTH, config=cfg)["n_counted"]
    assert n_shown == expected.sum()
    plt.close(fig)


def test_pass_fail_donuts_split_interim(now, cfg, tmp_path) -> None:
    river = now[now["SiteType"] == "River"]
    fig, axes = stp.plots.pass_fail_donuts(
        river, split_interim=True, count_statuses=BOTH, config=cfg
    )
    assert "Pass (Interim)" in _legend_texts(fig)
    # "Ammoniacal-N (Mean)" and "Ammoniacal-N (Mean) " are one ring
    centre = [t.get_text() for ax in axes for t in ax.texts if "Ammoniacal" in t.get_text()]
    assert len(centre) == 1
    stp.save_figure(fig, tmp_path / "donuts.png", config=cfg)
    plt.close(fig)
    fig, _ = stp.plots.pass_fail_donuts(river, split_interim=True, config=cfg)  # Final only
    assert "Pass (Interim)" not in _legend_texts(fig)
    plt.close(fig)


def test_pass_fail_bar_split_interim(now, cfg) -> None:
    river = now[now["SiteType"] == "River"]
    fig, ax = stp.plots.pass_fail_bar(
        river, split_interim=True, split_by="site_status", count_statuses=BOTH, config=cfg
    )
    labels = _legend_texts(ax)
    assert "Fail (Interim)" in labels and "Pass (Final)" in labels and "SoE" in labels
    plt.close(fig)


# ---- best-to-worst site order -----------------------------------------------------------


def test_order_sites_by_compliance(now, cfg) -> None:
    sub = now[now[cfg.columns["zone"]] == "Manawatu"]
    order = order_sites_by_compliance(sub, config=cfg)
    assert sorted(order) == sorted(sub[cfg.columns["site_id"]].astype(str).unique())
    pct = summarise_site_compliance(sub, config=cfg).set_index(cfg.columns["site_id"])["pct_met"]
    ranked = [pct.get(s) for s in order if pd.notna(pct.get(s))]
    assert ranked == sorted(ranked, reverse=True)
    assert order_sites_by_compliance(sub, worst_first=True, config=cfg)[: len(ranked)] == list(
        reversed(order[: len(ranked)])
    )


def test_order_sites_tie_break_and_edges(cfg) -> None:
    base = {
        "CriteriaName": ["DRP"] * 3,
        "SitePasses": [True, True, None],
        "nOK": ["Final", "Final", "Final"],
        "CriteriaValue": [0.01, 0.01, 0.01],
    }
    df = pd.DataFrame(
        {"Site.Name": ["Close", "Far", "NoResult"], "TestStat": [0.009, 0.001, 0.1], **base}
    )
    # both meet; "Far" is further inside the limit; no counted result goes last
    assert order_sites_by_compliance(df, config=cfg) == ["Far", "Close", "NoResult"]
    custom = df.rename(columns={"Site.Name": "Where"})
    assert order_sites_by_compliance(custom, site_col="Where", config=cfg)[0] == "Far"
    with pytest.raises((KeyError, ValueError), match="Site.Name"):
        order_sites_by_compliance(custom, config=cfg)


# ---- Word picture clean-up ---------------------------------------------------------------


def _doc_with_pictures(tmp_path: Path) -> Path:
    import docx
    from docx.shared import Mm
    from PIL import Image

    fig, ax = plt.subplots(figsize=(4, 8))
    ax.bar(["a", "b", "c"], [3, 1, 2], color=["#00799d", "#cf202f", "#888888"])
    chart = tmp_path / "chart.png"
    fig.savefig(chart, dpi=150)
    plt.close(fig)
    rng = np.random.default_rng(0)
    photo = tmp_path / "photo.png"
    Image.fromarray(rng.integers(0, 255, (200, 200, 3), dtype=np.uint8)).save(photo)
    doc = docx.Document()
    doc.add_picture(str(chart), width=Mm(150))  # 300 mm tall
    doc.add_picture(str(photo), width=Mm(50))
    path = tmp_path / "pics.docx"
    doc.save(str(path))
    return path


def test_fit_figures_to_page(tmp_path, cfg) -> None:
    import docx

    path = _doc_with_pictures(tmp_path)
    assert stp.reporting.fit_figures_to_page(path, config=cfg) == 0  # no limit set
    assert stp.reporting.fit_figures_to_page(path, 200) == 1
    shapes = docx.Document(str(path)).inline_shapes
    assert shapes[0].height.mm == pytest.approx(200, abs=0.1)
    assert shapes[0].width.mm == pytest.approx(100, abs=0.5)  # shape kept
    assert shapes[1].height.mm == pytest.approx(50, abs=0.5)


def test_compress_docx_images(tmp_path) -> None:
    import docx

    path = _doc_with_pictures(tmp_path)
    blobs = {p.partname: p.blob for p in docx.Document(str(path)).part.package.parts}
    saved = stp.reporting.compress_docx_images(path)
    assert saved > 0
    after = {p.partname: p.blob for p in docx.Document(str(path)).part.package.parts}
    changed = [k for k in blobs if str(k).endswith(".png") and blobs[k] != after[k]]
    unchanged = [k for k in blobs if str(k).endswith(".png") and blobs[k] == after[k]]
    assert len(changed) == 1 and len(unchanged) == 1  # the noisy "photo" is left alone


def test_render_docx_report_cleanup_options(tmp_path, cfg) -> None:
    import docx

    tpl = stp.reporting.create_starter_docx_template(tmp_path / "tpl.docx", config=cfg)
    fig, ax = plt.subplots(figsize=(4, 9))
    ax.plot([0, 1], [0, 1])
    png = tmp_path / "tall.png"
    fig.savefig(png, dpi=120)
    plt.close(fig)
    out = stp.reporting.render_docx_report(
        tpl,
        tmp_path / "out.docx",
        figures={"state_bar_fig": png},
        max_figure_height_mm=120,
        compress_images=True,
        config=cfg,
    )
    heights = [s.height.mm for s in docx.Document(str(out)).inline_shapes]
    assert max(heights) <= 120.1


# ---- discharges -------------------------------------------------------------------------


def test_pair_status_columns(now, cfg) -> None:
    pairs = pair_discharge_sites(now, count_statuses=BOTH, config=cfg)
    for col in ("UpstreamStatus", "DownstreamStatus", "UpstreamPass", "DownstreamPass"):
        assert col in pairs.columns
    assert set(pairs["DownstreamStatus"]) <= {"Final", "Interim", "Insufficient"}
    assert "Interim" in set(pairs["UpstreamStatus"]) | set(pairs["DownstreamStatus"])
    empty = pair_discharge_sites(now[now["Site.Name"].str.contains("Site 1")], config=cfg)
    assert "UpstreamStatus" in empty.columns and empty.empty


def test_discharge_pair_dots(now, cfg, tmp_path) -> None:
    fig, axes = stp.plots.discharge_pair_dots(now, count_statuses=BOTH, config=cfg)
    assert axes.shape[1] == 4
    assert "Hollow: Interim (counted)" in _legend_texts(fig)
    stp.save_figure(fig, tmp_path / "pair_dots.png", config=cfg)
    plt.close(fig)
    fig, axes = stp.plots.discharge_pair_dots(now, criteria=["DRP"], config=cfg)
    assert axes.shape[1] == 1
    assert "Hollow: Interim (not counted)" in _legend_texts(fig)
    plt.close(fig)
    with pytest.raises(ValueError, match="none of"):
        stp.plots.discharge_pair_dots(now, criteria=["Nothing"], config=cfg)
    with pytest.raises(ValueError, match="above and below"):
        stp.plots.discharge_pair_dots(now[now["Site.Name"].str.contains("Site 1")], config=cfg)


def test_discharge_effect_chart_detail(bundle, cfg, tmp_path) -> None:
    d = bundle["discharge_df"]
    d = d[d["Period"] == d["Period"].max()]
    fig, axes = stp.plots.discharge_effect_chart(
        d, criteria=["AbsDiff:Temp"], annotate=True, ncols=1, config=cfg
    )
    visible = [ax for ax in axes.ravel() if ax.get_visible()]
    assert len(visible) == 1
    texts = [t.get_text() for t in visible[0].texts]
    assert any("(limit 3)" in t and "samples" in t for t in texts)
    stp.save_figure(fig, tmp_path / "detail.png", config=cfg)
    plt.close(fig)
    with pytest.raises(ValueError, match="not found"):
        stp.plots.discharge_effect_chart(d, criteria=["Nope"], config=cfg)


def test_discharge_effect_chart_not_counted_legend(bundle, cfg) -> None:
    """The hatched-bar legend names only the statuses left out of the count."""
    d = bundle["discharge_df"]
    d = d[d["Period"] == d["Period"].max()].copy()
    status_col = cfg.columns["filter_ok"]
    d[status_col] = ["Interim", "Insufficient"] * (len(d) // 2) + ["Final"] * (len(d) % 2)

    def hatched_label(**kw) -> str:
        fig, _ = stp.plots.discharge_effect_chart(d, config=cfg, **kw)
        labels = [t.get_text() for leg in fig.legends for t in leg.get_texts()]
        plt.close(fig)
        return next(lab for lab in labels if lab.startswith("Not counted"))

    assert hatched_label() == "Not counted (Interim / insufficient data)"
    both = hatched_label(count_statuses=["Final", "Interim"])
    assert both == "Not counted (insufficient data)"


def test_dot_matrix_merges_whitespace_variants(now, cfg) -> None:
    fig, ax = stp.plots.compliance_dot_matrix(now, config=cfg)
    cols = [t.get_text() for t in ax.get_xticklabels()]
    assert len(cols) == len(set(cols))
    assert sum("Ammoniacal" in c for c in cols) == 1
    plt.close(fig)


def test_compress_docx_images_opaque_rgba_chart(tmp_path) -> None:
    """matplotlib saves charts as RGBA with every pixel opaque: they must still shrink."""
    import docx
    from docx.shared import Mm

    fig, ax = plt.subplots(figsize=(6, 4))
    for i in range(12):
        ax.plot(np.arange(50), np.sin(np.arange(50) / (i + 2)) + i, lw=1.5)
    ax.set_title("Antialiased lines and text")
    png = tmp_path / "chart.png"
    fig.savefig(png, dpi=150, facecolor="white")
    plt.close(fig)
    from PIL import Image

    assert Image.open(png).mode == "RGBA"
    doc = docx.Document()
    doc.add_picture(str(png), width=Mm(120))
    path = tmp_path / "chart.docx"
    doc.save(str(path))
    assert stp.reporting.compress_docx_images(path) > 0
    parts = docx.Document(str(path)).part.package.parts
    (part,) = [p for p in parts if p.partname.endswith(".png") and "media" in p.partname]
    import io

    stored = Image.open(io.BytesIO(part.blob))
    assert stored.mode == "P"
    before = np.asarray(Image.open(png).convert("RGB"), dtype=np.int16)
    after = np.asarray(stored.convert("RGB"), dtype=np.int16)
    assert np.abs(before - after).mean() < 0.5  # opaque: the RGB path (octree gives ~1.1)
