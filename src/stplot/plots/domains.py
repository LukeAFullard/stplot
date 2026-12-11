"""Multi-domain infographic templates (Rivers, Lakes, Estuaries, Coastal, Discharges)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch, Polygon, Rectangle

from stplot.config import (
    Config,
    ensure_config,
    resolve_category_order,
    resolve_column,
    resolve_label,
    resolve_palette,
)
from stplot.theme.colors import contrast_text_color as _contrast_text
from stplot.theme.mpl import mpl_theme
from stplot.transform.columns import validate_columns
from stplot.transform.status import counts_results


def domain_summary_strip(
    domains: list[dict[str, Any]],
    *,
    palette: dict[str, str] | None = None,
    palette_name: str = "state_bands",
    title: str = "Regional Water Quality — Multi-Domain Overview",
    subtitle: str | None = None,
    figsize: tuple[float, float] | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Render a horizontal strip of domain cards (Rivers SoE/Impact, Lakes, Estuaries, etc.).

    Each dict in ``domains`` supports:
      - ``name`` (str): Domain title (e.g., ``"Rivers (SoE)"``, ``"Lakes"``, ``"Discharges"``)
      - ``headline`` (str): Bold KPI value (e.g., ``"74%"`` or ``"Band B"``)
      - ``headline_label`` (str): Short KPI subtitle (e.g., ``"Band A/B"`` or ``"Passing"``)
      - ``n_sites`` (int): Number of monitored sites
      - ``proportions`` (dict[str, float]): Category -> percentage (sums to ~100) for mini bar
      - ``trend`` (str, optional): ``"Improving"``, ``"Indeterminate"``, or ``"Degrading"``
      - ``accent`` (str, optional): Optional top-bar hex color override

    Returns:
        Tuple of ``(fig, ax)``.
    """
    if not domains:
        raise ValueError("domain_summary_strip: 'domains' list cannot be empty.")

    cfg = ensure_config(config)
    resolved_pal = resolve_palette(palette, cfg, palette_name)
    trend_pal = resolve_palette(None, cfg, "trend_directions")
    trend_sym = {
        "Improving": "↗ Improving",
        "Indeterminate": "→ Stable",
        "Degrading": "↘ Degrading",
    }

    n = len(domains)
    n_cols = min(n, 6)
    n_rows = int(np.ceil(n / n_cols))

    with mpl_theme(cfg):
        fig_w = max(11.0, 2.25 * n_cols + 0.8)
        fig_h = 3.2 * n_rows + (1.1 if subtitle else 0.85)
        fig = plt.figure(figsize=figsize or (fig_w, fig_h), facecolor="#ffffff")
        ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
        ax.set_xlim(0, n_cols * 2.2 + 0.3)
        ax.set_ylim(0, n_rows * 2.9 + 1.1)
        ax.axis("off")

        top_y = n_rows * 2.9 + 0.72
        ax.text(
            0.25,
            top_y,
            title,
            ha="left",
            va="center",
            fontsize=cfg.theme.title_size + 1.5,
            fontweight="bold",
            color=cfg.theme.text_color,
        )
        if subtitle:
            ax.text(
                0.25,
                top_y - 0.36,
                subtitle,
                ha="left",
                va="center",
                fontsize=cfg.theme.subtitle_size,
                color=cfg.theme.caption_color,
            )

        order = (
            resolve_category_order(None, cfg, palette_name)
            if palette_name in cfg.category_orders
            else list(resolved_pal.keys())
        )
        card_w = 1.98
        card_h = 2.48
        x_gap = 0.22
        y_gap = 0.38

        for idx, item in enumerate(domains):
            r = idx // n_cols
            c = idx % n_cols
            x0 = 0.25 + c * (card_w + x_gap)
            y0 = (n_rows - 1 - r) * (card_h + y_gap) + 0.18
            accent = item.get("accent") or cfg.theme.accent_color

            # Card body
            ax.add_patch(
                FancyBboxPatch(
                    (x0, y0),
                    card_w,
                    card_h,
                    boxstyle="round,pad=0.02,rounding_size=0.14",
                    facecolor="#f9fbfd",
                    edgecolor="#d7e0ea",
                    linewidth=1.3,
                    zorder=1,
                )
            )
            # Top accent bar
            ax.add_patch(
                FancyBboxPatch(
                    (x0, y0 + card_h - 0.42),
                    card_w,
                    0.42,
                    boxstyle="round,pad=0.02,rounding_size=0.12",
                    facecolor=accent,
                    edgecolor="none",
                    zorder=2,
                )
            )
            ax.text(
                x0 + card_w / 2.0,
                y0 + card_h - 0.21,
                str(item["name"]),
                ha="center",
                va="center",
                fontsize=cfg.theme.tick_size,
                fontweight="bold",
                color=_contrast_text(accent),
                zorder=3,
            )

            # Headline KPI
            ax.text(
                x0 + card_w / 2.0,
                y0 + 1.56,
                str(item.get("headline", "—")),
                ha="center",
                va="center",
                fontsize=20,
                fontweight="bold",
                color=cfg.theme.text_color,
                zorder=3,
            )
            ax.text(
                x0 + card_w / 2.0,
                y0 + 1.18,
                str(item.get("headline_label", "")),
                ha="center",
                va="center",
                fontsize=cfg.theme.caption_size - 0.5,
                color=cfg.theme.caption_color,
                zorder=3,
            )
            if "n_sites" in item:
                ax.text(
                    x0 + card_w / 2.0,
                    y0 + 0.94,
                    f"n = {item['n_sites']} sites",
                    ha="center",
                    va="center",
                    fontsize=cfg.theme.caption_size - 1.0,
                    fontweight="bold",
                    color="#475569",
                    zorder=3,
                )

            # Mini 100% stacked proportion bar
            props = item.get("proportions", {})
            if props:
                bar_x = x0 + 0.14
                bar_w = card_w - 0.28
                bar_y = y0 + 0.54
                bar_h = 0.22
                tot = sum(max(float(v), 0.0) for v in props.values()) or 1.0
                cats = [k for k in order if k in props] + [k for k in props if k not in order]
                curr = bar_x
                for cat in cats:
                    seg_w = bar_w * (max(float(props[cat]), 0.0) / tot)
                    if seg_w <= 0:
                        continue
                    ax.add_patch(
                        Rectangle(
                            (curr, bar_y),
                            seg_w,
                            bar_h,
                            facecolor=resolved_pal.get(cat, "#cbd5e1"),
                            edgecolor="#ffffff",
                            linewidth=0.5,
                            zorder=3,
                        )
                    )
                    curr += seg_w

            # Optional trend pill
            tr = item.get("trend")
            if tr:
                t_col = trend_pal.get(str(tr), "#cbd5e1")
                ax.add_patch(
                    FancyBboxPatch(
                        (x0 + 0.24, y0 + 0.14),
                        card_w - 0.48,
                        0.28,
                        boxstyle="round,pad=0.02,rounding_size=0.08",
                        facecolor=t_col,
                        edgecolor="none",
                        alpha=0.90,
                        zorder=3,
                    )
                )
                ax.text(
                    x0 + card_w / 2.0,
                    y0 + 0.28,
                    trend_sym.get(str(tr), str(tr)),
                    ha="center",
                    va="center",
                    fontsize=cfg.theme.caption_size - 1.2,
                    fontweight="bold",
                    color=_contrast_text(t_col),
                    zorder=4,
                )

    return fig, ax


def discharge_impact_card(
    df: pd.DataFrame,
    *,
    discharge_name: str,
    receiving_water: str,
    compliance_status: str = "Compliant",
    indicator_col: str | None = None,
    upstream_grade_col: str = "Upstream_Grade",
    downstream_grade_col: str = "Downstream_Grade",
    upstream_value_col: str = "Upstream_Value",
    downstream_value_col: str = "Downstream_Value",
    unit_col: str | None = "Unit",
    palette: dict[str, str] | None = None,
    palette_name: str = "state_bands",
    summary_note: str | None = None,
    figsize: tuple[float, float] | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Render a point-source Discharge Impact Card comparing Upstream (u/s) vs Downstream (d/s).

    Displays a compliance status header banner and one row per indicator showing:
      - Indicator label
      - Upstream NOF Grade / Pass badge -> Downstream badge
      - Numeric u/s vs d/s values and `% change` callout bar

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    r_ind = resolve_column(indicator_col, cfg, "indicator")
    validate_columns(
        df,
        [r_ind, upstream_grade_col, downstream_grade_col, upstream_value_col, downstream_value_col],
        context="discharge_impact_card",
    )

    work = df.copy().reset_index(drop=True)
    if work.empty:
        raise ValueError("discharge_impact_card: Input DataFrame is empty.")

    pal = resolve_palette(palette, cfg, palette_name)
    n = len(work)

    status_lower = compliance_status.strip().lower()
    if "non" in status_lower or "fail" in status_lower or "breach" in status_lower:
        header_col = "#c62828"
    elif "partial" in status_lower or "caution" in status_lower:
        header_col = "#d97706"
    else:
        header_col = "#2e7d32"

    with mpl_theme(cfg):
        fig_h = max(4.0, 0.72 * n + 2.3)
        fig = plt.figure(figsize=figsize or (10.6, fig_h), facecolor="#ffffff")
        ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
        ax.set_xlim(0, 10)
        ax.set_ylim(0, n + 2.5)
        ax.axis("off")

        # Outer card frame
        ax.add_patch(
            FancyBboxPatch(
                (0.15, 0.15),
                9.7,
                n + 2.2,
                boxstyle="round,pad=0.02,rounding_size=0.16",
                facecolor="#f9fbfd",
                edgecolor="#d7e0ea",
                linewidth=1.4,
                zorder=1,
            )
        )

        # Header banner
        ax.add_patch(
            FancyBboxPatch(
                (0.15, n + 1.35),
                9.7,
                1.0,
                boxstyle="round,pad=0.02,rounding_size=0.16",
                facecolor="#1e2a38",
                edgecolor="none",
                zorder=2,
            )
        )
        ax.text(
            0.45,
            n + 2.00,
            discharge_name,
            ha="left",
            va="center",
            fontsize=cfg.theme.title_size + 1,
            fontweight="bold",
            color="#ffffff",
            zorder=3,
        )
        ax.text(
            0.45,
            n + 1.62,
            f"Receiving water: {receiving_water}",
            ha="left",
            va="center",
            fontsize=cfg.theme.subtitle_size - 0.5,
            color="#cbd5e1",
            zorder=3,
        )
        # Compliance pill
        ax.add_patch(
            FancyBboxPatch(
                (7.45, n + 1.58),
                2.15,
                0.52,
                boxstyle="round,pad=0.02,rounding_size=0.12",
                facecolor=header_col,
                edgecolor="#ffffff",
                linewidth=1.2,
                zorder=3,
            )
        )
        ax.text(
            8.525,
            n + 1.84,
            compliance_status,
            ha="center",
            va="center",
            fontsize=cfg.theme.tick_size,
            fontweight="bold",
            color=_contrast_text(header_col),
            zorder=4,
        )

        # Column headers
        hy = n + 1.02
        for hx, htxt, ha in [
            (0.45, "Parameter", "left"),
            (3.75, "Upstream (u/s)", "center"),
            (5.55, "Downstream (d/s)", "center"),
            (8.25, "Downstream Change", "center"),
        ]:
            ax.text(
                hx,
                hy,
                htxt,
                ha=ha,
                va="center",
                fontsize=cfg.theme.caption_size,
                fontweight="bold",
                color=cfg.theme.caption_color,
                zorder=3,
            )
        ax.plot([0.35, 9.65], [hy - 0.24, hy - 0.24], color="#d7e0ea", linewidth=1.0, zorder=2)

        for idx, row in work.iterrows():
            y = n + 0.36 - idx * 0.92
            ind = resolve_label(str(row[r_ind]), cfg)
            ug = str(row[upstream_grade_col])
            dg = str(row[downstream_grade_col])
            uv = float(row[upstream_value_col])
            dv = float(row[downstream_value_col])
            unit = (
                str(row[unit_col])
                if (unit_col and unit_col in work.columns and pd.notna(row[unit_col]))
                else ""
            )
            pct = 100.0 * (dv - uv) / abs(uv) if uv != 0 else 0.0

            ax.plot([0.35, 9.65], [y - 0.44, y - 0.44], color="#e2e8f0", linewidth=0.7, zorder=2)
            ax.text(
                0.45,
                y,
                ind,
                ha="left",
                va="center",
                fontsize=cfg.theme.tick_size,
                fontweight="bold",
                color=cfg.theme.text_color,
                zorder=3,
            )

            # Upstream badge + value
            u_col = pal.get(ug, "#bdbdbd")
            ax.add_patch(
                FancyBboxPatch(
                    (3.15, y - 0.22),
                    0.50,
                    0.44,
                    boxstyle="round,pad=0.02,rounding_size=0.08",
                    facecolor=u_col,
                    edgecolor="#ffffff",
                    zorder=3,
                )
            )
            ax.text(
                3.40,
                y,
                ug,
                ha="center",
                va="center",
                fontsize=cfg.theme.tick_size - 0.5,
                fontweight="bold",
                color=_contrast_text(u_col),
                zorder=4,
            )
            ax.text(
                3.76,
                y,
                f"{uv:g} {unit}".strip(),
                ha="left",
                va="center",
                fontsize=cfg.theme.caption_size - 0.5,
                color=cfg.theme.text_color,
                zorder=3,
            )

            # Arrow u/s -> d/s
            ax.annotate(
                "",
                xy=(5.02, y),
                xytext=(4.62, y),
                arrowprops={"arrowstyle": "-|>", "color": "#64748b", "lw": 1.6},
                zorder=3,
            )

            # Downstream badge + value
            d_col = pal.get(dg, "#bdbdbd")
            ax.add_patch(
                FancyBboxPatch(
                    (5.10, y - 0.22),
                    0.50,
                    0.44,
                    boxstyle="round,pad=0.02,rounding_size=0.08",
                    facecolor=d_col,
                    edgecolor="#ffffff",
                    zorder=3,
                )
            )
            ax.text(
                5.35,
                y,
                dg,
                ha="center",
                va="center",
                fontsize=cfg.theme.tick_size - 0.5,
                fontweight="bold",
                color=_contrast_text(d_col),
                zorder=4,
            )
            ax.text(
                5.72,
                y,
                f"{dv:g} {unit}".strip(),
                ha="left",
                va="center",
                fontsize=cfg.theme.caption_size - 0.5,
                color=cfg.theme.text_color,
                zorder=3,
            )

            # Mini delta bar + % label
            bar_x0 = 7.35
            bar_max_w = 1.35
            bar_w = bar_max_w * min(abs(pct) / 100.0, 1.0)
            bar_col = "#c62828" if pct > 10 else ("#2e7d32" if pct < -5 else "#64748b")
            ax.add_patch(
                Rectangle(
                    (bar_x0, y - 0.13),
                    bar_max_w,
                    0.26,
                    facecolor="#e5e9f0",
                    edgecolor="none",
                    zorder=2,
                )
            )
            ax.add_patch(
                Rectangle(
                    (bar_x0, y - 0.13), bar_w, 0.26, facecolor=bar_col, edgecolor="none", zorder=3
                )
            )
            ax.text(
                bar_x0 + bar_max_w + 0.12,
                y,
                f"{pct:+.0f}%",
                ha="left",
                va="center",
                fontsize=cfg.theme.caption_size,
                fontweight="bold",
                color=bar_col,
                zorder=4,
            )

        if summary_note:
            ax.text(
                0.45,
                0.45,
                summary_note,
                ha="left",
                va="center",
                fontsize=cfg.theme.caption_size,
                style="italic",
                color=cfg.theme.caption_color,
                zorder=3,
            )

    return fig, ax


@counts_results
def _one_row_per(df: pd.DataFrame, col: str, context: str, what: str) -> None:
    """Cards show one row per indicator: refuse several sites / periods at once."""
    dup = df[col][df[col].duplicated()].astype(str).unique().tolist()
    if dup:
        raise ValueError(
            f"{context}: give one {what}'s results for one period (one row per "
            f"'{col}'); {', '.join(dup[:3])}{' ...' if len(dup) > 3 else ''} appear more "
            "than once. Filter the data to one site and period first."
        )


def lake_health_card(
    attributes_df: pd.DataFrame,
    *,
    lake_name: str,
    fmu_name: str | None = None,
    tli_score: float,
    period: str = "2021–2025",
    indicator_col: str | None = None,
    band_col: str | None = None,
    value_col: str | None = None,
    trend_col: str | None = None,
    palette: dict[str, str] | None = None,
    summary_note: str | None = None,
    figsize: tuple[float, float] = (10.6, 5.2),
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Render a Lake Health & Trophic Level Index (TLI) infographic card.

    Combines an Oligotrophic -> Hypertrophic TLI gradient gauge bar with NPS-FM lake
    attribute badges (e.g., ``Chl-a``, ``TN``, ``TP``, ``Cyanobacteria``, ``E. coli``)
    and optional trend pills.

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    r_ind = resolve_column(indicator_col, cfg, "indicator")
    r_band = resolve_column(band_col, cfg, "state_band")
    validate_columns(attributes_df, [r_ind, r_band], context="lake_health_card")

    work = attributes_df.copy().reset_index(drop=True)
    if work.empty:
        raise ValueError("lake_health_card: attributes_df is empty.")
    _one_row_per(work, r_ind, "lake_health_card", "lake")

    pal = resolve_palette(palette, cfg, "state_bands")
    t_pal = resolve_palette(None, cfg, "trend_directions")
    trend_sym = {"Improving": "↗", "Indeterminate": "→", "Degrading": "↘"}

    # Classify TLI (NZ Burns et al. / LAWA bands)
    if tli_score < 2.0:
        tli_class = "Microtrophic"
    elif tli_score < 3.0:
        tli_class = "Oligotrophic"
    elif tli_score < 4.0:
        tli_class = "Mesotrophic"
    elif tli_score < 5.0:
        tli_class = "Eutrophic"
    elif tli_score < 6.0:
        tli_class = "Supertrophic"
    else:
        tli_class = "Hypertrophic"

    with mpl_theme(cfg):
        fig = plt.figure(figsize=figsize, facecolor="#ffffff")
        ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
        ax.set_xlim(0, 10)
        ax.set_ylim(0, 5.6)
        ax.axis("off")

        # Card frame
        ax.add_patch(
            FancyBboxPatch(
                (0.15, 0.15),
                9.7,
                5.3,
                boxstyle="round,pad=0.02,rounding_size=0.16",
                facecolor="#f9fbfd",
                edgecolor="#d7e0ea",
                linewidth=1.4,
                zorder=1,
            )
        )
        # Header banner
        ax.add_patch(
            FancyBboxPatch(
                (0.15, 4.45),
                9.7,
                1.0,
                boxstyle="round,pad=0.02,rounding_size=0.16",
                facecolor="#005f83",
                edgecolor="none",
                zorder=2,
            )
        )
        ax.text(
            0.45,
            5.10,
            lake_name,
            ha="left",
            va="center",
            fontsize=cfg.theme.title_size + 1.5,
            fontweight="bold",
            color="#ffffff",
            zorder=3,
        )
        sub_txt = f"{fmu_name} FMU  •  {period}" if fmu_name else period
        ax.text(
            0.45,
            4.72,
            sub_txt,
            ha="left",
            va="center",
            fontsize=cfg.theme.subtitle_size - 0.5,
            color="#d6eef8",
            zorder=3,
        )

        # TLI headline badge on right of header
        ax.add_patch(
            FancyBboxPatch(
                (7.45, 4.62),
                2.15,
                0.66,
                boxstyle="round,pad=0.02,rounding_size=0.12",
                facecolor="#ffffff",
                edgecolor="none",
                zorder=3,
            )
        )
        ax.text(
            8.525,
            5.06,
            f"TLI {tli_score:.1f}",
            ha="center",
            va="center",
            fontsize=13,
            fontweight="bold",
            color="#005f83",
            zorder=4,
        )
        ax.text(
            8.525,
            4.76,
            tli_class,
            ha="center",
            va="center",
            fontsize=cfg.theme.caption_size - 0.5,
            fontweight="bold",
            color="#475569",
            zorder=4,
        )

        # Trophic Level Index (TLI) gradient bar (1.0 -> 7.0)
        bar_x0, bar_w, bar_y, bar_h = 0.55, 8.9, 3.35, 0.38
        tli_segments = [
            (1.0, 2.0, "#29b6f6", "Microtrophic"),
            (2.0, 3.0, "#66bb6a", "Oligotrophic"),
            (3.0, 4.0, "#d4e157", "Mesotrophic"),
            (4.0, 5.0, "#ffa726", "Eutrophic"),
            (5.0, 6.0, "#ef5350", "Supertrophic"),
            (6.0, 7.0, "#8e24aa", "Hypertrophic"),
        ]
        ax.text(
            bar_x0,
            bar_y + 0.62,
            "Trophic Level Index (TLI) Scale",
            ha="left",
            va="center",
            fontsize=cfg.theme.tick_size,
            fontweight="bold",
            color=cfg.theme.text_color,
            zorder=3,
        )
        for low, high, col, lbl in tli_segments:
            sx = bar_x0 + bar_w * ((low - 1.0) / 6.0)
            sw = bar_w * ((high - low) / 6.0)
            ax.add_patch(
                Rectangle(
                    (sx, bar_y), sw, bar_h, facecolor=col, edgecolor="#ffffff", lw=1.0, zorder=2
                )
            )
            ax.text(
                sx + sw / 2.0,
                bar_y + bar_h / 2.0,
                lbl,
                ha="center",
                va="center",
                fontsize=cfg.theme.caption_size - 1.3,
                fontweight="bold",
                color=_contrast_text(col),
                zorder=3,
            )

        # Pointer triangle at tli_score
        clamped = float(np.clip(tli_score, 1.0, 7.0))
        px = bar_x0 + bar_w * ((clamped - 1.0) / 6.0)
        tri = Polygon(
            [
                (px, bar_y + bar_h + 0.02),
                (px - 0.14, bar_y + bar_h + 0.25),
                (px + 0.14, bar_y + bar_h + 0.25),
            ],
            closed=True,
            facecolor="#111827",
            edgecolor="#ffffff",
            lw=0.8,
            zorder=5,
        )
        ax.add_patch(tri)

        # Attribute grade badge cards along the bottom
        n_attr = len(work)
        card_gap = 0.22
        total_w = 8.9
        cw = (total_w - card_gap * (n_attr - 1)) / n_attr
        cy0, ch = 0.88, 1.95

        for i, row in work.iterrows():
            cx0 = 0.55 + i * (cw + card_gap)
            ind_lbl = resolve_label(str(row[r_ind]), cfg)
            grade = str(row[r_band])
            g_col = pal.get(grade, "#bdbdbd")

            ax.add_patch(
                FancyBboxPatch(
                    (cx0, cy0),
                    cw,
                    ch,
                    boxstyle="round,pad=0.02,rounding_size=0.12",
                    facecolor="#ffffff",
                    edgecolor="#d7e0ea",
                    linewidth=1.1,
                    zorder=2,
                )
            )
            ax.text(
                cx0 + cw / 2.0,
                cy0 + ch - 0.28,
                ind_lbl,
                ha="center",
                va="center",
                fontsize=cfg.theme.caption_size,
                fontweight="bold",
                color=cfg.theme.text_color,
                zorder=3,
            )
            ax.add_patch(
                FancyBboxPatch(
                    (cx0 + cw / 2.0 - 0.34, cy0 + 0.78),
                    0.68,
                    0.68,
                    boxstyle="round,pad=0.02,rounding_size=0.10",
                    facecolor=g_col,
                    edgecolor="#ffffff",
                    lw=1.2,
                    zorder=3,
                )
            )
            ax.text(
                cx0 + cw / 2.0,
                cy0 + 1.12,
                grade,
                ha="center",
                va="center",
                fontsize=16,
                fontweight="bold",
                color=_contrast_text(g_col),
                zorder=4,
            )
            if value_col and value_col in work.columns and pd.notna(row[value_col]):
                ax.text(
                    cx0 + cw / 2.0,
                    cy0 + 0.52,
                    f"{row[value_col]}",
                    ha="center",
                    va="center",
                    fontsize=cfg.theme.caption_size - 0.5,
                    color=cfg.theme.caption_color,
                    zorder=3,
                )
            if trend_col and trend_col in work.columns and pd.notna(row[trend_col]):
                tr = str(row[trend_col])
                tc = t_pal.get(tr, "#cbd5e1")
                ax.add_patch(
                    FancyBboxPatch(
                        (cx0 + 0.14, cy0 + 0.12),
                        cw - 0.28,
                        0.28,
                        boxstyle="round,pad=0.02,rounding_size=0.07",
                        facecolor=tc,
                        edgecolor="none",
                        zorder=3,
                    )
                )
                ax.text(
                    cx0 + cw / 2.0,
                    cy0 + 0.26,
                    f"{trend_sym.get(tr, '')} {tr}".strip(),
                    ha="center",
                    va="center",
                    fontsize=cfg.theme.caption_size - 1.5,
                    fontweight="bold",
                    color=_contrast_text(tc),
                    zorder=4,
                )

        if summary_note:
            ax.text(
                0.55,
                0.42,
                summary_note,
                ha="left",
                va="center",
                fontsize=cfg.theme.caption_size,
                style="italic",
                color=cfg.theme.caption_color,
                zorder=3,
            )

    return fig, ax


def estuary_coastal_card(
    metrics_df: pd.DataFrame,
    *,
    site_name: str,
    domain_type: str = "Estuary",
    overall_grade: str = "B",
    period: str = "2021–2025",
    metric_col: str = "Metric",
    score_col: str = "Score",
    grade_col: str = "Grade",
    swim_months: dict[str, str] | None = None,
    palette: dict[str, str] | None = None,
    summary_note: str | None = None,
    figsize: tuple[float, float] = (10.6, 5.0),
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Render an Estuary / Coastal Health Dashboard Card with indicator bars & swim strip.

    Pairs an overall estuary/coastal grade badge, horizontal ecological indicator score bars
    (e.g., Mud/Sedimentation, Macroalgae, Nutrients, Dissolved Oxygen), and an optional
    summer bathing suitability strip (``Nov``–``Mar`` colored by LAWA Green/Amber/Red).

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    validate_columns(metrics_df, [metric_col, score_col], context="estuary_coastal_card")

    work = metrics_df.copy().reset_index(drop=True)
    if work.empty:
        raise ValueError("estuary_coastal_card: metrics_df is empty.")
    _one_row_per(work, metric_col, "estuary_coastal_card", "site")

    pal = resolve_palette(palette, cfg, "state_bands")
    swim_pal = resolve_palette(None, cfg, "recreational_swim")
    overall_col = pal.get(overall_grade, cfg.theme.accent_color)

    with mpl_theme(cfg):
        fig = plt.figure(figsize=figsize, facecolor="#ffffff")
        ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
        ax.set_xlim(0, 10)
        ax.set_ylim(0, 5.4)
        ax.axis("off")

        # Card frame
        ax.add_patch(
            FancyBboxPatch(
                (0.15, 0.15),
                9.7,
                5.1,
                boxstyle="round,pad=0.02,rounding_size=0.16",
                facecolor="#f9fbfd",
                edgecolor="#d7e0ea",
                linewidth=1.4,
                zorder=1,
            )
        )
        # Header banner
        ax.add_patch(
            FancyBboxPatch(
                (0.15, 4.25),
                9.7,
                1.0,
                boxstyle="round,pad=0.02,rounding_size=0.16",
                facecolor="#0d5c63",
                edgecolor="none",
                zorder=2,
            )
        )
        ax.text(
            0.45,
            4.90,
            site_name,
            ha="left",
            va="center",
            fontsize=cfg.theme.title_size + 1.5,
            fontweight="bold",
            color="#ffffff",
            zorder=3,
        )
        ax.text(
            0.45,
            4.52,
            f"{domain_type} Ecological & Recreational Health  •  {period}",
            ha="left",
            va="center",
            fontsize=cfg.theme.subtitle_size - 0.5,
            color="#ccebea",
            zorder=3,
        )

        # Overall grade badge
        ax.add_patch(
            FancyBboxPatch(
                (8.25, 4.40),
                1.32,
                0.70,
                boxstyle="round,pad=0.02,rounding_size=0.12",
                facecolor=overall_col,
                edgecolor="#ffffff",
                linewidth=1.6,
                zorder=3,
            )
        )
        ax.text(
            8.91,
            4.75,
            f"Grade {overall_grade}",
            ha="center",
            va="center",
            fontsize=cfg.theme.tick_size + 1,
            fontweight="bold",
            color=_contrast_text(overall_col),
            zorder=4,
        )

        # Left/center: Horizontal ecological indicator bars
        ax.text(
            0.45,
            3.92,
            "Ecological Health Indicators (0–100)",
            ha="left",
            va="center",
            fontsize=cfg.theme.tick_size,
            fontweight="bold",
            color=cfg.theme.text_color,
            zorder=3,
        )
        n_m = len(work)
        bar_x0 = 2.65
        bar_w = 3.25 if swim_months else 6.1
        y_top = 3.45
        step_y = min(0.58, 2.35 / max(n_m, 1))

        cmap = mcolors.LinearSegmentedColormap.from_list(
            "stplot_estuary", ["#ef5350", "#ffa726", "#e6e600", "#81c784", "#29b6f6"]
        )
        for idx, row in work.iterrows():
            y = y_top - idx * step_y
            m_name = resolve_label(str(row[metric_col]), cfg)
            sc = float(np.clip(float(row[score_col]), 0.0, 100.0))
            if grade_col in work.columns and pd.notna(row[grade_col]):
                gr = str(row[grade_col])
                fill = pal.get(gr, mcolors.to_hex(cmap(sc / 100.0)))
                lbl_right = f"{sc:.0f} ({gr})"
            else:
                fill = mcolors.to_hex(cmap(sc / 100.0))
                lbl_right = f"{sc:.0f}%"

            ax.text(
                bar_x0 - 0.14,
                y,
                m_name,
                ha="right",
                va="center",
                fontsize=cfg.theme.caption_size,
                fontweight="bold",
                color=cfg.theme.text_color,
                zorder=3,
            )
            ax.add_patch(
                FancyBboxPatch(
                    (bar_x0, y - 0.14),
                    bar_w,
                    0.28,
                    boxstyle="round,pad=0.01,rounding_size=0.06",
                    facecolor="#e5e9f0",
                    edgecolor="none",
                    zorder=2,
                )
            )
            ax.add_patch(
                FancyBboxPatch(
                    (bar_x0, y - 0.14),
                    max(0.08, bar_w * sc / 100.0),
                    0.28,
                    boxstyle="round,pad=0.01,rounding_size=0.06",
                    facecolor=fill,
                    edgecolor="none",
                    zorder=3,
                )
            )
            ax.text(
                bar_x0 + bar_w + 0.12,
                y,
                lbl_right,
                ha="left",
                va="center",
                fontsize=cfg.theme.caption_size - 0.5,
                fontweight="bold",
                color=cfg.theme.text_color,
                zorder=3,
            )

        # Right panel: Summer bathing suitability strip
        if swim_months:
            sx0 = 6.95
            ax.add_patch(
                FancyBboxPatch(
                    (sx0 - 0.15, 1.05),
                    2.80,
                    2.98,
                    boxstyle="round,pad=0.02,rounding_size=0.12",
                    facecolor="#ffffff",
                    edgecolor="#d7e0ea",
                    linewidth=1.0,
                    zorder=2,
                )
            )
            ax.text(
                sx0 + 1.25,
                3.78,
                "Summer Swim Suitability",
                ha="center",
                va="center",
                fontsize=cfg.theme.caption_size,
                fontweight="bold",
                color=cfg.theme.text_color,
                zorder=3,
            )
            items = list(swim_months.items())
            m_step = min(0.48, 2.30 / max(len(items), 1))
            for m_idx, (mon, st) in enumerate(items):
                my = 3.30 - m_idx * m_step
                scol = swim_pal.get(str(st), "#cbd5e1")
                ax.text(
                    sx0 + 0.10,
                    my,
                    str(mon),
                    ha="left",
                    va="center",
                    fontsize=cfg.theme.caption_size,
                    fontweight="bold",
                    color=cfg.theme.text_color,
                    zorder=3,
                )
                ax.add_patch(
                    FancyBboxPatch(
                        (sx0 + 0.85, my - 0.15),
                        1.55,
                        0.30,
                        boxstyle="round,pad=0.02,rounding_size=0.08",
                        facecolor=scol,
                        edgecolor="none",
                        zorder=3,
                    )
                )
                ax.text(
                    sx0 + 1.625,
                    my,
                    str(st),
                    ha="center",
                    va="center",
                    fontsize=cfg.theme.caption_size - 0.8,
                    fontweight="bold",
                    color=_contrast_text(scol),
                    zorder=4,
                )

        if summary_note:
            ax.text(
                0.45,
                0.45,
                summary_note,
                ha="left",
                va="center",
                fontsize=cfg.theme.caption_size,
                style="italic",
                color=cfg.theme.caption_color,
                zorder=3,
            )

    return fig, ax
