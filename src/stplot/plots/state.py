"""Templated state band visualization functions."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from stplot.config import (
    Config,
    ensure_config,
    resolve_category_order,
    resolve_column,
    resolve_palette,
)
from stplot.theme.mpl import mpl_theme, style_axes
from stplot.transform.categories import order_categories
from stplot.transform.zones import summarise_by_group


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
        legend_title: Optional legend heading. Defaults to resolved ``band_col``.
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
    summary = summary[active_cols]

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
            title=legend_title if legend_title is not None else resolved_band,
            bbox_to_anchor=(1.02, 1.0),
            loc="upper left",
            frameon=False,
            fontsize=cfg.theme.legend_size,
            title_fontsize=cfg.theme.legend_size,
        )

    return fig, ax
