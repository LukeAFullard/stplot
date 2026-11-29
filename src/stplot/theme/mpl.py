"""Matplotlib and Seaborn theme adapters."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
from matplotlib.axes import Axes

from stplot.config import Config, ensure_config


def build_mpl_rcparams(config: str | Path | Config | None = None) -> dict[str, Any]:
    """Translate ``config.theme`` tokens into a Matplotlib ``rcParams`` dictionary."""
    cfg = ensure_config(config)
    t = cfg.theme
    return {
        "font.family": t.font_family,
        "axes.titlesize": t.title_size,
        "axes.labelsize": t.label_size,
        "xtick.labelsize": t.tick_size,
        "ytick.labelsize": t.tick_size,
        "legend.fontsize": t.legend_size,
        "figure.dpi": t.figure_dpi,
        "figure.figsize": t.default_figsize,
        "figure.facecolor": t.background_color,
        "axes.facecolor": t.axes_facecolor,
        "axes.edgecolor": t.spine_color,
        "axes.labelcolor": t.text_color,
        "text.color": t.text_color,
        "xtick.color": t.text_color,
        "ytick.color": t.text_color,
        "grid.color": t.grid_color,
        "grid.linewidth": t.grid_width,
        "axes.grid": t.show_grid,
        "axes.axisbelow": True,
    }


def apply_mpl_theme(config: str | Path | Config | None = None) -> None:
    """Apply the stplot theme globally to Matplotlib ``rcParams``."""
    plt.rcParams.update(build_mpl_rcparams(config))


@contextmanager
def mpl_theme(config: str | Path | Config | None = None) -> Iterator[Config]:
    """Context manager that temporarily applies stplot's Matplotlib theme."""
    cfg = ensure_config(config)
    with plt.rc_context(build_mpl_rcparams(cfg)):
        yield cfg


def style_axes(
    ax: Axes,
    *,
    title: str | None = None,
    xlabel: str | None = None,
    ylabel: str | None = None,
    config: str | Path | Config | None = None,
) -> Axes:
    """Apply consistent axis labels, title, grid, and spine styling to a Matplotlib Axes."""
    cfg = ensure_config(config)
    t = cfg.theme

    ax.set_facecolor(t.axes_facecolor)

    if title is not None:
        ax.set_title(
            title,
            fontsize=t.title_size,
            color=t.text_color,
            fontweight=t.title_weight,
            pad=10,
        )
    if xlabel is not None:
        ax.set_xlabel(xlabel, fontsize=t.label_size, color=t.text_color)
    if ylabel is not None:
        ax.set_ylabel(ylabel, fontsize=t.label_size, color=t.text_color)

    if t.despine:
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color(t.spine_color)

    if t.show_grid:
        ax.grid(True, color=t.grid_color, linestyle="-", linewidth=t.grid_width, alpha=0.9)
    else:
        ax.grid(False)

    ax.set_axisbelow(True)
    return ax
