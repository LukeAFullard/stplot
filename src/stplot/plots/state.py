"""Templated state band visualization functions."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import Patch

from stplot.config import (
    Config,
    column_display_label,
    ensure_config,
    resolve_category_order,
    resolve_column,
    resolve_palette,
)
from stplot.theme.colors import category_hatches
from stplot.theme.mpl import mpl_theme, style_axes
from stplot.transform.categories import order_categories
from stplot.transform.columns import validate_columns
from stplot.transform.filters import as_band_labels
from stplot.transform.status import counts_results
from stplot.transform.zones import summarise_by_group


@counts_results
def state_band_bar(
    df: pd.DataFrame,
    *,
    group_col: str | None = None,
    band_col: str | None = None,
    normalize: bool = True,
    horizontal: bool = False,
    palette: dict[str, str] | None = None,
    band_order: list[str] | None = None,
    title: str | None = None,
    xlabel: str | None = None,
    ylabel: str | None = None,
    legend_title: str | None = None,
    hatch: bool = False,
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Plot a stacked bar chart of state band counts or percentages by group.

    Required columns (resolved via ``config.columns`` unless explicitly overridden):
        - ``group_col`` (default key: ``"zone"``)
        - ``band_col`` (default key: ``"state_band"``)

    Args:
        df: Pre-computed state results DataFrame.
        group_col: Column used to group bars (e.g., management zone or indicator).
        band_col: Column containing state band grades (e.g., ``"A"``–``"E"``).
        normalize: If True, plot percentages (0–100%); if False, plot raw site counts.
        horizontal: If True, render horizontal stacked bars instead of vertical bars.
        palette: Optional mapping of band label to color hex override.
        band_order: Optional explicit band display order override.
        title: Optional chart title.
        xlabel: Optional x-axis label override.
        ylabel: Optional y-axis label override.
        legend_title: Optional legend heading. Defaults to a readable label for ``band_col``.
        hatch: If True, add a distinct hatch pattern per band as a redundant, non-colour
            encoding (colour-blind and greyscale-print friendly).
        figsize: Optional ``(width, height)`` override when ``ax`` is None.
        ax: Optional existing Matplotlib ``Axes`` to draw onto.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    resolved_group = resolve_column(group_col, cfg, "zone")
    resolved_band = resolve_column(band_col, cfg, "state_band")
    resolved_order = resolve_category_order(band_order, cfg, "state_bands")
    resolved_palette = resolve_palette(palette, cfg, "state_bands")

    ordered_df = order_categories(
        df,
        col=resolved_band,
        order=resolved_order,
        include_extras=True,
        config=cfg,
    )
    summary = summarise_by_group(
        ordered_df,
        group_col=resolved_group,
        category_col=resolved_band,
        normalize=normalize,
        config=cfg,
    )
    # Keep only categories with at least one non-zero value while preserving canonical order
    active_cols = [c for c in summary.columns if summary[c].sum() > 0]
    summary = summary.loc[:, active_cols]

    colors = [resolved_palette.get(str(col), "#999999") for col in summary.columns]

    with mpl_theme(cfg):
        if ax is None:
            fig, ax = plt.subplots(figsize=figsize or cfg.theme.default_figsize)
        else:
            fig = ax.figure  # type: ignore[assignment]

        kind = "barh" if horizontal else "bar"
        summary.plot(
            kind=kind,
            stacked=True,
            color=colors,
            ax=ax,
            width=0.72,
            edgecolor=cfg.theme.background_color,
            linewidth=0.5,
        )

        if hatch:
            for container, pattern in zip(
                ax.containers, category_hatches(len(ax.containers)), strict=False
            ):
                for patch in container.patches:
                    patch.set_hatch(pattern)

        metric_label = "Percentage of sites (%)" if normalize else "Number of sites"

        default_x = metric_label if horizontal else resolved_group
        default_y = resolved_group if horizontal else metric_label

        style_axes(
            ax,
            title=title,
            xlabel=xlabel if xlabel is not None else default_x,
            ylabel=ylabel if ylabel is not None else default_y,
            config=cfg,
        )

        if not horizontal:
            ax.tick_params(axis="x", rotation=0)

        ax.legend(
            title=(
                legend_title
                if legend_title is not None
                else column_display_label(resolved_band, cfg)
            ),
            bbox_to_anchor=(1.02, 1.0),
            loc="upper left",
            frameon=False,
            fontsize=cfg.theme.legend_size,
            title_fontsize=cfg.theme.legend_size,
        )

    return fig, ax


@counts_results
def horizontal_proportion_bar(
    df: pd.DataFrame,
    *,
    group_col: str | None = None,
    category_col: str = "Category",
    category_order: list[str] | None = None,
    palette_key: str = "recreational_swim",
    palette: dict[str, str] | None = None,
    sort_by_first_category: bool = True,
    show_n_in_label: bool = True,
    title: str | None = None,
    xlabel: str | None = None,
    caption: str | None = None,
    show_legend: bool = True,
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Plot a sorted horizontal 100% stacked bar chart with ``(n = XX)`` site labels.

    Ideal for recreational swimming traffic-light breakdowns (Green / Amber / Red) or
    any multi-category proportion summary across sites or zones.

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    resolved_group = resolve_column(group_col, cfg, "site_id")
    validate_columns(df, [resolved_group, category_col], context="horizontal_proportion_bar")

    df = as_band_labels(df, category_col)
    counts = pd.crosstab(df[resolved_group], df[category_col])
    if palette is not None:
        resolved_palette = dict(palette)
    else:
        # Prefer ``palette_key``, but only if it actually covers the data's categories;
        # otherwise use whichever configured palette covers the most of them (e.g. NOF
        # state bands) instead of rendering every bar in the grey fallback colour.
        observed = {str(c) for c in counts.columns}
        candidates = [palette_key, "state_bands", *cfg.palettes.keys()]
        resolved_palette = max(
            (dict(cfg.palettes[k]) for k in dict.fromkeys(candidates) if k in cfg.palettes),
            key=lambda pal: len(observed & {str(k) for k in pal}),
            default=resolve_palette(None, cfg, "state_bands"),
        )

    if category_order is not None:
        order = [c for c in category_order if c in counts.columns]
    else:
        palette_keys = [k for k in resolved_palette if k in counts.columns]
        extras = [c for c in counts.columns if c not in palette_keys]
        order = [*palette_keys, *extras]
    counts = counts.loc[:, order]

    totals = counts.sum(axis=1)
    pcts = counts.div(totals.replace(0, pd.NA), axis=0).mul(100.0).fillna(0.0)

    if sort_by_first_category and len(order) > 0:
        sort_idx = pcts[order[0]].sort_values(ascending=False).index
        pcts = pcts.loc[sort_idx]
        totals = totals.loc[sort_idx]

    labels = [
        f"{grp} (n = {int(n)})" if show_n_in_label else str(grp)
        for grp, n in zip(pcts.index, totals.to_numpy(), strict=True)
    ]
    colors = [resolved_palette.get(str(c), "#999999") for c in pcts.columns]

    with mpl_theme(cfg):
        if ax is None:
            fig_h = max(4.5, 0.52 * len(pcts) + 1.4)
            fig, ax = plt.subplots(figsize=figsize or (10.0, fig_h))
        else:
            fig = ax.figure  # type: ignore[assignment]

        y_pos = np.arange(len(pcts))
        left = np.zeros(len(pcts), dtype=float)
        for col_name, color in zip(pcts.columns, colors, strict=True):
            vals = pcts[col_name].to_numpy(dtype=float)
            ax.barh(
                y_pos,
                vals,
                left=left,
                height=0.52,
                color=color,
                edgecolor="none",
                label=str(col_name),
            )
            left += vals

        ax.set_yticks(y_pos)
        ax.set_yticklabels(labels, fontweight="bold")
        ax.set_xlim(0, 100)
        ax.set_xticks(range(0, 101, 10))
        ax.xaxis.set_major_formatter(mtick.PercentFormatter(xmax=100, decimals=0))

        style_axes(ax, title=title, xlabel=xlabel, ylabel=None, config=cfg)
        ax.yaxis.grid(False)
        ax.spines["left"].set_visible(False)
        ax.tick_params(axis="y", length=0, pad=8)

        if show_legend:
            # Legend below the axes so it never collides with the title.
            ax.legend(
                loc="upper center",
                bbox_to_anchor=(0.5, -0.08),
                ncol=len(pcts.columns),
                frameon=False,
                fontsize=cfg.theme.legend_size,
            )

        if caption:
            fig.text(
                0.01,
                -0.06,
                caption,
                ha="left",
                va="top",
                fontsize=cfg.theme.caption_size,
                color=cfg.theme.caption_color,
            )

    return fig, ax


@counts_results
def state_distribution_plot(
    df: pd.DataFrame,
    *,
    group_col: str | None = None,
    value_col: str | None = None,
    band_col: str | None = None,
    band_thresholds: dict[str, tuple[float, float]] | None = None,
    log_scale: bool = False,
    palette: dict[str, str] | None = None,
    title: str | None = None,
    xlabel: str | None = None,
    ylabel: str | None = None,
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Plot site value distributions by FMU/zone overlaid on pastel NOF band shading.

    Combines clean semi-transparent boxplots with jittered individual site points
    colored by ``NOF_Grade`` (when ``band_col`` is available) over optional horizontal
    NPS-FM band threshold regions.

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    resolved_group = resolve_column(group_col, cfg, "zone")
    resolved_val = resolve_column(value_col, cfg, "state_value")
    validate_columns(df, [resolved_group, resolved_val], context="state_distribution_plot")

    resolved_band = band_col if band_col is not None else cfg.columns.get("state_band")
    resolved_palette = resolve_palette(palette, cfg, "state_bands")
    work = df.dropna(subset=[resolved_group, resolved_val]).copy()
    work = as_band_labels(work, resolved_band, missing_label="Not assessed")
    resolved_palette = {"Not assessed": "#d9d9d9", **resolved_palette}

    with mpl_theme(cfg):
        if ax is None:
            fig, ax = plt.subplots(figsize=figsize or cfg.theme.default_figsize)
        else:
            fig = ax.figure  # type: ignore[assignment]

        band_handles: list[Patch] = []
        if band_thresholds:
            for band_name, (ymin, ymax) in band_thresholds.items():
                b_col = resolved_palette.get(band_name, "#cccccc")
                ax.axhspan(ymin, ymax, color=b_col, alpha=0.18, zorder=0)
                band_handles.append(Patch(facecolor=b_col, alpha=0.55, label=f"Band {band_name}"))

        sns.boxplot(
            data=work,
            x=resolved_group,
            y=resolved_val,
            ax=ax,
            width=0.45,
            color="#ffffff",
            showfliers=False,
            boxprops={"edgecolor": cfg.theme.text_color, "linewidth": 1.1, "alpha": 0.75},
            whiskerprops={"color": cfg.theme.text_color, "linewidth": 1.0},
            capprops={"color": cfg.theme.text_color, "linewidth": 1.0},
            medianprops={"color": cfg.theme.text_color, "linewidth": 1.8},
            zorder=2,
        )

        if resolved_band and resolved_band in work.columns:
            sns.stripplot(
                data=work,
                x=resolved_group,
                y=resolved_val,
                hue=resolved_band,
                palette=resolved_palette,
                ax=ax,
                size=6.5,
                jitter=0.18,
                edgecolor="#222222",
                linewidth=0.6,
                zorder=4,
            )
            if ax.get_legend() is not None:
                ax.get_legend().remove()
        else:
            sns.stripplot(
                data=work,
                x=resolved_group,
                y=resolved_val,
                color=cfg.theme.accent_color,
                ax=ax,
                size=6.5,
                jitter=0.18,
                edgecolor="#222222",
                linewidth=0.6,
                zorder=4,
            )

        if log_scale:
            from stplot.theme.mpl import format_log_axis

            format_log_axis(ax, "y")

        style_axes(
            ax,
            title=title,
            xlabel=xlabel if xlabel is not None else resolved_group,
            ylabel=ylabel if ylabel is not None else resolved_val,
            config=cfg,
        )
        ax.xaxis.grid(False)

        if band_handles:
            ax.legend(
                handles=band_handles,
                title="NOF Band",
                loc="upper left",
                bbox_to_anchor=(1.02, 1.0),
                frameon=False,
                fontsize=cfg.theme.legend_size,
                title_fontsize=cfg.theme.legend_size,
            )

    return fig, ax
