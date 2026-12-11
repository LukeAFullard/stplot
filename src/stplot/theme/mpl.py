"""Matplotlib and Seaborn theme adapters."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
from matplotlib.axes import Axes

from stplot.config import Config, column_display_label, ensure_config

_FONT_CACHE: dict[str, list[str]] = {}

# Print width of a report figure (160 mm: an A4 page less its margins), and the space above
# the plot that :func:`figure_header` takes for the title and its legend line.
REPORT_FIGURE_WIDTH_IN = 160 / 25.4
HEADER_HEIGHT_IN = 0.85


def font_stack(family: str) -> list[str]:
    """Installed fonts from a comma-separated font list (``"Calibri, Carlito, Arial"``),
    in order, so Matplotlib never warns about a missing font. Falls back to
    ``"DejaVu Sans"`` (bundled with Matplotlib) when none is installed."""
    if family not in _FONT_CACHE:
        from matplotlib import font_manager

        names = [f.strip().strip("'\"") for f in str(family).split(",") if f.strip()]
        have = {f.name.lower() for f in font_manager.fontManager.ttflist}
        generic = {"sans-serif", "serif", "monospace", "cursive", "fantasy"}
        found = [n for n in names if n.lower() in have or n.lower() in generic]
        _FONT_CACHE[family] = found or ["DejaVu Sans"]
    return _FONT_CACHE[family]


def build_mpl_rcparams(config: str | Path | Config | None = None) -> dict[str, Any]:
    """Translate ``config.theme`` tokens into a Matplotlib ``rcParams`` dictionary."""
    cfg = ensure_config(config)
    t = cfg.theme
    extra: dict[str, Any] = {}
    if t.color_cycle:
        from cycler import cycler

        extra["axes.prop_cycle"] = cycler(color=list(t.color_cycle))
    return {
        **extra,
        "font.family": font_stack(t.font_family),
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
    # Raw column names (set explicitly, or automatically by pandas/seaborn) are replaced with
    # readable titles, e.g. "Freshwater.Management.Unit.FMU" -> "FMU".
    x_text = xlabel if xlabel is not None else ax.get_xlabel()
    y_text = ylabel if ylabel is not None else ax.get_ylabel()
    if xlabel is not None or x_text:
        ax.set_xlabel(column_display_label(x_text, cfg), fontsize=t.label_size, color=t.text_color)
    if ylabel is not None or y_text:
        ax.set_ylabel(column_display_label(y_text, cfg), fontsize=t.label_size, color=t.text_color)
    legend = ax.get_legend()
    if legend is not None and legend.get_title().get_text():
        legend.set_title(column_display_label(legend.get_title().get_text(), cfg))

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


def format_log_value(val: float, _pos: int | None = None) -> str:
    """Format a positive log-axis tick value as a clean human-readable number.

    Examples:
      - ``0.001`` -> ``"0.001"``
      - ``0.01`` -> ``"0.01"``
      - ``1.0`` -> ``"1"``
      - ``100.0`` -> ``"100"``
      - ``1000.0`` -> ``"1,000"``
      - ``10000.0`` -> ``"10,000"``
    """
    import math

    if val <= 0 or math.isnan(val):
        return ""
    if val >= 1000:
        if abs(val - round(val)) < 1e-6:
            return f"{int(round(val)):,}"
        return f"{val:,.2g}"
    if val >= 1:
        if abs(val - round(val)) < 1e-6:
            return f"{int(round(val))}"
        return f"{val:g}"
    # Sub-1 values: avoid scientific notation down to 1e-5
    if val >= 1e-5:
        formatted = f"{val:.6f}".rstrip("0").rstrip(".")
        return formatted
    return f"{val:.1e}"


def _short_span_minor_formatter(axis_obj: Any) -> Any:
    """Minor-tick formatter that only labels when the axis spans too few decades.

    A log axis covering less than ~1.3 decades shows at most one labelled major tick,
    so the reader cannot read values. Evaluated at draw time from the current view:
    below 0.6 decades every minor tick (2..9) is labelled, below 1.3 decades only 2 and 5.
    """
    import math

    def _fmt(val: float, _pos: int | None = None) -> str:
        lo, hi = sorted(axis_obj.get_view_interval())
        if lo <= 0 or val <= 0:
            return ""
        span = math.log10(hi / lo)
        if span >= 1.3:
            return ""
        mantissa = round(val / 10 ** math.floor(math.log10(val) + 1e-9), 6)
        if span < 0.6 or mantissa in (2.0, 5.0):
            return format_log_value(val)
        return ""

    return _fmt


def format_log_axis(
    ax: Axes,
    axis: str = "y",
    *,
    show_minor_ticks: bool = True,
    show_minor_grid: bool = False,
    style: str = "plain",
) -> Axes:
    """Apply clean, publication-ready base-10 logarithmic scaling and tick labels to an Axes.

    Replaces scientific ``10^x`` / ``1e-03`` Matplotlib defaults with clean plain numbers
    (``0.001``, ``0.01``, ``0.1``, ``1``, ``10``, ``100``, ``1,000``) plus crisp unlabeled
    minor log ticks at 2–9× decades.

    Args:
        ax: Target Matplotlib Axes.
        axis: ``"x"``, ``"y"``, or ``"both"``.
        show_minor_ticks: If True (default), display unlabeled minor log ticks at 2..9.
        show_minor_grid: If True, draw subtle dotted minor gridlines.
        style: ``"plain"`` (default, human-readable numbers) or ``"scientific"``.

    Returns:
        The styled Axes.
    """
    import numpy as np
    from matplotlib.ticker import FuncFormatter, LogLocator, NullFormatter

    targets = ["x", "y"] if axis == "both" else [axis.lower()]
    for target in targets:
        if target == "x":
            ax.set_xscale("log")
            ax_obj = ax.xaxis
        elif target == "y":
            ax.set_yscale("log")
            ax_obj = ax.yaxis
        else:
            raise ValueError(f"format_log_axis: axis must be 'x', 'y', or 'both', got '{axis}'.")

        ax_obj.set_major_locator(LogLocator(base=10.0, numticks=12))
        if style == "plain":
            ax_obj.set_major_formatter(FuncFormatter(format_log_value))

        if show_minor_ticks:
            ax_obj.set_minor_locator(LogLocator(base=10.0, subs=np.arange(2, 10), numticks=100))
            ax_obj.set_minor_formatter(FuncFormatter(_short_span_minor_formatter(ax_obj)))
            if show_minor_grid:
                ax.grid(True, which="minor", axis=target, linestyle=":", linewidth=0.4, alpha=0.45)
        else:
            ax_obj.set_minor_formatter(NullFormatter())
            ax.tick_params(axis=target, which="minor", length=0)

    return ax


def figure_header(
    fig: Any,
    title: str,
    handles: list | None = None,
    *,
    labels: list[str] | None = None,
    ncol: int | None = None,
    handler_map: dict | None = None,
    legend_size: float | None = None,
    config: str | Path | Config | None = None,
) -> None:
    """Title at the top left of a figure with its legend on the line below, both above the
    plot area (leave :data:`HEADER_HEIGHT_IN` free at the top with ``subplots_adjust``).
    Used by the multi-panel report figures (donut grids, discharge charts)."""
    cfg = ensure_config(config)
    t = cfg.theme
    h = fig.get_figheight()
    fig.text(
        0.0,
        1 - 0.04 / h,
        title,
        ha="left",
        va="top",
        fontsize=t.title_size,
        fontweight=t.title_weight,
        color=t.text_color,
    )
    if not handles:
        return
    kw: dict[str, Any] = {"handles": handles}
    if labels is not None:
        kw["labels"] = labels
    if handler_map is not None:
        kw["handler_map"] = handler_map
    fig.legend(
        loc="upper left",
        bbox_to_anchor=(0.0, 1 - 0.38 / h),
        ncol=ncol or len(handles),
        frameon=False,
        fontsize=legend_size or t.legend_size,
        handlelength=1.2,
        handletextpad=0.4,
        columnspacing=1.3,
        borderaxespad=0,
        borderpad=0,
        **kw,
    )
