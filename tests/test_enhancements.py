"""Tests for the audit §3 plot / infographic enhancements."""

from __future__ import annotations

from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
import pytest

import stplot as stp
from stplot.config import column_display_label

matplotlib.use("Agg")


def _demo() -> pd.DataFrame:
    rows = []
    for i in range(24):
        rows.append(
            {
                "sID": f"S{i:02d}",
                "Freshwater.Management.Unit.FMU": ["North", "South", "East"][i % 3],
                "npID": ["DRP", "ECOLI"][i % 2],
                "NOF_Grade": ["A", "B", "C", "D"][i % 4],
                "Median": 0.01 * (i + 1),
            }
        )
    return pd.DataFrame(rows)


# --- 1. Readable axis / legend titles -------------------------------------------------


def test_column_display_label_maps_roles_and_cleans_names() -> None:
    cfg = stp.load_config("npsfm_lawa")
    assert column_display_label("Freshwater.Management.Unit.FMU", cfg) == "FMU"
    assert column_display_label("NOF_Grade", cfg) == "State Band"
    assert column_display_label("my_custom.col", cfg) == "my custom col"
    assert column_display_label("Percentage of sites (%)", cfg) == "Percentage of sites (%)"


def test_column_display_label_respects_config_labels() -> None:
    cfg = stp.load_config("npsfm_lawa")
    cfg.labels["NOF_Grade"] = "NOF attribute band"
    assert column_display_label("NOF_Grade", cfg) == "NOF attribute band"


def test_state_band_bar_axis_titles_are_readable(tmp_path: Path) -> None:
    fig, ax = stp.plots.state_band_bar(_demo(), config="npsfm_lawa")
    legend = ax.get_legend()
    assert "Freshwater." not in ax.get_xlabel()
    assert legend is None or legend.get_title().get_text() != "NOF_Grade"
    stp.plots.save_figure(fig, tmp_path / "s.png")
    plt.close(fig)


# --- 3. bullet_scorecard row limit ----------------------------------------------------


def test_bullet_scorecard_limits_rows_to_worst(tmp_path: Path) -> None:
    df = pd.DataFrame({"npID": [f"M{i:02d}" for i in range(40)], "Value": list(range(40))})
    fig, ax = stp.plots.bullet_scorecard(df, indicator_col="npID", max_rows=10)
    labels = [t.get_text() for t in ax.get_yticklabels()]
    notes = [t.get_text() for t in ax.texts if t.get_text().startswith("Showing")]
    stp.plots.save_figure(fig, tmp_path / "b.png")
    plt.close(fig)
    assert len(labels) == 10 and "M00" in labels and "M39" not in labels
    assert notes == ["Showing 10 of 40 rows (furthest below target)"]

    fig, ax = stp.plots.bullet_scorecard(df, indicator_col="npID", max_rows=None)
    assert len(ax.get_yticklabels()) == 40
    plt.close(fig)


# --- 4. ecosystem_flower_plot label collisions -----------------------------------------


def test_flower_plot_aggregates_duplicate_indicators() -> None:
    df = pd.DataFrame({"npID": ["DRP"] * 5 + ["NH4"] * 5, "Score": [10, 20, 30, 40, 50] * 2})
    fig, ax = stp.plots.ecosystem_flower_plot(df, indicator_col="npID", score_col="Score")
    petal_labels = [t.get_text() for t in ax.texts if "%" in t.get_text() and "\n" in t.get_text()]
    plt.close(fig)
    assert len(petal_labels) == 2 and all("30%" in t for t in petal_labels)


def test_flower_plot_many_petals_use_radial_labels_and_cap(tmp_path: Path) -> None:
    df = pd.DataFrame({"npID": [f"Indicator {i}" for i in range(20)], "Score": range(0, 100, 5)})
    fig, ax = stp.plots.ecosystem_flower_plot(df, indicator_col="npID", score_col="Score")
    rotated = [t for t in ax.texts if t.get_rotation() not in (0.0,)]
    stp.plots.save_figure(fig, tmp_path / "f.png")
    plt.close(fig)
    assert len(rotated) >= 15
    big = pd.DataFrame({"npID": [f"I{i}" for i in range(50)], "Score": [50] * 50})
    with pytest.raises(ValueError, match="cannot be labelled"):
        stp.plots.ecosystem_flower_plot(big, indicator_col="npID", score_col="Score")


# --- 5. compliance_dot_matrix pass_values ---------------------------------------------


def test_compliance_dot_matrix_refuses_grades_without_pass_values() -> None:
    df = _demo()
    kw = {"site_col": "sID", "indicator_col": "npID", "result_col": "NOF_Grade"}
    with pytest.raises(ValueError, match="pass_values"):
        stp.plots.compliance_dot_matrix(df, **kw)
    fig, ax = stp.plots.compliance_dot_matrix(df, pass_values=["A", "B"], pattern_cues=False, **kw)
    import matplotlib.colors as mcolors

    faces = [mcolors.to_hex(c.get_facecolors()[0]) for c in ax.collections]
    plt.close(fig)
    assert len(set(faces)) == 2  # both Pass and Fail colours drawn


def test_compliance_dot_matrix_accepts_pass_fail_and_bools() -> None:
    df = pd.DataFrame({"s": ["a", "b"], "i": ["x", "x"], "r": ["Pass", "Fail"]})
    fig, _ = stp.plots.compliance_dot_matrix(df, site_col="s", indicator_col="i", result_col="r")
    plt.close(fig)
    df["r"] = [True, False]
    fig, _ = stp.plots.compliance_dot_matrix(df, site_col="s", indicator_col="i", result_col="r")
    plt.close(fig)


# --- 6. site_report_card trend pills ----------------------------------------------------


def test_site_report_card_normalises_raw_trend_labels(tmp_path: Path) -> None:
    import matplotlib.colors as mcolors

    cfg = stp.load_config("npsfm_lawa")
    df = pd.DataFrame(
        {
            "npID": ["DRP", "NH4N", "ECOLI"],
            "NOF_Grade": ["A", "B", "C"],
            "DirectionConf": ["Very likely improving", "As likely as not", "Likely degrading"],
        }
    )
    fig, ax = stp.plots.site_report_card(
        df, site_name="Site 1", trend_col="DirectionConf", config=cfg
    )
    texts = {t.get_text() for t in ax.texts}
    faces = {mcolors.to_hex(p.get_facecolor()) for p in ax.patches}
    stp.plots.save_figure(fig, tmp_path / "card.png")
    plt.close(fig)
    assert {"↗ Improving", "→ Indeterminate", "↘ Degrading"} <= texts
    assert "#bdbdbd" not in faces
    assert mcolors.to_hex(cfg.palettes["trend_directions"]["Improving"]) in faces


# --- 7. Paired plots: short log spans and repeated periods -----------------------------


def _paired(periods: list[str], sites: list[str]) -> pd.DataFrame:
    rows = [
        {
            "DischargeSite": s,
            "Period": p,
            "UpstreamValue": 0.008 + 0.001 * i,
            "DownstreamValue": 0.02 + 0.001 * i,
            "UpstreamGrade": "B",
            "DownstreamGrade": "D",
        }
        for i, (s, p) in enumerate((s, p) for s in sites for p in periods)
    ]
    return pd.DataFrame(rows)


def test_short_log_span_labels_minor_ticks(tmp_path: Path) -> None:
    df = _paired(["2020-2025"], ["Site A", "Site B", "Site C"])
    fig, ax = stp.plots.upstream_downstream_comparison(df)
    stp.plots.save_figure(fig, tmp_path / "c.png")
    lo, hi = ax.get_ylim()
    visible = [
        t.get_text()
        for t in ax.get_yticklabels(minor=True) + ax.get_yticklabels()
        if t.get_text() and lo <= t.get_position()[1] <= hi
    ]
    plt.close(fig)
    assert len(visible) >= 3, visible
    assert all(t.get_rotation() == 0 for t in ax.get_xticklabels())


def test_paired_timeseries_rejects_repeated_periods() -> None:
    df = _paired(["2015-2020", "2020-2025"], ["Site A", "Site B"])
    with pytest.raises(ValueError, match="single discharge site"):
        stp.plots.upstream_downstream_timeseries(df, period_col="Period")
    fig, ax = stp.plots.upstream_downstream_timeseries(
        df[df.DischargeSite == "Site A"], period_col="Period"
    )
    labels = [t.get_text() for t in ax.get_xticklabels()]
    plt.close(fig)
    assert labels == ["2015-2020", "2020-2025"]
    with pytest.raises(ValueError, match="single period"):
        stp.plots.upstream_downstream_comparison(df)


# --- 8. state_trend_butterfly labels every segment -------------------------------------


def test_butterfly_labels_indeterminate_segment() -> None:
    df = pd.DataFrame(
        {
            "FMU": ["N"] * 10,
            "Band": list("AABBCCDDAB"),
            "Trend": ["Improving"] * 4 + ["Indeterminate"] * 3 + ["Degrading"] * 3,
        }
    )
    fig, (_, ax_t) = stp.plots.state_trend_butterfly(
        df, group_col="FMU", band_col="Band", trend_col="Trend", config="npsfm_lawa"
    )
    texts = sorted(t.get_text() for t in ax_t.texts)
    plt.close(fig)
    assert texts == ["30%", "30%", "40%"]


# --- 9. water_quality_stripes scaling ------------------------------------------------------


def _stripes_df(n_sites: int) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"site": f"Site {i}", "Period": p, "Band": "ABCD"[(i + j) % 4]}
            for i in range(n_sites)
            for j, p in enumerate(["2015-2020", "2018-2023", "2020-2025"])
        ]
    )


def test_stripes_fonts_scale_with_height_and_fit_rows(tmp_path: Path) -> None:
    cfg = stp.load_config("npsfm_lawa")
    fig, ax = stp.plots.water_quality_stripes(
        _stripes_df(16), entity_col="site", band_col="Band", period_col="Period", config=cfg
    )
    sizes = {t.get_fontsize() for t in ax.texts}
    gap_top_in = (1 - ax.get_position().y1) * fig.get_size_inches()[1]
    stp.plots.save_figure(fig, tmp_path / "s.png")
    plt.close(fig)
    assert min(sizes) > cfg.theme.tick_size  # scaled up for a tall figure
    assert gap_top_in < 1.0  # margins in inches, not a fixed fraction of a tall figure

    fig, ax = stp.plots.water_quality_stripes(
        _stripes_df(40),
        entity_col="site",
        band_col="Band",
        period_col="Period",
        figsize=(8, 4),
        config=cfg,
    )
    row_pts = 72 * 4 * 0.7 / 40
    assert max(t.get_fontsize() for t in ax.texts) <= 0.55 * row_pts + 1e-6
    plt.close(fig)


def test_stripes_without_entity_rejects_multiple_sites() -> None:
    with pytest.raises(ValueError, match="entity_col"):
        stp.plots.water_quality_stripes(_stripes_df(3), band_col="Band", period_col="Period")


# --- 10. Responsive poster / waffle layout -------------------------------------------------


@pytest.mark.parametrize("layout", ["right", "below"])
def test_waffle_layouts_keep_annotations_inside_axes(layout: str) -> None:
    fig, ax = stp.plots.waffle_infographic(
        {"A": 14, "B": 8, "C": 3, "D": 2, "E": 73},
        headline_value="73%",
        headline_label="of sites in Band E",
        layout=layout,
    )
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    fig_box = fig.bbox
    for t in ax.texts:
        bb = t.get_window_extent(renderer)
        assert bb.x1 <= fig_box.x1 + 1 and bb.y0 >= fig_box.y0 - 1, t.get_text()
    plt.close(fig)


def test_waffle_rejects_unknown_layout() -> None:
    with pytest.raises(ValueError, match="layout"):
        stp.plots.waffle_infographic({"A": 1}, layout="diagonal")


# --- 11. Accessibility: WCAG text contrast and redundant encodings --------------------------


def test_contrast_text_color_meets_wcag_on_every_band() -> None:
    from stplot.theme import contrast_ratio, contrast_text_color

    for preset in ("npsfm_lawa", "horizons_one_plan"):
        cfg = stp.load_config(preset)
        for pal in cfg.palettes.values():
            for color in pal.values():
                text = contrast_text_color(color)
                # The best of black/white always reaches at least WCAG large-text AA.
                assert contrast_ratio(text, color) >= 3.0, (preset, color, text)
    # Mid-tone fills where a crude brightness cut-off picked white text.
    assert contrast_text_color("#29b6f6") == "#111111"
    assert contrast_text_color("#e6e600") == "#111111"
    assert contrast_text_color("#263742") == "#ffffff"
    assert contrast_text_color("not-a-colour", fallback="#222222") == "#222222"


def test_state_band_bar_hatch_encoding(tmp_path: Path) -> None:
    fig, ax = stp.plots.state_band_bar(_demo(), config="npsfm_lawa", hatch=True)
    hatches = {p.get_hatch() for c in ax.containers for p in c.patches}
    legend_hatches = {h.get_hatch() for h in ax.get_legend().legend_handles}
    stp.plots.save_figure(fig, tmp_path / "h.png")
    plt.close(fig)
    assert len(hatches) == 4 and len(legend_hatches) == 4


# --- 12. Small multiples ------------------------------------------------------------------


def test_small_multiples_one_panel_per_indicator(tmp_path: Path) -> None:
    fig, axes = stp.plots.small_multiples(
        _demo(),
        "state_band_bar",
        group_col="Freshwater.Management.Unit.FMU",
        band_col="NOF_Grade",
        ncols=3,
        title="State by FMU",
        config="npsfm_lawa",
    )
    visible = [ax for ax in axes.ravel() if ax.get_visible()]
    titles = [ax.get_title() for ax in visible]
    stp.plots.save_figure(fig, tmp_path / "facets.png")
    assert axes.shape == (1, 2) and len(visible) == 2
    assert any("Phosphorus" in t or "DRP" in t for t in titles)
    assert all(ax.get_legend() is None for ax in visible)  # moved to one shared legend
    assert len(fig.legends) == 1
    plt.close(fig)


def test_small_multiples_overrides_and_errors() -> None:
    df = _demo()
    fig, axes = stp.plots.small_multiples(
        df,
        stp.plots.state_band_bar,
        facet_col="Freshwater.Management.Unit.FMU",
        facet_order=["South", "North"],
        group_col="npID",
        band_col="NOF_Grade",
        shared_legend=False,
    )
    assert [ax.get_title() for ax in axes.ravel()] == ["South", "North"]
    plt.close(fig)
    with pytest.raises(ValueError, match="does not accept ax"):
        stp.plots.small_multiples(df, stp.plots.state_over_time)
    with pytest.raises(ValueError, match="max_panels"):
        stp.plots.small_multiples(df, "state_band_bar", facet_col="sID", max_panels=5)
    with pytest.raises(ValueError, match="panel 'DRP'"):
        stp.plots.small_multiples(df, "state_band_bar", band_col="missing_col")


def test_small_multiples_shared_legend_is_union_in_canonical_order() -> None:
    df = pd.DataFrame(
        {
            "npID": ["X", "X", "Y", "Y"],
            "FMU": ["N", "S", "N", "S"],
            "NOF_Grade": ["B", "A", "D", "C"],
        }
    )
    fig, _ = stp.plots.small_multiples(
        df, "state_band_bar", group_col="FMU", band_col="NOF_Grade", config="npsfm_lawa"
    )
    labels = [t.get_text() for t in fig.legends[0].get_texts()]
    plt.close(fig)
    assert labels == ["A", "B", "C", "D"]


def test_compliance_dot_matrix_first_site_on_top() -> None:
    df = pd.DataFrame({"s": ["b", "a", "c"], "i": ["x", "x", "x"], "r": ["Pass", "Fail", "Pass"]})
    order = ["c", "a", "b"]
    fig, ax = stp.plots.compliance_dot_matrix(
        df, site_col="s", indicator_col="i", result_col="r", site_order=order
    )
    ticks = {t.get_text(): y for t, y in zip(ax.get_yticklabels(), ax.get_yticks(), strict=True)}
    plt.close(fig)
    assert ticks["c"] > ticks["a"] > ticks["b"]  # first in the order is the top row
