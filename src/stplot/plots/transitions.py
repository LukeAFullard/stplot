"""Static matrix templates: grade transition heatmap and monitoring coverage heatmap."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.colors import ListedColormap, to_rgba
from matplotlib.figure import Figure
from matplotlib.patches import Patch, Rectangle

from stplot.config import Config, ensure_config, resolve_column, resolve_label
from stplot.theme.colors import contrast_text_color
from stplot.theme.mpl import mpl_theme
from stplot.transform.ordering import ordered_levels
from stplot.transform.status import counts_results
from stplot.transform.summaries import build_grade_transition_matrix, build_monitoring_coverage


@counts_results
def grade_transition_heatmap(
    df: pd.DataFrame,
    *,
    from_period: str,
    to_period: str,
    site_col: str | None = None,
    period_col: str | None = None,
    band_col: str | None = None,
    indicator_col: str | None = None,
    band_order: list[str] | None = None,
    show_pct: bool = True,
    title: str | None = None,
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """From→to band transition matrix: the static, report-friendly Sankey counterpart.

    Cells count site(-indicator)s by band in ``from_period`` (rows) and ``to_period``
    (columns), via :func:`stplot.transform.build_grade_transition_matrix`. The diagonal
    (no change) is outlined; cells below it are improvements (blue) and above it
    declines (red), assuming bands are ordered best to worst.

    Required columns (config keys): ``site_col`` (``"site_id"``), ``period_col``
    (``"period"``), ``band_col`` (``"state_band"``).

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    matrix = build_grade_transition_matrix(
        df,
        from_period=from_period,
        to_period=to_period,
        site_col=site_col,
        period_col=period_col,
        band_col=band_col,
        indicator_col=indicator_col,
        band_order=band_order,
        config=cfg,
    )
    counts = matrix.to_numpy(dtype=float)
    total = counts.sum()
    n = len(matrix)
    improve = to_rgba(cfg.palettes.get("trend_directions", {}).get("Improving", "#29b6f6"))
    decline = to_rgba(cfg.palettes.get("trend_directions", {}).get("Degrading", "#ff6666"))
    same = to_rgba(cfg.theme.grid_color)

    with mpl_theme(cfg):
        if ax is None:
            fig, ax = plt.subplots(figsize=figsize or (2.0 + 1.05 * n, 1.6 + 0.95 * n))
        else:
            fig = ax.figure  # type: ignore[assignment]
        peak = counts.max() or 1.0
        for i in range(n):
            for j in range(n):
                base = same if i == j else (improve if j < i else decline)
                strength = 0.12 + 0.88 * counts[i, j] / peak if counts[i, j] else 0.0
                face = (*base[:3], strength) if counts[i, j] else (1, 1, 1, 0)
                ax.add_patch(
                    Rectangle((j, n - 1 - i), 1, 1, facecolor=face, edgecolor="#ffffff", lw=1.5)
                )
                if counts[i, j]:
                    label = f"{int(counts[i, j])}"
                    if show_pct and total:
                        label += f"\n{100.0 * counts[i, j] / total:.0f}%"
                    blended = tuple(1 - strength * (1 - c) for c in base[:3])
                    ax.text(
                        j + 0.5,
                        n - 0.5 - i,
                        label,
                        ha="center",
                        va="center",
                        fontsize=cfg.theme.tick_size,
                        fontweight="bold",
                        color=contrast_text_color(blended),
                    )
            ax.add_patch(
                Rectangle((i, n - 1 - i), 1, 1, fill=False, edgecolor=cfg.theme.text_color, lw=1.2)
            )
        bands = [str(b) for b in matrix.index]
        ax.set_xlim(0, n)
        ax.set_ylim(0, n)
        ax.set_xticks(np.arange(n) + 0.5, bands)
        ax.set_yticks(np.arange(n) + 0.5, bands[::-1])
        ax.xaxis.tick_top()
        ax.xaxis.set_label_position("top")
        ax.set_xlabel(f"Band in {to_period}", fontweight="bold")
        ax.set_ylabel(f"Band in {from_period}", fontweight="bold")
        ax.tick_params(length=0)
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.set_aspect("equal")
        ax.grid(False)
        improved = int(np.tril(counts, -1).sum())
        declined = int(np.triu(counts, 1).sum())
        ax.set_title(
            title or "Grade transitions",
            fontsize=cfg.theme.title_size,
            fontweight=cfg.theme.title_weight,
            color=cfg.theme.text_color,
            pad=34,
        )
        ax.text(
            0.0,
            -0.06,
            f"n = {int(total)}  ·  improved {improved}  ·  unchanged {int(np.trace(counts))}"
            f"  ·  declined {declined}",
            transform=ax.transAxes,
            va="top",
            fontsize=cfg.theme.caption_size,
            color=cfg.theme.caption_color,
        )
    return fig, ax


def monitoring_coverage_heatmap(
    df: pd.DataFrame,
    *,
    site_col: str | None = None,
    indicator_col: str | None = None,
    filter_col: str | None = None,
    palette: dict[str, str] | None = None,
    max_sites: int | None = 60,
    title: str | None = None,
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Site × indicator grid showing Full / Preliminary / Missing results.

    Visualises :func:`stplot.transform.build_monitoring_coverage` (the cell-level view
    of ``build_data_sufficiency_table``). Filter to one period first.

    Required columns (config keys): ``site_col`` (``"site_id"``), ``indicator_col``
    (``"indicator"``); ``filter_col`` (``"filter_ok"``) is optional.

    Args:
        palette: Colours for ``Full``, ``Preliminary`` and ``Missing`` (defaults to the
            ``"coverage"`` palette when configured, else accent / amber / light grey).
        max_sites: Refuse to draw more site rows than this (split by FMU instead).

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "site_id")
    r_ind = resolve_column(indicator_col, cfg, "indicator")
    cov = build_monitoring_coverage(
        df, site_col=r_site, indicator_col=r_ind, filter_col=filter_col, config=cfg
    )
    sites = ordered_levels(cov[r_site], col=r_site, kind="sites", data=df, config=cfg)
    inds = ordered_levels(cov[r_ind], col=r_ind, kind="indicators", config=cfg)
    if max_sites is not None and len(sites) > max_sites:
        raise ValueError(
            f"monitoring_coverage_heatmap: {len(sites)} sites exceeds max_sites={max_sites}; "
            "filter to one FMU or use small_multiples."
        )
    states = ["Full", "Preliminary", "Missing"]
    pal = {
        "Full": cfg.theme.accent_color,
        "Preliminary": cfg.palettes.get("state_bands", {}).get("D", "#ffa726"),
        "Missing": "#eceff1",
        **cfg.palettes.get("coverage", {}),
        **(palette or {}),
    }
    grid = (
        cov.assign(_code=cov["Coverage"].map({s: i for i, s in enumerate(states)}))
        .pivot(index=r_site, columns=r_ind, values="_code")
        .reindex(index=sites, columns=inds)
    )

    with mpl_theme(cfg):
        if ax is None:
            fig, ax = plt.subplots(
                figsize=figsize or (2.6 + 0.9 * len(inds), 1.8 + 0.3 * len(sites))
            )
        else:
            fig = ax.figure  # type: ignore[assignment]
        cmap = ListedColormap([pal[s] for s in states])
        ax.pcolormesh(
            grid.to_numpy(dtype=float),
            cmap=cmap,
            vmin=-0.5,
            vmax=2.5,
            edgecolors="#ffffff",
            linewidth=1.2,
        )
        ax.set_xticks(
            np.arange(len(inds)) + 0.5,
            [resolve_label(str(i), cfg) for i in inds],
            rotation=35,
            ha="right",
            rotation_mode="anchor",
        )
        ax.set_yticks(np.arange(len(sites)) + 0.5, [resolve_label(str(s), cfg) for s in sites])
        ax.invert_yaxis()
        ax.grid(False)
        ax.tick_params(length=0)
        for spine in ax.spines.values():
            spine.set_visible(False)
        counts = cov["Coverage"].value_counts()
        ax.legend(
            handles=[
                Patch(
                    facecolor=pal[s],
                    edgecolor=cfg.theme.spine_color,
                    label=f"{s} ({int(counts.get(s, 0))})",
                )
                for s in states
            ],
            loc="upper left",
            bbox_to_anchor=(1.01, 1.0),
            frameon=False,
            fontsize=cfg.theme.legend_size,
        )
        ax.set_title(
            title or "Monitoring coverage",
            fontsize=cfg.theme.title_size,
            fontweight=cfg.theme.title_weight,
            color=cfg.theme.text_color,
            loc="left",
        )
    return fig, ax
