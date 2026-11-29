"""Horizons One Plan Pass/Fail compliance bar chart template."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from stplot.config import Config, ensure_config, resolve_column, resolve_palette
from stplot.theme.mpl import mpl_theme, style_axes
from stplot.transform.columns import validate_columns
from stplot.transform.filters import derive_pass_fail


def pass_fail_bar(
    df: pd.DataFrame,
    *,
    group_col: str | None = None,
    result_col: str | None = None,
    pass_label: str = "Pass",
    fail_label: str = "Fail",
    min_label_pct: float = 4.0,
    show_n: bool = True,
    palette: dict[str, str] | None = None,
    title: str | None = None,
    subtitle: str | None = None,
    xlabel: str | None = "Variable and statistic type",
    ylabel: str | None = "Proportion of sites",
    legend_title: str | None = "Site result",
    x_rotation: float = 40.0,
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Plot a 100% stacked vertical Pass/Fail bar chart by variable or criteria.

    Matches the Horizons One Plan reporting style with ``n = XX`` totals above each bar,
    white bold percentage labels inside segments, a title + subtitle header, and a
    centered horizontal legend above the plot.

    Required columns (resolved via ``config.columns`` unless explicitly overridden):
        - ``group_col`` (default key: ``"attribute_label"`` if present, else ``"attribute"``)
        - ``result_col`` (default key: ``"state_band"``; boolean columns are automatically
          mapped to ``Pass`` / ``Fail`` via :func:`stplot.transform.derive_pass_fail`)

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config if config is not None else "horizons_one_plan")

    if group_col is not None:
        resolved_group = group_col
    elif "attribute_label" in cfg.columns and cfg.columns["attribute_label"] in df.columns:
        resolved_group = cfg.columns["attribute_label"]
    else:
        resolved_group = resolve_column(None, cfg, "attribute")

    resolved_result = resolve_column(result_col, cfg, "state_band")
    validate_columns(df, [resolved_group, resolved_result], context="pass_fail_bar")

    work = df.copy()
    if pd.api.types.is_bool_dtype(work[resolved_result]):
        work = derive_pass_fail(
            work,
            passes_col=resolved_result,
            out_col="_stplot_result",
            pass_label=pass_label,
            fail_label=fail_label,
            include_insufficient=False,
            config=cfg,
        )
        cat_col = "_stplot_result"
    else:
        cat_col = resolved_result

    work = work[work[cat_col].isin([pass_label, fail_label])]
    counts = pd.crosstab(work[resolved_group], work[cat_col])
    for col_name in (pass_label, fail_label):
        if col_name not in counts.columns:
            counts[col_name] = 0
    counts = counts[[pass_label, fail_label]]

    totals = counts.sum(axis=1)
    pcts = counts.div(totals.replace(0, pd.NA), axis=0).mul(100.0).fillna(0.0)

    resolved_palette = resolve_palette(palette, cfg, "state_bands")
    colors = [
        resolved_palette.get(pass_label, "#2e8b57"),
        resolved_palette.get(fail_label, "#d95f59"),
    ]

    with mpl_theme(cfg):
        if ax is None:
            fig, ax = plt.subplots(figsize=figsize or (12.0, 6.2))
        else:
            fig = ax.figure  # type: ignore[assignment]

        x_positions = range(len(pcts.index))
        pass_vals = pcts[pass_label].to_numpy()
        fail_vals = pcts[fail_label].to_numpy()

        ax.bar(
            x_positions,
            pass_vals,
            color=colors[0],
            width=0.72,
            edgecolor=cfg.theme.background_color,
            linewidth=0.8,
            label=pass_label,
        )
        ax.bar(
            x_positions,
            fail_vals,
            bottom=pass_vals,
            color=colors[1],
            width=0.72,
            edgecolor=cfg.theme.background_color,
            linewidth=0.8,
            label=fail_label,
        )

        # In-bar percentage labels and top n = XX annotations
        for idx, (p_val, f_val, n_total) in enumerate(
            zip(pass_vals, fail_vals, totals.to_numpy(), strict=True)
        ):
            if p_val >= min_label_pct:
                ax.text(
                    idx,
                    p_val / 2.0,
                    f"{p_val:.0f}%",
                    ha="center",
                    va="center",
                    color="#ffffff",
                    fontsize=max(cfg.theme.tick_size - 1, 8),
                    fontweight="bold",
                )
            if f_val >= min_label_pct:
                ax.text(
                    idx,
                    p_val + f_val / 2.0,
                    f"{f_val:.0f}%",
                    ha="center",
                    va="center",
                    color="#ffffff",
                    fontsize=max(cfg.theme.tick_size - 1, 8),
                    fontweight="bold",
                )
            if show_n:
                ax.text(
                    idx,
                    102.0,
                    f"n = {int(n_total)}",
                    ha="center",
                    va="bottom",
                    color=cfg.theme.text_color,
                    fontsize=max(cfg.theme.tick_size - 1, 8),
                )

        ax.set_xticks(list(x_positions))
        ax.set_xticklabels(
            [str(label) for label in pcts.index],
            rotation=x_rotation,
            ha="right" if x_rotation else "center",
        )
        ax.set_ylim(0, 108 if show_n else 102)
        ax.set_yticks(range(0, 101, 10))
        ax.yaxis.set_major_formatter(mtick.PercentFormatter(xmax=100, decimals=0))

        style_axes(ax, title=None, xlabel=xlabel, ylabel=ylabel, config=cfg)
        ax.xaxis.grid(False)

        ax.legend(
            title=legend_title,
            loc="upper center",
            bbox_to_anchor=(0.5, 1.15),
            ncol=2,
            frameon=False,
            fontsize=cfg.theme.legend_size,
            title_fontsize=cfg.theme.legend_size,
        )

        if title or subtitle:
            if title:
                ax.text(
                    0.5,
                    1.24 if subtitle else 1.19,
                    title,
                    transform=ax.transAxes,
                    ha="center",
                    va="bottom",
                    fontsize=cfg.theme.title_size,
                    color=cfg.theme.text_color,
                    fontweight="semibold",
                )
            if subtitle:
                ax.text(
                    0.5,
                    1.18,
                    subtitle,
                    transform=ax.transAxes,
                    ha="center",
                    va="bottom",
                    fontsize=cfg.theme.subtitle_size,
                    color=cfg.theme.text_color,
                )

    return fig, ax
