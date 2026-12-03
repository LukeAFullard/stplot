"""Upstream vs Downstream paired comparison and rolling-period plot templates."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

from stplot.config import Config, ensure_config, resolve_palette
from stplot.theme.colors import contrast_text_color
from stplot.theme.mpl import mpl_theme, style_axes
from stplot.transform.columns import validate_columns, validate_unique_keys


def _category_xticks(ax: Axes, labels: list[str], *, wrap: int = 14) -> None:
    """Readable categorical x tick labels: wrapped and horizontal when they fit."""
    import textwrap

    wrapped = [textwrap.fill(lbl, width=wrap) for lbl in labels]
    ax.set_xticks(range(len(labels)))
    if len(labels) <= 8:
        ax.set_xticklabels(wrapped, rotation=0, ha="center")
    else:
        ax.set_xticklabels(labels, rotation=45, ha="right", rotation_mode="anchor")
    ax.set_xlim(-0.6, len(labels) - 0.4)


def upstream_downstream_comparison(
    df: pd.DataFrame,
    *,
    site_col: str = "DischargeSite",
    upstream_val_col: str = "UpstreamValue",
    downstream_val_col: str = "DownstreamValue",
    upstream_grade_col: str | None = "UpstreamGrade",
    downstream_grade_col: str | None = "DownstreamGrade",
    group_col: str | None = None,
    log_scale: bool = True,
    upstream_color: str = "#1f77b4",
    downstream_color: str = "#d62728",
    title: str | None = None,
    note: str | None = None,
    ylabel: str | None = None,
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Plot paired Upstream (▲) vs Downstream (▼) values grouped by district/zone.

    Draws dashed vertical connectors between upstream and downstream triangles, with
    optional NOF grade letters printed inside each triangle and alternating shaded
    background bands for groups (e.g., territorial authorities ``MDC``, ``PNCC``, ``RDC``).

    Args:
        df: Paired DataFrame with one row per discharge/STP site.
        site_col: Column containing discharge site labels on the x-axis.
        upstream_val_col: Column containing upstream numeric values.
        downstream_val_col: Column containing downstream numeric values.
        upstream_grade_col: Optional column containing upstream NOF grade letters.
        downstream_grade_col: Optional column containing downstream NOF grade letters.
        group_col: Optional district/zone grouping column used to shade and label spans.
        log_scale: If True, use a logarithmic y-axis.
        upstream_color: Fill color for upward upstream triangles.
        downstream_color: Fill color for downward downstream triangles.
        title: Optional chart title.
        note: Optional italic note box placed at top-left.
        ylabel: Optional y-axis label.
        figsize: Optional ``(width, height)`` override when ``ax`` is None.
        ax: Optional existing Matplotlib ``Axes`` to draw onto.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    required = [site_col, upstream_val_col, downstream_val_col]
    if group_col is not None:
        required.append(group_col)
    validate_columns(df, required, context="upstream_downstream_comparison")
    validate_unique_keys(
        df,
        [site_col],
        context="upstream_downstream_comparison",
        hint="Filter to a single period and indicator (one row per discharge site).",
    )

    work = df.copy().reset_index(drop=True)
    if group_col is not None:
        work = work.sort_values(by=[group_col], kind="stable").reset_index(drop=True)

    with mpl_theme(cfg):
        if ax is None:
            fig, ax = plt.subplots(figsize=figsize or (12.5, 6.2))
        else:
            fig = ax.figure  # type: ignore[assignment]

        # Alternating shaded background bands by group
        group_spans: list[tuple[str, float, float]] = []
        if group_col is not None:
            current_group = None
            start_idx = 0
            for idx, grp in enumerate(work[group_col].astype(str)):
                if grp != current_group:
                    if current_group is not None:
                        group_spans.append((current_group, start_idx - 0.45, idx - 0.55))
                    current_group = grp
                    start_idx = idx
            if current_group is not None:
                group_spans.append((current_group, start_idx - 0.45, len(work) - 0.55))

            for band_idx, (_, x0, x1) in enumerate(group_spans):
                if band_idx % 2 == 0:
                    ax.axvspan(x0, x1, color="#eef4fa", alpha=0.75, zorder=0)

        for idx, row in work.iterrows():
            u_val = row[upstream_val_col]
            d_val = row[downstream_val_col]
            if pd.notna(u_val) and pd.notna(d_val):
                ax.plot(
                    [idx, idx],
                    [u_val, d_val],
                    linestyle="--",
                    color="#7f8c8d",
                    linewidth=1.0,
                    zorder=2,
                )
            if pd.notna(u_val):
                ax.scatter(
                    idx,
                    u_val,
                    marker="^",
                    s=260,
                    color=upstream_color,
                    edgecolors="#1a252f",
                    linewidths=0.9,
                    zorder=4,
                )
                if upstream_grade_col and upstream_grade_col in work.columns:
                    grade = row[upstream_grade_col]
                    if pd.notna(grade):
                        ax.text(
                            idx,
                            u_val,
                            str(grade),
                            ha="center",
                            va="center",
                            color=contrast_text_color(upstream_color),
                            fontsize=7.5,
                            fontweight="bold",
                            zorder=5,
                        )
            if pd.notna(d_val):
                ax.scatter(
                    idx,
                    d_val,
                    marker="v",
                    s=260,
                    color=downstream_color,
                    edgecolors="#1a252f",
                    linewidths=0.9,
                    zorder=4,
                )
                if downstream_grade_col and downstream_grade_col in work.columns:
                    grade = row[downstream_grade_col]
                    if pd.notna(grade):
                        ax.text(
                            idx,
                            d_val,
                            str(grade),
                            ha="center",
                            va="center",
                            color=contrast_text_color(downstream_color),
                            fontsize=7.5,
                            fontweight="bold",
                            zorder=5,
                        )

        if log_scale:
            from stplot.theme.mpl import format_log_axis

            format_log_axis(ax, "y")

        _category_xticks(ax, work[site_col].astype(str).tolist())
        if log_scale:
            ax.margins(y=0.12)

        style_axes(ax, title=None, xlabel=None, ylabel=ylabel, config=cfg)
        if title:
            ax.set_title(
                title,
                fontsize=cfg.theme.title_size,
                color=cfg.theme.text_color,
                fontweight=cfg.theme.title_weight,
                pad=32,
            )

        if note:
            ax.text(
                0.0,
                1.025,
                note,
                transform=ax.transAxes,
                fontsize=cfg.theme.caption_size,
                style="italic",
                color=cfg.theme.text_color,
                bbox={"facecolor": "#ffffff", "edgecolor": cfg.theme.spine_color, "pad": 3},
            )

        handles = [
            Line2D(
                [0],
                [0],
                marker="^",
                color="w",
                label="Upstream",
                markerfacecolor=upstream_color,
                markeredgecolor="#1a252f",
                markersize=10,
            ),
            Line2D(
                [0],
                [0],
                marker="v",
                color="w",
                label="Downstream",
                markerfacecolor=downstream_color,
                markeredgecolor="#1a252f",
                markersize=10,
            ),
        ]
        ax.legend(
            handles=handles,
            loc="upper right",
            bbox_to_anchor=(1.0, 1.095),
            ncol=2,
            frameon=False,
            fontsize=cfg.theme.legend_size,
        )

        # Group labels beneath the x-axis tick labels
        if group_spans:
            for grp_name, x0, x1 in group_spans:
                mid = (x0 + x1) / 2.0
                ax.text(
                    mid,
                    -0.28,
                    grp_name,
                    transform=ax.get_xaxis_transform(),
                    ha="center",
                    va="top",
                    fontsize=cfg.theme.tick_size,
                    fontweight="bold",
                    color=cfg.theme.text_color,
                )

    return fig, ax


def upstream_downstream_timeseries(
    df: pd.DataFrame,
    *,
    period_col: str | None = None,
    upstream_val_col: str = "UpstreamValue",
    downstream_val_col: str = "DownstreamValue",
    upstream_grade_col: str | None = "UpstreamGrade",
    downstream_grade_col: str | None = "DownstreamGrade",
    upstream_label: str = "Upstream",
    downstream_label: str = "Downstream",
    band_thresholds: dict[str, tuple[float, float]] | None = None,
    log_scale: bool = True,
    upstream_color: str = "#7b939e",
    downstream_color: str = "#111111",
    palette: dict[str, str] | None = None,
    title: str | None = None,
    note: str | None = None,
    ylabel: str | None = None,
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Plot rolling-period Upstream (▲) vs Downstream (▼) values with NOF band shading.

    Args:
        df: DataFrame with one row per rolling period (e.g., ``"2008 - 2012"``).
        period_col: Period column name. Defaults to ``config.columns["period"]``.
        upstream_val_col: Column containing upstream values.
        downstream_val_col: Column containing downstream values.
        upstream_grade_col: Optional column containing upstream NOF grade letters.
        downstream_grade_col: Optional column containing downstream NOF grade letters.
        upstream_label: Legend label for the upstream site.
        downstream_label: Legend label for the downstream site.
        band_thresholds: Optional mapping of band label to ``(ymin, ymax)`` intervals
            for pastel horizontal background shading (e.g.,
            ``{"A": (0.002, 0.03), "B": (0.03, 0.05)}``).
        log_scale: If True, use a logarithmic y-axis.
        upstream_color: Marker fill color for upstream triangles.
        downstream_color: Marker fill color for downstream triangles.
        palette: Optional state band palette override for background shading.
        title: Optional chart title.
        note: Optional italic note displayed above the plot.
        ylabel: Optional y-axis label.
        figsize: Optional ``(width, height)`` override when ``ax`` is None.
        ax: Optional existing Matplotlib ``Axes`` to draw onto.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    p_col = period_col if period_col is not None else cfg.columns.get("period", "yearz")
    validate_columns(
        df,
        [p_col, upstream_val_col, downstream_val_col],
        context="upstream_downstream_timeseries",
    )

    validate_unique_keys(
        df,
        [p_col],
        context="upstream_downstream_timeseries",
        hint="Filter to a single discharge site and indicator (one row per period).",
    )

    resolved_palette = resolve_palette(palette, cfg, "state_bands")
    work = df.copy().reset_index(drop=True)

    with mpl_theme(cfg):
        if ax is None:
            fig, ax = plt.subplots(figsize=figsize or (11.0, 5.5))
        else:
            fig = ax.figure  # type: ignore[assignment]

        band_handles: list[Patch] = []
        if band_thresholds:
            for band_name, (ymin, ymax) in band_thresholds.items():
                band_color = resolved_palette.get(band_name, "#cccccc")
                ax.axhspan(ymin, ymax, color=band_color, alpha=0.22, zorder=0)
                band_handles.append(
                    Patch(facecolor=band_color, alpha=0.6, label=f"Band {band_name}")
                )

        for idx, row in work.iterrows():
            u_val = row[upstream_val_col]
            d_val = row[downstream_val_col]
            if pd.notna(u_val):
                ax.scatter(
                    idx,
                    u_val,
                    marker="^",
                    s=240,
                    color=upstream_color,
                    edgecolors="#1a252f",
                    linewidths=0.9,
                    zorder=4,
                )
                if upstream_grade_col and upstream_grade_col in work.columns:
                    grade = row[upstream_grade_col]
                    if pd.notna(grade):
                        ax.text(
                            idx,
                            u_val,
                            str(grade),
                            ha="center",
                            va="center",
                            color=contrast_text_color(upstream_color),
                            fontsize=7.5,
                            fontweight="bold",
                            zorder=5,
                        )
            if pd.notna(d_val):
                ax.scatter(
                    idx,
                    d_val,
                    marker="v",
                    s=240,
                    color=downstream_color,
                    edgecolors="#111111",
                    linewidths=0.9,
                    zorder=4,
                )
                if downstream_grade_col and downstream_grade_col in work.columns:
                    grade = row[downstream_grade_col]
                    if pd.notna(grade):
                        ax.text(
                            idx,
                            d_val,
                            str(grade),
                            ha="center",
                            va="center",
                            color=contrast_text_color(downstream_color),
                            fontsize=7.5,
                            fontweight="bold",
                            zorder=5,
                        )

        if log_scale:
            from stplot.theme.mpl import format_log_axis

            format_log_axis(ax, "y")

        _category_xticks(ax, work[p_col].astype(str).tolist())
        if log_scale:
            ax.margins(y=0.12)

        style_axes(ax, title=None, xlabel=None, ylabel=ylabel, config=cfg)
        if title:
            ax.set_title(
                title,
                fontsize=cfg.theme.title_size,
                color=cfg.theme.text_color,
                fontweight=cfg.theme.title_weight,
                loc="left",
                pad=24 if note else 10,
            )

        if note:
            ax.text(
                0.0,
                1.02,
                note,
                transform=ax.transAxes,
                fontsize=cfg.theme.caption_size,
                style="italic",
                color=cfg.theme.text_color,
            )

        handles: list[Any] = [
            Line2D(
                [0],
                [0],
                marker="^",
                color="w",
                label=upstream_label,
                markerfacecolor=upstream_color,
                markeredgecolor="#1a252f",
                markersize=10,
            ),
            Line2D(
                [0],
                [0],
                marker="v",
                color="w",
                label=downstream_label,
                markerfacecolor=downstream_color,
                markeredgecolor="#111111",
                markersize=10,
            ),
            *band_handles,
        ]
        ax.legend(
            handles=handles,
            loc="upper left",
            bbox_to_anchor=(1.02, 1.0),
            frameon=False,
            fontsize=cfg.theme.legend_size,
        )

    return fig, ax
