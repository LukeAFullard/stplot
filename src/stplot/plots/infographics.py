"""Publication-ready infographic templates for public, councillor, and report summaries."""

from __future__ import annotations

import math
import textwrap
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.gridspec import GridSpec
from matplotlib.patches import FancyBboxPatch, Wedge

from stplot.config import (
    Config,
    ensure_config,
    resolve_category_order,
    resolve_column,
    resolve_label,
    resolve_palette,
)
from stplot.plots.maps import publication_map
from stplot.theme.colors import contrast_text_color as _contrast_text
from stplot.theme.mpl import mpl_theme
from stplot.transform.columns import validate_columns, validate_unique_keys
from stplot.transform.filters import (
    derive_trend_direction_3level,
    resolve_trend_direction_column,
)
from stplot.transform.ordering import ordered_levels
from stplot.transform.status import counts_results


@counts_results
def catchment_profile_infographic(
    df: pd.DataFrame,
    *,
    site_col: str | None = None,
    order_col: str = "Site.Order.in.catchment.(Report)",
    band_col: str | None = None,
    value_col: str | None = None,
    value_unit: str = "",
    palette: dict[str, str] | None = None,
    title: str = "Mountains-to-Sea Catchment Profile",
    subtitle: str | None = None,
    upstream_label: str = "Headwaters",
    downstream_label: str = "Coast / Estuary",
    figsize: tuple[float, float] | None = None,
    max_sites: int = 30,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Plot a Mountains-to-Sea river continuum profile ordered from headwaters to coast.

    Displays sites sequentially along a flowing river ribbon colored by NPS-FM NOF Grade,
    with alternating above/below callouts showing site name and optional numeric value.
    Meant for the sites of one river and one indicator: more than ``max_sites`` rows
    raise a ``ValueError`` (the figure grows with every site).

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    resolved_site = resolve_column(site_col, cfg, "site_id")
    resolved_band = resolve_column(band_col, cfg, "state_band")
    validate_columns(df, [resolved_site, resolved_band], context="catchment_profile_infographic")

    work = df.copy()
    if order_col in work.columns:
        work["_ord"] = pd.to_numeric(work[order_col], errors="coerce")
        work = work.sort_values(by="_ord", kind="stable").reset_index(drop=True)
    else:
        work = work.reset_index(drop=True)

    resolved_pal = resolve_palette(palette, cfg, "state_bands")
    n = len(work)
    if n == 0:
        raise ValueError("catchment_profile_infographic: Input DataFrame is empty.")
    if n > max_sites:
        raise ValueError(
            f"catchment_profile_infographic: {n} rows, but the profile shows one river's "
            f"sites (at most max_sites={max_sites}). Filter to one river and one indicator "
            "and period first."
        )

    with mpl_theme(cfg):
        if ax is None:
            fig_w = max(11.0, 1.35 * n + 2.0)
            fig, ax = plt.subplots(figsize=figsize or (fig_w, 5.4))
        else:
            fig = ax.figure  # type: ignore[assignment]

        ax.set_facecolor(cfg.theme.background_color)
        xs = np.linspace(0.8, max(n - 0.2, 1.8), n)
        x_smooth = np.linspace(xs[0] - 0.55, xs[-1] + 0.55, 300)
        y_smooth = 0.22 * np.sin(np.linspace(0, 2.2 * np.pi, 300))

        # Flowing river ribbon (outer soft halo + inner river blue)
        ax.plot(x_smooth, y_smooth, color="#d6eef8", linewidth=22, solid_capstyle="round", zorder=1)
        ax.plot(x_smooth, y_smooth, color="#7ec8e3", linewidth=10, solid_capstyle="round", zorder=2)

        # Flow direction arrows along ribbon
        ax.annotate(
            "",
            xy=(x_smooth[-1] + 0.15, y_smooth[-1]),
            xytext=(x_smooth[-1] - 0.25, y_smooth[-1]),
            arrowprops={"arrowstyle": "-|>", "color": "#0077a3", "lw": 2.4},
            zorder=3,
        )

        ax.text(
            x_smooth[0],
            -1.08,
            f"◀ {upstream_label}",
            ha="left",
            va="center",
            fontsize=cfg.theme.caption_size,
            fontweight="bold",
            color="#0077a3",
        )
        ax.text(
            x_smooth[-1],
            -1.08,
            f"{downstream_label} ▶",
            ha="right",
            va="center",
            fontsize=cfg.theme.caption_size,
            fontweight="bold",
            color="#0077a3",
        )

        # Site milestone nodes and alternating callouts
        for idx, row in work.iterrows():
            x = float(xs[idx])
            y = float(np.interp(x, x_smooth, y_smooth))
            band = str(row[resolved_band])
            color = resolved_pal.get(band, "#bdbdbd")
            site_name = resolve_label(str(row[resolved_site]), cfg)

            ax.scatter(
                x,
                y,
                s=520,
                color=color,
                edgecolors="#1e2a38",
                linewidths=1.6,
                zorder=5,
            )
            ax.text(
                x,
                y,
                band,
                ha="center",
                va="center",
                fontsize=11,
                fontweight="bold",
                color=_contrast_text(color),
                zorder=6,
            )

            above = idx % 2 == 0
            y_label = y + 0.62 if above else y - 0.62
            ax.plot(
                [x, x],
                [y + (0.14 if above else -0.14), y_label - (0.08 if above else -0.08)],
                color=cfg.theme.spine_color,
                linewidth=1.1,
                linestyle="--",
                zorder=3,
            )

            wrapped = "\n".join(textwrap.wrap(site_name, width=18))
            if value_col and value_col in work.columns and pd.notna(row[value_col]):
                val_txt = f"{float(row[value_col]):.3g}"
                if value_unit:
                    val_txt = f"{val_txt} {value_unit}"
                wrapped = f"{wrapped}\n({val_txt})"

            ax.text(
                x,
                y_label,
                wrapped,
                ha="center",
                va="bottom" if above else "top",
                fontsize=cfg.theme.caption_size,
                color=cfg.theme.text_color,
                fontweight="bold" if idx in {0, n - 1} else "normal",
                zorder=6,
            )

        ax.set_xlim(x_smooth[0] - 0.35, x_smooth[-1] + 0.45)
        ax.set_ylim(-1.35, 1.35)
        ax.axis("off")

        fig.suptitle(
            title,
            fontsize=cfg.theme.title_size + 1,
            fontweight=cfg.theme.title_weight,
            color=cfg.theme.text_color,
            y=0.97,
        )
        if subtitle:
            fig.text(
                0.5,
                0.90,
                subtitle,
                ha="center",
                va="top",
                fontsize=cfg.theme.subtitle_size,
                color=cfg.theme.caption_color,
            )

    return fig, ax


@counts_results
def site_report_card(
    df: pd.DataFrame,
    *,
    site_name: str,
    fmu_name: str | None = None,
    period: str | None = None,
    indicator_col: str | None = None,
    band_col: str | None = None,
    trend_col: str | None = None,
    value_col: str | None = None,
    palette: dict[str, str] | None = None,
    trend_palette: dict[str, str] | None = None,
    figsize: tuple[float, float] | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Render a LAWA-style single-site report card with NOF Grade badges and trend pills.

    Args:
        df: DataFrame with one row per indicator for the target site.
        site_name: Site display title shown in the header banner.
        fmu_name: Optional FMU / catchment subtitle.
        period: Optional reporting period label (e.g., ``"2021–2025"``).
        indicator_col: Indicator column override (defaults to ``config.columns["indicator"]``).
        band_col: State band column override (defaults to ``config.columns["state_band"]``).
        trend_col: Optional trend direction column (``Improving`` / ``Indeterminate`` /
            ``Degrading``).
        value_col: Optional numeric metric value shown beneath each badge.
        palette: Optional state band color mapping override.
        trend_palette: Optional trend direction color mapping override.
        figsize: Optional ``(width, height)`` override.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    resolved_ind = resolve_column(indicator_col, cfg, "indicator")
    resolved_band = resolve_column(band_col, cfg, "state_band")
    validate_columns(df, [resolved_ind, resolved_band], context="site_report_card")
    validate_unique_keys(
        df,
        [resolved_ind],
        context="site_report_card",
        hint="Filter to a single site and period (one row per indicator) before plotting.",
    )

    state_pal = resolve_palette(palette, cfg, "state_bands")
    tr_pal = resolve_palette(trend_palette, cfg, "trend_directions")

    work = df.copy().reset_index(drop=True)
    n = len(work)
    if n == 0:
        raise ValueError("site_report_card: Input DataFrame is empty.")

    trend_symbols = {"Improving": "↗", "Indeterminate": "→", "Degrading": "↘"}
    if trend_col is not None and trend_col in work.columns:
        # Raw IPCC/LWP likelihoods ("Very likely improving", "Likely increasing", ...)
        # collapse to Improving / Indeterminate / Degrading so pills use the trend palette.
        work, trend_col = resolve_trend_direction_column(
            work,
            direction_col=trend_col,
            auto_derive_direction=True,
            config=cfg,
            context="site_report_card",
        )

    with mpl_theme(cfg):
        fig_w = max(9.0, 2.05 * n + 0.8)
        fig, ax = plt.subplots(figsize=figsize or (fig_w, 4.3))
        fig.patch.set_facecolor(cfg.theme.background_color)
        ax.set_xlim(0, n)
        ax.set_ylim(0, 1.0)
        ax.axis("off")

        # Top branded header banner
        banner = FancyBboxPatch(
            (0.08, 0.76),
            n - 0.16,
            0.20,
            boxstyle="round,pad=0.02,rounding_size=0.04",
            facecolor="#263742",
            edgecolor="none",
        )
        ax.add_patch(banner)
        ax.text(
            0.24,
            0.885,
            resolve_label(site_name, cfg),
            ha="left",
            va="center",
            fontsize=cfg.theme.title_size + 1,
            fontweight="bold",
            color="#ffffff",
        )
        meta_parts = [p for p in (fmu_name, period) if p]
        if meta_parts:
            ax.text(
                0.24,
                0.805,
                "   |   ".join(resolve_label(p, cfg) for p in meta_parts),
                ha="left",
                va="center",
                fontsize=cfg.theme.caption_size + 0.5,
                color="#cfd8dc",
            )

        # Indicator badge cards
        for idx, row in work.iterrows():
            cx = idx + 0.5
            card = FancyBboxPatch(
                (idx + 0.08, 0.06),
                0.84,
                0.63,
                boxstyle="round,pad=0.02,rounding_size=0.04",
                facecolor="#f8fafc",
                edgecolor=cfg.theme.spine_color,
                linewidth=1.0,
            )
            ax.add_patch(card)

            ind_lbl = resolve_label(str(row[resolved_ind]), cfg)
            ax.text(
                cx,
                0.61,
                "\n".join(textwrap.wrap(ind_lbl, width=15)),
                ha="center",
                va="center",
                fontsize=cfg.theme.tick_size - 0.5,
                fontweight="bold",
                color=cfg.theme.text_color,
            )

            band = str(row[resolved_band])
            b_color = state_pal.get(band, "#bdbdbd")
            badge = FancyBboxPatch(
                (cx - 0.22, 0.30),
                0.44,
                0.20,
                boxstyle="round,pad=0.02,rounding_size=0.05",
                facecolor=b_color,
                edgecolor="#1e2a38",
                linewidth=0.9,
            )
            ax.add_patch(badge)
            ax.text(
                cx,
                0.40,
                band,
                ha="center",
                va="center",
                fontsize=18,
                fontweight="bold",
                color=_contrast_text(b_color),
            )

            if value_col and value_col in work.columns and pd.notna(row[value_col]):
                ax.text(
                    cx,
                    0.23,
                    f"Median: {float(row[value_col]):.3g}",
                    ha="center",
                    va="center",
                    fontsize=cfg.theme.caption_size - 0.8,
                    color=cfg.theme.caption_color,
                )

            if trend_col and trend_col in work.columns and pd.notna(row[trend_col]):
                tr_val = str(row[trend_col])
                tr_col = tr_pal.get(tr_val, "#bdbdbd")
                pill = FancyBboxPatch(
                    (cx - 0.34, 0.09),
                    0.68,
                    0.09,
                    boxstyle="round,pad=0.01,rounding_size=0.03",
                    facecolor=tr_col,
                    edgecolor="none",
                    alpha=0.9,
                )
                ax.add_patch(pill)
                sym = trend_symbols.get(tr_val, "")
                ax.text(
                    cx,
                    0.135,
                    f"{sym} {tr_val}".strip(),
                    ha="center",
                    va="center",
                    fontsize=cfg.theme.caption_size - 1.0,
                    fontweight="bold",
                    color=_contrast_text(tr_col),
                )

        fig.tight_layout()

    return fig, ax


@counts_results
def catchment_report_card(
    state_df: pd.DataFrame,
    *,
    catchment_name: str,
    trend_df: pd.DataFrame | None = None,
    period: str = "2021–2025",
    indicator_col: str | None = None,
    band_col: str | None = None,
    site_col: str | None = None,
    ncols: int = 3,
    palette: dict[str, str] | None = None,
    trend_palette: dict[str, str] | None = None,
    figsize: tuple[float, float] | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, list[Axes]]:
    """Render a Catchment / FMU Report Card summarizing state bands and trends per indicator.

    Displays a branded catchment header banner (name, total unique sites, period) above
    a multi-column grid of indicator cards — each showing a 100% horizontal NOF grade
    bar, ``% Band A/B`` headline readout, and optional ``% Improving`` / ``% Degrading``
    trend summary.

    Returns:
        Tuple of ``(fig, axes_list)``.
    """
    cfg = ensure_config(config)
    resolved_ind = resolve_column(indicator_col, cfg, "indicator")
    resolved_band = resolve_column(band_col, cfg, "state_band")
    resolved_site = site_col if site_col is not None else cfg.columns.get("site_id")
    validate_columns(state_df, [resolved_ind, resolved_band], context="catchment_report_card")

    state_pal = resolve_palette(palette, cfg, "state_bands")
    tr_pal = resolve_palette(trend_palette, cfg, "trend_directions")
    band_order = [
        b
        for b in resolve_category_order(None, cfg, "state_bands")
        if b in {"A", "B", "C", "D", "E"}
    ]

    indicators = ordered_levels(
        state_df[resolved_ind].dropna().astype(str),
        col=resolved_ind,
        kind="indicators",
        config=cfg,
    )
    n_ind = len(indicators)
    if n_ind == 0:
        raise ValueError("catchment_report_card: No indicators found in state_df.")

    n_sites = (
        int(state_df[resolved_site].nunique())
        if resolved_site and resolved_site in state_df.columns
        else len(state_df)
    )

    tr_work = None
    if trend_df is not None and not trend_df.empty and resolved_ind in trend_df.columns:
        tr_work = derive_trend_direction_3level(trend_df, out_col="_tr_3", config=cfg)

    n_cols = min(ncols, n_ind)
    n_rows = math.ceil(n_ind / n_cols)

    with mpl_theme(cfg):
        fig_size = figsize or (3.9 * n_cols, 2.35 * n_rows + 1.55)
        fig = plt.figure(figsize=fig_size)
        fig.patch.set_facecolor(cfg.theme.background_color)

        gs = GridSpec(
            n_rows + 1,
            n_cols,
            figure=fig,
            height_ratios=[0.52, *([1.0] * n_rows)],
            hspace=0.25,
            wspace=0.14,
        )

        # Header banner across top row
        ax_hdr = fig.add_subplot(gs[0, :])
        ax_hdr.set_xlim(0, 1)
        ax_hdr.set_ylim(0, 1)
        ax_hdr.axis("off")
        hdr_box = FancyBboxPatch(
            (0.0, 0.08),
            1.0,
            0.86,
            boxstyle="round,pad=0.01,rounding_size=0.04",
            facecolor="#263742",
            edgecolor="none",
        )
        ax_hdr.add_patch(hdr_box)
        ax_hdr.text(
            0.025,
            0.64,
            f"{resolve_label(catchment_name, cfg)} — Catchment Report Card",
            ha="left",
            va="center",
            fontsize=cfg.theme.title_size + 2,
            fontweight="bold",
            color="#ffffff",
        )
        ax_hdr.text(
            0.025,
            0.27,
            f"Reporting Period: {period}   |   {n_sites} Monitoring Sites   |   {n_ind} Indicators",
            ha="left",
            va="center",
            fontsize=cfg.theme.caption_size + 0.8,
            color="#cfd8dc",
        )

        card_axes: list[Axes] = []
        for idx in range(n_rows * n_cols):
            r, c = divmod(idx, n_cols)
            ax = fig.add_subplot(gs[r + 1, c])
            ax.set_xlim(0, 1)
            ax.set_ylim(0, 1)
            ax.axis("off")
            if idx >= n_ind:
                continue
            card_axes.append(ax)

            ind = indicators[idx]
            sub = state_df[state_df[resolved_ind].astype(str) == ind]
            counts = sub[resolved_band].astype(str).value_counts()
            total = int(sum(counts.get(b, 0) for b in band_order))
            pct_ab = 100.0 * (counts.get("A", 0) + counts.get("B", 0)) / total if total > 0 else 0.0

            box = FancyBboxPatch(
                (0.02, 0.04),
                0.96,
                0.92,
                boxstyle="round,pad=0.02,rounding_size=0.05",
                facecolor="#f8fafc",
                edgecolor=cfg.theme.spine_color,
                linewidth=1.0,
            )
            ax.add_patch(box)

            ind_title = resolve_label(ind, cfg)
            title_fs = cfg.theme.label_size - (1.4 if len(ind_title) > 22 else 0.3)
            ax.text(
                0.08,
                0.84,
                ind_title,
                ha="left",
                va="center",
                fontsize=title_fs,
                fontweight="bold",
                color=cfg.theme.text_color,
            )
            ax.text(
                0.92,
                0.84,
                f"n = {total}",
                ha="right",
                va="center",
                fontsize=cfg.theme.caption_size - 0.5,
                color=cfg.theme.caption_color,
            )

            ax.text(
                0.08,
                0.62,
                f"{pct_ab:.0f}%",
                ha="left",
                va="center",
                fontsize=19,
                fontweight="bold",
                color=cfg.theme.accent_color,
            )
            ax.text(
                0.36,
                0.62,
                "in Band A or B",
                ha="left",
                va="center",
                fontsize=cfg.theme.caption_size,
                color=cfg.theme.caption_color,
            )

            # Mini 100% horizontal stacked bar of bands A-E
            x_cur = 0.08
            bar_w = 0.84
            for b in band_order:
                frac = counts.get(b, 0) / total if total > 0 else 0.0
                if frac <= 0:
                    continue
                seg_w = bar_w * frac
                seg = FancyBboxPatch(
                    (x_cur, 0.34),
                    seg_w,
                    0.14,
                    boxstyle="square,pad=0",
                    facecolor=state_pal.get(b, "#bdbdbd"),
                    edgecolor="#ffffff",
                    linewidth=0.8,
                )
                ax.add_patch(seg)
                if frac >= 0.14:
                    ax.text(
                        x_cur + seg_w / 2.0,
                        0.41,
                        b,
                        ha="center",
                        va="center",
                        fontsize=8.5,
                        fontweight="bold",
                        color=_contrast_text(state_pal.get(b, "#bdbdbd")),
                    )
                x_cur += seg_w

            # Optional trend summary footer pill
            if tr_work is not None:
                t_sub = tr_work[tr_work[resolved_ind].astype(str) == ind]
                t_tot = len(t_sub)
                if t_tot > 0:
                    n_imp = int((t_sub["_tr_3"] == "Improving").sum())
                    n_deg = int((t_sub["_tr_3"] == "Degrading").sum())
                    p_imp = 100.0 * n_imp / t_tot
                    p_deg = 100.0 * n_deg / t_tot
                    ax.text(
                        0.08,
                        0.16,
                        f"↗ {p_imp:.0f}% improving",
                        ha="left",
                        va="center",
                        fontsize=cfg.theme.caption_size - 0.5,
                        fontweight="bold",
                        color=tr_pal.get("Improving", "#29b6f6"),
                    )
                    ax.text(
                        0.92,
                        0.16,
                        f"↘ {p_deg:.0f}% degrading",
                        ha="right",
                        va="center",
                        fontsize=cfg.theme.caption_size - 0.5,
                        fontweight="bold",
                        color=tr_pal.get("Degrading", "#ff6666"),
                    )

        fig.subplots_adjust(left=0.03, right=0.97, top=0.96, bottom=0.04)

    return fig, card_axes


def _waffle_annotations_right(
    ax: Axes,
    floored: dict[str, int],
    counts: dict[str, float],
    total_val: float,
    rows: int,
    cols: int,
    resolved_pal: dict[str, str],
    headline_value: str | None,
    headline_label: str | None,
    cfg: Config,
) -> None:
    """Headline + legend beside the waffle grid (wide panels)."""
    x_right = cols + (5.2 if headline_value else 3.2)
    ax.set_xlim(-0.2, x_right)
    ax.set_ylim(-0.4, rows + 0.4)
    ax.set_aspect("equal")
    ax.axis("off")

    if headline_value:
        ax.text(
            cols + 0.8,
            rows * 0.78,
            headline_value,
            ha="left",
            va="center",
            fontsize=34,
            fontweight="bold",
            color=cfg.theme.text_color,
        )
        if headline_label:
            ax.text(
                cols + 0.8,
                rows * 0.60,
                "\n".join(textwrap.wrap(headline_label, width=22)),
                ha="left",
                va="top",
                fontsize=cfg.theme.label_size,
                color=cfg.theme.caption_color,
            )

    leg_y = rows * (0.38 if headline_value else 0.85)
    for idx, cat in enumerate(floored):
        y_pos = leg_y - idx * 0.85
        _waffle_legend_entry(
            ax, cols + 0.8, y_pos, cat, 100.0 * counts[cat] / total_val, resolved_pal, cfg
        )


def _waffle_annotations_below(
    ax: Axes,
    floored: dict[str, int],
    counts: dict[str, float],
    total_val: float,
    rows: int,
    cols: int,
    resolved_pal: dict[str, str],
    headline_value: str | None,
    headline_label: str | None,
    cfg: Config,
) -> None:
    """Headline + multi-column legend stacked under the waffle grid (narrow panels)."""
    y = -0.5
    if headline_value:
        ax.text(
            0.1,
            y,
            headline_value,
            ha="left",
            va="top",
            fontsize=30,
            fontweight="bold",
            color=cfg.theme.text_color,
        )
        if headline_label:
            ax.text(
                cols * 0.45,
                y - 0.35,
                "\n".join(textwrap.wrap(headline_label, width=20)),
                ha="left",
                va="top",
                fontsize=cfg.theme.label_size,
                color=cfg.theme.caption_color,
            )
        y -= 2.9
    n_leg_cols = 3 if len(floored) > 4 else 2
    col_w = cols / n_leg_cols
    for idx, cat in enumerate(floored):
        r, c = divmod(idx, n_leg_cols)
        _waffle_legend_entry(
            ax,
            0.1 + c * col_w,
            y - r * 0.85,
            cat,
            100.0 * counts[cat] / total_val,
            resolved_pal,
            cfg,
        )
    n_leg_rows = -(-len(floored) // n_leg_cols)
    ax.set_xlim(-0.2, cols + 0.2)
    ax.set_ylim(y - n_leg_rows * 0.85 - 0.1, rows + 0.4)
    ax.set_aspect("equal")
    ax.axis("off")


def _waffle_legend_entry(
    ax: Axes, x: float, y: float, cat: str, pct: float, resolved_pal: dict[str, str], cfg: Config
) -> None:
    ax.add_patch(
        FancyBboxPatch(
            (x, y - 0.22),
            0.45,
            0.45,
            boxstyle="round,pad=0.01,rounding_size=0.1",
            facecolor=resolved_pal.get(cat, "#bdbdbd"),
            edgecolor="none",
        )
    )
    ax.text(
        x + 0.65,
        y,
        f"{cat} ({pct:.0f}%)",
        ha="left",
        va="center",
        fontsize=cfg.theme.legend_size,
        color=cfg.theme.text_color,
    )


def waffle_infographic(
    counts: dict[str, int | float],
    *,
    rows: int = 10,
    cols: int = 10,
    palette_key: str = "state_bands",
    palette: dict[str, str] | None = None,
    headline_value: str | None = None,
    headline_label: str | None = None,
    layout: str = "right",
    title: str | None = None,
    subtitle: str | None = None,
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Plot a 10×10 rounded-tile waffle infographic for intuitive proportion storytelling.

    Args:
        counts: Mapping of ``{category: count_or_pct}`` (automatically scaled to ``rows * cols``).
        rows: Number of tile rows (default ``10``).
        cols: Number of tile columns (default ``10``).
        palette_key: Palette key in ``config.palettes`` (default ``"state_bands"``).
        palette: Optional explicit category-to-hex color mapping override.
        headline_value: Optional large callout stat displayed to the right (e.g., ``"73%"``).
        headline_label: Optional caption below ``headline_value``.
        layout: ``"right"`` (default) puts the headline and legend beside the grid;
            ``"below"`` stacks them under it, for narrow / tall panels such as posters.
        title: Optional infographic title.
        subtitle: Optional subtitle.
        figsize: Optional ``(width, height)`` override when ``ax`` is None.
        ax: Optional existing Matplotlib ``Axes`` to draw onto.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    resolved_pal = (
        dict(palette)
        if palette is not None
        else cfg.palettes.get(palette_key, resolve_palette(None, cfg, "state_bands"))
    )

    total_cells = rows * cols
    total_val = float(sum(counts.values()))
    if total_val <= 0:
        raise ValueError("waffle_infographic: Sum of 'counts' must be positive.")

    # Largest-remainder allocation so tiles sum exactly to rows * cols
    raw_alloc = {k: (v / total_val) * total_cells for k, v in counts.items()}
    floored = {k: int(math.floor(v)) for k, v in raw_alloc.items()}
    remainder = total_cells - sum(floored.values())
    for k in sorted(raw_alloc, key=lambda key: raw_alloc[key] - floored[key], reverse=True)[
        :remainder
    ]:
        floored[k] += 1

    cell_categories: list[str] = []
    for k, n_tiles in floored.items():
        cell_categories.extend([k] * n_tiles)

    with mpl_theme(cfg):
        if ax is None:
            fig_w = 9.0 if headline_value else 6.8
            fig, ax = plt.subplots(figsize=figsize or (fig_w, 5.4))
        else:
            fig = ax.figure  # type: ignore[assignment]

        ax.set_facecolor(cfg.theme.background_color)
        for idx, cat in enumerate(cell_categories):
            r_idx = idx // cols
            c_idx = idx % cols
            tile = FancyBboxPatch(
                (c_idx + 0.08, rows - 1 - r_idx + 0.08),
                0.84,
                0.84,
                boxstyle="round,pad=0.02,rounding_size=0.16",
                facecolor=resolved_pal.get(cat, "#bdbdbd"),
                edgecolor="none",
            )
            ax.add_patch(tile)

        if layout not in ("right", "below"):
            raise ValueError(
                f"waffle_infographic: layout must be 'right' or 'below', got {layout!r}."
            )
        if layout == "below":
            _waffle_annotations_below(
                ax,
                floored,
                counts,
                total_val,
                rows,
                cols,
                resolved_pal,
                headline_value,
                headline_label,
                cfg,
            )
        else:
            _waffle_annotations_right(
                ax,
                floored,
                counts,
                total_val,
                rows,
                cols,
                resolved_pal,
                headline_value,
                headline_label,
                cfg,
            )

        if title:
            ax.set_title(
                title if not subtitle else f"{title}\n{subtitle}",
                fontsize=cfg.theme.title_size,
                fontweight=cfg.theme.title_weight,
                color=cfg.theme.text_color,
                loc="left",
                pad=12,
            )

    return fig, ax


def target_gauge_strip(
    items: list[dict[str, Any]],
    *,
    target_pct: float = 80.0,
    pass_color: str | None = None,
    warn_color: str = "#ffa726",
    fail_color: str = "#ff6666",
    title: str | None = None,
    subtitle: str | None = None,
    figsize: tuple[float, float] | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, list[Axes]]:
    """Plot a horizontal strip of 180° semi-circular target-progress gauges.

    Args:
        items: List of dicts, each with ``"label"`` (str), ``"value"`` (0–100 float),
            and optional ``"target"`` (float, defaults to ``target_pct``) and ``"color"``.
        target_pct: Default target threshold (0–100) shown as a dark benchmark tick.
        pass_color: Arc color when ``value >= target`` (defaults to ``config.theme.accent_color``).
        warn_color: Arc color when ``value >= target * 0.7``.
        fail_color: Arc color when ``value < target * 0.7``.
        title: Optional heading above the gauge strip.
        subtitle: Optional subtitle.
        figsize: Optional ``(width, height)`` override.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Tuple of ``(fig, axes_list)``.
    """
    if not items:
        raise ValueError("target_gauge_strip: 'items' must contain at least one gauge dict.")

    cfg = ensure_config(config)
    n = len(items)
    resolved_pass = pass_color or cfg.theme.accent_color

    with mpl_theme(cfg):
        fig_size = figsize or (2.9 * n, 3.1 if title else 2.6)
        fig, axes_raw = plt.subplots(1, n, figsize=fig_size)
        fig.patch.set_facecolor(cfg.theme.background_color)
        axes_list: list[Axes] = list(np.asarray(axes_raw).ravel()) if n > 1 else [axes_raw]  # type: ignore[list-item]

        for ax, item in zip(axes_list, items, strict=True):
            val = float(np.clip(item["value"], 0.0, 100.0))
            tgt = float(item.get("target", target_pct))
            if item.get("color"):
                arc_color = str(item["color"])
            elif val >= tgt:
                arc_color = resolved_pass
            elif val >= tgt * 0.7:
                arc_color = warn_color
            else:
                arc_color = fail_color

            # Track background (180° to 0°)
            bg_arc = Wedge((0, 0), 1.0, 0, 180, width=0.28, facecolor="#e6eaee", edgecolor="none")
            ax.add_patch(bg_arc)

            # Value arc (starts from left = 180° sweeping clockwise)
            end_angle = 180.0 - (val / 100.0) * 180.0
            if val > 0:
                val_arc = Wedge(
                    (0, 0), 1.0, end_angle, 180.0, width=0.28, facecolor=arc_color, edgecolor="none"
                )
                ax.add_patch(val_arc)

            # Target benchmark tick line
            tgt_angle = math.radians(180.0 - (tgt / 100.0) * 180.0)
            ax.plot(
                [0.68 * math.cos(tgt_angle), 1.06 * math.cos(tgt_angle)],
                [0.68 * math.sin(tgt_angle), 1.06 * math.sin(tgt_angle)],
                color="#1e2a38",
                linewidth=2.2,
                zorder=5,
            )

            ax.text(
                0,
                0.22,
                f"{val:.0f}%",
                ha="center",
                va="center",
                fontsize=20,
                fontweight="bold",
                color=cfg.theme.text_color,
            )
            ax.text(
                0,
                -0.02,
                f"Target: {tgt:.0f}%",
                ha="center",
                va="center",
                fontsize=cfg.theme.caption_size - 0.5,
                color=cfg.theme.caption_color,
            )
            ax.text(
                0,
                -0.30,
                "\n".join(textwrap.wrap(resolve_label(str(item["label"]), cfg), width=18)),
                ha="center",
                va="top",
                fontsize=cfg.theme.label_size - 0.5,
                fontweight="bold",
                color=cfg.theme.text_color,
            )

            ax.set_xlim(-1.18, 1.18)
            ax.set_ylim(-0.62, 1.15)
            ax.set_aspect("equal")
            ax.axis("off")

        if title:
            fig.suptitle(
                title,
                fontsize=cfg.theme.title_size,
                fontweight=cfg.theme.title_weight,
                color=cfg.theme.text_color,
                y=0.98,
            )
        if subtitle:
            fig.text(
                0.5,
                0.89,
                subtitle,
                ha="center",
                va="top",
                fontsize=cfg.theme.subtitle_size,
                color=cfg.theme.caption_color,
            )
        fig.tight_layout(rect=(0.0, 0.0, 1.0, 0.86 if title else 1.0))

    return fig, axes_list


def _map_aspect(*layers: Any) -> float:
    """Height / width of the combined bounds of the given GeoDataFrames (1.0 if unknown)."""
    bounds = [lyr.total_bounds for lyr in layers if lyr is not None and len(lyr)]
    if not bounds:
        return 1.0
    arr = np.array(bounds, dtype=float)
    w = arr[:, 2].max() - arr[:, 0].min()
    h = arr[:, 3].max() - arr[:, 1].min()
    return float(h / w) if w > 0 and h > 0 else 1.0


def regional_infographic_poster(
    *,
    title: str,
    subtitle: str,
    kpis: list[dict[str, Any]],
    fmu_polygons: Any,
    waffle_counts: dict[str, int | float],
    takeaways: list[str],
    context_polygons: Any = None,
    rivers: Any = None,
    towns: pd.DataFrame | None = None,
    sites_df: pd.DataFrame | None = None,
    fmu_name_col: str | None = None,
    highlight_fmu: str | None = None,
    waffle_title: str = "Regional State Grade Breakdown",
    waffle_headline: str | None = None,
    waffle_label: str | None = None,
    footer: str = "Generated with stplot",
    config: str | Path | Config | None = None,
) -> tuple[Figure, dict[str, Axes]]:
    """Assemble a vertical A4 1-page Regional 'At-a-Glance' Infographic Poster.

    Combines a branded top banner, KPI strip, editorial FMU map, 10×10 waffle breakdown,
    and a Key Takeaways callout box into a single exportable A4 figure.

    Returns:
        Tuple of ``(fig, axes_dict)``.
    """
    cfg = ensure_config(config)
    a4_size = cfg.figure_sizes.get("a4_poster", (8.27, 11.69))

    with mpl_theme(cfg):
        fig = plt.figure(figsize=(a4_size[0] * 1.15, a4_size[1] * 1.15))
        fig.patch.set_facecolor(cfg.theme.background_color)

        # Responsive layout: the map column is sized to the region's aspect ratio and the
        # takeaways row to its wrapped text, instead of fixed ratios that left empty bands.
        fig_w_in, fig_h_in = fig.get_size_inches()
        wrap_chars = 105
        wrapped_takeaways = [textwrap.wrap(t, width=wrap_chars) or [""] for t in takeaways]
        n_note_lines = sum(len(w) for w in wrapped_takeaways)
        notes_ratio = 0.32 + 0.12 * n_note_lines + 0.04 * len(takeaways)
        height_ratios = [0.55, 0.65, 2.35, notes_ratio]
        map_h_in = fig_h_in * 0.9 * 2.35 / sum(height_ratios)
        map_w_frac = float(
            np.clip(
                map_h_in / _map_aspect(fmu_polygons, context_polygons) / (fig_w_in * 0.92),
                0.40,
                0.62,
            )
        )
        gs = GridSpec(
            4,
            2,
            figure=fig,
            height_ratios=height_ratios,
            width_ratios=[map_w_frac, 1.0 - map_w_frac],
            hspace=0.22,
            wspace=0.08,
        )

        # Row 0: Branded Title Banner
        ax_banner = fig.add_subplot(gs[0, :])
        ax_banner.set_xlim(0, 1)
        ax_banner.set_ylim(0, 1)
        ax_banner.axis("off")
        banner = FancyBboxPatch(
            (0.0, 0.05),
            1.0,
            0.90,
            boxstyle="round,pad=0.01,rounding_size=0.04",
            facecolor="#263742",
            edgecolor="none",
        )
        ax_banner.add_patch(banner)
        ax_banner.text(
            0.03,
            0.64,
            title,
            ha="left",
            va="center",
            fontsize=18,
            fontweight="bold",
            color="#ffffff",
        )
        ax_banner.text(
            0.03,
            0.25,
            subtitle,
            ha="left",
            va="center",
            fontsize=11,
            color="#cfd8dc",
        )

        # Row 1: KPI Strip
        ax_kpi = fig.add_subplot(gs[1, :])
        ax_kpi.set_xlim(0, len(kpis))
        ax_kpi.set_ylim(0, 1)
        ax_kpi.axis("off")
        for idx, card in enumerate(kpis):
            accent = str(card.get("color") or cfg.theme.accent_color)
            box = FancyBboxPatch(
                (idx + 0.04, 0.05),
                0.92,
                0.90,
                boxstyle="round,pad=0.01,rounding_size=0.05",
                facecolor="#f8fafc",
                edgecolor=cfg.theme.spine_color,
                linewidth=1.0,
            )
            ax_kpi.add_patch(box)
            top = FancyBboxPatch(
                (idx + 0.04, 0.85),
                0.92,
                0.10,
                boxstyle="round,pad=0.01,rounding_size=0.03",
                facecolor=accent,
                edgecolor="none",
            )
            ax_kpi.add_patch(top)
            ax_kpi.text(
                idx + 0.5,
                0.56,
                str(card["value"]),
                ha="center",
                va="center",
                fontsize=20,
                fontweight="bold",
                color=cfg.theme.text_color,
            )
            ax_kpi.text(
                idx + 0.5,
                0.24,
                str(card["label"]),
                ha="center",
                va="center",
                fontsize=9.5,
                fontweight="bold",
                color=cfg.theme.caption_color,
            )

        # Row 2 Left: Editorial Map
        ax_map = fig.add_subplot(gs[2, 0])
        publication_map(
            fmu_polygons,
            context_polygons=context_polygons,
            rivers=rivers,
            towns=towns,
            sites_df=sites_df,
            fmu_name_col=fmu_name_col,
            highlight_fmu=highlight_fmu,
            title="Regional Monitoring Network",
            ax=ax_map,
            config=cfg,
        )
        ax_map.set_anchor("N")

        # Row 2 Right: Waffle Infographic
        ax_waffle = fig.add_subplot(gs[2, 1])
        waffle_infographic(
            waffle_counts,
            headline_value=waffle_headline,
            headline_label=waffle_label,
            title=waffle_title,
            layout="below",
            ax=ax_waffle,
            config=cfg,
        )
        ax_waffle.set_anchor("N")

        # Row 3: Key Takeaways Box
        ax_notes = fig.add_subplot(gs[3, :])
        ax_notes.set_xlim(0, 1)
        ax_notes.set_ylim(0, 1)
        ax_notes.axis("off")
        notes_box = FancyBboxPatch(
            (0.0, 0.08),
            1.0,
            0.88,
            boxstyle="round,pad=0.01,rounding_size=0.04",
            facecolor="#f3f5f7",
            edgecolor=cfg.theme.spine_color,
            linewidth=1.0,
        )
        ax_notes.add_patch(notes_box)
        ax_notes.text(
            0.025,
            0.82,
            "Key Takeaways",
            ha="left",
            va="center",
            fontsize=12,
            fontweight="bold",
            color="#263742",
        )
        notes_h_in = fig_h_in * 0.9 * notes_ratio / sum(height_ratios)
        line_frac = (10 * 1.45 / 72.0) / notes_h_in
        # Bullets start a fixed 0.32" below the "Key Takeaways" heading.
        y_cursor = 0.82 - 0.32 / notes_h_in
        for lines in wrapped_takeaways:
            ax_notes.text(
                0.035,
                y_cursor,
                "•  " + "\n    ".join(lines),
                ha="left",
                va="top",
                fontsize=10,
                linespacing=1.3,
                color=cfg.theme.text_color,
            )
            y_cursor -= line_frac * len(lines) + line_frac * 0.4

        fig.text(
            0.5,
            0.012,
            footer,
            ha="center",
            va="bottom",
            fontsize=8.5,
            color=cfg.theme.caption_color,
        )
        fig.subplots_adjust(left=0.04, right=0.96, top=0.97, bottom=0.04)

    return fig, {
        "banner": ax_banner,
        "kpi": ax_kpi,
        "map": ax_map,
        "waffle": ax_waffle,
        "takeaways": ax_notes,
    }
