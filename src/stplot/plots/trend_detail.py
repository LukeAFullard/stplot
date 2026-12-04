"""Detailed trend templates: Sen-slope forest plot and full-likelihood diverging bar."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.lines import Line2D

from stplot.config import (
    Config,
    column_display_label,
    ensure_config,
    resolve_column,
    resolve_label,
    resolve_palette,
)
from stplot.theme.colors import contrast_text_color
from stplot.theme.mpl import mpl_theme, style_axes
from stplot.transform.columns import validate_columns
from stplot.transform.ordering import ordered_levels
from stplot.transform.summaries import (
    NOT_ANALYSED,
    TREND_LIKELIHOOD_LEVELS,
    normalize_trend_likelihood,
)


def trend_forest_plot(
    df: pd.DataFrame,
    *,
    site_col: str | None = None,
    value_col: str | None = None,
    lci_col: str | None = None,
    uci_col: str | None = None,
    likelihood_col: str | None = None,
    sort: bool = True,
    max_rows: int | None = 40,
    palette: dict[str, str] | None = None,
    title: str | None = None,
    xlabel: str | None = None,
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Plot per-site trend magnitude with its pre-computed confidence interval.

    Each row is a site: a point at the slope (``value_col``) and a horizontal line from
    ``lci_col`` to ``uci_col``, coloured by the 9-level likelihood category (see
    :func:`stplot.transform.normalize_trend_likelihood`). A vertical line marks zero.
    Intervals are drawn as given; nothing is recomputed.

    Required columns (config keys): ``site_col`` (``"site_id"``), ``value_col``
    (``"sen_slope"``), ``lci_col`` (``"trend_lci"``), ``uci_col`` (``"trend_uci"``).
    ``likelihood_col`` (``"trend_confidence"``) is optional; without it points are grey.
    Filter to one indicator (and trend period) first: one row per site.

    Args:
        sort: Sort rows by slope (largest decrease at the bottom).
        max_rows: Show at most this many rows, keeping the largest absolute slopes.
        palette: Likelihood colour override (default palette ``"trend_likelihood"``).

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "site_id")
    r_val = resolve_column(value_col, cfg, "sen_slope")
    r_lci = resolve_column(lci_col, cfg, "trend_lci")
    r_uci = resolve_column(uci_col, cfg, "trend_uci")
    validate_columns(df, [r_site, r_val, r_lci, r_uci], context="trend_forest_plot")
    if df[r_site].duplicated().any():
        raise ValueError(
            f"trend_forest_plot: column {r_site!r} has repeated sites. Filter to a single "
            "indicator and trend period (one row per site)."
        )

    work = df.copy()
    for col in (r_val, r_lci, r_uci):
        work[col] = pd.to_numeric(work[col], errors="coerce")
    work = work.dropna(subset=[r_val])
    if work.empty:
        raise ValueError(f"trend_forest_plot: no numeric values in {r_val!r}.")

    r_like = likelihood_col if likelihood_col is not None else cfg.columns.get("trend_confidence")
    pal = resolve_palette(palette, cfg, "trend_likelihood")
    if r_like and r_like in work.columns:
        work = normalize_trend_likelihood(work, likelihood_col=r_like, out_col="_lvl", config=cfg)
    else:
        work["_lvl"] = NOT_ANALYSED

    n_total = len(work)
    if max_rows is not None and n_total > max_rows:
        work = work.loc[work[r_val].abs().sort_values(ascending=False).index[:max_rows]]
    if sort:
        work = work.sort_values(r_val, ascending=True, kind="stable")
    work = work.reset_index(drop=True)
    n = len(work)
    grey = pal.get(NOT_ANALYSED, cfg.theme.grid_color)

    with mpl_theme(cfg):
        if ax is None:
            fig, ax = plt.subplots(figsize=figsize or (9.0, max(3.2, 0.32 * n + 1.6)))
        else:
            fig = ax.figure  # type: ignore[assignment]
        ys = np.arange(n)
        colors = [pal.get(lvl, grey) for lvl in work["_lvl"]]
        lo = work[r_lci].to_numpy(dtype=float)
        hi = work[r_uci].to_numpy(dtype=float)
        has_ci = ~(np.isnan(lo) | np.isnan(hi))
        ax.hlines(ys[has_ci], lo[has_ci], hi[has_ci], colors=np.array(colors)[has_ci], lw=2.2)
        ax.scatter(
            work[r_val], ys, c=colors, s=46, zorder=3, edgecolors=cfg.theme.text_color, lw=0.6
        )
        ax.axvline(0.0, color=cfg.theme.text_color, lw=1.0, zorder=1)
        ax.set_yticks(ys)
        ax.set_yticklabels([resolve_label(str(s), cfg) for s in work[r_site]])
        ax.set_ylim(-0.7, n - 0.3)

        style_axes(
            ax,
            title=title,
            xlabel=xlabel if xlabel is not None else column_display_label(r_val, cfg),
            ylabel="",
            config=cfg,
        )
        ax.yaxis.grid(False)
        present = [lv for lv in (*TREND_LIKELIHOOD_LEVELS, NOT_ANALYSED) if lv in set(work["_lvl"])]
        if present != [NOT_ANALYSED]:
            handles = [
                Line2D([0], [0], marker="o", lw=2.2, color=pal.get(lv, grey), label=lv)
                for lv in present
            ]
            ax.legend(
                handles=handles,
                title="Trend likelihood",
                loc="upper left",
                bbox_to_anchor=(1.01, 1.0),
                frameon=False,
                fontsize=cfg.theme.legend_size,
                title_fontsize=cfg.theme.legend_size,
            )
        if n < n_total:
            ax.text(
                0.0,
                -0.6 / max(n, 1) - 0.06,
                f"Showing {n} of {n_total} sites (largest absolute change)",
                transform=ax.transAxes,
                fontsize=cfg.theme.caption_size,
                style="italic",
                color=cfg.theme.caption_color,
                va="top",
            )
    return fig, ax


def trend_likelihood_bar(
    df: pd.DataFrame,
    *,
    group_col: str | None = None,
    likelihood_col: str | None = None,
    show_not_analysed: bool = False,
    min_label_pct: float = 7.0,
    palette: dict[str, str] | None = None,
    title: str | None = None,
    xlabel: str = "Percentage of sites (%)",
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """LAWA-style diverging bar of all 9 trend likelihood categories per group.

    Improving categories extend right and degrading left in graded blues / reds; "As
    likely as not" is centred on zero. Unlike :func:`trend_diverging_bar`, confidence
    levels are kept rather than collapsed to three.

    Required columns (config keys): ``group_col`` (``"indicator"``) and
    ``likelihood_col`` (``"trend_confidence"``); labels are normalised with
    :func:`stplot.transform.normalize_trend_likelihood`.

    Args:
        show_not_analysed: Add a grey "Not Analysed" share at the right end.
        min_label_pct: Segments at least this wide get a percentage label.

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    r_grp = resolve_column(group_col, cfg, "indicator")
    validate_columns(df, [r_grp], context="trend_likelihood_bar")
    work = normalize_trend_likelihood(df, likelihood_col=likelihood_col, out_col="_lvl", config=cfg)
    if not show_not_analysed:
        work = work[work["_lvl"] != NOT_ANALYSED]
    if work.empty:
        raise ValueError(
            "trend_likelihood_bar: no recognised likelihood labels (e.g. 'Likely improving')."
        )
    pal = resolve_palette(palette, cfg, "trend_likelihood")
    pct = pd.crosstab(work[r_grp].astype(str), work["_lvl"], normalize="index") * 100.0
    groups = ordered_levels(work[r_grp].astype(str), col=r_grp, kind="groups", config=cfg)[::-1]
    pct = pct.reindex(index=groups, fill_value=0.0)
    imp = list(TREND_LIKELIHOOD_LEVELS[:4])[::-1]  # nearest zero first
    deg = list(TREND_LIKELIHOOD_LEVELS[5:])
    mid = TREND_LIKELIHOOD_LEVELS[4]

    def _col(name: str) -> np.ndarray:
        return pct[name].to_numpy(dtype=float) if name in pct.columns else np.zeros(len(pct))

    with mpl_theme(cfg):
        if ax is None:
            fig, ax = plt.subplots(figsize=figsize or (11.0, max(3.2, 0.62 * len(groups) + 2.0)))
        else:
            fig = ax.figure  # type: ignore[assignment]
        ys = np.arange(len(groups))
        half = _col(mid) / 2.0
        segments: list[tuple[str, np.ndarray, np.ndarray]] = [(mid, -half, 2 * half)]
        right, left = half.copy(), -half.copy()
        for lv in imp:
            w = _col(lv)
            segments.append((lv, right.copy(), w))
            right += w
        for lv in deg:
            w = _col(lv)
            left -= w
            segments.append((lv, left.copy(), w))
        if show_not_analysed:
            w = _col(NOT_ANALYSED)
            segments.append((NOT_ANALYSED, right.copy() + 2.0, w))

        for lv, start, width in segments:
            color = pal.get(lv, cfg.theme.grid_color)
            ax.barh(ys, width, left=start, color=color, height=0.66, edgecolor="#ffffff", lw=0.6)
            for y, s0, w in zip(ys, start, width, strict=True):
                if w >= min_label_pct:
                    ax.text(
                        s0 + w / 2.0,
                        y,
                        f"{w:.0f}",
                        ha="center",
                        va="center",
                        fontsize=cfg.theme.caption_size - 0.5,
                        fontweight="bold",
                        color=contrast_text_color(color),
                    )
        ax.axvline(0.0, color=cfg.theme.text_color, lw=1.0)
        lim = max(float(np.max(right)), float(np.max(-left)), 10.0)
        lim = min(100.0, np.ceil(lim / 10.0) * 10.0 + 5.0)
        ax.set_xlim(-lim, lim + (12 if show_not_analysed else 0))
        ax.xaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _p: f"{abs(v):.0f}"))
        ax.set_yticks(ys)
        ax.set_yticklabels([resolve_label(g, cfg) for g in groups])
        style_axes(ax, title=title, xlabel=f"← Degrading   {xlabel}   Improving →", config=cfg)
        ax.yaxis.grid(False)

        order = [*TREND_LIKELIHOOD_LEVELS] + ([NOT_ANALYSED] if show_not_analysed else [])
        shown = [lv for lv in order if lv in pct.columns]
        handles = [
            plt.Rectangle((0, 0), 1, 1, color=pal.get(lv, cfg.theme.grid_color)) for lv in shown
        ]
        ax.legend(
            handles,
            shown,
            loc="upper center",
            bbox_to_anchor=(0.5, -0.16),
            ncol=min(len(shown), 5),
            frameon=False,
            fontsize=cfg.theme.legend_size - 0.5,
        )
    return fig, ax
