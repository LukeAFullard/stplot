"""Small-multiples (facet) helper: repeat any ``ax=``-aware template once per category."""

from __future__ import annotations

import inspect
import math
from collections.abc import Callable
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from stplot.config import Config, ensure_config, resolve_column, resolve_label
from stplot.theme.mpl import mpl_theme
from stplot.transform.columns import validate_columns
from stplot.transform.ordering import ordered_levels


def small_multiples(
    df: pd.DataFrame,
    plot_fn: Callable[..., Any] | str,
    *,
    facet_col: str | None = None,
    facet_order: list[str] | None = None,
    ncols: int = 3,
    panel_size: tuple[float, float] = (4.6, 3.6),
    title: str | None = None,
    shared_legend: bool = True,
    max_panels: int = 24,
    config: str | Path | Config | None = None,
    **plot_kwargs: Any,
) -> tuple[Figure, np.ndarray]:
    """Draw one panel of a Matplotlib template per value of ``facet_col`` on a shared grid.

    Turns any template that accepts ``ax=`` (e.g. ``state_band_bar``, ``trend_diverging_bar``,
    ``beeswarm_nof_plot``) into a consistent small-multiples figure, typically one panel per
    indicator, so a whole report section is a single call.

    Args:
        df: Input DataFrame holding every facet's rows.
        plot_fn: A ``stplot.plots`` function (or its name) that accepts ``ax=``.
        facet_col: Column whose values become panels (default key: ``"indicator"``).
        facet_order: Optional explicit panel order (others are dropped); default is the
            order of first appearance.
        ncols: Panels per row.
        panel_size: ``(width, height)`` in inches per panel.
        title: Optional overall figure title.
        shared_legend: If True, panel legends are removed and the first panel's legend is
            shown once below the grid.
        max_panels: Refuse to draw more panels than this (guards unreadable figures).
        config: Optional Config object, preset name, or path to YAML/TOML config.
        **plot_kwargs: Passed to ``plot_fn`` for every panel (e.g. ``group_col=...``).

    Returns:
        Tuple of ``(fig, axes)`` where ``axes`` is a 2-D array; unused cells are hidden.

    Raises:
        ValueError: If ``plot_fn`` does not accept ``ax``, there are no facet values, or
            there are more than ``max_panels``. Errors from a panel are re-raised naming
            the facet value.
    """
    cfg = ensure_config(config)
    if isinstance(plot_fn, str):
        import stplot.plots as _plots

        if not hasattr(_plots, plot_fn):
            raise ValueError(f"small_multiples: unknown plot template {plot_fn!r}.")
        plot_fn = getattr(_plots, plot_fn)
    params = inspect.signature(plot_fn).parameters
    fn_name = getattr(plot_fn, "__name__", repr(plot_fn))
    if "ax" not in params:
        raise ValueError(
            f"small_multiples: {fn_name} does not accept ax=, so it cannot be drawn as a panel."
        )
    if ncols < 1:
        raise ValueError(f"small_multiples: ncols must be >= 1, got {ncols}.")

    resolved_facet = resolve_column(facet_col, cfg, "indicator")
    validate_columns(df, [resolved_facet], context="small_multiples")

    present = ordered_levels(
        df[resolved_facet].dropna().astype(str), col=resolved_facet, data=df, config=cfg
    )
    facets = [f for f in facet_order if f in present] if facet_order is not None else present
    if not facets:
        raise ValueError(f"small_multiples: no values to facet on in column {resolved_facet!r}.")
    if len(facets) > max_panels:
        raise ValueError(
            f"small_multiples: {len(facets)} panels exceeds max_panels={max_panels}. "
            "Filter the data or pass facet_order= / a larger max_panels."
        )

    n = len(facets)
    ncols = min(ncols, n)
    nrows = math.ceil(n / ncols)
    keys = df[resolved_facet].astype(str)

    with mpl_theme(cfg):
        fig, axes = plt.subplots(
            nrows,
            ncols,
            figsize=(panel_size[0] * ncols, panel_size[1] * nrows + (0.6 if title else 0.0)),
            squeeze=False,
        )
        flat: list[Axes] = list(axes.ravel())
        legend_entries: dict[str, Any] = {}  # label -> handle, union over all panels
        legend_title: str | None = None
        for ax, facet in zip(flat, facets, strict=False):
            kw = dict(plot_kwargs)
            if "config" in params:
                kw["config"] = cfg
            if "title" in params and "title" not in plot_kwargs:
                kw["title"] = resolve_label(facet, cfg)
            try:
                plot_fn(df[keys == facet], ax=ax, **kw)
            except Exception as exc:
                plt.close(fig)
                raise ValueError(
                    f"small_multiples: panel {facet!r} ({fn_name}) failed: {exc}"
                ) from exc
            if "title" not in params:
                ax.set_title(resolve_label(facet, cfg), loc="left", fontweight="bold")
            leg = ax.get_legend()
            if shared_legend and leg is not None:
                for handle, text in zip(leg.legend_handles, leg.get_texts(), strict=False):
                    legend_entries.setdefault(text.get_text(), handle)
                legend_title = legend_title or leg.get_title().get_text() or None
                leg.remove()
        for ax in flat[n:]:
            ax.set_visible(False)

        bottom = 0.0
        if legend_entries:
            labels = _canonical_order(list(legend_entries), cfg)
            fig.legend(
                [legend_entries[lbl] for lbl in labels],
                labels,
                title=legend_title,
                loc="lower center",
                ncol=min(len(labels), 8),
                frameon=False,
                fontsize=cfg.theme.legend_size,
                title_fontsize=cfg.theme.legend_size,
            )
            bottom = 0.7 / fig.get_size_inches()[1]
        if title:
            fig.suptitle(
                title,
                fontsize=cfg.theme.title_size + 1,
                fontweight=cfg.theme.title_weight,
                color=cfg.theme.text_color,
            )
        fig.tight_layout(rect=(0.0, bottom, 1.0, 1.0))

    return fig, axes


def _canonical_order(labels: list[str], cfg: Config) -> list[str]:
    """Order legend labels by the first configured category order that covers them.

    Labels may carry a prefix such as ``"Grade A"``; the last word is matched then.
    """

    def _key(label: str, known: set[str]) -> str | None:
        if label in known:
            return label
        tail = label.split()[-1] if label.split() else label
        return tail if tail in known else None

    for order in cfg.category_orders.values():
        known_list = [str(c) for c in order]
        known = set(known_list)
        keys = {lbl: _key(lbl, known) for lbl in labels}
        if all(k is not None for k in keys.values()):
            rank = {c: i for i, c in enumerate(known_list)}
            return sorted(labels, key=lambda lbl: rank[keys[lbl]])
    return labels
