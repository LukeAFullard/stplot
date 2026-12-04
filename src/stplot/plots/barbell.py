"""Barbell (2-node and multi-node over time) and slopegraph templates."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.lines import Line2D

from stplot.config import Config, ensure_config, resolve_column
from stplot.theme.mpl import mpl_theme, style_axes
from stplot.transform.columns import validate_columns, validate_unique_keys
from stplot.transform.ordering import ordered_levels


def _format_number(value: float, fmt: str | None, *, signed: bool = False) -> str:
    """Format with ``fmt`` if given, else 3 significant figures (keeps 0.011 readable)."""
    if fmt is not None:
        return fmt.format(value)
    return f"{value:+.3g}" if signed else f"{value:.3g}"


def barbell_plot(
    df: pd.DataFrame,
    *,
    label_col: str | None = None,
    start_col: str = "Baseline",
    end_col: str = "Current",
    start_label: str | None = None,
    end_label: str | None = None,
    start_color: str = "#9fb3c8",
    end_color: str | None = None,
    sort_by: str | None = "end",
    show_delta: bool = True,
    delta_fmt: str | None = None,
    title: str | None = None,
    xlabel: str | None = None,
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Plot a 2-node horizontal barbell (dumbbell) chart comparing two periods or states.

    Args:
        df: Wide DataFrame with one row per site/FMU/indicator and two value columns.
        label_col: Row label column (defaults to ``config.columns["site_id"]``).
        start_col: Column for the start/baseline node.
        end_col: Column for the end/current node.
        start_label: Legend label for start node (defaults to ``start_col``).
        end_label: Legend label for end node (defaults to ``end_col``).
        start_color: Marker color for start nodes.
        end_color: Marker color for end nodes (defaults to ``config.theme.accent_color``).
        sort_by: Sort rows by ``"end"``, ``"start"``, ``"delta"``, or ``None`` (keep order).
        show_delta: If True, annotate the signed difference next to each barbell.
        delta_fmt: Format string for delta annotations.
        title: Optional chart title.
        xlabel: Optional x-axis label.
        figsize: Optional ``(width, height)`` override when ``ax`` is None.
        ax: Optional existing Matplotlib ``Axes`` to draw onto.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    resolved_label = resolve_column(label_col, cfg, "site_id")
    validate_columns(df, [resolved_label, start_col, end_col], context="barbell_plot")

    work = df[[resolved_label, start_col, end_col]].dropna().copy()
    work["_delta"] = work[end_col] - work[start_col]

    if sort_by == "end":
        work = work.sort_values(by=end_col, ascending=True)
    elif sort_by == "start":
        work = work.sort_values(by=start_col, ascending=True)
    elif sort_by == "delta":
        work = work.sort_values(by="_delta", ascending=True)
    work = work.reset_index(drop=True)

    resolved_end_color = end_color or cfg.theme.accent_color

    with mpl_theme(cfg):
        if ax is None:
            fig_h = max(4.2, 0.52 * len(work) + 1.4)
            fig, ax = plt.subplots(figsize=figsize or (10.0, fig_h))
        else:
            fig = ax.figure  # type: ignore[assignment]

        y_pos = np.arange(len(work))
        for idx, row in work.iterrows():
            x0, x1 = float(row[start_col]), float(row[end_col])
            ax.plot(
                [x0, x1],
                [idx, idx],
                color=cfg.theme.spine_color,
                linewidth=2.6,
                zorder=2,
            )

        ax.scatter(
            work[start_col],
            y_pos,
            s=120,
            color=start_color,
            edgecolors=cfg.theme.text_color,
            linewidths=0.8,
            label=start_label or start_col,
            zorder=4,
        )
        ax.scatter(
            work[end_col],
            y_pos,
            s=140,
            color=resolved_end_color,
            edgecolors=cfg.theme.text_color,
            linewidths=0.8,
            label=end_label or end_col,
            zorder=5,
        )

        if show_delta and len(work) > 0:
            x_span = float(
                max(work[start_col].max(), work[end_col].max())
                - min(work[start_col].min(), work[end_col].min())
            )
            # Scale-aware padding: an absolute floor would squash small-valued data
            # (e.g. DRP in mg/L) against zero.
            x_abs = float(max(work[start_col].abs().max(), work[end_col].abs().max()))
            pad = x_span * 0.03 if x_span > 0 else max(x_abs * 0.05, 1e-9)
            for idx, row in work.iterrows():
                x_max = max(float(row[start_col]), float(row[end_col]))
                ax.text(
                    x_max + pad,
                    idx,
                    _format_number(float(row["_delta"]), delta_fmt, signed=True),
                    va="center",
                    ha="left",
                    fontsize=cfg.theme.tick_size - 1,
                    color=cfg.theme.caption_color,
                )
            ax.set_xlim(right=float(max(work[start_col].max(), work[end_col].max())) + pad * 4.5)

        ax.set_yticks(y_pos)
        ax.set_yticklabels(work[resolved_label].astype(str))
        style_axes(ax, title=title, xlabel=xlabel, ylabel=None, config=cfg)
        ax.yaxis.grid(False)
        # Legend below the axes so it never collides with the title.
        ax.legend(
            loc="upper center",
            bbox_to_anchor=(0.5, -0.1),
            ncol=2,
            frameon=False,
            fontsize=cfg.theme.legend_size,
        )

    return fig, ax


def multi_node_barbell(
    df: pd.DataFrame,
    *,
    label_col: str | None = None,
    period_col: str | None = None,
    value_col: str | None = None,
    period_order: list[str] | None = None,
    label_order: list[str] | None = None,
    period_colors: list[str] | None = None,
    log_scale: bool = False,
    title: str | None = None,
    xlabel: str | None = None,
    legend_title: str = "Period",
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Plot a multi-node horizontal barbell showing trajectory across 3+ time periods.

    Places each period as a progressively darker/larger node along a horizontal track
    per site, FMU, or indicator so readers can see both range and direction of change
    over time in a compact layout.

    Required columns (resolved via ``config.columns`` unless explicitly overridden):
        - ``label_col`` (default key: ``"site_id"``)
        - ``period_col`` (default key: ``"period"``)
        - ``value_col`` (default key: ``"state_value"``)

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    resolved_label = resolve_column(label_col, cfg, "site_id")
    resolved_period = resolve_column(period_col, cfg, "period")
    resolved_val = resolve_column(value_col, cfg, "state_value")
    validate_columns(
        df, [resolved_label, resolved_period, resolved_val], context="multi_node_barbell"
    )

    work = df[[resolved_label, resolved_period, resolved_val]].dropna().copy()
    work[resolved_label] = work[resolved_label].astype(str)
    work[resolved_period] = work[resolved_period].astype(str)
    validate_unique_keys(work, [resolved_label, resolved_period], context="multi_node_barbell")

    periods = (
        list(period_order)
        if period_order is not None
        else ordered_levels(
            work[resolved_period], col=resolved_period, kind="periods", default="sorted", config=cfg
        )
    )
    if label_order is not None:
        labels = list(label_order)
    else:
        latest = work[work[resolved_period] == periods[-1]].set_index(resolved_label)[resolved_val]
        all_labels = work[resolved_label].unique().tolist()
        labels = sorted(all_labels, key=lambda lbl: float(latest.get(lbl, np.inf)))

    # Progressive color ramp from light slate to deep brand accent
    if period_colors is not None:
        colors = list(period_colors)
    else:
        cmap = plt.get_cmap("YlGnBu")
        n_p = max(len(periods), 2)
        colors = [
            plt.matplotlib.colors.to_hex(cmap(0.28 + 0.65 * i / (n_p - 1)))  # type: ignore[attr-defined]
            for i in range(len(periods))
        ]

    sizes = np.linspace(85, 175, max(len(periods), 1))

    with mpl_theme(cfg):
        if ax is None:
            fig_h = max(4.5, 0.55 * len(labels) + 1.6)
            fig, ax = plt.subplots(figsize=figsize or (10.5, fig_h))
        else:
            fig = ax.figure  # type: ignore[assignment]

        label_to_y = {lbl: idx for idx, lbl in enumerate(labels)}

        # Connecting horizontal span for each row
        for lbl, grp in work.groupby(resolved_label):
            if lbl not in label_to_y:
                continue
            y = label_to_y[lbl]
            vals = grp[resolved_val].to_numpy(dtype=float)
            if len(vals) >= 2:
                ax.plot(
                    [float(vals.min()), float(vals.max())],
                    [y, y],
                    color=cfg.theme.spine_color,
                    linewidth=2.4,
                    zorder=2,
                )

        # Progressive period nodes
        handles: list[Line2D] = []
        for p_idx, period in enumerate(periods):
            sub = work[work[resolved_period] == period]
            color = colors[p_idx % len(colors)]
            size = float(sizes[p_idx])
            ys = [label_to_y[lbl] for lbl in sub[resolved_label] if lbl in label_to_y]
            xs = [
                float(val)
                for lbl, val in zip(sub[resolved_label], sub[resolved_val], strict=True)
                if lbl in label_to_y
            ]
            ax.scatter(
                xs,
                ys,
                s=size,
                color=color,
                edgecolors=cfg.theme.text_color,
                linewidths=0.8,
                zorder=4 + p_idx,
            )
            handles.append(
                Line2D(
                    [0],
                    [0],
                    marker="o",
                    color="w",
                    label=period,
                    markerfacecolor=color,
                    markeredgecolor=cfg.theme.text_color,
                    markersize=6.5 + 0.9 * p_idx,
                )
            )

        if log_scale:
            from stplot.theme.mpl import format_log_axis

            format_log_axis(ax, "x")

        ax.set_yticks(range(len(labels)))
        ax.set_yticklabels(labels)
        style_axes(ax, title=title, xlabel=xlabel or resolved_val, ylabel=None, config=cfg)
        ax.yaxis.grid(False)
        ax.legend(
            handles=handles,
            title=legend_title,
            loc="upper left",
            bbox_to_anchor=(1.02, 1.0),
            frameon=False,
            fontsize=cfg.theme.legend_size,
            title_fontsize=cfg.theme.legend_size,
        )

    return fig, ax


def slopegraph(
    df: pd.DataFrame,
    *,
    label_col: str | None = None,
    start_col: str = "Baseline",
    end_col: str = "Current",
    start_label: str | None = None,
    end_label: str | None = None,
    value_fmt: str | None = None,
    higher_is_better: bool = True,
    improve_color: str = "#29b6f6",
    degrade_color: str = "#ff6666",
    neutral_color: str = "#9aa5b1",
    title: str | None = None,
    ylabel: str | None = None,
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Plot a 2-period slopegraph highlighting value and rank shifts between periods.

    Args:
        df: Wide DataFrame with one row per group (e.g., FMU or indicator).
        label_col: Group label column (defaults to ``config.columns["zone"]``).
        start_col: Start/before value column.
        end_col: End/after value column.
        start_label: X-axis label for left column (defaults to ``start_col``).
        end_label: X-axis label for right column (defaults to ``end_col``).
        value_fmt: Format string for numeric callout labels at each end (default: 3
            significant figures, so small concentrations such as 0.011 stay readable).
        higher_is_better: Controls whether positive change is colored as improving or degrading.
        improve_color: Line/node color for improving trajectories.
        degrade_color: Line/node color for degrading trajectories.
        neutral_color: Line/node color when start == end.
        title: Optional chart title.
        ylabel: Optional y-axis label.
        figsize: Optional ``(width, height)`` override when ``ax`` is None.
        ax: Optional existing Matplotlib ``Axes`` to draw onto.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    resolved_label = resolve_column(label_col, cfg, "zone")
    validate_columns(df, [resolved_label, start_col, end_col], context="slopegraph")

    work = df[[resolved_label, start_col, end_col]].dropna().copy()

    with mpl_theme(cfg):
        if ax is None:
            fig, ax = plt.subplots(figsize=figsize or (8.5, 5.8))
        else:
            fig = ax.figure  # type: ignore[assignment]

        for _, row in work.iterrows():
            lbl = str(row[resolved_label])
            y0, y1 = float(row[start_col]), float(row[end_col])
            delta = y1 - y0
            if abs(delta) < 1e-9:
                color = neutral_color
            elif (delta > 0 and higher_is_better) or (delta < 0 and not higher_is_better):
                color = improve_color
            else:
                color = degrade_color

            ax.plot([0, 1], [y0, y1], color=color, linewidth=2.2, zorder=3)
            ax.scatter([0, 1], [y0, y1], color=color, s=65, zorder=4)
            ax.text(
                -0.04,
                y0,
                f"{lbl}  {_format_number(y0, value_fmt)}",
                ha="right",
                va="center",
                fontsize=cfg.theme.tick_size - 0.5,
                color=cfg.theme.text_color,
            )
            ax.text(
                1.04,
                y1,
                f"{_format_number(y1, value_fmt)}  {lbl}",
                ha="left",
                va="center",
                fontsize=cfg.theme.tick_size - 0.5,
                color=cfg.theme.text_color,
            )

        ax.set_xlim(-0.55, 1.55)
        ax.set_xticks([0, 1])
        ax.set_xticklabels(
            [start_label or start_col, end_label or end_col],
            fontsize=cfg.theme.label_size,
            fontweight="bold",
        )
        style_axes(ax, title=title, xlabel=None, ylabel=ylabel, config=cfg)
        ax.grid(False)
        ax.spines["left"].set_visible(False)
        ax.spines["bottom"].set_visible(False)
        ax.tick_params(axis="y", left=False, labelleft=False)
        ax.axvline(0, color=cfg.theme.spine_color, linewidth=1.0, zorder=1)
        ax.axvline(1, color=cfg.theme.spine_color, linewidth=1.0, zorder=1)

    return fig, ax
