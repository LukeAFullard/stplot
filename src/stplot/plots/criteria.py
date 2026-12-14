"""Criterion-relative templates for One Plan style results with site-specific limits.

One Plan limits vary by site (DRP has three different limits), so a single set of band
edges per indicator does not fit. These templates express each result relative to its
own limit instead.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.lines import Line2D

from stplot.config import Config, ensure_config, resolve_column, resolve_label
from stplot.theme.mpl import HEADER_HEIGHT_IN, REPORT_FIGURE_WIDTH_IN, figure_header, mpl_theme
from stplot.transform.columns import validate_columns
from stplot.transform.compliance import counted_statuses
from stplot.transform.filters import _to_pass_bool
from stplot.transform.ordering import ordered_levels
from stplot.transform.status import (
    STATUS_EXCLUDED,
    STATUS_INSUFFICIENT,
    STATUS_INTERIM,
    flow_limited_mask,
    result_status,
    site_type_filter,
)


def _pass_fail_colors(cfg: Config) -> tuple[str, str]:
    pal = cfg.palettes.get("state_bands", {})
    return pal.get("Pass", "#2e8b57"), pal.get("Fail", "#d95f59")


@site_type_filter
def criteria_ratio_plot(
    df: pd.DataFrame,
    *,
    value_col: str | None = None,
    criteria_col: str | None = None,
    below_passes_col: str | None = None,
    site_col: str | None = None,
    attribute_col: str | None = None,
    result_col: str | None = None,
    filter_col: str | None = None,
    mode: str = "auto",
    max_rows: int = 40,
    show_interim: bool = True,
    title: str | None = None,
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Each result as a multiple of its own limit (log scale; values above 1 fail).

    The ratio is ``value / limit`` for criteria where lower is better
    (``below_passes`` True) and ``limit / value`` where higher is better (clarity, MCI,
    DO saturation), so "2×" always means twice as far from compliance as the limit
    allows. Dots are coloured by the reported pass flag (``result_col``) and hollow for
    results that are not counted (by default Interim); Insufficient results are left out
    and counted in a note unless counted. Results whose flow record was insufficient
    (config key ``"flow_ok"``, One Plan ``FlowOK`` False) are drawn as squares.

    ``count_statuses`` (default ``config.result_filter``, else Final) and
    ``flow_limited`` (``"count"`` / ``"interim"`` / ``"exclude"``) set which results
    count; ``show_interim=False`` hides results that are not counted.

    ``mode="site"`` (one attribute): one row per site, sorted. ``mode="criteria"``: one
    row per attribute with a dot per site. ``"auto"`` picks ``"site"`` for one attribute.

    Required columns (config keys): ``value_col`` (``"state_value"``), ``criteria_col``
    (``"criteria_value"``), ``site_col`` (``"site_id"``), ``attribute_col``
    (``"attribute"``); ``below_passes_col`` (``"below_passes"``), ``result_col``
    (``"state_band"``) and ``filter_col`` (``"filter_ok"``) are used when present.

    Returns:
        Tuple of ``(fig, ax)``.

    Raises:
        ValueError: If no rows have a positive value and limit, or ``mode`` is unknown.
    """
    cfg = ensure_config(config)
    r_val = resolve_column(value_col, cfg, "state_value")
    r_crit = resolve_column(criteria_col, cfg, "criteria_value")
    r_site = resolve_column(site_col, cfg, "site_id")
    r_attr = resolve_column(attribute_col, cfg, "attribute")
    validate_columns(df, [r_val, r_crit, r_site, r_attr], context="criteria_ratio_plot")
    r_below = below_passes_col or cfg.columns.get("below_passes")
    r_res = result_col or cfg.columns.get("state_band")
    label_col = cfg.columns.get("attribute_label")

    counted, fl = counted_statuses(count_statuses, flow_limited, cfg)
    work = df.copy()
    work["_status"] = result_status(
        work, filter_col=filter_col, flow_limited=fl, config=cfg
    ).to_numpy()
    work["_flow"] = flow_limited_mask(work, config=cfg).to_numpy()
    work["_counted"] = work["_status"].isin(counted)
    insufficient = (work["_status"] == STATUS_INSUFFICIENT) & ~work["_counted"]
    excluded = work["_status"] == STATUS_EXCLUDED
    n_insufficient = int(insufficient.sum())
    n_excluded = int(excluded.sum())
    keep = ~insufficient & ~excluded
    if not show_interim:
        keep &= work["_counted"]
    work = work[keep]
    v = pd.to_numeric(work[r_val], errors="coerce")
    c = pd.to_numeric(work[r_crit], errors="coerce")
    lower_better = (
        work[r_below].map(_to_pass_bool).fillna(True).astype(bool)
        if r_below and r_below in work.columns
        else pd.Series(True, index=work.index)
    )
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = np.where(lower_better, v / c, c / v)
    work["_ratio"] = ratio
    valid = np.isfinite(work["_ratio"]) & (work["_ratio"] > 0)
    n_dropped = int((~valid).sum())
    work = work[valid]
    if work.empty:
        raise ValueError(
            "criteria_ratio_plot: no rows with a positive value and limit to plot "
            f"(columns {r_val!r} / {r_crit!r})."
        )
    if r_res and r_res in work.columns:
        work["_pass"] = work[r_res].map(_to_pass_bool).astype(object)
    else:
        work["_pass"] = (work["_ratio"] <= 1).astype(object)
    attrs = ordered_levels(work[r_attr].astype(str), col=r_attr, kind="indicators", config=cfg)
    if mode == "auto":
        mode = "site" if len(attrs) == 1 else "criteria"
    if mode not in ("site", "criteria"):
        raise ValueError("criteria_ratio_plot: mode must be 'auto', 'site' or 'criteria'.")

    def _attr_label(a: str) -> str:
        if label_col and label_col in work.columns:
            lab = work.loc[work[r_attr].astype(str) == a, label_col].dropna()
            if not lab.empty:
                return resolve_label(" ".join(str(lab.iloc[0]).split()), cfg)
        return resolve_label(a, cfg)

    pass_c, fail_c = _pass_fail_colors(cfg)
    note_bits: list[str] = []
    if mode == "site":
        work = work.sort_values("_ratio", ascending=False)
        if len(work) > max_rows:
            note_bits.append(f"showing the {max_rows} furthest from the limit of {len(work)}")
            work = work.head(max_rows)
        rows = [resolve_label(str(s), cfg) for s in work[r_site]]
        y = np.arange(len(work))[::-1].astype(float)
        tick_pos = list(y)
    else:
        order = (
            work.groupby(r_attr)["_ratio"].median().sort_values(ascending=False).index.astype(str)
        )
        rows = [_attr_label(a) for a in order]
        pos = {a: len(order) - 1 - i for i, a in enumerate(order)}
        tick_pos = [pos[a] for a in order]
        rng = np.random.default_rng(0)
        y = work[r_attr].astype(str).map(pos).to_numpy() + rng.uniform(-0.25, 0.25, len(work))

    if n_insufficient:
        note_bits.append(f"{n_insufficient} Insufficient result(s) not shown")
    if n_excluded:
        note_bits.append(f"{n_excluded} result(s) with insufficient flow data excluded")
    if n_dropped:
        note_bits.append(f"{n_dropped} without a positive value / limit")

    with mpl_theme(cfg):
        if ax is None:
            height = 1.6 + 0.28 * len(rows) if mode == "site" else 1.6 + 0.42 * len(rows)
            fig, ax = plt.subplots(figsize=figsize or (8.5, max(3.2, height)))
        else:
            fig = ax.figure  # type: ignore[assignment]
        interim = (~work["_counted"]).to_numpy()
        flow = work["_flow"].to_numpy(bool)
        colors = np.array(
            [
                pass_c if p is True else fail_c if p is False else cfg.theme.caption_color
                for p in work["_pass"]
            ],
            dtype=object,
        )
        size = 46 if mode == "site" else 30
        ratios = work["_ratio"].to_numpy(float)
        for hollow in (False, True):
            for is_flow in (False, True):
                m = (interim == hollow) & (flow == is_flow)
                if not m.any():
                    continue
                style = (
                    {"facecolors": "white", "edgecolors": list(colors[m]), "linewidths": 1.6}
                    if hollow
                    else {"c": list(colors[m]), "edgecolors": "white", "linewidths": 0.6}
                )
                ax.scatter(
                    ratios[m],
                    y[m],
                    s=size,
                    marker="s" if is_flow else "o",
                    zorder=3,
                    **style,
                )
        if mode == "site":
            for yi, r in zip(y, work["_ratio"], strict=False):
                ax.plot([1, r], [yi, yi], color=cfg.theme.grid_color, lw=1.2, zorder=1)
        ax.axvline(1, color=cfg.theme.text_color, lw=1.2, ls="--", zorder=2)
        ax.set_xscale("log")
        lo, hi = float(work["_ratio"].min()), float(work["_ratio"].max())
        ax.set_xlim(min(lo, 1) / 1.6, max(hi, 1) * 1.6)
        ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f"{x:.10g}×"))
        ax.set_yticks(tick_pos, rows)
        ax.set_ylim(-0.7, len(rows) - 0.3)
        ax.set_xlabel("Result relative to its One Plan limit (log scale; > 1× fails)")
        ax.grid(axis="y", visible=False)
        ax.text(
            0.995,
            1.01,
            "◀ meets limit   |   fails ▶",
            transform=ax.transAxes,
            ha="right",
            va="bottom",
            fontsize=cfg.theme.caption_size,
            color=cfg.theme.caption_color,
        )
        handles = [
            Line2D([0], [0], marker="o", ls="", color=pass_c, label="Pass", markersize=7),
            Line2D([0], [0], marker="o", ls="", color=fail_c, label="Fail", markersize=7),
        ]
        if interim.any():
            handles.append(
                Line2D(
                    [0],
                    [0],
                    marker="o",
                    ls="",
                    markerfacecolor="white",
                    markeredgecolor=cfg.theme.text_color,
                    label="Not counted (e.g. Interim)",
                    markersize=7,
                )
            )
        if flow.any():
            handles.append(
                Line2D(
                    [0],
                    [0],
                    marker="s",
                    ls="",
                    color=cfg.theme.caption_color,
                    label="Flow data insufficient",
                    markersize=7,
                )
            )
        ax.legend(
            handles=handles,
            loc="lower right",
            frameon=False,
            fontsize=cfg.theme.legend_size,
        )
        heading = title
        if heading is None:
            heading = (
                f"{_attr_label(attrs[0])}: result vs limit"
                if mode == "site"
                else "Results relative to their limits"
            )
        ax.set_title(
            heading,
            fontsize=cfg.theme.title_size,
            fontweight=cfg.theme.title_weight,
            color=cfg.theme.text_color,
            loc="left",
            pad=18,
        )
        if note_bits:
            from matplotlib.transforms import offset_copy

            note = "; ".join(note_bits)
            ax.text(
                0.0,
                0.0,
                note[0].upper() + note[1:] + ".",
                # below the tick labels and the axis title, whatever the figure height
                transform=offset_copy(
                    ax.transAxes, fig=fig, y=-3.4 * cfg.theme.label_size, units="points"
                ),
                va="top",
                fontsize=cfg.theme.caption_size,
                color=cfg.theme.caption_color,
            )
    return fig, ax


# Consent statistics: short names for panel titles, long ones for axis labels.
CONSENT_STAT_NAMES: dict[str, tuple[str, str]] = {
    "Percent.Red": ("% reduction", "% reduction below the discharge"),
    "AbsDiff": ("absolute change", "change below the discharge"),
}


def _consent_name(crit: str, cfg: Config, *, long: bool) -> str:
    """``"Percent.Red:CLAR"`` -> ``"Clarity: % reduction below the discharge"`` (long) or
    ``"Clarity\n% reduction"`` (short, for a narrow panel title)."""
    import textwrap

    kind, _, analyte = crit.partition(":")
    if not analyte:
        return crit if long else textwrap.fill(crit, 14)
    short, full = CONSENT_STAT_NAMES.get(kind, (kind, kind))
    name = resolve_label(analyte, cfg)
    return f"{name}: {full}" if long else f"{textwrap.fill(name, 14)}\n{short}"


@site_type_filter
def discharge_effect_chart(
    df: pd.DataFrame,
    *,
    site_col: str | None = None,
    criteria_col: str | None = None,
    stat_col: str | None = None,
    limit_col: str | None = None,
    result_col: str | None = None,
    filter_col: str | None = None,
    criteria: list[str] | None = None,
    annotate: bool = False,
    n_samples_col: str | None = None,
    ncols: int | None = None,
    panel_size: tuple[float, float] | None = None,
    title: str | None = None,
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, np.ndarray]:
    """Discharge consent results: each discharge's statistic against its own limit.

    Default layout: one row per discharge (alphabetical), one panel per criterion (e.g.
    ``Percent.Red:CLAR`` clarity reduction, ``AbsDiff:pH`` pH change), side by side with
    the rows shared, so a discharge reads across. With ``annotate=True`` the criteria are
    stacked instead, one panel each, and every discharge's value, limit, number of samples
    (``n_samples_col``) and "not counted" are written at the right (an appendix figure,
    usually for one criterion at a time: ``criteria=["AbsDiff:pH"]``).

    Bars are the reported statistic, coloured met / not met by the reported pass flag; the
    black tick is the consent limit. Results that are not counted (``count_statuses``,
    default ``config.result_filter``, else Final) are hatched and unfilled.
    ``flow_limited="exclude"`` drops results with an insufficient flow record (config key
    ``"flow_ok"``). A discharge without a statistic shows "no statistic"; one without the
    criterion a dash.

    Required columns (config keys): ``site_col`` (``"discharge_site"``),
    ``criteria_col`` (``"discharge_criteria"``), ``stat_col`` (``"discharge_stat"``),
    ``limit_col`` (``"discharge_limit"``); ``result_col`` (``"state_band"``),
    ``filter_col`` (``"filter_ok"``) and ``n_samples_col`` (``"n_samples"``) are used
    when present. Filter to one period first.

    Args:
        criteria: Criteria to draw, in order (codes such as ``"Percent.Red:CLAR"``);
            default all, alphabetical.
        annotate: Stacked panels with the values written out (see above).
        ncols: Not used (kept for compatibility).
        panel_size: ``(width, height per discharge)`` in inches; default fits the report
            page width.

    Returns:
        Tuple of ``(fig, axes)``.
    """
    from matplotlib.patches import Patch
    from matplotlib.ticker import MaxNLocator

    from stplot.theme.mpl import figure_header

    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "discharge_site")
    r_crit = resolve_column(criteria_col, cfg, "discharge_criteria")
    r_stat = resolve_column(stat_col, cfg, "discharge_stat")
    r_lim = resolve_column(limit_col, cfg, "discharge_limit")
    validate_columns(df, [r_site, r_crit, r_stat, r_lim], context="discharge_effect_chart")
    r_res = result_col or cfg.columns.get("state_band")
    period_col = cfg.columns.get("period")
    if period_col in df.columns and df[period_col].nunique() > 1:
        raise ValueError(
            "discharge_effect_chart: data has several periods "
            f"({sorted(df[period_col].astype(str).unique())[:4]}); filter to one first."
        )
    counted, fl = counted_statuses(count_statuses, flow_limited, cfg)
    work = df.copy()
    work["_status"] = result_status(
        work, filter_col=filter_col, flow_limited=fl, config=cfg
    ).to_numpy()
    work = work[work["_status"] != STATUS_EXCLUDED]
    work["_counted"] = work["_status"].isin(counted)
    work["_stat"] = pd.to_numeric(work[r_stat], errors="coerce")
    work["_lim"] = pd.to_numeric(work[r_lim], errors="coerce")
    # object dtype keeps plain True / False: a boolean column would hand each row a numpy
    # bool, which fails the ``is True`` tests below (every bar drawn grey).
    work["_pass"] = (
        work[r_res].map(_to_pass_bool).astype(object)
        if r_res and r_res in work.columns
        else pd.Series(pd.NA, index=work.index, dtype=object)
    )
    crits = sorted(work[r_crit].dropna().astype(str).unique())
    if criteria is not None:
        want = [str(c) for c in criteria]
        missing = [c for c in want if c not in crits]
        if missing:
            raise ValueError(
                f"discharge_effect_chart: criteria {missing} not found (available: {crits[:8]})."
            )
        crits = want
        work = work[work[r_crit].astype(str).isin(want)]
    if not crits:
        raise ValueError("discharge_effect_chart: no criteria found to plot.")
    r_n = n_samples_col or cfg.columns.get("n_samples")
    has_n = bool(r_n and r_n in work.columns)
    pass_c, fail_c = _pass_fail_colors(cfg)
    t = cfg.theme
    band = t.grid_color
    sites_all = sorted(work[r_site].dropna().astype(str).unique(), key=str.casefold)

    def draw_row(ax: Axes, i: int, row: pd.Series | None, *, dash: bool) -> None:
        if i % 2 == 0:
            ax.axhspan(i - 0.5, i + 0.5, color=band, alpha=0.35, zorder=0, lw=0)
        if row is None:
            if dash:
                ax.text(
                    0.03,
                    i,
                    "–",
                    transform=ax.get_yaxis_transform(),
                    va="center",
                    color=t.caption_color,
                    fontsize=t.caption_size,
                )
            return
        ok = row["_pass"]
        colour = pass_c if ok is True else fail_c if ok is False else t.spine_color
        final = bool(row["_counted"])
        if pd.notna(row["_stat"]):
            ax.barh(
                i,
                row["_stat"],
                height=0.62,
                color=colour if final else t.background_color,
                edgecolor=colour,
                hatch=None if final else "////",
                lw=0.8,
                zorder=2,
            )
        elif not annotate:
            ax.text(
                0.03,
                i,
                "no statistic",
                transform=ax.get_yaxis_transform(),
                va="center",
                fontsize=t.caption_size - 1.5,
                color=t.caption_color,
                style="italic",
            )
        if pd.notna(row["_lim"]):
            ax.plot([row["_lim"]] * 2, [i - 0.4, i + 0.4], color=t.text_color, lw=1.8, zorder=3)
        if annotate:
            val = "no statistic" if pd.isna(row["_stat"]) else f"{row['_stat']:.3g}"
            bits = [f"{val} (limit {row['_lim']:g})" if pd.notna(row["_lim"]) else val]
            n_s = pd.to_numeric(row.get(r_n), errors="coerce") if has_n else np.nan
            if pd.notna(n_s):
                bits.append(f"{int(n_s)} sample" + ("" if int(n_s) == 1 else "s"))
            if not final:
                status = str(row["_status"])
                bits.append(
                    "insufficient data"
                    if status == STATUS_INSUFFICIENT
                    else f"{status.lower()} (not counted)"
                )
            ax.text(
                1.02,
                i,
                " · ".join(bits),
                transform=ax.get_yaxis_transform(),
                va="center",
                fontsize=t.caption_size - 0.5,
                color=t.text_color if final else t.caption_color,
            )

    def tidy(ax: Axes, nbins: int) -> None:
        ax.axvline(0, color=t.spine_color, lw=0.8)
        ax.xaxis.set_major_locator(MaxNLocator(nbins=nbins))
        ax.tick_params(axis="y", length=0)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.spines["bottom"].set_color(t.spine_color)
        ax.grid(False)
        ax.grid(axis="x", color=t.grid_color, lw=0.6)
        ax.set_axisbelow(True)

    width = REPORT_FIGURE_WIDTH_IN if panel_size is None else panel_size[0]
    with mpl_theme(cfg):
        if not annotate:
            row_h = 0.24 if panel_size is None else panel_size[1]
            height = HEADER_HEIGHT_IN + 0.85 + row_h * len(sites_all)
            fig, axes = plt.subplots(
                1, len(crits), figsize=(width, height), sharey=True, squeeze=False
            )
            for ax, crit in zip(axes[0], crits, strict=True):
                sub = work[work[r_crit].astype(str) == crit].drop_duplicates(r_site)
                sub = sub.set_index(sub[r_site].astype(str))
                for i, site in enumerate(sites_all):
                    draw_row(ax, i, sub.loc[site] if site in sub.index else None, dash=True)
                ax.set_title(
                    _consent_name(crit, cfg, long=False),
                    fontsize=t.caption_size,
                    fontweight="bold",
                    color=t.text_color,
                    loc="left",
                )
                ax.tick_params(axis="x", labelsize=t.caption_size - 0.5)
                tidy(ax, 3)
            axes[0][0].set_yticks(
                range(len(sites_all)),
                [resolve_label(s_, cfg) for s_ in sites_all],
                fontsize=t.caption_size,
            )
            axes[0][0].set_ylim(len(sites_all) - 0.5, -0.5)
            fig.subplots_adjust(
                left=0.4,
                right=0.99,
                wspace=0.15,
                top=1 - (HEADER_HEIGHT_IN + 0.5) / height,
                bottom=0.3 / height,
            )
        else:
            import textwrap

            per = [
                sorted(
                    work.loc[work[r_crit].astype(str) == c, r_site].dropna().astype(str).unique(),
                    key=str.casefold,
                )
                for c in crits
            ]
            row_h = 0.27 if panel_size is None else panel_size[1]
            panel_h = [0.7 + row_h * len(p_) for p_ in per]
            height = HEADER_HEIGHT_IN + 0.1 + sum(panel_h) + 0.35 * (len(crits) - 1)
            fig, axes = plt.subplots(
                len(crits),
                1,
                figsize=(width, height),
                squeeze=False,
                gridspec_kw={"height_ratios": panel_h},
            )
            for ax, crit, sites in zip(axes[:, 0], crits, per, strict=True):
                sub = work[work[r_crit].astype(str) == crit].drop_duplicates(r_site)
                sub = sub.set_index(sub[r_site].astype(str))
                for i, site in enumerate(sites):
                    draw_row(ax, i, sub.loc[site], dash=False)
                ax.set_yticks(
                    range(len(sites)),
                    [textwrap.fill(resolve_label(s_, cfg), 42) for s_ in sites],
                    fontsize=t.caption_size,
                )
                ax.set_ylim(len(sites) - 0.5, -0.5)
                ax.set_xlabel(
                    _consent_name(crit, cfg, long=True), fontsize=t.label_size, color=t.text_color
                )
                tidy(ax, 5)
            fig.subplots_adjust(
                left=0.36,
                right=0.66,
                hspace=0.35 * len(crits) / height * 4,
                top=1 - (HEADER_HEIGHT_IN + 0.1) / height,
                bottom=0.6 / height,
            )
        handles = [
            Patch(facecolor=pass_c, label="Met"),
            Patch(facecolor=fail_c, label="Not met"),
            Line2D([0], [0], color=t.text_color, lw=1.8, label="Consent limit"),
        ]
        if (~work["_counted"]).any():
            # Name only the statuses actually left out (Interim may be counted).
            left_out = set(work.loc[~work["_counted"], "_status"].astype(str))
            why = [
                w
                for st_, w in (
                    (STATUS_INTERIM, "Interim"),
                    (STATUS_INSUFFICIENT, "insufficient data"),
                )
                if st_ in left_out
            ]
            why += sorted(left_out - {STATUS_INTERIM, STATUS_INSUFFICIENT})
            label = (
                f"{why[0][:1].upper()}{why[0][1:]} (not counted)"
                if len(why) == 1
                else f"Not counted ({' / '.join(why)})"
            )
            handles.append(
                Patch(
                    facecolor=t.background_color,
                    edgecolor=t.caption_color,
                    hatch="////",
                    label=label,
                )
            )
        figure_header(
            fig, "Discharge consent results" if title is None else title, handles, config=cfg
        )
    return fig, axes


__all__: list[str] = [
    "criteria_ratio_plot",
    "discharge_effect_chart",
    "discharge_pair_dots",
    "result_limit_lollipop",
]


# Effect of a discharge on one criterion -> (colour key, legend label), in legend order.
PAIR_EFFECT_STYLE: dict[str, tuple[str, str]] = {
    "Not met below only": ("fail", "Met above, not met below"),
    "Not met above and below": ("fail_light", "Not met above or below"),
    "Not met above only": ("pass_light", "Not met above, met below"),
    "Met above and below": ("pass", "Met above and below"),
    "Not compared": ("none", "Not compared (Insufficient data)"),
}


def _fit_column_labels(labels: list[str], col_in: float, fontsize: float) -> list[str]:
    """Wrap rotated column labels into as many lines as fit across one column."""
    import textwrap

    fit = max(1, int(col_in / (fontsize * 1.15 / 72)))
    out = []
    for lab in labels:
        w = 14
        while len(textwrap.wrap(lab, w)) > fit and w < len(lab):
            w += 2
        out.append(textwrap.fill(lab, w))
    return out


def discharge_pair_matrix(
    df: pd.DataFrame,
    *,
    pairs: pd.DataFrame | None = None,
    criteria: list[str] | None = None,
    max_criteria: int | None = None,
    palette: dict[str, str] | None = None,
    title: str | None = None,
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    pattern_cues: bool | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """What each discharge does to each criterion: one cell per discharge (rows) and
    criterion (columns), coloured by comparing the sites above and below it.

    Cells: dark not-met colour = met above, not met below (the discharge may be the
    cause); light not-met = not met above or below; light met = not met above, met below;
    met colour = met above and below; grey = not compared (a site has no counted result);
    blank = not measured at both sites. Rows are alphabetical; criteria are ordered by how
    many discharges fail them below (met above or not). Sites are paired by name with
    :func:`stplot.transform.pair_discharge_sites` (or pass ``pairs``); ``df`` may also be
    its output. Filter to one period first.

    Required columns (config keys): as :func:`stplot.transform.pair_discharge_sites`.

    Args:
        criteria: Criterion codes or labels to show (default: all).
        max_criteria: Show only the first n criteria (default: all).
        palette: ``{"Met": colour, "Not met": colour}`` (default ``state_bands`` Pass /
            Fail); the light shades are tints of these.
        pattern_cues: Hatch the "met above, not met below" cells as well as colouring them
            (default ``config.theme.pattern_cues``).

    Returns:
        Tuple of ``(fig, ax)``.
    """

    from matplotlib.patches import Patch, Rectangle

    from stplot.theme.colors import LIGHT_TINT, tint_color
    from stplot.transform.pairing import pair_discharge_sites

    cfg = ensure_config(config)
    need = {"Discharge", "Label", "Upstream", "Downstream", "Effect", "Criterion"}
    paired = (
        df
        if need <= set(df.columns)
        else pair_discharge_sites(
            df,
            pairs=pairs,
            count_statuses=count_statuses,
            flow_limited=flow_limited,
            config=cfg,
        )
    )
    if paired.empty:
        raise ValueError(
            "discharge_pair_matrix: no sites above and below the same discharge were found "
            "(names like 'River at u/s X STP' / 'River at d/s X STP', or pass pairs=)."
        )
    paired = paired.copy()
    paired["Label"] = paired["Label"].map(lambda v: resolve_label(str(v), cfg))
    if criteria is not None:
        want = {str(c) for c in criteria}
        paired = paired[paired["Criterion"].astype(str).isin(want) | paired["Label"].isin(want)]
        if paired.empty:
            raise ValueError(f"discharge_pair_matrix: none of {list(criteria)} found.")
    bad = paired["Effect"].isin(["Not met below only", "Not met above and below"])
    rank = (
        paired.assign(_bad=bad)
        .groupby("Label")["_bad"]
        .sum()
        .sort_values(ascending=False, kind="stable")
    )
    cols = rank.index.tolist()[:max_criteria]
    paired = paired[paired["Label"].isin(cols)]
    rivers = paired.get("River", pd.Series("", index=paired.index)).fillna("").astype(str)
    paired["RowLabel"] = [
        f"{d} ({r})" if r and r.lower() not in str(d).lower() else str(d)
        for d, r in zip(paired["Discharge"], rivers, strict=True)
    ]
    rows = sorted(paired["RowLabel"].unique(), key=str.casefold)
    pass_c, fail_c = _pass_fail_colors(cfg)
    pal = {"Met": pass_c, "Not met": fail_c, **(palette or {})}
    t = cfg.theme
    colours = {
        "fail": pal["Not met"],
        "fail_light": tint_color(pal["Not met"], LIGHT_TINT),
        "pass_light": tint_color(pal["Met"], LIGHT_TINT),
        "pass": pal["Met"],
        "none": t.grid_color,
    }
    cues = t.pattern_cues if pattern_cues is None else bool(pattern_cues)
    effect = {
        (r.RowLabel, r.Label): str(r.Effect)
        for r in paired.drop_duplicates(["RowLabel", "Label"]).itertuples()
    }
    n_r, n_c = len(rows), len(cols)
    width = REPORT_FIGURE_WIDTH_IN
    head, col_label, row_label = HEADER_HEIGHT_IN + 0.45, 1.3, 2.25  # inches
    col_fs = cfg.theme.caption_size - 0.5
    with mpl_theme(cfg):
        own = ax is None
        if own:
            col_in = ((figsize or (width,))[0] - row_label - 0.1) / max(n_c, 1)
        else:
            col_in = ax.get_position().width * ax.figure.get_figwidth() / max(n_c, 1)
        col_text = _fit_column_labels([str(c) for c in cols], col_in, col_fs)
        longest = max((len(line) for c in col_text for line in c.split("\n")), default=0)
        col_label = max(col_label, longest * col_fs * 0.44 / 72 + 0.1)
        if own:
            size = figsize or (width, head + col_label + 0.2 * n_r)
            fig, ax = plt.subplots(figsize=size)
        else:
            fig = ax.figure
        for i, r in enumerate(rows):
            for j, c in enumerate(cols):
                eff = effect.get((r, c))
                key = PAIR_EFFECT_STYLE.get(eff, ("none", ""))[0] if eff else None
                ax.add_patch(
                    Rectangle(
                        (j + 0.06, i + 0.08),
                        0.88,
                        0.84,
                        facecolor=colours[key] if key else t.background_color,
                        edgecolor=t.background_color if key else t.grid_color,
                        lw=0.6,
                    )
                )
                if cues and key == "fail":
                    ax.scatter(
                        j + 0.5,
                        i + 0.5,
                        marker="x",
                        s=22,
                        c=t.background_color,
                        linewidths=1.2,
                        zorder=3,
                    )
        ax.set_xlim(0, n_c)
        ax.set_ylim(n_r, 0)
        ax.set_yticks(np.arange(n_r) + 0.5, rows, fontsize=t.caption_size)
        ax.xaxis.tick_top()
        ax.set_xticks(
            np.arange(n_c) + 0.5,
            col_text,
            rotation=90,
            fontsize=col_fs,
            va="bottom",
            ha="center",
            linespacing=1.0,
        )
        ax.tick_params(length=0)
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.grid(False)
        from matplotlib.legend_handler import HandlerTuple

        handles: list = []
        labels: list[str] = []
        for k, lab in PAIR_EFFECT_STYLE.values():
            patch = Patch(facecolor=colours[k], edgecolor=t.background_color)
            if cues and k == "fail":
                cross = Line2D([], [], marker="x", ls="", mec=t.background_color, ms=4.5, mew=1.2)
                handles.append((patch, cross))
            else:
                handles.append(patch)
            labels.append(lab)
        handles.append(Patch(facecolor=t.background_color, edgecolor=t.spine_color))
        labels.append("Not measured at both sites")
        name = "Sites above and below discharges" if title is None else title
        legend_kw = {
            "handles": handles,
            "labels": labels,
            "handler_map": {tuple: HandlerTuple(ndivide=1)},
            "ncol": 3,
        }
        if own:
            h = fig.get_figheight()
            fig.subplots_adjust(
                left=row_label / fig.get_figwidth(),
                right=0.99,
                top=1 - (head + col_label) / h,
                bottom=0.05 / h,
            )
            figure_header(fig, name, legend_size=t.caption_size, config=cfg, **legend_kw)
        else:
            ax.legend(
                loc="upper center",
                bbox_to_anchor=(0.5, 0.0),
                frameon=False,
                fontsize=t.caption_size,
                **legend_kw,
            )
            ax.set_title(
                name,
                fontsize=t.title_size,
                fontweight="bold",
                color=t.text_color,
                loc="left",
                pad=8,
            )
    return fig, ax


def _value_axis(ax: Axes, values: pd.Series, numticks: int = 5) -> bool:
    """Log scale when a panel's values span more than 30-fold; tidy tick labels."""
    from matplotlib.ticker import FuncFormatter, LogLocator, MaxNLocator, NullFormatter

    v = pd.to_numeric(values, errors="coerce").dropna()
    log = bool(len(v)) and bool((v > 0).all()) and float(v.max() / v.min()) > 30
    if log:
        ax.set_xscale("log")
        ax.xaxis.set_major_locator(LogLocator(base=10, numticks=max(numticks, 2)))
        ax.xaxis.set_minor_formatter(NullFormatter())
    else:
        ax.xaxis.set_major_locator(MaxNLocator(nbins=4))
    ax.xaxis.set_major_formatter(
        FuncFormatter(lambda x, _p: f"{x:,.0f}" if abs(x) >= 10 or x == 0 else f"{x:g}")
    )
    return log


@site_type_filter
def result_limit_lollipop(
    df: pd.DataFrame,
    *,
    site_order: list[str] | None = None,
    site_col: str | None = None,
    label_col: str | None = None,
    value_col: str | None = None,
    limit_col: str | None = None,
    result_col: str | None = None,
    filter_col: str | None = None,
    flow_col: str | None = None,
    inequality_col: str | None = None,
    stat_type_col: str | None = None,
    title: str | None = None,
    figsize: tuple[float, float] | None = None,
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, np.ndarray]:
    """Each site's result against its limit: sites down the side, one panel per criterion,
    a stem from the limit (black tick) to the result.

    Made for one variable at one site type (e.g. Total Phosphorus at lakes in one FMU), so
    each panel is one criterion with comparable limits. Stems and dots are coloured met /
    not met; hollow dots are results that are counted but not Final (Interim); grey ones
    are not counted (e.g. Insufficient data); a square marks a result with an insufficient
    flow record (``flow_col``). A panel whose values span more than 30-fold uses a log
    scale. The panel title gives the statistic and whether the criterion is met below or
    above the limit (``inequality_col``: ``"<"`` = met if below).

    Required columns (config keys): ``site_col`` (``"site_id"``), ``label_col``
    (``"attribute_label"``, else ``"attribute"``), ``value_col`` (``"state_value"``),
    ``limit_col`` (``"criteria_value"``), ``result_col`` (``"state_band"``). Used when
    present: ``filter_col`` (``"filter_ok"``), ``flow_col`` (``"flow_ok"``),
    ``inequality_col`` (``"inequality"``), ``stat_type_col`` (``"stat_type"``). Filter
    to one period first.

    Args:
        site_order: Sites top to bottom (default best to worst, from
            :func:`stplot.transform.order_sites_by_compliance`); others are left out.

    Returns:
        Tuple of ``(fig, axes)`` (one row of panels).
    """
    import textwrap

    from stplot.theme.mpl import figure_header
    from stplot.transform.compliance import order_sites_by_compliance

    cfg = ensure_config(config)
    c = cfg.columns
    r_site = resolve_column(site_col, cfg, "site_id")
    if label_col is None:
        lab = c.get("attribute_label")
        label_col = lab if lab and lab in df.columns else resolve_column(None, cfg, "attribute")
    r_val = resolve_column(value_col, cfg, "state_value")
    r_lim = resolve_column(limit_col, cfg, "criteria_value")
    r_res = resolve_column(result_col, cfg, "state_band")
    validate_columns(df, [r_site, label_col, r_val, r_lim, r_res], context="result_limit_lollipop")
    r_flow = flow_col or c.get("flow_ok")
    r_ineq = inequality_col or c.get("inequality")
    r_type = stat_type_col or c.get("stat_type")
    period_col = c.get("period")
    if period_col in df.columns and df[period_col].nunique() > 1:
        raise ValueError(
            "result_limit_lollipop: data has several periods; filter to one period first."
        )
    counted, fl = counted_statuses(count_statuses, flow_limited, cfg)
    work = df.copy()
    work["_status"] = result_status(
        work, filter_col=filter_col, flow_limited=fl, config=cfg
    ).to_numpy()
    work = work[work["_status"] != STATUS_EXCLUDED]
    if work.empty:
        raise ValueError("result_limit_lollipop: no results to plot.")
    if site_order is None:
        sites = order_sites_by_compliance(
            work,
            site_col=r_site,
            result_col=r_res,
            value_col=r_val,
            criteria_col=r_lim,
            filter_col=filter_col,
            count_statuses=count_statuses,
            flow_limited=flow_limited,
            config=cfg,
        )
    else:
        sites = [str(s_) for s_ in site_order]
    work[r_site] = work[r_site].astype(str)
    work = work[work[r_site].isin(sites)]
    if work.empty:
        raise ValueError("result_limit_lollipop: none of the sites in site_order are in the data.")
    crits = sorted(work[label_col].astype(str).unique(), key=lambda v: resolve_label(v, cfg))
    pass_c, fail_c = _pass_fail_colors(cfg)
    grey = cfg.palettes.get("state_bands", {}).get("Insufficient data", cfg.theme.spine_color)
    t = cfg.theme
    head = 1.5
    height = head + 0.4 + 0.2 * len(sites)
    size = figsize or (REPORT_FIGURE_WIDTH_IN, height)
    wrap_at = {1: 60, 2: 30, 3: 20}.get(len(crits), 16)
    seen = {"hollow": False, "grey": False, "flow": False}
    with mpl_theme(cfg):
        fig, axes = plt.subplots(1, len(crits), figsize=size, sharey=True, squeeze=False)
        for ax, cr in zip(axes[0], crits, strict=True):
            d = work[work[label_col].astype(str) == cr].drop_duplicates(r_site).set_index(r_site)
            vals = pd.to_numeric(d[r_val], errors="coerce")
            lims = pd.to_numeric(d[r_lim], errors="coerce")
            log = _value_axis(ax, pd.concat([vals, lims]))
            for i, site in enumerate(sites):
                if i % 2 == 0:
                    ax.axhspan(i - 0.5, i + 0.5, color=t.grid_color, alpha=0.35, zorder=0, lw=0)
                if site not in d.index or pd.isna(vals.get(site)):
                    continue
                v, lim = vals[site], lims.get(site)
                status = str(d.loc[site, "_status"])
                ok = _to_pass_bool(d.loc[site, r_res])
                is_counted = status in counted
                colour = grey if not is_counted else pass_c if ok is True else fail_c
                if pd.notna(lim):
                    ax.plot([lim, v], [i, i], color=colour, lw=1.5, zorder=2, solid_capstyle="butt")
                    ax.plot([lim, lim], [i - 0.36, i + 0.36], color=t.text_color, lw=1.3, zorder=3)
                filled = status == "Final"
                poor_flow = (
                    _to_pass_bool(d.loc[site, r_flow]) is False
                    if r_flow and r_flow in d.columns
                    else False
                )
                seen["hollow"] |= is_counted and not filled
                seen["grey"] |= not is_counted
                seen["flow"] |= poor_flow
                ax.scatter(
                    v,
                    i,
                    s=24 if poor_flow else 26,
                    marker="s" if poor_flow else "o",
                    color=colour if filled else t.background_color,
                    edgecolor=colour,
                    linewidth=1.3,
                    zorder=4,
                )
            first = d.iloc[0]
            ineq = str(first.get(r_ineq, "")).strip() if r_ineq else ""
            rule = (
                "met if below limit" if ineq == "<" else "met if at / above limit" if ineq else ""
            )
            stat = str(first.get(r_type, "")).strip() if r_type else ""
            stat = "" if stat.lower() == "nan" else stat
            note = " · ".join(x for x in (stat, rule, "log scale" if log else "") if x)
            ax.set_title(
                f"{textwrap.fill(resolve_label(cr, cfg), wrap_at)}\n"
                f"{textwrap.fill(note, wrap_at + 6)}",
                fontsize=t.caption_size,
                color=t.text_color,
                loc="left",
                pad=4,
                linespacing=1.15,
            )
            ax.tick_params(axis="x", labelsize=t.caption_size - 1)
            ax.tick_params(axis="y", length=0)
            for side in ("top", "right", "left"):
                ax.spines[side].set_visible(False)
            ax.spines["bottom"].set_color(t.spine_color)
            ax.grid(False)
            ax.grid(axis="x", color=t.grid_color, lw=0.6)
            ax.set_axisbelow(True)
        axes[0][0].set_yticks(
            range(len(sites)), [resolve_label(s_, cfg) for s_ in sites], fontsize=t.caption_size
        )
        axes[0][0].set_ylim(len(sites) - 0.5, -0.5)
        longest = max((len(resolve_label(s_, cfg)) for s_ in sites), default=10)
        fig.subplots_adjust(
            left=min(0.42, 0.04 + longest * 0.0105),
            right=0.98,
            wspace=0.12,
            top=1 - head / size[1],
            bottom=0.3 / size[1],
        )
        left_out = sorted(set(work.loc[~work["_status"].isin(counted), "_status"].astype(str)))
        hollow = sorted(set(work.loc[work["_status"].isin(counted), "_status"]) - {"Final"})
        handles = [
            Line2D([0], [0], marker="o", ls="-", color=pass_c, label="Met"),
            Line2D([0], [0], marker="o", ls="-", color=fail_c, label="Not met"),
        ]
        if seen["hollow"]:
            handles.append(
                Line2D(
                    [0],
                    [0],
                    marker="o",
                    ls="",
                    markerfacecolor=t.background_color,
                    markeredgecolor=t.text_color,
                    label=f"hollow: {' / '.join(hollow)} (counted)",
                )
            )
        if seen["grey"]:
            handles.append(
                Line2D(
                    [0],
                    [0],
                    marker="o",
                    ls="",
                    markerfacecolor=t.background_color,
                    markeredgecolor=grey,
                    label=f"grey: {' / '.join(left_out)} (not counted)",
                )
            )
        if seen["flow"]:
            handles.append(
                Line2D(
                    [0],
                    [0],
                    marker="s",
                    ls="",
                    markerfacecolor=t.text_color,
                    markeredgecolor=t.text_color,
                    label="square: insufficient flow data",
                )
            )
        handles.append(
            Line2D(
                [0],
                [0],
                marker="|",
                ls="",
                color=t.text_color,
                markersize=9,
                markeredgewidth=1.5,
                label="Limit",
            )
        )
        figure_header(
            fig,
            "Results against their limits" if title is None else title,
            handles,
            ncol=4,
            legend_size=t.caption_size,
            config=cfg,
        )
    return fig, axes


def discharge_pair_dots(
    df: pd.DataFrame,
    *,
    pairs: pd.DataFrame | None = None,
    criteria: list[str] | None = None,
    max_criteria: int = 4,
    palette: dict[str, str] | None = None,
    title: str | None = None,
    figsize: tuple[float, float] | None = None,
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, np.ndarray]:
    """The results above and below each discharge against their limit.

    Discharges down the side, one panel per criterion. The site above the discharge is a
    circle, the site below a diamond, joined by a line, with the limit as a black tick,
    so the size of the change and which side of the limit each result sits on can be
    read off. Markers are coloured met / not met; filled markers are Final results,
    hollow ones Interim, grey ones Insufficient (not counted). A panel switches to a log
    scale when its values span more than 30-fold. Sites are paired by name with
    :func:`stplot.transform.pair_discharge_sites` (or pass ``pairs``); ``df`` may also be
    its output. Filter to one period first.

    Required columns (config keys): as :func:`stplot.transform.pair_discharge_sites`,
    which also needs ``"state_value"`` and ``"criteria_value"`` here for the positions.

    Args:
        criteria: Criterion codes or labels to show (default: the ``max_criteria``
            measured at the most pairs).
        max_criteria: Panels drawn when ``criteria`` is not given.
        palette: ``{"Met": colour, "Not met": colour}`` (default ``state_bands`` Pass /
            Fail).

    Returns:
        Tuple of ``(fig, axes)``.
    """
    import textwrap

    from stplot.transform.pairing import pair_discharge_sites

    cfg = ensure_config(config)
    need = {"Discharge", "Label", "UpstreamValue", "DownstreamValue", "UpstreamStatus"}
    paired = (
        df
        if need <= set(df.columns)
        else pair_discharge_sites(
            df,
            pairs=pairs,
            count_statuses=count_statuses,
            flow_limited=flow_limited,
            config=cfg,
        )
    ).copy()
    for c in ("UpstreamValue", "DownstreamValue", "Limit"):
        paired[c] = pd.to_numeric(paired[c], errors="coerce")
    paired = paired[paired[["UpstreamValue", "DownstreamValue"]].notna().any(axis=1)]
    if paired.empty:
        raise ValueError(
            "discharge_pair_dots: no results above and below the same discharge to plot "
            "(it needs site names like 'River at u/s X STP' / 'River at d/s X STP', or "
            "pairs=, and result values)."
        )
    paired["Label"] = paired["Label"].map(lambda v: resolve_label(str(v), cfg))
    if criteria is not None:
        want = {str(c) for c in criteria}
        paired = paired[paired["Criterion"].astype(str).isin(want) | paired["Label"].isin(want)]
        if paired.empty:
            raise ValueError(f"discharge_pair_dots: none of {list(criteria)} found.")
        crits = list(dict.fromkeys(paired["Label"]))
    else:
        crits = paired["Label"].value_counts().index[: max(max_criteria, 1)].tolist()
        paired = paired[paired["Label"].isin(crits)]
    rivers = paired.get("River", pd.Series("", index=paired.index)).fillna("").astype(str)
    paired["_row"] = [
        f"{d} ({r})" if r and r.lower() not in str(d).lower() else str(d)
        for d, r in zip(paired["Discharge"], rivers, strict=True)
    ]
    rows = sorted(paired["_row"].unique(), key=str.casefold)
    pass_c, fail_c = _pass_fail_colors(cfg)
    if palette:
        pass_c, fail_c = palette.get("Met", pass_c), palette.get("Not met", fail_c)
    t = cfg.theme
    grey = t.spine_color
    n = len(crits)
    size = figsize or (max(8.0, 2.6 * n + 2.6), 2.9 + 0.3 * len(rows))
    wrap_at = max(int(8.5 * (size[0] - 2.0) / n), 14)  # about 8.5 characters an inch

    def colour(passed: object) -> str:
        flag = _to_pass_bool(passed)
        return pass_c if flag is True else fail_c if flag is False else grey

    with mpl_theme(cfg):
        fig, axes = plt.subplots(1, n, figsize=size, sharey=True, squeeze=False)
        for ax, crit in zip(axes[0], crits, strict=True):
            d = paired[paired["Label"] == crit].drop_duplicates("_row").set_index("_row")
            log = _value_axis(
                ax,
                pd.concat([d["UpstreamValue"], d["DownstreamValue"], d["Limit"]]),
                numticks=7 - min(n, 4),
            )
            for i, row in enumerate(rows):
                if i % 2 == 0:
                    ax.axhspan(i - 0.5, i + 0.5, color=t.grid_color, alpha=0.35, zorder=0, lw=0)
                if row not in d.index:
                    continue
                r = d.loc[row]
                up, down, lim = r["UpstreamValue"], r["DownstreamValue"], r["Limit"]
                if pd.notna(lim):
                    ax.plot([lim, lim], [i - 0.38, i + 0.38], color=t.text_color, lw=1.3, zorder=2)
                if pd.notna(up) and pd.notna(down):
                    ax.plot([up, down], [i, i], color=t.spine_color, lw=1.6, zorder=2.5)
                for value, passed, status, marker, size_ in (
                    (up, r.get("UpstreamPass"), r.get("UpstreamStatus"), "o", 34),
                    (down, r.get("DownstreamPass"), r.get("DownstreamStatus"), "D", 30),
                ):
                    if pd.isna(value):
                        continue
                    col = grey if status == STATUS_INSUFFICIENT else colour(passed)
                    ax.scatter(
                        value,
                        i,
                        s=size_,
                        marker=marker,
                        color=col if status == "Final" else t.background_color,
                        edgecolor=col,
                        linewidth=1.3,
                        zorder=4 if marker == "D" else 3,
                    )
            below = d["BelowPasses"].map(_to_pass_bool) if "BelowPasses" in d else None
            rule = ""
            if below is not None and below.notna().any():
                rule = "met if below limit" if below.dropna().iloc[0] else "met if above limit"
            note = " · ".join(x for x in (rule, "log scale" if log else "") if x)
            ax.set_title(
                textwrap.fill(crit, wrap_at) + (f"\n{note}" if note else ""),
                fontsize=t.caption_size,
                color=t.text_color,
                loc="left",
                pad=4,
            )
            ax.grid(axis="y", visible=False)
            ax.tick_params(axis="y", length=0)
            for side in ("top", "right"):
                ax.spines[side].set_visible(False)
        axes[0][0].set_yticks(range(len(rows)), rows)
        axes[0][0].set_ylim(len(rows) - 0.5, -0.5)

        def mark(marker: str, face: str, edge: str, label: str) -> Line2D:
            return Line2D(
                [0], [0], marker=marker, ls="", markerfacecolor=face, markeredgecolor=edge,
                markersize=7, label=label,
            )  # fmt: skip

        counted, _ = counted_statuses(count_statuses, flow_limited, cfg)
        interim_word = "counted" if "Interim" in counted else "not counted"
        handles = [
            mark("o", t.caption_color, t.caption_color, "Above the discharge"),
            mark("D", t.caption_color, t.caption_color, "Below the discharge"),
            Line2D([0], [0], color=t.text_color, lw=1.3, label="Limit"),
            mark("s", pass_c, pass_c, "Met"),
            mark("s", fail_c, fail_c, "Not met"),
            mark("o", t.background_color, t.text_color, f"Hollow: Interim ({interim_word})"),
            mark("o", t.background_color, grey, "Grey: Insufficient (not counted)"),
        ]
        fig.legend(
            handles=handles,
            loc="lower center",
            ncol=4,
            frameon=False,
            fontsize=t.legend_size,
            bbox_to_anchor=(0.5, 0.0),
        )
        legend_in = 0.75  # two legend rows below the tick labels
        if title:
            fig.suptitle(
                title,
                fontsize=t.title_size,
                fontweight=t.title_weight,
                color=t.text_color,
                x=0.01,
                ha="left",
            )
        fig.tight_layout(rect=(0, legend_in / size[1], 1, 1))
    return fig, axes
