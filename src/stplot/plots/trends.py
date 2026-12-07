"""Regional trend summary templates: diverging bar and state-vs-trend quadrant."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from stplot.config import Config, ensure_config, resolve_column, resolve_palette
from stplot.theme.mpl import mpl_theme, style_axes
from stplot.transform.columns import validate_columns
from stplot.transform.filters import (
    resolve_trend_direction_column,
)
from stplot.transform.status import counts_results


def trend_diverging_bar(
    df: pd.DataFrame,
    *,
    group_col: str | None = None,
    direction_col: str | None = None,
    auto_derive_direction: bool = True,
    palette: dict[str, str] | None = None,
    show_n: bool = True,
    title: str | None = None,
    xlabel: str = "Percentage of sites (%)",
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Plot a LAWA-style diverging horizontal stacked bar chart of trends around 0%.

    ``Improving`` extends right (+%), ``Degrading`` extends left (-%), and
    ``Indeterminate`` is centered symmetrically around 0%.

    Required columns (resolved via ``config.columns`` unless explicitly overridden):
        - ``group_col`` (default key: ``"indicator"``)
        - ``direction_col`` (optional; if omitted and ``auto_derive_direction=True``,
          derived via :func:`stplot.transform.derive_trend_direction_3level`)

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    resolved_group = resolve_column(group_col, cfg, "indicator")
    validate_columns(df, [resolved_group], context="trend_diverging_bar")

    work = df.copy()
    work, resolved_dir = resolve_trend_direction_column(
        work,
        direction_col=direction_col,
        auto_derive_direction=auto_derive_direction,
        config=cfg,
        context="trend_diverging_bar",
    )

    found = sorted(work[resolved_dir].dropna().astype(str).unique().tolist())[:8]
    work = work[work[resolved_dir].isin(["Improving", "Indeterminate", "Degrading"])]
    if work.empty:
        raise ValueError(
            "trend_diverging_bar: No Improving/Indeterminate/Degrading values in column "
            f"{resolved_dir!r} (found {found}). Pass direction_col= with trend likelihood "
            "labels and auto_derive_direction=True, or derive them first with "
            "stplot.transform.derive_trend_direction_3level()."
        )
    counts = pd.crosstab(work[resolved_group], work[resolved_dir])
    for col_name in ("Degrading", "Indeterminate", "Improving"):
        if col_name not in counts.columns:
            counts[col_name] = 0
    counts = counts[["Degrading", "Indeterminate", "Improving"]]

    totals = counts.sum(axis=1)
    pcts = counts.div(totals.replace(0, pd.NA), axis=0).mul(100.0).fillna(0.0)
    # Sort by % Improving descending (top bar = best improving)
    pcts = pcts.sort_values(by="Improving", ascending=True)
    totals = totals.loc[pcts.index]

    resolved_palette = resolve_palette(palette, cfg, "trend_directions")
    c_imp = resolved_palette.get("Improving", "#29b6f6")
    c_ind = resolved_palette.get("Indeterminate", "#e6e600")
    c_deg = resolved_palette.get("Degrading", "#ff6666")

    with mpl_theme(cfg):
        if ax is None:
            fig_h = max(4.2, 0.52 * len(pcts) + 1.6)
            fig, ax = plt.subplots(figsize=figsize or (10.5, fig_h))
        else:
            fig = ax.figure  # type: ignore[assignment]

        y_pos = np.arange(len(pcts))
        ind_vals = pcts["Indeterminate"].to_numpy(dtype=float)
        imp_vals = pcts["Improving"].to_numpy(dtype=float)
        deg_vals = pcts["Degrading"].to_numpy(dtype=float)

        # Center Indeterminate symmetrically around 0
        ax.barh(
            y_pos, ind_vals, left=-ind_vals / 2.0, height=0.58, color=c_ind, label="Indeterminate"
        )
        ax.barh(y_pos, imp_vals, left=ind_vals / 2.0, height=0.58, color=c_imp, label="Improving")
        ax.barh(
            y_pos,
            -deg_vals,
            left=-ind_vals / 2.0,
            height=0.58,
            color=c_deg,
            label="Degrading",
        )

        ax.axvline(0, color=cfg.theme.text_color, linewidth=1.1, zorder=5)
        ax.set_xlim(-105, 105)
        ax.xaxis.set_major_formatter(mtick.FuncFormatter(lambda x, _pos: f"{abs(int(x))}%"))

        y_labels = [
            f"{grp} (n = {int(n)})" if show_n else str(grp)
            for grp, n in zip(pcts.index, totals.to_numpy(), strict=True)
        ]
        ax.set_yticks(y_pos)
        ax.set_yticklabels(y_labels)

        style_axes(ax, title=None, xlabel=xlabel, ylabel=None, config=cfg)
        if title:
            ax.set_title(
                title,
                fontsize=cfg.theme.title_size,
                fontweight=cfg.theme.title_weight,
                color=cfg.theme.text_color,
                pad=28,
            )
        ax.yaxis.grid(False)
        ax.legend(
            loc="upper center",
            bbox_to_anchor=(0.5, 1.13),
            ncol=3,
            frameon=False,
            fontsize=cfg.theme.legend_size,
        )

    return fig, ax


@counts_results
def state_trend_quadrant(
    df: pd.DataFrame,
    *,
    state_col: str | None = None,
    trend_col: str | None = None,
    band_col: str | None = None,
    label_col: str | None = None,
    indicator: str | None = None,
    indicator_directions: dict[str, str] | None = None,
    state_threshold: float | None = None,
    higher_state_is_worse: bool | None = None,
    log_x: bool = True,
    annotate_top_n: int = 6,
    palette: dict[str, str] | None = None,
    title: str | None = None,
    xlabel: str | None = None,
    ylabel: str = "Percent annual change (%/year)",
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Plot a 4-quadrant State vs Trend management prioritization scatter plot.

    Plots current state metric on the x-axis against ``Percent.annual.change`` on the
    y-axis, dividing the space into four actionable management quadrants:
    *Good & Improving*, *Good but Degrading (Watchlist)*, *Poor but Improving*, and
    *Poor & Degrading (Priority)*.

    When ``higher_state_is_worse`` is ``None``, polarity is resolved automatically from
    ``indicator`` (or a single unique value in ``config.columns["indicator"]``) via
    ``indicator_directions`` / ``config.indicator_directions`` (defaulting to ``True``).

    Returns:
        Tuple of ``(fig, ax)``.
    """
    from stplot.config import is_lower_better

    cfg = ensure_config(config)
    resolved_state = resolve_column(state_col, cfg, "state_value")
    resolved_trend = resolve_column(trend_col, cfg, "pct_annual_change")
    validate_columns(df, [resolved_state, resolved_trend], context="state_trend_quadrant")

    inferred_ind = indicator
    if inferred_ind is None:
        ind_col = cfg.columns.get("indicator")
        if ind_col and ind_col in df.columns:
            uniq = df[ind_col].dropna().astype(str).unique()
            if len(uniq) == 1:
                inferred_ind = str(uniq[0])
    resolved_higher_worse = is_lower_better(
        inferred_ind,
        cfg,
        lower_is_better=higher_state_is_worse,
        overrides=indicator_directions,
        default=True,
    )

    resolved_band = band_col if band_col is not None else cfg.columns.get("state_band")
    resolved_label = label_col if label_col is not None else cfg.columns.get("site_id")
    resolved_palette = resolve_palette(palette, cfg, "state_bands")

    work = df.dropna(subset=[resolved_state, resolved_trend]).copy()
    if log_x:
        work = work[work[resolved_state] > 0]

    x_thresh = (
        float(state_threshold)
        if state_threshold is not None
        else float(work[resolved_state].median())
    )

    with mpl_theme(cfg):
        if ax is None:
            fig, ax = plt.subplots(figsize=figsize or (10.0, 6.5))
        else:
            fig = ax.figure  # type: ignore[assignment]

        if resolved_band and resolved_band in work.columns:
            for band, sub in work.groupby(resolved_band):
                ax.scatter(
                    sub[resolved_state],
                    sub[resolved_trend],
                    s=95,
                    color=resolved_palette.get(str(band), cfg.theme.accent_color),
                    edgecolors="#222222",
                    linewidths=0.8,
                    label=f"Grade {band}" if len(str(band)) == 1 else str(band),
                    zorder=4,
                )
        else:
            ax.scatter(
                work[resolved_state],
                work[resolved_trend],
                s=95,
                color=cfg.theme.accent_color,
                edgecolors="#222222",
                linewidths=0.8,
                zorder=4,
            )

        if log_x:
            from stplot.theme.mpl import format_log_axis

            format_log_axis(ax, "x")

        ax.margins(x=0.14, y=0.18)
        ax.axvline(x_thresh, color=cfg.theme.text_color, linestyle="--", linewidth=1.1, zorder=2)
        ax.axhline(0.0, color=cfg.theme.text_color, linestyle="--", linewidth=1.1, zorder=2)

        # Subtle quadrant corner labels
        if resolved_higher_worse:
            q_tl, q_tr = "Good & Degrading\n(Watchlist)", "Poor & Degrading\n(Priority)"
            q_bl, q_br = "Good & Improving", "Poor & Improving"
        else:
            q_tl, q_tr = "Poor & Improving", "Good & Improving"
            q_bl, q_br = "Poor & Degrading\n(Priority)", "Good & Degrading\n(Watchlist)"

        quad_style = {
            "fontsize": cfg.theme.caption_size,
            "color": cfg.theme.caption_color,
            "fontweight": "bold",
            "alpha": 0.85,
        }
        ax.text(0.02, 0.97, q_tl, transform=ax.transAxes, ha="left", va="top", **quad_style)
        ax.text(0.98, 0.97, q_tr, transform=ax.transAxes, ha="right", va="top", **quad_style)
        ax.text(0.02, 0.03, q_bl, transform=ax.transAxes, ha="left", va="bottom", **quad_style)
        ax.text(0.98, 0.03, q_br, transform=ax.transAxes, ha="right", va="bottom", **quad_style)

        # Annotate extreme/priority sites with smart left/right alignment
        if annotate_top_n > 0 and resolved_label and resolved_label in work.columns:
            scored = work.assign(
                _score=work[resolved_trend].abs() + (work[resolved_state].rank(pct=True) * 5.0)
            ).nlargest(annotate_top_n, "_score")
            for _, row in scored.iterrows():
                px, py = float(row[resolved_state]), float(row[resolved_trend])
                align_right = px >= x_thresh
                ax.annotate(
                    str(row[resolved_label]),
                    (px, py),
                    xytext=(-7 if align_right else 7, -10 if py > 3.5 else 5),
                    textcoords="offset points",
                    ha="right" if align_right else "left",
                    fontsize=cfg.theme.caption_size - 0.5,
                    color=cfg.theme.text_color,
                    zorder=5,
                )

        style_axes(
            ax,
            title=title,
            xlabel=xlabel or resolved_state,
            ylabel=ylabel,
            config=cfg,
        )
        if resolved_band and resolved_band in work.columns:
            ax.legend(
                title="NOF Grade",
                loc="upper left",
                bbox_to_anchor=(1.02, 1.0),
                frameon=False,
                fontsize=cfg.theme.legend_size,
                title_fontsize=cfg.theme.legend_size,
            )

    return fig, ax
