"""Additional infographic templates (flower, stripes, bullet, beeswarm, bump, swim, spotlight)."""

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
from matplotlib.patches import Circle, FancyBboxPatch, Polygon, Rectangle

from stplot.config import (
    Config,
    column_display_label,
    ensure_config,
    resolve_category_order,
    resolve_column,
    resolve_label,
    resolve_palette,
)
from stplot.theme.colors import contrast_text_color as _contrast_text
from stplot.theme.mpl import mpl_theme, style_axes
from stplot.transform.columns import validate_columns, validate_unique_keys
from stplot.transform.filters import as_band_labels
from stplot.transform.ordering import ordered_levels
from stplot.transform.status import counts_results


def _default_pass_set() -> set[str]:
    return {"A", "B", "PASS", "TRUE", "1", "SUITABLE", "GREEN"}


_FLOWER_MAX_PETALS = 36


@counts_results
def ecosystem_flower_plot(
    df: pd.DataFrame,
    *,
    indicator_col: str | None = None,
    score_col: str | None = None,
    grade_col: str | None = None,
    weight_col: str | None = None,
    pass_values: tuple[Any, ...] | list[Any] | None = None,
    center_label: str | None = None,
    center_sublabel: str = "Overall",
    center_color: str | None = None,
    palette: dict[str, str] | None = None,
    palette_name: str = "state_bands",
    title: str = "Ecosystem Health Flower",
    subtitle: str | None = None,
    ring_ticks: tuple[int, ...] = (25, 50, 75, 100),
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Render an Ocean Health Index / Waterway Report Card style flower (petal) plot.

    Each radial petal represents one environmental indicator. Petal length encodes the
    indicator score (0–100, e.g., ``% Band A/B`` or ``% Passing One Plan``), petal color
    encodes the indicator grade (or score band), and optional ``weight_col`` scales each
    petal's angular width.

    Accepts either:
      - Pre-summarized data with one row per indicator (provide ``score_col`` and
        optionally ``grade_col`` / ``weight_col``), OR
      - Site-level rows (omit ``score_col`` and provide ``grade_col`` / default
        ``state_band``), in which case ``%`` of sites in ``pass_values`` is computed
        automatically per indicator.

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    resolved_ind = resolve_column(indicator_col, cfg, "indicator")
    resolved_grade = resolve_column(grade_col, cfg, "state_band")
    resolved_pal = resolve_palette(palette, cfg, palette_name)

    if len(df) == 0:
        raise ValueError("ecosystem_flower_plot: Input DataFrame is empty.")

    work = df.copy()
    if score_col is not None:
        validate_columns(work, [resolved_ind, score_col], context="ecosystem_flower_plot")
        summary = work.copy()
        summary["_score"] = pd.to_numeric(summary[score_col], errors="coerce").clip(0, 100)
        if resolved_grade in summary.columns:
            summary["_grade"] = summary[resolved_grade].astype(str)
        else:
            summary["_grade"] = summary["_score"].apply(
                lambda v: (
                    "A"
                    if v >= 80
                    else ("B" if v >= 60 else ("C" if v >= 40 else ("D" if v >= 20 else "E")))
                )
            )
        if weight_col and weight_col in summary.columns:
            summary["_weight"] = (
                pd.to_numeric(summary[weight_col], errors="coerce").fillna(1.0).clip(lower=0.1)
            )
        else:
            summary["_weight"] = 1.0
        if summary[resolved_ind].duplicated().any():
            # Several rows per indicator (e.g. one per site): one petal per indicator.
            summary = (
                summary.dropna(subset=["_score"])
                .groupby(resolved_ind, sort=False)
                .agg(
                    _score=("_score", "mean"),
                    _grade=("_grade", lambda g: str(g.mode().iloc[0])),
                    _weight=("_weight", "sum"),
                )
                .reset_index()
            )
    else:
        validate_columns(work, [resolved_ind, resolved_grade], context="ecosystem_flower_plot")
        pass_set = (
            {str(v).strip().upper() for v in pass_values}
            if pass_values is not None
            else _default_pass_set()
        )
        rows = []
        for ind, grp in work.groupby(resolved_ind, sort=False):
            vals = grp[resolved_grade].dropna()
            n_ok = len(vals)
            pct = (
                100.0 * vals.astype(str).str.strip().str.upper().isin(pass_set).mean()
                if n_ok > 0
                else 0.0
            )
            mode_grade = str(vals.mode().iloc[0]) if n_ok > 0 else "Not assessed"
            rows.append(
                {
                    resolved_ind: ind,
                    "_score": pct,
                    "_grade": mode_grade,
                    "_weight": float(max(n_ok, 1)),
                }
            )
        summary = pd.DataFrame(rows)

    summary = summary.dropna(subset=["_score"]).reset_index(drop=True)
    if summary.empty:
        raise ValueError("ecosystem_flower_plot: No valid numeric scores to plot.")

    n = len(summary)
    if n > _FLOWER_MAX_PETALS:
        raise ValueError(
            f"ecosystem_flower_plot: {n} petals cannot be labelled legibly (max "
            f"{_FLOWER_MAX_PETALS}). Filter to fewer indicators or use bullet_scorecard / "
            "grade_matrix for long lists."
        )
    # Above ~12 petals horizontal labels collide; switch to radial single-line labels.
    radial_labels = n > 12
    weights = summary["_weight"].to_numpy(dtype=float)
    total_w = float(weights.sum())
    # Start at 12 o'clock (pi/2) and proceed clockwise
    angles_span = 2.0 * np.pi * (weights / total_w)

    r_inner = 0.27
    r_max = 0.94

    overall_score = float(np.average(summary["_score"], weights=weights))
    resolved_center_label = center_label if center_label is not None else f"{overall_score:.0f}%"
    if center_color is None:
        if resolved_center_label in resolved_pal:
            center_color = resolved_pal[resolved_center_label]
        else:
            auto_grade = (
                "A"
                if overall_score >= 80
                else (
                    "B"
                    if overall_score >= 60
                    else ("C" if overall_score >= 40 else ("D" if overall_score >= 20 else "E"))
                )
            )
            center_color = resolved_pal.get(auto_grade, cfg.theme.accent_color)

    with mpl_theme(cfg):
        if ax is None:
            fig, ax = plt.subplots(figsize=figsize or (7.8, 7.6))
        else:
            fig = ax.figure  # type: ignore[assignment]

        ax.set_facecolor(cfg.theme.background_color)
        ax.set_aspect("equal")

        # Concentric reference rings
        for tick in ring_ticks:
            r_ring = r_inner + (r_max - r_inner) * (tick / 100.0)
            circle = Circle(
                (0, 0),
                r_ring,
                facecolor="none",
                edgecolor=cfg.theme.grid_color,
                linewidth=0.9 if tick < 100 else 1.2,
                linestyle="--" if tick < 100 else "-",
                zorder=1,
            )
            ax.add_patch(circle)
            ax.text(
                0.0,
                r_ring,
                f"{tick}%",
                fontsize=cfg.theme.caption_size - 1.5,
                color=cfg.theme.caption_color,
                ha="center",
                va="center",
                bbox={
                    "boxstyle": "round,pad=0.12",
                    "facecolor": "#ffffff",
                    "edgecolor": "none",
                    "alpha": 0.85,
                },
                zorder=6,
            )

        # Draw each petal as a smooth curved wedge with slight gap
        theta_curr = np.pi / 2.0
        gap = min(0.045, 0.16 * (2.0 * np.pi / max(n, 1)))

        for i, row in summary.iterrows():
            span = float(angles_span[i])
            t0 = theta_curr - gap / 2.0
            t1 = theta_curr - span + gap / 2.0
            t_mid = (t0 + t1) / 2.0
            theta_curr -= span

            score = float(row["_score"])
            grade = str(row["_grade"])
            r_outer = r_inner + (r_max - r_inner) * (score / 100.0)
            color = resolved_pal.get(grade, cfg.theme.accent_color)

            # Soft background guide wedge to 100%
            arc_full = np.linspace(t0, t1, 28)
            bg_pts = np.vstack(
                [
                    np.column_stack([r_inner * np.cos(arc_full), r_inner * np.sin(arc_full)]),
                    np.column_stack(
                        [r_max * np.cos(arc_full[::-1]), r_max * np.sin(arc_full[::-1])]
                    ),
                ]
            )
            ax.add_patch(
                Polygon(
                    bg_pts,
                    closed=True,
                    facecolor="#f4f6f9",
                    edgecolor="none",
                    alpha=0.55,
                    zorder=1,
                )
            )

            # Actual petal with gently rounded outer arc
            arc_in = np.linspace(t0, t1, 24)
            arc_out = np.linspace(t1, t0, 36)
            # Taper slightly at edges for organic petal look
            taper = 1.0 - 0.03 * ((arc_out - t_mid) / max(abs(t0 - t1) / 2.0, 1e-6)) ** 2
            r_curve = np.maximum(r_inner + 0.02, r_outer * taper)

            petal_pts = np.vstack(
                [
                    np.column_stack([r_inner * np.cos(arc_in), r_inner * np.sin(arc_in)]),
                    np.column_stack([r_curve * np.cos(arc_out), r_curve * np.sin(arc_out)]),
                ]
            )
            ax.add_patch(
                Polygon(
                    petal_pts,
                    closed=True,
                    facecolor=color,
                    edgecolor="#ffffff",
                    linewidth=1.5,
                    alpha=0.92,
                    zorder=3,
                )
            )

            # Outer indicator label + score
            r_label = r_max + 0.11
            lx = r_label * np.cos(t_mid)
            ly = r_label * np.sin(t_mid)
            cos_m = np.cos(t_mid)
            if abs(cos_m) < 0.18:
                ha = "center"
            elif cos_m > 0:
                ha = "left"
            else:
                ha = "right"
            va = (
                "center"
                if abs(np.sin(t_mid)) < 0.85
                else ("bottom" if np.sin(t_mid) > 0 else "top")
            )

            ind_name = resolve_label(str(row[resolved_ind]), cfg)
            if radial_labels:
                # Rotate along the petal axis, flipping on the left so text reads upright.
                deg = float(np.degrees(t_mid)) % 360.0
                left = 90.0 < deg < 270.0
                ax.text(
                    (r_max + 0.04) * np.cos(t_mid),
                    (r_max + 0.04) * np.sin(t_mid),
                    f"{textwrap.shorten(ind_name, width=22, placeholder='…')} {score:.0f}%",
                    rotation=deg - 180.0 if left else deg,
                    rotation_mode="anchor",
                    ha="right" if left else "left",
                    va="center",
                    fontsize=cfg.theme.caption_size,
                    fontweight="bold",
                    color=cfg.theme.text_color,
                    zorder=6,
                )
                continue
            ind_short = textwrap.fill(ind_name, width=18)
            ax.text(
                lx,
                ly,
                f"{ind_short}\n{score:.0f}% ({grade})",
                ha=ha,
                va=va,
                fontsize=cfg.theme.tick_size,
                fontweight="bold",
                color=cfg.theme.text_color,
                linespacing=1.18,
                zorder=6,
            )

        # Center halo + overall grade/score badge
        ax.add_patch(
            Circle((0, 0), r_inner + 0.015, facecolor="#ffffff", edgecolor="none", zorder=4)
        )
        ax.add_patch(
            Circle(
                (0, 0),
                r_inner - 0.01,
                facecolor=center_color,
                edgecolor="#ffffff",
                linewidth=2.0,
                zorder=5,
            )
        )
        c_txt = _contrast_text(center_color)
        ax.text(
            0,
            0.035,
            resolved_center_label,
            ha="center",
            va="center",
            fontsize=cfg.theme.title_size + 5,
            fontweight="bold",
            color=c_txt,
            zorder=6,
        )
        ax.text(
            0,
            -0.11,
            center_sublabel,
            ha="center",
            va="center",
            fontsize=cfg.theme.caption_size,
            color=c_txt,
            alpha=0.92,
            zorder=6,
        )

        lim = 1.62 if radial_labels else 1.46
        ax.set_xlim(-lim, lim)
        ax.set_ylim(-(lim - 0.08), lim - 0.08)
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
                0.925,
                subtitle,
                ha="center",
                va="top",
                fontsize=cfg.theme.subtitle_size,
                color=cfg.theme.caption_color,
            )

    return fig, ax


@counts_results
def water_quality_stripes(
    df: pd.DataFrame,
    *,
    period_col: str | None = None,
    band_col: str | None = None,
    entity_col: str | None = None,
    period_order: list[str] | None = None,
    entity_order: list[str] | None = None,
    palette: dict[str, str] | None = None,
    palette_name: str = "state_bands",
    minimal: bool = False,
    show_legend: bool = True,
    title: str = "Water Quality Stripes",
    subtitle: str | None = None,
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Render #ShowYourStripes-inspired chronological water quality stripes.

    Each vertical stripe represents one monitoring period (e.g., rolling 5-year window or
    year), colored by NPS-FM NOF Grade or One Plan Pass/Fail. Supply ``entity_col`` to
    stack multiple sites or FMUs as sleek horizontal ribbons, or omit it for a single
    full-bleed poster strip.

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    resolved_period = resolve_column(period_col, cfg, "period")
    resolved_band = resolve_column(band_col, cfg, "state_band")
    req = [resolved_period, resolved_band]
    if entity_col is not None:
        req.append(entity_col)
    validate_columns(df, req, context="water_quality_stripes")

    if len(df) == 0:
        raise ValueError("water_quality_stripes: Input DataFrame is empty.")

    work = df.copy()
    if entity_col is None:
        work["_entity"] = ""
        entities = [""]
    else:
        work["_entity"] = work[entity_col].astype(str)
        entities = (
            entity_order
            if entity_order is not None
            else ordered_levels(work["_entity"], col=entity_col, data=work, config=cfg)
        )

    periods = (
        period_order
        if period_order is not None
        else ordered_levels(
            work[resolved_period].dropna().astype(str),
            col=resolved_period,
            kind="periods",
            default="sorted",
            config=cfg,
        )
    )
    if not periods:
        raise ValueError("water_quality_stripes: No valid period values found.")
    validate_unique_keys(
        work,
        ["_entity", resolved_period],
        context="water_quality_stripes",
        hint=(
            "Pass entity_col= (e.g. the site column) to draw one stripe row per site, "
            "or filter to a single site and indicator."
        ),
    )

    resolved_pal = resolve_palette(palette, cfg, palette_name)
    pivot = (
        work.assign(_p=work[resolved_period].astype(str))
        .pivot_table(index="_entity", columns="_p", values=resolved_band, aggfunc="first")
        .reindex(index=entities, columns=periods)
    )

    n_rows = len(entities)
    n_cols = len(periods)

    with mpl_theme(cfg):
        if ax is None:
            fig_h = max(2.6, 0.62 * n_rows + (1.2 if minimal else 2.2))
            fig, ax = plt.subplots(figsize=figsize or (11.0, fig_h))
        else:
            fig = ax.figure  # type: ignore[assignment]

        # Text scales with the figure instead of using fixed point sizes: larger for tall
        # figures, but never taller than a stripe so labels cannot overlap.
        fig_w_in, fig_h_in = fig.get_size_inches()
        font_scale = float(np.clip(np.sqrt(fig_h_in / 4.0), 1.0, 1.35))
        row_pts = 72.0 * fig_h_in * 0.7 / max(n_rows, 1)
        label_size = min(cfg.theme.tick_size * font_scale, 0.55 * row_pts)
        tick_size = cfg.theme.tick_size * font_scale
        legend_size = cfg.theme.legend_size * font_scale
        title_size = (cfg.theme.title_size + 1) * font_scale

        ax.set_facecolor(cfg.theme.background_color)
        row_gap = 0.22 if n_rows > 1 else 0.0
        row_h = 1.0 - row_gap

        present_cats: list[str] = []
        for r_idx, ent in enumerate(entities):
            y_base = (n_rows - 1 - r_idx) + row_gap / 2.0
            for c_idx, per in enumerate(periods):
                val = pivot.loc[ent, per]
                cat = "Not assessed" if pd.isna(val) else str(val)
                if cat not in present_cats:
                    present_cats.append(cat)
                color = resolved_pal.get(cat, "#d9dee6")
                ax.add_patch(
                    Rectangle(
                        (c_idx, y_base),
                        1.0,
                        row_h,
                        facecolor=color,
                        edgecolor="none",
                        zorder=2,
                    )
                )

            if not minimal and entity_col is not None:
                ax.text(
                    -0.18,
                    y_base + row_h / 2.0,
                    ent,
                    ha="right",
                    va="center",
                    fontsize=label_size,
                    fontweight="bold",
                    color=cfg.theme.text_color,
                )

        ax.set_xlim(0, n_cols)
        ax.set_ylim(0, n_rows)

        if minimal:
            ax.axis("off")
        else:
            ax.set_yticks([])
            step = max(1, math.ceil(n_cols / 10))
            tick_idx = list(range(0, n_cols, step))
            if (n_cols - 1) not in tick_idx:
                tick_idx.append(n_cols - 1)
            ax.set_xticks([i + 0.5 for i in tick_idx])
            ax.set_xticklabels(
                [periods[i] for i in tick_idx],
                fontsize=tick_size,
                color=cfg.theme.text_color,
            )
            ax.tick_params(axis="x", length=0, pad=6)
            for spine in ax.spines.values():
                spine.set_visible(False)

            if show_legend:
                order = resolve_category_order(None, cfg, palette_name)
                ordered_cats = [c for c in order if c in present_cats] + [
                    c for c in present_cats if c not in order
                ]
                handles = [
                    Rectangle(
                        (0, 0), 1, 1, facecolor=resolved_pal.get(c, "#d9dee6"), edgecolor="none"
                    )
                    for c in ordered_cats
                ]
                # Legend sits a fixed physical distance below the period labels.
                fig.legend(
                    handles,
                    ordered_cats,
                    loc="lower center",
                    bbox_to_anchor=(0.5, 0.12 / fig_h_in),
                    ncol=min(len(ordered_cats), 6),
                    frameon=False,
                    fontsize=legend_size,
                )

        if title and not minimal:
            fig.suptitle(
                title,
                fontsize=title_size,
                fontweight=cfg.theme.title_weight,
                color=cfg.theme.text_color,
                y=1.0 - 0.12 / fig_h_in,
                va="top",
            )
            if subtitle:
                fig.text(
                    0.5,
                    1.0 - (0.2 + title_size / 72.0) / fig_h_in,
                    subtitle,
                    ha="center",
                    va="top",
                    fontsize=cfg.theme.subtitle_size * font_scale,
                    color=cfg.theme.caption_color,
                )
        if not minimal and ax is not None and fig.axes == [ax]:
            # Margins in inches so tall figures do not grow large empty bands.
            top_in = (0.3 + title_size / 72.0 if title else 0.15) + (
                0.3 * font_scale if subtitle and title else 0.0
            )
            bottom_in = (
                0.25
                + 1.6 * tick_size / 72.0
                + (0.2 + 1.8 * legend_size / 72.0 if show_legend else 0.0)
            )
            left_in = 0.25
            if entity_col is not None:
                longest = max((len(str(e)) for e in entities), default=0)
                left_in += 0.6 * label_size / 72.0 * longest + 0.2
            fig.subplots_adjust(
                left=min(left_in / fig_w_in, 0.45),
                right=0.98,
                top=1.0 - top_in / fig_h_in,
                bottom=bottom_in / fig_h_in,
            )

    return fig, ax


def bullet_scorecard(
    df: pd.DataFrame,
    *,
    indicator_col: str | None = None,
    value_col: str = "Value",
    target_col: str | None = None,
    target: float | None = 80.0,
    scale_max: float | None = 100.0,
    bands: list[tuple[float, str]] | None = None,
    bar_color: str | None = None,
    target_color: str = "#111827",
    value_fmt: str = "{:.0f}%",
    target_label: str = "Target",
    title: str = "Multi-Metric Bullet Scorecard",
    subtitle: str | None = None,
    xlabel: str = "Score / % Compliance",
    ylabel: str = "",
    figsize: tuple[float, float] | None = None,
    max_rows: int | None = 25,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Render a compact Stephen Few / IBCS-style multi-metric bullet chart scorecard.

    Each horizontal row shows qualitative shaded background ranges (e.g., Poor / Fair /
    Good / Excellent), a crisp dark actual value bar, a bold vertical target marker
    (e.g., National Bottom Line or One Plan target), and a right-hand gap readout.

    Args:
        max_rows: Keep the chart readable by showing at most this many rows: those
            furthest below target (or lowest value when there is no target), in their
            original order, with a "Showing N of M" note. ``None`` shows every row.

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    resolved_ind = resolve_column(indicator_col, cfg, "indicator")
    req = [resolved_ind, value_col]
    if target_col is not None:
        req.append(target_col)
    validate_columns(df, req, context="bullet_scorecard")

    work = df.copy().reset_index(drop=True)
    if work.empty:
        raise ValueError("bullet_scorecard: Input DataFrame is empty.")
    if max_rows is not None and max_rows < 1:
        raise ValueError(f"bullet_scorecard: max_rows must be >= 1 or None, got {max_rows}.")

    n_total = len(work)
    if max_rows is not None and n_total > max_rows:
        score = pd.to_numeric(work[value_col], errors="coerce").fillna(0.0)
        if target_col is not None:
            score = score - pd.to_numeric(work[target_col], errors="coerce").fillna(0.0)
        keep = score.sort_values(kind="stable").index[:max_rows]
        work = work.loc[sorted(keep)].reset_index(drop=True)
        trunc_note = (
            f"Showing {max_rows} of {n_total} rows "
            f"({'furthest below target' if target_col or target is not None else 'lowest values'})"
        )
    else:
        trunc_note = None

    vals = pd.to_numeric(work[value_col], errors="coerce").fillna(0.0).to_numpy(dtype=float)
    if target_col is not None:
        targets = pd.to_numeric(work[target_col], errors="coerce").to_numpy(dtype=float)
    else:
        targets = np.full(len(work), target if target is not None else np.nan, dtype=float)

    vmax = (
        float(scale_max)
        if scale_max is not None
        else float(
            max(np.nanmax(vals), np.nanmax(targets) if not np.all(np.isnan(targets)) else 0.0)
            * 1.15
        )
    )
    if vmax <= 0:
        vmax = 100.0

    # Qualitative background bands: list of (upper_bound, hex_color)
    resolved_bands = bands or [
        (0.40 * vmax, "#e5e9f0"),
        (0.70 * vmax, "#eef2f7"),
        (vmax, "#f7f9fc"),
    ]
    resolved_bands = sorted(resolved_bands, key=lambda b: b[0])
    resolved_bar_color = bar_color or cfg.theme.accent_color

    n = len(work)
    labels = [resolve_label(str(v), cfg) for v in work[resolved_ind]]

    with mpl_theme(cfg):
        if ax is None:
            fig_h = max(3.6, 0.58 * n + 1.8)
            fig, ax = plt.subplots(figsize=figsize or (10.5, fig_h))
        else:
            fig = ax.figure  # type: ignore[assignment]

        ys = np.arange(n)[::-1]
        band_h = 0.62
        bar_h = 0.28

        for idx, y in enumerate(ys):
            # Qualitative background bands
            prev = 0.0
            for upper, b_color in resolved_bands:
                width = max(0.0, upper - prev)
                ax.barh(
                    y,
                    width,
                    left=prev,
                    height=band_h,
                    color=b_color,
                    edgecolor="#d8dfe8",
                    linewidth=0.5,
                    zorder=1,
                )
                prev = upper

            # Actual bar
            val = vals[idx]
            tgt = targets[idx]
            meets = (not np.isnan(tgt)) and val >= tgt
            fill = resolved_bar_color if (np.isnan(tgt) or meets) else "#c94c4c"
            ax.barh(y, val, height=bar_h, color=fill, edgecolor="none", zorder=3)

            # Target marker
            if not np.isnan(tgt):
                ax.plot(
                    [tgt, tgt],
                    [y - band_h * 0.56, y + band_h * 0.56],
                    color=target_color,
                    linewidth=2.6,
                    solid_capstyle="butt",
                    zorder=4,
                )
                diff = val - tgt
                diff_str = (
                    f"({diff:+.0f})"
                    if value_fmt.endswith("%}") or ".0f" in value_fmt
                    else f"({diff:+.2f})"
                )
                diff_color = "#2e7d32" if diff >= 0 else "#c62828"
                ax.text(
                    vmax * 1.02,
                    y,
                    f"{value_fmt.format(val)} ",
                    ha="left",
                    va="center",
                    fontsize=cfg.theme.tick_size,
                    fontweight="bold",
                    color=cfg.theme.text_color,
                )
                ax.text(
                    vmax * 1.11,
                    y,
                    diff_str,
                    ha="left",
                    va="center",
                    fontsize=cfg.theme.caption_size,
                    fontweight="bold",
                    color=diff_color,
                )
            else:
                ax.text(
                    vmax * 1.02,
                    y,
                    value_fmt.format(val),
                    ha="left",
                    va="center",
                    fontsize=cfg.theme.tick_size,
                    fontweight="bold",
                    color=cfg.theme.text_color,
                )

        ax.set_yticks(ys)
        ax.set_yticklabels(labels, fontsize=cfg.theme.tick_size, fontweight="bold")
        ax.set_xlim(0, vmax * 1.22)
        ax.set_ylim(-0.6, n - 0.35)
        ax.xaxis.grid(True, linestyle=":", color=cfg.theme.grid_color, zorder=0)
        ax.yaxis.grid(False)

        # Compact legend for actual bar & target marker
        legend_handles = [
            Rectangle((0, 0), 1, 1, facecolor=resolved_bar_color, label="Meets target"),
            Rectangle((0, 0), 1, 1, facecolor="#c94c4c", label="Below target"),
            plt.Line2D([0], [0], color=target_color, linewidth=2.6, label=target_label),
        ]
        ax.legend(
            handles=legend_handles,
            loc="upper right",
            frameon=False,
            ncol=3,
            fontsize=cfg.theme.legend_size - 0.5,
            bbox_to_anchor=(1.0, 1.09),
        )

        style_axes(ax, title=None, xlabel=xlabel, ylabel=ylabel, config=cfg)
        ax.yaxis.grid(False)
        ax.xaxis.grid(True, linestyle=":", color=cfg.theme.grid_color, zorder=0)
        fig.suptitle(
            title,
            fontsize=cfg.theme.title_size + 1,
            fontweight=cfg.theme.title_weight,
            color=cfg.theme.text_color,
            y=0.98,
        )
        if subtitle:
            fig.text(
                0.5,
                0.92,
                subtitle,
                ha="center",
                va="top",
                fontsize=cfg.theme.subtitle_size,
                color=cfg.theme.caption_color,
            )
        if trunc_note:
            ax.text(
                0.0,
                -0.08,
                trunc_note,
                transform=ax.transAxes,
                ha="left",
                va="top",
                fontsize=cfg.theme.caption_size,
                style="italic",
                color=cfg.theme.caption_color,
            )
        fig.tight_layout(rect=(0.0, 0.0, 1.0, 0.87 if subtitle else 0.92))

    return fig, ax


def _pack_beeswarm(values: np.ndarray, radius_y: float, step_x: float, max_x: float) -> np.ndarray:
    """Deterministic greedy beeswarm x-offset packer (zero external deps)."""
    n = len(values)
    order = np.argsort(values)
    offsets = np.zeros(n, dtype=float)
    placed_x: list[float] = []
    placed_y: list[float] = []

    candidates = [0.0]
    k = 1
    while k * step_x <= max_x:
        candidates.extend([k * step_x, -k * step_x])
        k += 1

    for idx in order:
        y = float(values[idx])
        best_x = 0.0
        for cx in candidates:
            collision = False
            for px, py in zip(placed_x, placed_y, strict=False):
                if abs(y - py) < radius_y * 2.0:
                    dx = (cx - px) / max(step_x, 1e-9)
                    dy = (y - py) / max(radius_y, 1e-9)
                    if (dx * dx + dy * dy) < 1.05:
                        collision = True
                        break
            if not collision:
                best_x = cx
                break
        offsets[idx] = best_x
        placed_x.append(best_x)
        placed_y.append(y)

    return offsets


@counts_results
def beeswarm_nof_plot(
    df: pd.DataFrame,
    *,
    value_col: str | None = None,
    group_col: str | None = None,
    band_col: str | None = None,
    site_col: str | None = None,
    thresholds: list[tuple[str, float, float]] | None = None,
    nbl_value: float | None = None,
    nbl_label: str = "National Bottom Line",
    highlight_sites: list[str] | None = None,
    log_scale: bool = False,
    palette: dict[str, str] | None = None,
    title: str = "Site Distribution Across NPS-FM Bands",
    subtitle: str | None = None,
    xlabel: str = "",
    ylabel: str | None = None,
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Plot a non-overlapping beeswarm distribution of monitoring sites over NOF Band zones.

    Every individual monitoring site is visible as a packed dot colored by its NOF Grade,
    with optional soft background band zones, a National Bottom Line reference line, and
    labeled callouts for focal ``highlight_sites`` (e.g., community/farm or Impact sites).

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    resolved_val = resolve_column(value_col, cfg, "state_value")
    resolved_band = resolve_column(band_col, cfg, "state_band")
    resolved_site = resolve_column(site_col, cfg, "site_id")
    validate_columns(df, [resolved_val], context="beeswarm_nof_plot")

    work = as_band_labels(df.copy(), resolved_band)
    work["_val"] = pd.to_numeric(work[resolved_val], errors="coerce")
    work = work.dropna(subset=["_val"]).reset_index(drop=True)
    if work.empty:
        raise ValueError("beeswarm_nof_plot: No valid numeric values to plot.")

    if group_col is not None:
        validate_columns(work, [group_col], context="beeswarm_nof_plot")
        groups = ordered_levels(
            work[group_col].astype(str), col=group_col, kind="groups", data=work, config=cfg
        )
        work["_grp"] = work[group_col].astype(str)
    else:
        groups = ["All Sites"]
        work["_grp"] = "All Sites"

    resolved_pal = resolve_palette(palette, cfg, "state_bands")
    highlight_set = set(highlight_sites or [])

    with mpl_theme(cfg):
        if ax is None:
            fig_w = max(7.5, 2.0 * len(groups) + 2.5)
            fig, ax = plt.subplots(figsize=figsize or (fig_w, 5.8))
        else:
            fig = ax.figure  # type: ignore[assignment]

        # Background NOF band zones
        if thresholds:
            for band_name, low, high in thresholds:
                b_col = resolved_pal.get(band_name, "#e0e0e0")
                ax.axhspan(low, high, facecolor=b_col, alpha=0.14, zorder=0)
                ax.text(
                    len(groups) - 0.45,
                    (low + high) / 2.0
                    if not log_scale
                    else math.sqrt(max(low, 1e-6) * max(high, 1e-6)),
                    f"Band {band_name}",
                    ha="right",
                    va="center",
                    fontsize=cfg.theme.caption_size - 0.5,
                    fontweight="bold",
                    color=cfg.theme.caption_color,
                    alpha=0.85,
                    zorder=1,
                )

        if nbl_value is not None:
            ax.axhline(nbl_value, color="#c62828", linestyle="--", linewidth=1.6, zorder=2)
            ax.text(
                -0.44,
                nbl_value,
                f" {nbl_label}",
                ha="left",
                va="bottom",
                fontsize=cfg.theme.caption_size - 0.5,
                fontweight="bold",
                color="#c62828",
                zorder=4,
            )

        y_vals_all = (
            np.log10(np.maximum(work["_val"].to_numpy(), 1e-9))
            if log_scale
            else work["_val"].to_numpy()
        )
        y_span = float(np.ptp(y_vals_all)) or 1.0
        radius_y = y_span * 0.022

        present_bands: set[str] = set()
        for g_idx, grp_name in enumerate(groups):
            sub = work[work["_grp"] == grp_name].reset_index(drop=True)
            y_raw = sub["_val"].to_numpy(dtype=float)
            y_pack = np.log10(np.maximum(y_raw, 1e-9)) if log_scale else y_raw
            offsets = _pack_beeswarm(y_pack, radius_y=radius_y, step_x=0.055, max_x=0.34)
            xs = g_idx + offsets

            if resolved_band in sub.columns:
                bands_arr = sub[resolved_band].astype(str).tolist()
                colors = [resolved_pal.get(b, cfg.theme.accent_color) for b in bands_arr]
                present_bands.update(bands_arr)
            else:
                colors = [cfg.theme.accent_color] * len(sub)

            # Plot regular sites
            ax.scatter(
                xs,
                y_raw,
                s=68,
                c=colors,
                edgecolors="#ffffff",
                linewidths=0.9,
                alpha=0.92,
                zorder=3,
            )

            # Group median tick
            med = float(np.median(y_raw))
            ax.plot(
                [g_idx - 0.28, g_idx + 0.28],
                [med, med],
                color="#1e2a38",
                linewidth=2.0,
                zorder=4,
            )

            # Highlighted focal sites
            if highlight_set and resolved_site in sub.columns:
                for i, s_name in enumerate(sub[resolved_site].astype(str)):
                    if s_name in highlight_set:
                        ax.scatter(
                            [xs[i]],
                            [y_raw[i]],
                            s=155,
                            c=[colors[i]],
                            edgecolors="#111827",
                            linewidths=2.0,
                            zorder=5,
                        )
                        ax.annotate(
                            s_name,
                            xy=(xs[i], y_raw[i]),
                            xytext=(12, 8),
                            textcoords="offset points",
                            fontsize=cfg.theme.caption_size - 0.5,
                            fontweight="bold",
                            color="#111827",
                            bbox={
                                "boxstyle": "round,pad=0.22",
                                "facecolor": "#ffffff",
                                "edgecolor": "#111827",
                                "linewidth": 0.8,
                                "alpha": 0.92,
                            },
                            arrowprops={"arrowstyle": "-", "color": "#111827", "lw": 0.9},
                            zorder=6,
                        )

        if log_scale:
            from stplot.theme.mpl import format_log_axis

            format_log_axis(ax, "y")

        ax.set_xticks(range(len(groups)))
        ax.set_xticklabels(groups, fontsize=cfg.theme.tick_size, fontweight="bold")
        ax.set_xlim(-0.52, len(groups) - 0.42)
        ax.xaxis.grid(False)

        if present_bands:
            order = resolve_category_order(None, cfg, "state_bands")
            ordered = [b for b in order if b in present_bands] + [
                b for b in sorted(present_bands, key=str) if b not in order
            ]
            handles = [
                plt.Line2D(
                    [0],
                    [0],
                    marker="o",
                    color="none",
                    markerfacecolor=resolved_pal.get(b, cfg.theme.accent_color),
                    markeredgecolor="#ffffff",
                    markersize=8,
                    label=f"Band {b}",
                )
                for b in ordered
            ]
            handles.append(
                plt.Line2D([0], [0], color="#1e2a38", linewidth=2.0, label="Group Median")
            )
            ax.legend(
                handles=handles,
                loc="upper center",
                bbox_to_anchor=(0.5, -0.11),
                ncol=min(len(handles), 6),
                frameon=False,
                fontsize=cfg.theme.legend_size,
            )

        style_axes(
            ax,
            title=None,
            xlabel=xlabel,
            ylabel=ylabel or column_display_label(resolved_val, cfg),
            config=cfg,
        )
        ax.xaxis.grid(False)
        fig.suptitle(
            title,
            fontsize=cfg.theme.title_size + 1,
            fontweight=cfg.theme.title_weight,
            color=cfg.theme.text_color,
            y=0.98,
        )
        if subtitle:
            fig.text(
                0.5,
                0.92,
                subtitle,
                ha="center",
                va="top",
                fontsize=cfg.theme.subtitle_size,
                color=cfg.theme.caption_color,
            )
        fig.tight_layout(rect=(0.0, 0.0, 1.0, 0.89 if subtitle else 0.94))

    return fig, ax


def rank_bump_chart(
    df: pd.DataFrame,
    *,
    entity_col: str | None = None,
    period_col: str | None = None,
    value_col: str = "Value",
    higher_is_better: bool = True,
    already_ranked: bool = False,
    period_order: list[str] | None = None,
    highlight_entities: list[str] | None = None,
    palette: dict[str, str] | None = None,
    title: str = "FMU Ranking Over Time",
    subtitle: str | None = None,
    xlabel: str = "",
    ylabel: str = "Rank (1 = Best)",
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Render a smooth bump chart tracking how FMUs or catchments shift in rank over time.

    Computes ranks per period from ``value_col`` (or uses pre-computed integer ranks when
    ``already_ranked=True``), draws smooth S-curve ribbons with circular rank badges, and
    annotates start/end ranks plus rank movement (``▲`` / ``▼`` / ``—``).

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    resolved_entity = resolve_column(entity_col, cfg, "zone")
    resolved_period = resolve_column(period_col, cfg, "period")
    validate_columns(df, [resolved_entity, resolved_period, value_col], context="rank_bump_chart")

    work = df.copy()
    work["_val"] = pd.to_numeric(work[value_col], errors="coerce")
    work = work.dropna(subset=["_val"])
    if work.empty:
        raise ValueError("rank_bump_chart: No valid numeric values to rank.")

    work["_ent"] = work[resolved_entity].astype(str)
    work["_per"] = work[resolved_period].astype(str)

    periods = (
        period_order
        if period_order is not None
        else ordered_levels(
            work["_per"], col=resolved_period, kind="periods", default="sorted", config=cfg
        )
    )
    if len(periods) < 2:
        raise ValueError("rank_bump_chart: At least 2 periods are required.")

    piv = work.pivot_table(index="_ent", columns="_per", values="_val", aggfunc="mean").reindex(
        columns=periods
    )
    if already_ranked:
        ranks = piv.copy()
    else:
        ranks = piv.rank(axis=0, ascending=not higher_is_better, method="first")

    entities = ranks.sort_values(by=periods[-1]).index.tolist()
    n_ent = len(entities)
    n_per = len(periods)

    default_cycle = [
        "#0077a3",
        "#2e9e6b",
        "#e68a00",
        "#8b5cf6",
        "#d94663",
        "#0d9488",
        "#4f46e5",
        "#b45309",
    ]
    highlight_set = set(highlight_entities or [])

    with mpl_theme(cfg):
        if ax is None:
            fig_h = max(4.8, 0.58 * n_ent + 1.8)
            fig, ax = plt.subplots(figsize=figsize or (11.2, fig_h))
        else:
            fig = ax.figure  # type: ignore[assignment]

        xs = np.arange(n_per, dtype=float)

        for idx, ent in enumerate(entities):
            ys = ranks.loc[ent].to_numpy(dtype=float)
            is_hi = (not highlight_set) or (ent in highlight_set)
            base_color = (
                palette[ent]
                if (palette and ent in palette)
                else default_cycle[idx % len(default_cycle)]
            )
            color = base_color if is_hi else "#cbd5e1"
            lw = 3.4 if is_hi else 1.8
            alpha = 0.94 if is_hi else 0.55
            z = 4 if is_hi else 2

            # Smooth cosine-interpolated S-curves between adjacent periods
            for p_i in range(n_per - 1):
                if np.isnan(ys[p_i]) or np.isnan(ys[p_i + 1]):
                    continue
                t = np.linspace(0.0, 1.0, 40)
                x_seg = xs[p_i] + t
                y_seg = ys[p_i] + (ys[p_i + 1] - ys[p_i]) * (0.5 - 0.5 * np.cos(np.pi * t))
                ax.plot(
                    x_seg,
                    y_seg,
                    color=color,
                    linewidth=lw,
                    alpha=alpha,
                    solid_capstyle="round",
                    zorder=z,
                )

            # Nodes with rank number inside
            valid_mask = ~np.isnan(ys)
            ax.scatter(
                xs[valid_mask],
                ys[valid_mask],
                s=220 if is_hi else 130,
                color=color,
                edgecolors="#ffffff",
                linewidths=1.8,
                zorder=z + 1,
            )
            for p_i in range(n_per):
                if not np.isnan(ys[p_i]):
                    ax.text(
                        xs[p_i],
                        ys[p_i],
                        f"{int(round(ys[p_i]))}",
                        ha="center",
                        va="center",
                        fontsize=cfg.theme.caption_size - 1,
                        fontweight="bold",
                        color=_contrast_text(color) if is_hi else "#475569",
                        zorder=z + 2,
                    )

            # Start label (left)
            if not np.isnan(ys[0]):
                ax.text(
                    -0.16,
                    ys[0],
                    ent,
                    ha="right",
                    va="center",
                    fontsize=cfg.theme.tick_size,
                    fontweight="bold" if is_hi else "normal",
                    color=cfg.theme.text_color if is_hi else cfg.theme.caption_color,
                )

            # End label + movement delta (right)
            if not np.isnan(ys[-1]):
                delta_str = ""
                if not np.isnan(ys[0]):
                    delta = int(round(ys[0] - ys[-1]))  # positive = improved rank
                    if delta > 0:
                        delta_str = f"  ▲{delta}"
                    elif delta < 0:
                        delta_str = f"  ▼{abs(delta)}"
                    else:
                        delta_str = "  —"
                ax.text(
                    n_per - 1 + 0.16,
                    ys[-1],
                    f"{ent}{delta_str}",
                    ha="left",
                    va="center",
                    fontsize=cfg.theme.tick_size,
                    fontweight="bold" if is_hi else "normal",
                    color=cfg.theme.text_color if is_hi else cfg.theme.caption_color,
                )

        ax.invert_yaxis()
        ax.set_xticks(xs)
        ax.set_xticklabels(periods, fontsize=cfg.theme.tick_size, fontweight="bold")
        ax.set_yticks([])
        ax.set_xlim(-1.05, n_per - 1 + 1.25)
        ax.set_ylim(n_ent + 0.6, 0.4)
        ax.yaxis.grid(False)
        ax.xaxis.grid(True, linestyle=":", color=cfg.theme.grid_color, zorder=0)
        for spine in ["left", "right", "top"]:
            ax.spines[spine].set_visible(False)

        style_axes(ax, title=None, xlabel=xlabel, ylabel=ylabel, config=cfg)
        ax.yaxis.grid(False)
        ax.xaxis.grid(True, linestyle=":", color=cfg.theme.grid_color, zorder=0)
        for spine in ["left", "right", "top"]:
            ax.spines[spine].set_visible(False)
        fig.suptitle(
            title,
            fontsize=cfg.theme.title_size + 1,
            fontweight=cfg.theme.title_weight,
            color=cfg.theme.text_color,
            y=0.98,
        )
        if subtitle:
            fig.text(
                0.5,
                0.915,
                subtitle,
                ha="center",
                va="top",
                fontsize=cfg.theme.subtitle_size,
                color=cfg.theme.caption_color,
            )
        fig.tight_layout(rect=(0.0, 0.0, 1.0, 0.88 if subtitle else 0.93))

    return fig, ax


def swim_season_calendar(
    df: pd.DataFrame,
    *,
    season_col: str = "Season",
    month_col: str = "Month",
    status_col: str = "Status",
    value_col: str | None = None,
    month_order: list[str] | None = None,
    season_order: list[str] | None = None,
    suitable_values: tuple[str, ...] = ("Green", "Suitable", "Pass", "A", "B"),
    palette: dict[str, str] | None = None,
    palette_name: str = "recreational_swim",
    show_season_summary: bool = True,
    title: str = "Swim Season Suitability Calendar",
    subtitle: str | None = None,
    xlabel: str = "",
    ylabel: str = "",
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Render a LAWA-style monthly swim-season calendar strip (season × month tiles).

    Each rounded tile is colored by recreational suitability (e.g., ``Green`` / ``Amber`` /
    ``Red`` or ``Suitable`` / ``Caution`` / ``Unsuitable``), with an optional right-hand
    ``% Suitable`` column per season.

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    validate_columns(df, [season_col, month_col, status_col], context="swim_season_calendar")

    work = df.copy()
    if work.empty:
        raise ValueError("swim_season_calendar: Input DataFrame is empty.")

    work["_s"] = work[season_col].astype(str)
    work["_m"] = work[month_col].astype(str)

    seasons = season_order if season_order is not None else list(dict.fromkeys(work["_s"]))
    months = month_order if month_order is not None else list(dict.fromkeys(work["_m"]))
    resolved_pal = resolve_palette(palette, cfg, palette_name)
    suit_set = {s.strip().upper() for s in suitable_values}

    piv_status = work.pivot_table(
        index="_s", columns="_m", values=status_col, aggfunc="first"
    ).reindex(index=seasons, columns=months)
    piv_val = (
        work.pivot_table(index="_s", columns="_m", values=value_col, aggfunc="first").reindex(
            index=seasons, columns=months
        )
        if value_col and value_col in work.columns
        else None
    )

    n_rows = len(seasons)
    n_cols = len(months)

    with mpl_theme(cfg):
        if ax is None:
            fig_w = max(7.2, 1.05 * n_cols + (2.6 if show_season_summary else 1.6))
            fig_h = max(3.6, 0.72 * n_rows + 1.8)
            fig, ax = plt.subplots(figsize=figsize or (fig_w, fig_h))
        else:
            fig = ax.figure  # type: ignore[assignment]

        ax.set_facecolor(cfg.theme.background_color)
        present_statuses: list[str] = []

        for r_idx, season in enumerate(seasons):
            y = n_rows - 1 - r_idx
            valid_count = 0
            suit_count = 0
            for c_idx, month in enumerate(months):
                val = piv_status.loc[season, month]
                if pd.isna(val):
                    color = "#eef1f5"
                    txt = "—"
                    t_col = "#94a3b8"
                else:
                    status = str(val)
                    if status not in present_statuses:
                        present_statuses.append(status)
                    color = resolved_pal.get(status, "#cbd5e1")
                    t_col = _contrast_text(color)
                    valid_count += 1
                    if status.strip().upper() in suit_set:
                        suit_count += 1
                    if piv_val is not None and not pd.isna(piv_val.loc[season, month]):
                        txt = str(piv_val.loc[season, month])
                    else:
                        txt = status[:1].upper()

                ax.add_patch(
                    FancyBboxPatch(
                        (c_idx + 0.08, y + 0.12),
                        0.84,
                        0.76,
                        boxstyle="round,pad=0.02,rounding_size=0.14",
                        facecolor=color,
                        edgecolor="#ffffff",
                        linewidth=1.5,
                        zorder=2,
                    )
                )
                ax.text(
                    c_idx + 0.5,
                    y + 0.5,
                    txt,
                    ha="center",
                    va="center",
                    fontsize=cfg.theme.tick_size,
                    fontweight="bold",
                    color=t_col,
                    zorder=3,
                )

            if show_season_summary:
                pct = 100.0 * suit_count / valid_count if valid_count > 0 else 0.0
                ax.text(
                    n_cols + 0.25,
                    y + 0.5,
                    f"{pct:.0f}%",
                    ha="left",
                    va="center",
                    fontsize=cfg.theme.tick_size,
                    fontweight="bold",
                    color="#2e7d32" if pct >= 80 else ("#b45309" if pct >= 50 else "#c62828"),
                )

        if show_season_summary:
            ax.text(
                n_cols + 0.25,
                n_rows + 0.15,
                "% Suitable",
                ha="left",
                va="bottom",
                fontsize=cfg.theme.caption_size,
                fontweight="bold",
                color=cfg.theme.caption_color,
            )

        ax.set_xticks([i + 0.5 for i in range(n_cols)])
        ax.set_xticklabels(months, fontsize=cfg.theme.tick_size, fontweight="bold")
        ax.xaxis.tick_top()
        ax.set_yticks([n_rows - 1 - i + 0.5 for i in range(n_rows)])
        ax.set_yticklabels(seasons, fontsize=cfg.theme.tick_size, fontweight="bold")
        ax.tick_params(length=0, pad=6)
        ax.set_xlim(0, n_cols + (1.35 if show_season_summary else 0.15))
        ax.set_ylim(-0.05, n_rows + 0.15)
        for spine in ax.spines.values():
            spine.set_visible(False)

        if present_statuses:
            handles = [
                FancyBboxPatch(
                    (0, 0),
                    1,
                    1,
                    boxstyle="round,pad=0.1",
                    facecolor=resolved_pal.get(s, "#cbd5e1"),
                    edgecolor="none",
                )
                for s in present_statuses
            ]
            ax.legend(
                handles,
                present_statuses,
                loc="upper center",
                bbox_to_anchor=(0.45, -0.06),
                ncol=min(len(present_statuses), 5),
                frameon=False,
                fontsize=cfg.theme.legend_size,
            )

        fig.suptitle(
            title,
            fontsize=cfg.theme.title_size + 1,
            fontweight=cfg.theme.title_weight,
            color=cfg.theme.text_color,
            y=0.98,
        )
        if subtitle:
            fig.text(
                0.5,
                0.915,
                subtitle,
                ha="center",
                va="top",
                fontsize=cfg.theme.subtitle_size,
                color=cfg.theme.caption_color,
            )
        fig.subplots_adjust(top=0.80 if subtitle else 0.85, bottom=0.14)

    return fig, ax


def intervention_spotlight_card(
    *,
    site_name: str,
    intervention_title: str,
    indicator_label: str,
    before_grade: str,
    after_grade: str,
    before_value: float,
    after_value: float,
    unit: str = "",
    before_period: str = "Before",
    after_period: str = "After",
    indicator: str | None = None,
    indicator_directions: dict[str, str] | None = None,
    lower_is_better: bool | None = None,
    timeseries_df: pd.DataFrame | None = None,
    period_col: str | None = None,
    value_col: str | None = None,
    intervention_index: float | None = None,
    intervention_label: str = "Upgrade",
    summary_note: str | None = None,
    palette: dict[str, str] | None = None,
    figsize: tuple[float, float] = (10.8, 4.6),
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Render a Before-and-After catchment intervention / upgrade spotlight card.

    Pairs **Before** vs **After** NPS-FM grade badges and a bold headline ``% change``
    callout with a mini trend sparkline (when ``timeseries_df`` is provided) or a
    Before/After comparison bar.

    When ``lower_is_better`` is ``None``, polarity is resolved from ``indicator`` (or
    ``indicator_label``) via ``indicator_directions`` / ``config.indicator_directions``.

    Returns:
        Tuple of ``(fig, ax)`` where ``ax`` is the primary card canvas.
    """
    from stplot.config import is_lower_better

    cfg = ensure_config(config)
    resolved_pal = resolve_palette(palette, cfg, "state_bands")
    resolved_lower_better = is_lower_better(
        indicator or indicator_label,
        cfg,
        lower_is_better=lower_is_better,
        overrides=indicator_directions,
        default=True,
    )

    pct_change = (
        100.0 * (after_value - before_value) / abs(before_value) if before_value != 0 else 0.0
    )
    improved = (pct_change < 0) if resolved_lower_better else (pct_change > 0)
    kpi_color = "#2e7d32" if improved else ("#c62828" if pct_change != 0 else "#475569")
    kpi_text = f"{pct_change:+.0f}%"

    with mpl_theme(cfg):
        fig = plt.figure(figsize=figsize, facecolor="#ffffff")
        ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
        ax.set_xlim(0, 10)
        ax.set_ylim(0, 5)
        ax.axis("off")

        # Card outer frame
        ax.add_patch(
            FancyBboxPatch(
                (0.15, 0.15),
                9.7,
                4.7,
                boxstyle="round,pad=0.02,rounding_size=0.18",
                facecolor="#f9fbfd",
                edgecolor="#d7e0ea",
                linewidth=1.5,
                zorder=1,
            )
        )

        # Header banner
        ax.add_patch(
            FancyBboxPatch(
                (0.15, 3.85),
                9.7,
                1.0,
                boxstyle="round,pad=0.02,rounding_size=0.18",
                facecolor=cfg.theme.accent_color,
                edgecolor="none",
                zorder=2,
            )
        )
        ax.text(
            0.48,
            4.48,
            intervention_title,
            ha="left",
            va="center",
            fontsize=cfg.theme.title_size + 1,
            fontweight="bold",
            color="#ffffff",
            zorder=3,
        )
        ax.text(
            0.48,
            4.10,
            f"{site_name}  •  {indicator_label}",
            ha="left",
            va="center",
            fontsize=cfg.theme.subtitle_size,
            color="#e2f1f8",
            zorder=3,
        )

        # Left panel: Before -> After grade badges
        b_col = resolved_pal.get(before_grade, "#94a3b8")
        a_col = resolved_pal.get(after_grade, "#2e9e6b")

        def _draw_badge(x0: float, grade: str, col: str, period_txt: str, val: float) -> None:
            ax.add_patch(
                FancyBboxPatch(
                    (x0, 2.15),
                    1.35,
                    1.22,
                    boxstyle="round,pad=0.02,rounding_size=0.16",
                    facecolor=col,
                    edgecolor="#ffffff",
                    linewidth=2.0,
                    zorder=3,
                )
            )
            ax.text(
                x0 + 0.675,
                2.82,
                grade,
                ha="center",
                va="center",
                fontsize=24,
                fontweight="bold",
                color=_contrast_text(col),
                zorder=4,
            )
            ax.text(
                x0 + 0.675,
                2.32,
                period_txt,
                ha="center",
                va="center",
                fontsize=cfg.theme.caption_size - 0.5,
                fontweight="bold",
                color=_contrast_text(col),
                alpha=0.92,
                zorder=4,
            )
            val_str = f"{val:g} {unit}".strip()
            ax.text(
                x0 + 0.675,
                1.86,
                val_str,
                ha="center",
                va="center",
                fontsize=cfg.theme.tick_size,
                fontweight="bold",
                color=cfg.theme.text_color,
                zorder=4,
            )

        _draw_badge(0.55, before_grade, b_col, before_period, before_value)
        ax.annotate(
            "",
            xy=(2.72, 2.76),
            xytext=(2.05, 2.76),
            arrowprops={"arrowstyle": "-|>", "color": cfg.theme.text_color, "lw": 2.8},
            zorder=4,
        )
        _draw_badge(2.85, after_grade, a_col, after_period, after_value)

        # Headline % change callout pill
        ax.add_patch(
            FancyBboxPatch(
                (0.55, 0.78),
                3.65,
                0.80,
                boxstyle="round,pad=0.02,rounding_size=0.14",
                facecolor="#ffffff",
                edgecolor=kpi_color,
                linewidth=1.8,
                zorder=3,
            )
        )
        ax.text(
            1.45,
            1.18,
            kpi_text,
            ha="center",
            va="center",
            fontsize=22,
            fontweight="bold",
            color=kpi_color,
            zorder=4,
        )
        change_desc = (
            "Reduction" if pct_change < 0 else ("Increase" if pct_change > 0 else "No change")
        )
        ax.text(
            2.45,
            1.28,
            change_desc,
            ha="left",
            va="center",
            fontsize=cfg.theme.tick_size,
            fontweight="bold",
            color=cfg.theme.text_color,
            zorder=4,
        )
        ax.text(
            2.45,
            0.98,
            "Post-intervention",
            ha="left",
            va="center",
            fontsize=cfg.theme.caption_size - 0.5,
            color=cfg.theme.caption_color,
            zorder=4,
        )

        # Right panel: Mini trend sparkline or Before/After comparison bar
        ax_sub = fig.add_axes([0.505, 0.22, 0.445, 0.49])
        ax_sub.set_facecolor("#ffffff")

        if timeseries_df is not None and not timeseries_df.empty:
            p_col = resolve_column(period_col, cfg, "period")
            v_col = resolve_column(value_col, cfg, "state_value")
            validate_columns(timeseries_df, [p_col, v_col], context="intervention_spotlight_card")
            ts = timeseries_df.copy().reset_index(drop=True)
            xs_ts = np.arange(len(ts), dtype=float)
            ys_ts = pd.to_numeric(ts[v_col], errors="coerce").to_numpy(dtype=float)

            split_x = (
                float(intervention_index) if intervention_index is not None else (len(ts) - 1) / 2.0
            )
            ax_sub.axvspan(-0.3, split_x, facecolor=b_col, alpha=0.10, zorder=0)
            ax_sub.axvspan(split_x, len(ts) - 0.7, facecolor=a_col, alpha=0.12, zorder=0)
            ax_sub.axvline(
                split_x, color=cfg.theme.text_color, linestyle="--", linewidth=1.4, zorder=2
            )
            ax_sub.text(
                split_x + 0.12,
                float(np.nanmax(ys_ts)) * 0.98,
                intervention_label,
                ha="left",
                va="top",
                fontsize=cfg.theme.caption_size - 0.5,
                fontweight="bold",
                color=cfg.theme.text_color,
                zorder=4,
            )

            ax_sub.plot(
                xs_ts,
                ys_ts,
                color=cfg.theme.accent_color,
                linewidth=2.4,
                marker="o",
                markersize=5.5,
                zorder=3,
            )
            ax_sub.fill_between(xs_ts, ys_ts, color=cfg.theme.accent_color, alpha=0.08, zorder=1)
            step = max(1, math.ceil(len(ts) / 6))
            tick_idx = list(range(0, len(ts), step))
            if (len(ts) - 1) not in tick_idx:
                tick_idx.append(len(ts) - 1)
            ax_sub.set_xticks(tick_idx)
            ax_sub.set_xticklabels(
                [str(ts[p_col].iloc[i]) for i in tick_idx],
                fontsize=cfg.theme.caption_size - 0.5,
            )
            ax_sub.set_ylabel(unit, fontsize=cfg.theme.caption_size)
            ax_sub.set_xlim(-0.3, len(ts) - 0.7)
            ax_sub.set_ylim(bottom=0, top=float(np.nanmax(ys_ts)) * 1.15)
        else:
            ax_sub.bar(
                [0, 1], [before_value, after_value], color=[b_col, a_col], width=0.52, zorder=3
            )
            ax_sub.set_xticks([0, 1])
            ax_sub.set_xticklabels(
                [before_period, after_period], fontsize=cfg.theme.tick_size, fontweight="bold"
            )
            ax_sub.set_ylabel(unit, fontsize=cfg.theme.caption_size)
            ax_sub.set_ylim(0, max(before_value, after_value) * 1.25)

        ax_sub.yaxis.grid(True, linestyle=":", color=cfg.theme.grid_color, zorder=0)
        ax_sub.xaxis.grid(False)
        ax_sub.spines["top"].set_visible(False)
        ax_sub.spines["right"].set_visible(False)

        if summary_note:
            ax.text(
                0.48,
                0.42,
                summary_note,
                ha="left",
                va="center",
                fontsize=cfg.theme.caption_size,
                style="italic",
                color=cfg.theme.caption_color,
                zorder=4,
            )

    return fig, ax


@counts_results
def top_bottom_sites_plot(
    df: pd.DataFrame,
    *,
    n: int = 5,
    site_col: str | None = None,
    value_col: str | None = None,
    band_col: str | None = None,
    trend_col: str | None = None,
    indicator_col: str | None = None,
    indicator: str | None = None,
    lower_is_better: bool | None = None,
    indicator_directions: dict[str, str] | None = None,
    unit: str = "",
    log_scale: bool = False,
    show_median_line: bool = True,
    median_label: str = "Regional Median",
    palette: dict[str, str] | None = None,
    palette_name: str = "state_bands",
    title: str = "Best & Worst Performing Sites",
    subtitle: str | None = None,
    xlabel: str | None = None,
    figsize: tuple[float, float] | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, tuple[Axes, Axes]]:
    """Plot the Best ``n`` and Worst ``n`` sites on a shared scale with a Regional Median line.

    Automatically resolves indicator polarity via ``config.indicator_directions`` (lowest values
    = Best for DRP/E. coli; highest values = Best for Clarity/MCI) and plots each site colored
    by its State Band alongside optional directional trend symbols (``↗`` / ``→`` / ``↘``).

    Returns:
        Tuple of ``(fig, (ax_best, ax_worst))``.
    """
    from stplot.theme.mpl import format_log_axis
    from stplot.transform.tables import select_top_bottom_sites

    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "site_id")
    r_val = resolve_column(value_col, cfg, "state_value")
    r_band = band_col if band_col is not None else cfg.columns.get("state_band")
    r_trend = trend_col if trend_col is not None else cfg.columns.get("trend_direction")
    validate_columns(df, [r_site, r_val], context="top_bottom_sites_plot")

    all_vals = pd.to_numeric(df[r_val], errors="coerce").dropna()
    if log_scale:
        all_vals = all_vals[all_vals > 0]
    if all_vals.empty:
        raise ValueError("top_bottom_sites_plot: No valid numeric values to plot.")
    reg_median = float(all_vals.median())

    work_df = df.copy()
    if log_scale:
        work_df = work_df[pd.to_numeric(work_df[r_val], errors="coerce") > 0].copy()

    selected = select_top_bottom_sites(
        work_df,
        n=n,
        value_col=r_val,
        indicator_col=indicator_col,
        indicator=indicator,
        lower_is_better=lower_is_better,
        indicator_directions=indicator_directions,
        group_label_col="_rank_grp",
        config=cfg,
    )
    groups = list(dict.fromkeys(selected["_rank_grp"].tolist()))
    best_df = selected[selected["_rank_grp"] == groups[0]].reset_index(drop=True)
    worst_df = (
        selected[selected["_rank_grp"] == groups[1]].reset_index(drop=True)
        if len(groups) > 1
        else pd.DataFrame(columns=selected.columns)
    )

    pal = resolve_palette(palette, cfg, palette_name)
    sym_map = {"Improving": "↗", "Indeterminate": "→", "Degrading": "↘"}
    sel_vals = pd.to_numeric(selected[r_val], errors="coerce")
    xmin = float(sel_vals.min()) * 0.5 if log_scale else 0.0
    xmax = float(sel_vals.max()) * (2.6 if log_scale else 1.24)

    with mpl_theme(cfg):
        n_rows = max(len(best_df), 1) + max(len(worst_df), 1)
        fig_h = max(5.2, 0.48 * n_rows + 2.4)
        fig, (ax_top, ax_bot) = plt.subplots(
            2,
            1,
            figsize=figsize or (10.6, fig_h),
            sharex=True,
            gridspec_kw={
                "height_ratios": [max(len(best_df), 1), max(len(worst_df), 1)],
                "hspace": 0.34,
            },
        )

        def _plot_panel(ax_p: Axes, sub: pd.DataFrame, header: str, accent: str) -> None:
            if sub.empty:
                ax_p.axis("off")
                return
            ys = np.arange(len(sub))[::-1]
            vals = pd.to_numeric(sub[r_val], errors="coerce").to_numpy(dtype=float)
            colors = [
                pal.get(str(b), cfg.theme.accent_color)
                for b in (sub[r_band] if (r_band and r_band in sub.columns) else [None] * len(sub))
            ]
            if log_scale:
                ax_p.barh(
                    ys,
                    vals - xmin,
                    left=xmin,
                    height=0.62,
                    color=colors,
                    edgecolor="#ffffff",
                    lw=0.8,
                    zorder=3,
                )
            else:
                ax_p.barh(
                    ys, vals, height=0.62, color=colors, edgecolor="#ffffff", lw=0.8, zorder=3
                )
            if show_median_line:
                ax_p.axvline(
                    reg_median,
                    color="#1e2a38",
                    linestyle="--",
                    linewidth=1.4,
                    zorder=4,
                )
            for idx, (y, v) in enumerate(zip(ys, vals, strict=True)):
                parts = [f"{v:g} {unit}".strip()]
                if r_band and r_band in sub.columns and pd.notna(sub[r_band].iloc[idx]):
                    parts.append(f"({sub[r_band].iloc[idx]})")
                if r_trend and r_trend in sub.columns and pd.notna(sub[r_trend].iloc[idx]):
                    tr = str(sub[r_trend].iloc[idx])
                    if tr in sym_map:
                        parts.append(sym_map[tr])
                txt_x = v * 1.12 if log_scale else (v + xmax * 0.015)
                ax_p.text(
                    txt_x,
                    y,
                    " ".join(parts),
                    ha="left",
                    va="center",
                    fontsize=cfg.theme.caption_size,
                    fontweight="bold",
                    color=cfg.theme.text_color,
                    zorder=5,
                )
            ax_p.set_yticks(ys)
            ax_p.set_yticklabels(
                sub[r_site].astype(str).tolist(),
                fontsize=cfg.theme.tick_size,
                fontweight="bold",
            )
            ax_p.set_xlim(xmin, xmax)
            if log_scale:
                format_log_axis(ax_p, "x")
            ax_p.set_title(
                header,
                loc="left",
                fontsize=cfg.theme.label_size,
                fontweight="bold",
                color=accent,
                pad=6,
            )
            style_axes(ax_p, title=None, config=cfg)
            ax_p.yaxis.grid(False)

        _plot_panel(ax_top, best_df, f"Best {len(best_df)} Sites", "#2e7d32")
        _plot_panel(ax_bot, worst_df, f"Worst {len(worst_df)} Sites", "#c62828")

        if show_median_line and not best_df.empty:
            med_x = reg_median * 1.10 if log_scale else (reg_median + xmax * 0.012)
            ax_top.text(
                med_x,
                len(best_df) - 0.55,
                f"{median_label}: {reg_median:g} {unit}".strip(),
                ha="left",
                va="top",
                fontsize=cfg.theme.caption_size - 0.5,
                fontweight="bold",
                color="#1e2a38",
                bbox={"boxstyle": "round,pad=0.18", "facecolor": "#ffffff", "edgecolor": "#cbd5e1"},
                zorder=6,
            )

        val_label = column_display_label(r_val, cfg)
        ax_bot.set_xlabel(
            xlabel or (f"{val_label} ({unit})" if unit else val_label),
            fontsize=cfg.theme.label_size,
            color=cfg.theme.text_color,
        )
        fig.suptitle(
            title,
            fontsize=cfg.theme.title_size + 1,
            fontweight=cfg.theme.title_weight,
            color=cfg.theme.text_color,
            y=0.98,
        )
        if subtitle:
            fig.text(
                0.5,
                0.925,
                subtitle,
                ha="center",
                va="top",
                fontsize=cfg.theme.subtitle_size,
                color=cfg.theme.caption_color,
            )
        fig.subplots_adjust(left=0.28, right=0.96, top=0.84 if subtitle else 0.89, bottom=0.10)

    return fig, (ax_top, ax_bot)
