"""Combined State + Trend visualization templates for simultaneous assessment."""

from __future__ import annotations

import textwrap
from pathlib import Path
from typing import Any

import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch, Rectangle

from stplot.config import (
    Config,
    ensure_config,
    resolve_category_order,
    resolve_column,
    resolve_label,
    resolve_palette,
)
from stplot.plots.background import add_map_background
from stplot.theme.colors import contrast_text_color as _contrast_text
from stplot.theme.mpl import mpl_theme, style_axes
from stplot.transform.columns import validate_columns
from stplot.transform.filters import derive_trend_direction_3level
from stplot.transform.ordering import ordered_levels
from stplot.transform.status import counts_results


def _normalize_trend_3level(df: pd.DataFrame, trend_col: str, cfg: Config) -> pd.Series:
    """Ensure a 3-level trend series (Improving / Indeterminate / Degrading / Not Analysed)."""
    raw = df[trend_col].astype(str).str.strip()
    known_3 = {"Improving", "Indeterminate", "Degrading", "Not Analysed"}
    if raw.isin(known_3).mean() >= 0.5:
        return raw
    derived = derive_trend_direction_3level(
        df,
        confidence_col=trend_col,
        out_col="_trend_3",
        config=cfg,
    )
    return derived["_trend_3"].astype(str)


@counts_results
def state_trend_butterfly(
    df: pd.DataFrame,
    *,
    group_col: str | None = None,
    band_col: str | None = None,
    trend_col: str | None = None,
    band_order: list[str] | None = None,
    group_order: list[str] | None = None,
    state_palette: dict[str, str] | None = None,
    trend_palette: dict[str, str] | None = None,
    state_palette_name: str = "state_bands",
    title: str = "State & Trends Overview by FMU",
    subtitle: str | None = None,
    state_xlabel: str = "Current State (% of Sites)",
    trend_xlabel: str = "← % Degrading   |   % Improving →",
    min_label_pct: float = 8.0,
    figsize: tuple[float, float] | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, tuple[Axes, Axes]]:
    """Plot a paired State (left) + Diverging Trend (right) butterfly chart on a shared y-axis.

    Allows instant row-by-row comparison of current water quality state (100% stacked NOF
    grades or One Plan Pass/Fail) alongside trend trajectory (`% Degrading` vs `% Improving`).

    Args:
        min_label_pct: Segments at least this wide (% of sites) get a percentage label,
            including the centred Indeterminate segment.

    Returns:
        Tuple of ``(fig, (ax_state, ax_trend))``.
    """
    cfg = ensure_config(config)
    r_group = resolve_column(group_col, cfg, "zone")
    r_band = resolve_column(band_col, cfg, "state_band")
    r_trend = resolve_column(trend_col, cfg, "trend_direction")
    validate_columns(df, [r_group, r_band, r_trend], context="state_trend_butterfly")

    work = df.copy()
    if work.empty:
        raise ValueError("state_trend_butterfly: Input DataFrame is empty.")

    work["_grp"] = work[r_group].astype(str)
    work["_band"] = work[r_band].astype(str)
    work["_trend"] = _normalize_trend_3level(work, r_trend, cfg)

    groups = (
        group_order
        if group_order is not None
        else ordered_levels(work["_grp"], col=r_group, kind="groups", config=cfg)
    )
    bands_present = list(dict.fromkeys(work["_band"].tolist()))
    cfg_order = resolve_category_order(band_order, cfg, state_palette_name)
    bands = [b for b in cfg_order if b in bands_present] + [
        b for b in bands_present if b not in cfg_order
    ]

    s_pal = resolve_palette(state_palette, cfg, state_palette_name)
    t_pal = resolve_palette(trend_palette, cfg, "trend_directions")

    n_grp = len(groups)
    ys = np.arange(n_grp)[::-1]

    with mpl_theme(cfg):
        fig_h = max(4.2, 0.62 * n_grp + 2.0)
        fig, (ax_state, ax_trend) = plt.subplots(
            1,
            2,
            figsize=figsize or (12.6, fig_h),
            sharey=True,
            gridspec_kw={"width_ratios": [1.05, 1.0], "wspace": 0.08},
        )

        # Left panel: 100% stacked State bands
        state_ct = pd.crosstab(work["_grp"], work["_band"]).reindex(
            index=groups, columns=bands, fill_value=0
        )
        state_totals = state_ct.sum(axis=1).replace(0, 1)
        state_pct = state_ct.div(state_totals, axis=0) * 100.0

        left_acc = np.zeros(n_grp, dtype=float)
        for band in bands:
            vals = state_pct[band].to_numpy(dtype=float)
            col = s_pal.get(band, "#bdbdbd")
            ax_state.barh(
                ys,
                vals,
                left=left_acc,
                height=0.62,
                color=col,
                edgecolor="#ffffff",
                linewidth=0.8,
                label=band,
                zorder=3,
            )
            for idx, v in enumerate(vals):
                if v >= min_label_pct:
                    ax_state.text(
                        left_acc[idx] + v / 2.0,
                        ys[idx],
                        f"{v:.0f}%",
                        ha="center",
                        va="center",
                        fontsize=cfg.theme.caption_size - 0.5,
                        fontweight="bold",
                        color=_contrast_text(col),
                        zorder=4,
                    )
            left_acc += vals

        y_labels = [f"{resolve_label(g, cfg)}  (n={int(state_ct.loc[g].sum())})" for g in groups]
        ax_state.set_yticks(ys)
        ax_state.set_yticklabels(y_labels, fontsize=cfg.theme.tick_size, fontweight="bold")
        ax_state.set_xlim(0, 100)
        style_axes(ax_state, title="Current State", xlabel=state_xlabel, config=cfg)
        ax_state.yaxis.grid(False)
        ax_state.legend(
            loc="upper center",
            bbox_to_anchor=(0.5, -0.15),
            ncol=min(len(bands), 6),
            frameon=False,
            fontsize=cfg.theme.legend_size - 0.5,
        )

        # Right panel: Diverging Trend bar around 0%
        trend_ct = pd.crosstab(work["_grp"], work["_trend"]).reindex(
            index=groups, columns=["Degrading", "Indeterminate", "Improving"], fill_value=0
        )
        trend_totals = trend_ct.sum(axis=1).replace(0, 1)
        trend_pct = trend_ct.div(trend_totals, axis=0) * 100.0

        deg = trend_pct["Degrading"].to_numpy(dtype=float)
        ind = trend_pct["Indeterminate"].to_numpy(dtype=float)
        imp = trend_pct["Improving"].to_numpy(dtype=float)

        c_deg = t_pal.get("Degrading", "#ff6666")
        c_ind = t_pal.get("Indeterminate", "#e6e600")
        c_imp = t_pal.get("Improving", "#29b6f6")

        # Center Indeterminate around 0, Degrading left, Improving right
        ax_trend.barh(
            ys,
            -ind / 2.0,
            left=0.0,
            height=0.62,
            color=c_ind,
            edgecolor="#ffffff",
            linewidth=0.6,
            label="Indeterminate",
            zorder=3,
        )
        ax_trend.barh(
            ys,
            ind / 2.0,
            left=0.0,
            height=0.62,
            color=c_ind,
            edgecolor="#ffffff",
            linewidth=0.6,
            zorder=3,
        )
        ax_trend.barh(
            ys,
            -deg,
            left=-ind / 2.0,
            height=0.62,
            color=c_deg,
            edgecolor="#ffffff",
            linewidth=0.8,
            label="Degrading",
            zorder=3,
        )
        ax_trend.barh(
            ys,
            imp,
            left=ind / 2.0,
            height=0.62,
            color=c_imp,
            edgecolor="#ffffff",
            linewidth=0.8,
            label="Improving",
            zorder=3,
        )

        for idx in range(n_grp):
            if deg[idx] >= min_label_pct:
                ax_trend.text(
                    -(ind[idx] / 2.0 + deg[idx] / 2.0),
                    ys[idx],
                    f"{deg[idx]:.0f}%",
                    ha="center",
                    va="center",
                    fontsize=cfg.theme.caption_size - 0.5,
                    fontweight="bold",
                    color=_contrast_text(c_deg),
                    zorder=4,
                )
            if ind[idx] >= min_label_pct:
                ax_trend.text(
                    0.0,
                    ys[idx],
                    f"{ind[idx]:.0f}%",
                    ha="center",
                    va="center",
                    fontsize=cfg.theme.caption_size - 0.5,
                    fontweight="bold",
                    color=_contrast_text(c_ind),
                    bbox={"boxstyle": "square,pad=0.1", "facecolor": c_ind, "edgecolor": "none"},
                    zorder=5,
                )
            if imp[idx] >= min_label_pct:
                ax_trend.text(
                    ind[idx] / 2.0 + imp[idx] / 2.0,
                    ys[idx],
                    f"{imp[idx]:.0f}%",
                    ha="center",
                    va="center",
                    fontsize=cfg.theme.caption_size - 0.5,
                    fontweight="bold",
                    color=_contrast_text(c_imp),
                    zorder=4,
                )

        ax_trend.axvline(0, color=cfg.theme.text_color, linewidth=1.2, zorder=4)
        max_ext = max(float(np.max(ind / 2.0 + deg)), float(np.max(ind / 2.0 + imp)), 50.0)
        lim = min(100.0, np.ceil(max_ext / 10.0) * 10.0 + 5.0)
        ax_trend.set_xlim(-lim, lim)
        ticks = ax_trend.get_xticks()
        ax_trend.set_xticks([t for t in ticks if -lim <= t <= lim])
        ax_trend.set_xticklabels([f"{abs(t):.0f}%" for t in ax_trend.get_xticks()])
        ax_trend.tick_params(axis="y", length=0)
        style_axes(ax_trend, title="Trend Direction", xlabel=trend_xlabel, config=cfg)
        ax_trend.yaxis.grid(False)
        ax_trend.legend(
            loc="upper center",
            bbox_to_anchor=(0.5, -0.15),
            ncol=3,
            frameon=False,
            fontsize=cfg.theme.legend_size - 0.5,
        )

        fig.suptitle(
            title,
            fontsize=cfg.theme.title_size + 1.5,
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
        fig.subplots_adjust(
            top=0.82 if subtitle else 0.87,
            bottom=0.20,
            left=0.22,
            right=0.97,
        )

    return fig, (ax_state, ax_trend)


@counts_results
def state_trend_lollipop(
    df: pd.DataFrame,
    *,
    site_col: str | None = None,
    value_col: str | None = None,
    band_col: str | None = None,
    slope_col: str | None = None,
    trend_col: str | None = None,
    horizon_years: float = 5.0,
    indicator: str | None = None,
    indicator_directions: dict[str, str] | None = None,
    lower_is_better: bool | None = None,
    thresholds: list[tuple[str, float, float]] | None = None,
    nbl_value: float | None = None,
    nbl_label: str = "National Bottom Line",
    palette: dict[str, str] | None = None,
    trend_palette: dict[str, str] | None = None,
    title: str = "Site State & 5-Year Trend Trajectory",
    subtitle: str | None = None,
    xlabel: str = "Current Median (arrow tip = projected 5-yr trajectory)",
    ylabel: str = "",
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Plot sites ranked by current State value with directional trend velocity arrows.

    Each site dot sits at its current 5-year median colored by ``NOF_Grade``, while an
    arrow extends to ``value * (1 + pct_annual_change / 100 * horizon_years)`` so readers
    immediately see both current state and trajectory toward/away from band thresholds.

    When ``lower_is_better`` is ``None`` and no ``trend_col`` is present, polarity is
    resolved automatically from ``indicator`` (or a single unique value in
    ``config.columns["indicator"]``) via ``indicator_directions`` /
    ``config.indicator_directions``.

    Returns:
        Tuple of ``(fig, ax)``.
    """
    from stplot.config import is_lower_better

    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "site_id")
    r_val = resolve_column(value_col, cfg, "state_value")
    r_band = resolve_column(band_col, cfg, "state_band")
    r_slope = resolve_column(slope_col, cfg, "pct_annual_change")
    validate_columns(df, [r_site, r_val, r_band, r_slope], context="state_trend_lollipop")

    work = df.copy()
    work["_val"] = pd.to_numeric(work[r_val], errors="coerce")
    work["_slope"] = pd.to_numeric(work[r_slope], errors="coerce").fillna(0.0)
    work = work.dropna(subset=["_val"]).sort_values("_val", ascending=True).reset_index(drop=True)
    if work.empty:
        raise ValueError("state_trend_lollipop: No valid numeric rows to plot.")

    inferred_ind = indicator
    if inferred_ind is None:
        ind_col = cfg.columns.get("indicator")
        if ind_col and ind_col in work.columns:
            uniq = work[ind_col].dropna().astype(str).unique()
            if len(uniq) == 1:
                inferred_ind = str(uniq[0])
    resolved_lower_better = is_lower_better(
        inferred_ind,
        cfg,
        lower_is_better=lower_is_better,
        overrides=indicator_directions,
        default=True,
    )

    r_trend = resolve_column(trend_col, cfg, "trend_direction")
    if r_trend in work.columns:
        work["_trend"] = _normalize_trend_3level(work, r_trend, cfg)
    else:
        work["_trend"] = np.where(
            np.abs(work["_slope"]) < 0.5,
            "Indeterminate",
            np.where(
                (work["_slope"] < 0) if resolved_lower_better else (work["_slope"] > 0),
                "Improving",
                "Degrading",
            ),
        )

    s_pal = resolve_palette(palette, cfg, "state_bands")
    t_pal = resolve_palette(trend_palette, cfg, "trend_directions")

    n = len(work)
    ys = np.arange(n)

    vals = work["_val"].to_numpy(dtype=float)
    slopes = work["_slope"].to_numpy(dtype=float)
    projected = np.maximum(0.0, vals * (1.0 + (slopes / 100.0) * horizon_years))
    xmax = float(max(np.max(vals), np.max(projected))) * 1.18
    if thresholds:
        xmax = max(xmax, max(high for _, _, high in thresholds) * 1.05)

    with mpl_theme(cfg):
        if ax is None:
            fig_h = max(4.4, 0.48 * n + 1.9)
            fig, ax = plt.subplots(figsize=figsize or (11.2, fig_h))
        else:
            fig = ax.figure  # type: ignore[assignment]

        # Vertical NOF Band zones
        if thresholds:
            for band_name, low, high in thresholds:
                b_col = s_pal.get(band_name, "#e0e0e0")
                ax.axvspan(low, high, facecolor=b_col, alpha=0.14, zorder=0)
                ax.text(
                    (low + high) / 2.0,
                    n - 0.35,
                    f"Band {band_name}",
                    ha="center",
                    va="bottom",
                    fontsize=cfg.theme.caption_size - 0.5,
                    fontweight="bold",
                    color=cfg.theme.caption_color,
                    zorder=1,
                )

        if nbl_value is not None:
            ax.axvline(nbl_value, color="#c62828", linestyle="--", linewidth=1.6, zorder=2)
            ax.text(
                nbl_value,
                -0.58,
                f" {nbl_label}",
                ha="left",
                va="bottom",
                fontsize=cfg.theme.caption_size - 0.5,
                fontweight="bold",
                color="#c62828",
                zorder=4,
            )

        for i, row in work.iterrows():
            y = ys[i]
            v = vals[i]
            p = projected[i]
            sl = slopes[i]
            band = str(row[r_band])
            tr = str(row["_trend"])
            dot_col = s_pal.get(band, cfg.theme.accent_color)
            arr_col = (
                t_pal.get("Improving", "#1976d2")
                if tr == "Improving"
                else (t_pal.get("Degrading", "#d32f2f") if tr == "Degrading" else "#64748b")
            )

            # Subtle lollipop stem from 0 to current state
            ax.plot([0, v], [y, y], color="#cbd5e1", linewidth=1.6, zorder=2)

            # Velocity arrow from current state to projected value
            if abs(p - v) > xmax * 0.008:
                ax.annotate(
                    "",
                    xy=(p, y),
                    xytext=(v, y),
                    arrowprops={
                        "arrowstyle": "-|>,head_length=0.55,head_width=0.32",
                        "color": arr_col,
                        "lw": 2.4,
                    },
                    zorder=4,
                )

            # Current state dot
            ax.scatter(
                [v],
                [y],
                s=135,
                color=dot_col,
                edgecolors="#1e2a38",
                linewidths=1.0,
                zorder=5,
            )
            ax.text(
                v,
                y,
                band[:1],
                ha="center",
                va="center",
                fontsize=7.5,
                fontweight="bold",
                color=_contrast_text(dot_col),
                zorder=6,
            )

            # Right-hand %/yr readout
            ax.text(
                xmax * 1.01,
                y,
                f"{sl:+.1f}%/yr",
                ha="left",
                va="center",
                fontsize=cfg.theme.caption_size,
                fontweight="bold",
                color=arr_col,
            )

        ax.set_yticks(ys)
        ax.set_yticklabels(
            work[r_site].astype(str).tolist(),
            fontsize=cfg.theme.tick_size,
            fontweight="bold",
        )
        ax.set_xlim(0, xmax * 1.15)
        ax.set_ylim(-0.7, n + 0.15)

        legend_handles = [
            plt.Line2D(
                [0], [0], color=t_pal.get("Improving", "#29b6f6"), lw=2.5, label="Improving arrow"
            ),
            plt.Line2D(
                [0], [0], color=t_pal.get("Degrading", "#ff6666"), lw=2.5, label="Degrading arrow"
            ),
            plt.Line2D([0], [0], color="#64748b", lw=2.0, label="Indeterminate"),
        ]
        ax.legend(
            handles=legend_handles,
            loc="upper center",
            bbox_to_anchor=(0.5, -0.13),
            ncol=3,
            frameon=False,
            fontsize=cfg.theme.legend_size - 0.5,
        )

        style_axes(ax, title=None, xlabel=xlabel, ylabel=ylabel, config=cfg)
        ax.yaxis.grid(False)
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
        fig.tight_layout(rect=(0.0, 0.03, 1.0, 0.89 if subtitle else 0.94))

    return fig, ax


@counts_results
def state_trend_map(
    sites_df: pd.DataFrame,
    *,
    zones_gdf: Any | None = None,
    x_col: str | None = None,
    y_col: str | None = None,
    band_col: str | None = None,
    trend_col: str | None = None,
    magnitude_col: str | None = None,
    crs: str | None = None,
    state_palette: dict[str, str] | None = None,
    state_palette_name: str = "state_bands",
    title: str = "Regional State & Trends Map",
    subtitle: str | None = None,
    figsize: tuple[float, float] = (9.6, 8.2),
    ax: Axes | None = None,
    background: str | Path | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Render a single static publication map encoding both State (color) and Trend (shape).

    Each monitoring site marker uses:
      - **Fill color** = Current State (``NOF_Grade`` A–E or One Plan Pass/Fail)
      - **Marker shape** = Trend Direction (``▲`` Improving, ``●`` Indeterminate,
        ``▼`` Degrading, ``■`` Not Analysed)
      - **Optional size** = scaled by ``|magnitude_col|`` (e.g., ``Percent.annual.change``)

    Requires the ``geo`` optional extra (``pip install "stplot[geo]"``).

    Args:
        background: Land / coastline / region background drawn under the map:
            ``"nz"`` (bundled New Zealand outline), ``"none"`` or a polygon file.
            Defaults to ``config.theme.map_background``.

    Returns:
        Tuple of ``(fig, ax)``.
    """
    try:
        import geopandas as gpd
    except ImportError as exc:
        raise ImportError(
            'geopandas is required for state_trend_map(). Install with: pip install "stplot[geo]"'
        ) from exc

    cfg = ensure_config(config)
    r_band = resolve_column(band_col, cfg, "state_band")
    r_trend = resolve_column(trend_col, cfg, "trend_direction")

    if isinstance(sites_df, gpd.GeoDataFrame):
        gdf = sites_df.copy()
        validate_columns(gdf, [r_band, r_trend], context="state_trend_map")
    else:
        r_x = resolve_column(x_col, cfg, "x")
        r_y = resolve_column(y_col, cfg, "y")
        validate_columns(sites_df, [r_x, r_y, r_band, r_trend], context="state_trend_map")
        src_crs = crs or cfg.columns.get("crs", "EPSG:2193")
        gdf = gpd.GeoDataFrame(
            sites_df.copy(),
            geometry=gpd.points_from_xy(sites_df[r_x], sites_df[r_y]),
            crs=src_crs,
        )

    if gdf.empty:
        raise ValueError("state_trend_map: Input sites DataFrame is empty.")

    gdf["_trend"] = _normalize_trend_3level(gdf, r_trend, cfg)
    s_pal = resolve_palette(state_palette, cfg, state_palette_name)

    zones_plot = None
    if zones_gdf is not None:
        zones_plot = zones_gdf.copy()
        if gdf.crs is not None and zones_plot.crs is not None and zones_plot.crs != gdf.crs:
            zones_plot = zones_plot.to_crs(gdf.crs)

    marker_map = {
        "Improving": ("^", "Improving (▲)"),
        "Indeterminate": ("o", "Indeterminate (●)"),
        "Degrading": ("v", "Degrading (▼)"),
        "Not Analysed": ("s", "Not Analysed (■)"),
    }

    with mpl_theme(cfg):
        if ax is None:
            fig, ax = plt.subplots(figsize=figsize)
        else:
            fig = ax.figure  # type: ignore[assignment]

        ax.set_facecolor("#eef3f7")

        if zones_plot is not None:
            zones_plot.plot(
                ax=ax,
                facecolor="#ffffff",
                edgecolor="#94a3b8",
                linewidth=1.0,
                zorder=1,
            )

        if magnitude_col and magnitude_col in gdf.columns:
            mags = pd.to_numeric(gdf[magnitude_col], errors="coerce").abs().fillna(1.0)
            m_max = max(float(mags.max()), 1.0)
            sizes = 85.0 + 180.0 * (mags / m_max)
        else:
            sizes = pd.Series(135.0, index=gdf.index)

        gdf["_size"] = sizes
        present_bands: set[str] = set()
        present_trends: list[str] = []

        for tr_key, (mk, _) in marker_map.items():
            sub = gdf[gdf["_trend"] == tr_key]
            if sub.empty:
                continue
            present_trends.append(tr_key)
            bands_sub = sub[r_band].astype(str).tolist()
            present_bands.update(bands_sub)
            colors = [s_pal.get(b, "#bdbdbd") for b in bands_sub]
            ax.scatter(
                sub.geometry.x,
                sub.geometry.y,
                s=sub["_size"],
                c=colors,
                marker=mk,
                edgecolors="#1e2a38",
                linewidths=0.95,
                alpha=0.94,
                zorder=4,
            )

        ax.set_aspect("equal")
        ax.autoscale_view()
        add_map_background(ax, background=background, crs=src_crs, config=cfg)
        ax.set_xlabel("")
        ax.set_ylabel("")
        ax.set_xticks([])
        ax.set_yticks([])
        for spine in ax.spines.values():
            spine.set_edgecolor("#cbd5e1")
            spine.set_linewidth(1.0)

        # Crisp North arrow in top-left
        ax.annotate(
            "N",
            xy=(0.055, 0.94),
            xytext=(0.055, 0.84),
            xycoords="axes fraction",
            textcoords="axes fraction",
            ha="center",
            va="center",
            fontsize=11,
            fontweight="bold",
            color="#1e2a38",
            arrowprops={"arrowstyle": "-|>", "color": "#1e2a38", "lw": 1.8},
            zorder=6,
        )

        # Dual legend: State Band colors + Trend shapes
        order = resolve_category_order(None, cfg, state_palette_name)
        ordered_bands = [b for b in order if b in present_bands] + [
            b for b in sorted(present_bands, key=str) if b not in order
        ]
        state_handles = [
            plt.Line2D(
                [0],
                [0],
                marker="o",
                color="none",
                markerfacecolor=s_pal.get(b, "#bdbdbd"),
                markeredgecolor="#1e2a38",
                markersize=9,
                label=f"Band {b}" if len(b) == 1 else b,
            )
            for b in ordered_bands
        ]
        trend_handles = [
            plt.Line2D(
                [0],
                [0],
                marker=marker_map[t][0],
                color="none",
                markerfacecolor="#475569",
                markeredgecolor="#1e2a38",
                markersize=9,
                label=marker_map[t][1],
            )
            for t in present_trends
        ]

        leg1 = ax.legend(
            handles=state_handles,
            title="Current State",
            loc="upper left",
            bbox_to_anchor=(1.02, 1.0),
            frameon=True,
            facecolor="#ffffff",
            edgecolor="#d7e0ea",
            fontsize=cfg.theme.legend_size,
            title_fontsize=cfg.theme.legend_size,
        )
        ax.add_artist(leg1)
        ax.legend(
            handles=trend_handles,
            title="Trend Direction",
            loc="upper left",
            bbox_to_anchor=(1.02, 0.56),
            frameon=True,
            facecolor="#ffffff",
            edgecolor="#d7e0ea",
            fontsize=cfg.theme.legend_size,
            title_fontsize=cfg.theme.legend_size,
        )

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
                0.92,
                subtitle,
                ha="center",
                va="top",
                fontsize=cfg.theme.subtitle_size,
                color=cfg.theme.caption_color,
            )
        fig.subplots_adjust(right=0.77, top=0.87 if subtitle else 0.91, bottom=0.05)

    return fig, ax


@counts_results
def state_trend_risk_matrix(
    df: pd.DataFrame,
    *,
    band_col: str | None = None,
    trend_col: str | None = None,
    band_order: list[str] | None = None,
    title: str = "State × Trend Management Risk Matrix",
    subtitle: str | None = None,
    figsize: tuple[float, float] = (8.8, 6.4),
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Render a 2D State Band × Trend Direction contingency matrix highlighting priority hotspots.

    Rows display current State Bands (``A``–``E``) and columns display Trend Direction
    (``Degrading`` / ``Indeterminate`` / ``Improving``), with site counts, percentages,
    row/column totals, and risk-priority shading (highlighting the bottom-left ``D/E + Degrading``
    urgent action corner).

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    r_band = resolve_column(band_col, cfg, "state_band")
    r_trend = resolve_column(trend_col, cfg, "trend_direction")
    validate_columns(df, [r_band, r_trend], context="state_trend_risk_matrix")

    work = df.copy()
    if work.empty:
        raise ValueError("state_trend_risk_matrix: Input DataFrame is empty.")

    work["_band"] = work[r_band].astype(str)
    work["_trend"] = _normalize_trend_3level(work, r_trend, cfg)

    trend_cols = ["Degrading", "Indeterminate", "Improving"]
    bands_present = list(dict.fromkeys(work["_band"].tolist()))
    cfg_bands = resolve_category_order(band_order, cfg, "state_bands")
    bands = [b for b in cfg_bands if b in bands_present and b != "Not assessed"]
    if not bands:
        bands = bands_present

    ct = pd.crosstab(work["_band"], work["_trend"]).reindex(
        index=bands, columns=trend_cols, fill_value=0
    )
    total_sites = int(ct.to_numpy().sum())
    if total_sites == 0:
        raise ValueError("state_trend_risk_matrix: No valid State × Trend combinations found.")

    n_rows = len(bands)
    n_cols = len(trend_cols)
    state_pal = resolve_palette(None, cfg, "state_bands")

    with mpl_theme(cfg):
        if ax is None:
            fig, ax = plt.subplots(figsize=figsize)
        else:
            fig = ax.figure  # type: ignore[assignment]

        ax.set_facecolor(cfg.theme.background_color)

        for r_idx, band in enumerate(bands):
            y = n_rows - 1 - r_idx
            # Risk score: 0 (top-right: good & improving) -> 1 (bottom-left: poor & degrading)
            band_risk = r_idx / max(n_rows - 1, 1)
            for c_idx, tr in enumerate(trend_cols):
                trend_risk = (n_cols - 1 - c_idx) / max(n_cols - 1, 1)
                risk = 0.60 * band_risk + 0.40 * trend_risk
                count = int(ct.loc[band, tr])
                pct = 100.0 * count / total_sites

                if risk >= 0.72:
                    fill, edge, lw = "#fde2e2", "#d32f2f", 2.0
                elif risk >= 0.48:
                    fill, edge, lw = "#fef3c7", "#d97706", 1.1
                elif risk <= 0.25:
                    fill, edge, lw = "#dcfce7", "#2e7d32", 1.3
                else:
                    fill, edge, lw = "#f1f5f9", "#cbd5e1", 1.0

                ax.add_patch(
                    FancyBboxPatch(
                        (c_idx + 0.06, y + 0.08),
                        0.88,
                        0.84,
                        boxstyle="round,pad=0.02,rounding_size=0.10",
                        facecolor=fill,
                        edgecolor=edge,
                        linewidth=lw,
                        zorder=2,
                    )
                )
                ax.text(
                    c_idx + 0.5,
                    y + 0.58,
                    f"{count}",
                    ha="center",
                    va="center",
                    fontsize=cfg.theme.title_size + 2,
                    fontweight="bold",
                    color="#991b1b" if (risk >= 0.72 and count > 0) else cfg.theme.text_color,
                    zorder=3,
                )
                ax.text(
                    c_idx + 0.5,
                    y + 0.28,
                    f"{pct:.1f}%",
                    ha="center",
                    va="center",
                    fontsize=cfg.theme.caption_size,
                    color=cfg.theme.caption_color,
                    zorder=3,
                )

            # Left state band pill
            b_col = state_pal.get(band, "#bdbdbd")
            ax.add_patch(
                FancyBboxPatch(
                    (-0.56, y + 0.18),
                    0.46,
                    0.64,
                    boxstyle="round,pad=0.02,rounding_size=0.10",
                    facecolor=b_col,
                    edgecolor="#ffffff",
                    linewidth=1.2,
                    zorder=3,
                )
            )
            ax.text(
                -0.33,
                y + 0.50,
                f"Band {band}" if len(str(band)) == 1 else band,
                ha="center",
                va="center",
                fontsize=cfg.theme.caption_size,
                fontweight="bold",
                color=_contrast_text(b_col),
                zorder=4,
            )

            # Right row total
            r_tot = int(ct.loc[band].sum())
            ax.text(
                n_cols + 0.14,
                y + 0.50,
                f"{r_tot} ({100.0 * r_tot / total_sites:.0f}%)",
                ha="left",
                va="center",
                fontsize=cfg.theme.tick_size,
                fontweight="bold",
                color=cfg.theme.text_color,
            )

        # Column totals at bottom
        for c_idx, tr in enumerate(trend_cols):
            c_tot = int(ct[tr].sum())
            ax.text(
                c_idx + 0.5,
                -0.28,
                f"Total: {c_tot} ({100.0 * c_tot / total_sites:.0f}%)",
                ha="center",
                va="center",
                fontsize=cfg.theme.caption_size,
                fontweight="bold",
                color=cfg.theme.text_color,
            )
            ax.text(
                c_idx + 0.5,
                n_rows + 0.16,
                tr,
                ha="center",
                va="bottom",
                fontsize=cfg.theme.label_size,
                fontweight="bold",
                color=(
                    "#c62828"
                    if tr == "Degrading"
                    else ("#1565c0" if tr == "Improving" else cfg.theme.text_color)
                ),
            )

        ax.text(
            n_cols + 0.14,
            n_rows + 0.16,
            f"Total\n(n={total_sites})",
            ha="left",
            va="bottom",
            fontsize=cfg.theme.caption_size,
            fontweight="bold",
            color=cfg.theme.caption_color,
        )

        # Corner callouts
        ax.text(
            0.5,
            -0.58,
            "▲ Priority Action Corner (Poor State + Degrading)",
            ha="left",
            va="center",
            fontsize=cfg.theme.caption_size - 0.5,
            fontweight="bold",
            color="#c62828",
        )

        ax.set_xlim(-0.65, n_cols + 0.95)
        ax.set_ylim(-0.75, n_rows + 0.48)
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
                0.915,
                subtitle,
                ha="center",
                va="top",
                fontsize=cfg.theme.subtitle_size,
                color=cfg.theme.caption_color,
            )
        fig.subplots_adjust(top=0.86 if subtitle else 0.90, bottom=0.05)

    return fig, ax


@counts_results
def state_trend_heatmap(
    df: pd.DataFrame,
    *,
    group_col: str | None = None,
    indicator_col: str | None = None,
    band_col: str | None = None,
    trend_col: str | None = None,
    pass_values: tuple[Any, ...] = ("A", "B", "Pass", "PASS", True, "True"),
    net_trend_threshold: float = 10.0,
    title: str = "Regional State & Trends Scorecard",
    subtitle: str | None = None,
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Render an FMU × Indicator heatmap combining State (% Band A/B or Pass) with Trend glyphs.

    Cell background color encodes current State compliance (0–100%), while an overlaid
    directional symbol (``▲`` net improving, ``—`` mixed/indeterminate, ``▼`` net degrading)
    summarizes the trend trajectory for each FMU × Indicator cell.

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    r_group = resolve_column(group_col, cfg, "zone")
    r_ind = resolve_column(indicator_col, cfg, "indicator")
    r_band = resolve_column(band_col, cfg, "state_band")
    r_trend = resolve_column(trend_col, cfg, "trend_direction")
    validate_columns(df, [r_group, r_ind, r_band, r_trend], context="state_trend_heatmap")

    work = df.copy()
    if work.empty:
        raise ValueError("state_trend_heatmap: Input DataFrame is empty.")

    pass_set = {str(v).strip().upper() for v in pass_values}
    work["_grp"] = work[r_group].astype(str)
    work["_ind"] = work[r_ind].astype(str)
    work["_pass"] = work[r_band].astype(str).str.strip().str.upper().isin(pass_set).astype(float)
    work["_trend"] = _normalize_trend_3level(work, r_trend, cfg)
    work["_imp"] = (work["_trend"] == "Improving").astype(float)
    work["_deg"] = (work["_trend"] == "Degrading").astype(float)

    groups = ordered_levels(work["_grp"], col=r_group, kind="groups", config=cfg)
    indicators = ordered_levels(work["_ind"], col=r_ind, kind="indicators", config=cfg)

    piv_state = (
        work.pivot_table(index="_grp", columns="_ind", values="_pass", aggfunc="mean").reindex(
            index=groups, columns=indicators
        )
        * 100.0
    )
    piv_net = (
        work.assign(_net=work["_imp"] - work["_deg"])
        .pivot_table(index="_grp", columns="_ind", values="_net", aggfunc="mean")
        .reindex(index=groups, columns=indicators)
        * 100.0
    )

    n_rows = len(groups)
    n_cols = len(indicators)
    cmap = mcolors.LinearSegmentedColormap.from_list(
        "stplot_state_ramp", ["#ef5350", "#ffb74d", "#fff176", "#81c784", "#29b6f6"]
    )

    with mpl_theme(cfg):
        if ax is None:
            fig_w = max(8.2, 1.35 * n_cols + 2.6)
            fig_h = max(4.2, 0.72 * n_rows + 2.0)
            fig, ax = plt.subplots(figsize=figsize or (fig_w, fig_h))
        else:
            fig = ax.figure  # type: ignore[assignment]

        ax.set_facecolor(cfg.theme.background_color)

        for r_idx, grp in enumerate(groups):
            y = n_rows - 1 - r_idx
            for c_idx, ind in enumerate(indicators):
                val = piv_state.loc[grp, ind]
                net = piv_net.loc[grp, ind]
                if pd.isna(val):
                    fill = "#eef1f5"
                    txt = "—"
                    t_col = "#94a3b8"
                else:
                    rgba = cmap(float(val) / 100.0)
                    fill = mcolors.to_hex(rgba)
                    t_col = _contrast_text(fill)
                    if pd.isna(net) or abs(float(net)) < net_trend_threshold:
                        glyph = "—"
                    elif float(net) > 0:
                        glyph = "▲"
                    else:
                        glyph = "▼"
                    txt = f"{val:.0f}%  {glyph}"

                ax.add_patch(
                    FancyBboxPatch(
                        (c_idx + 0.05, y + 0.08),
                        0.90,
                        0.84,
                        boxstyle="round,pad=0.02,rounding_size=0.08",
                        facecolor=fill,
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

        ax.set_xticks([i + 0.5 for i in range(n_cols)])
        ax.set_xticklabels(
            [textwrap.fill(resolve_label(ind, cfg), width=14) for ind in indicators],
            fontsize=cfg.theme.tick_size,
            fontweight="bold",
        )
        ax.xaxis.tick_top()
        ax.set_yticks([n_rows - 1 - i + 0.5 for i in range(n_rows)])
        ax.set_yticklabels(
            [resolve_label(g, cfg) for g in groups],
            fontsize=cfg.theme.tick_size,
            fontweight="bold",
        )
        ax.tick_params(length=0, pad=6)
        ax.set_xlim(0, n_cols)
        ax.set_ylim(0, n_rows)
        for spine in ax.spines.values():
            spine.set_visible(False)

        # Colorbar for State %
        sm = plt.cm.ScalarMappable(cmap=cmap, norm=mcolors.Normalize(vmin=0, vmax=100))
        sm.set_array([])
        cbar = fig.colorbar(sm, ax=ax, fraction=0.032, pad=0.03, aspect=22)
        cbar.set_label("% Sites Meeting State Target", fontsize=cfg.theme.caption_size)
        cbar.ax.tick_params(labelsize=cfg.theme.caption_size - 0.5)

        fig.text(
            0.5,
            0.03,
            (
                "Overlay glyph:   ▲ Net improving (> +10%)    •    "
                "— Mixed / Indeterminate    •    ▼ Net degrading (< −10%)"
            ),
            ha="center",
            va="bottom",
            fontsize=cfg.theme.caption_size,
            color=cfg.theme.caption_color,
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
        fig.subplots_adjust(top=0.80 if subtitle else 0.85, bottom=0.10)

    return fig, ax


@counts_results
def state_trend_sparktable(
    summary_df: pd.DataFrame,
    timeseries_df: pd.DataFrame,
    *,
    label_col: str | None = None,
    band_col: str | None = None,
    value_col: str | None = None,
    slope_col: str | None = None,
    trend_col: str | None = None,
    period_col: str | None = None,
    unit: str = "",
    palette: dict[str, str] | None = None,
    trend_palette: dict[str, str] | None = None,
    title: str = "Site State & 10-Year Trend Summary",
    subtitle: str | None = None,
    figsize: tuple[float, float] | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Render an Economist / FT-style visual table pairing State badges with trend sparklines.

    Each row displays:
      1. Entity label (site or indicator)
      2. Current NOF Grade badge + current median value
      3. Mini chronological trend sparkline with highlighted final point
      4. Annual % change + directional trend pill

    Returns:
        Tuple of ``(fig, ax)`` where ``ax`` is the primary canvas.
    """
    cfg = ensure_config(config)
    r_label = resolve_column(label_col, cfg, "site_id")
    r_band = resolve_column(band_col, cfg, "state_band")
    r_val = resolve_column(value_col, cfg, "state_value")
    r_slope = resolve_column(slope_col, cfg, "pct_annual_change")
    r_trend = resolve_column(trend_col, cfg, "trend_direction")
    r_period = resolve_column(period_col, cfg, "period")

    validate_columns(
        summary_df, [r_label, r_band, r_val, r_slope, r_trend], context="state_trend_sparktable"
    )
    validate_columns(timeseries_df, [r_label, r_period, r_val], context="state_trend_sparktable")

    work = summary_df.copy().reset_index(drop=True)
    if work.empty:
        raise ValueError("state_trend_sparktable: summary_df is empty.")

    work["_trend"] = _normalize_trend_3level(work, r_trend, cfg)
    s_pal = resolve_palette(palette, cfg, "state_bands")
    t_pal = resolve_palette(trend_palette, cfg, "trend_directions")
    trend_sym = {"Improving": "↗", "Indeterminate": "→", "Degrading": "↘", "Not Analysed": "•"}

    n = len(work)

    with mpl_theme(cfg):
        fig_h = max(3.8, 0.72 * n + 1.9)
        fig = plt.figure(figsize=figsize or (11.4, fig_h), facecolor="#ffffff")
        ax = fig.add_axes([0.0, 0.0, 1.0, 1.0])
        ax.set_xlim(0, 10)
        ax.set_ylim(0, n + 1.8)
        ax.axis("off")

        # Title & subtitle
        ax.text(
            0.35,
            n + 1.48,
            title,
            ha="left",
            va="center",
            fontsize=cfg.theme.title_size + 1.5,
            fontweight="bold",
            color=cfg.theme.text_color,
        )
        if subtitle:
            ax.text(
                0.35,
                n + 1.12,
                subtitle,
                ha="left",
                va="center",
                fontsize=cfg.theme.subtitle_size,
                color=cfg.theme.caption_color,
            )

        # Column headers
        header_y = n + 0.58
        ax.add_patch(
            Rectangle((0.25, header_y - 0.25), 9.5, 0.45, facecolor="#f1f5f9", edgecolor="none")
        )
        for hx, htxt, ha in [
            (0.40, "Site / Indicator", "left"),
            (3.45, "Current State", "center"),
            (5.95, "Trend Trajectory", "center"),
            (8.65, "Annual Change", "center"),
        ]:
            ax.text(
                hx,
                header_y - 0.02,
                htxt,
                ha=ha,
                va="center",
                fontsize=cfg.theme.caption_size,
                fontweight="bold",
                color=cfg.theme.caption_color,
            )

        for idx, row in work.iterrows():
            y = n - 0.35 - idx
            lbl = str(row[r_label])
            band = str(row[r_band])
            val = float(row[r_val])
            slope = float(row[r_slope])
            tr = str(row["_trend"])

            # Subtle alternating row band
            if idx % 2 == 1:
                ax.add_patch(
                    Rectangle(
                        (0.25, y - 0.44), 9.5, 0.88, facecolor="#fafbfd", edgecolor="none", zorder=0
                    )
                )
            ax.plot([0.25, 9.75], [y - 0.44, y - 0.44], color="#e2e8f0", linewidth=0.7, zorder=1)

            # Col 1: Label
            ax.text(
                0.40,
                y,
                resolve_label(lbl, cfg),
                ha="left",
                va="center",
                fontsize=cfg.theme.tick_size,
                fontweight="bold",
                color=cfg.theme.text_color,
            )

            # Col 2: State badge + median value
            b_col = s_pal.get(band, "#bdbdbd")
            ax.add_patch(
                FancyBboxPatch(
                    (2.85, y - 0.26),
                    0.52,
                    0.52,
                    boxstyle="round,pad=0.02,rounding_size=0.08",
                    facecolor=b_col,
                    edgecolor="#ffffff",
                    linewidth=1.0,
                    zorder=2,
                )
            )
            ax.text(
                3.11,
                y,
                band,
                ha="center",
                va="center",
                fontsize=cfg.theme.tick_size,
                fontweight="bold",
                color=_contrast_text(b_col),
                zorder=3,
            )
            val_txt = f"{val:g} {unit}".strip()
            ax.text(
                3.52,
                y,
                val_txt,
                ha="left",
                va="center",
                fontsize=cfg.theme.caption_size,
                color=cfg.theme.text_color,
            )

            # Col 3: Sparkline inset
            sub_ts = timeseries_df[timeseries_df[r_label].astype(str) == lbl].copy()
            if not sub_ts.empty:
                ts_vals = (
                    pd.to_numeric(sub_ts[r_val], errors="coerce").dropna().to_numpy(dtype=float)
                )
                if len(ts_vals) >= 2:
                    t_min, t_max = float(np.min(ts_vals)), float(np.max(ts_vals))
                    t_span = (t_max - t_min) or 1.0
                    sx = np.linspace(4.85, 7.05, len(ts_vals))
                    sy = (y - 0.26) + 0.52 * ((ts_vals - t_min) / t_span)
                    line_col = t_pal.get(tr, cfg.theme.accent_color)
                    ax.plot(sx, sy, color=line_col, linewidth=2.0, zorder=3)
                    ax.fill_between(sx, y - 0.26, sy, color=line_col, alpha=0.12, zorder=2)
                    ax.scatter(
                        [sx[-1]],
                        [sy[-1]],
                        s=36,
                        color=line_col,
                        edgecolor="#ffffff",
                        lw=0.8,
                        zorder=4,
                    )

            # Col 4: %/yr + trend pill
            t_col = t_pal.get(tr, "#cbd5e1")
            ax.text(
                7.60,
                y,
                f"{slope:+.1f}%/yr",
                ha="left",
                va="center",
                fontsize=cfg.theme.caption_size,
                fontweight="bold",
                color=cfg.theme.text_color,
            )
            ax.add_patch(
                FancyBboxPatch(
                    (8.48, y - 0.22),
                    1.15,
                    0.44,
                    boxstyle="round,pad=0.02,rounding_size=0.10",
                    facecolor=t_col,
                    edgecolor="none",
                    alpha=0.92,
                    zorder=2,
                )
            )
            ax.text(
                9.055,
                y,
                f"{trend_sym.get(tr, '•')} {tr}",
                ha="center",
                va="center",
                fontsize=cfg.theme.caption_size - 1.2,
                fontweight="bold",
                color=_contrast_text(t_col),
                zorder=3,
            )

    return fig, ax
