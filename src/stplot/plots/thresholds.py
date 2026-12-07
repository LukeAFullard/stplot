"""Distance-to-threshold dot plot: site values against NOF band edges and bottom line."""

from __future__ import annotations

import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

from stplot.config import (
    Config,
    column_display_label,
    ensure_config,
    resolve_column,
    resolve_indicator_direction,
    resolve_label,
    resolve_palette,
)
from stplot.theme.mpl import format_log_axis, mpl_theme, style_axes
from stplot.transform.columns import validate_columns
from stplot.transform.status import counts_results


def _resolve_thresholds(
    band_thresholds: dict[str, tuple[float, float] | list[float]] | None,
    indicator: str | None,
    cfg: Config,
) -> dict[str, tuple[float, float]]:
    raw = band_thresholds
    if raw is None and indicator is not None:
        raw = cfg.band_thresholds.get(indicator)
    if not raw:
        raise ValueError(
            "distance_to_threshold_plot: no band thresholds. Pass band_thresholds="
            '{"A": (0, 0.006), "B": (0.006, 0.010), ...} or set config.band_thresholds'
            f"[{indicator!r}]."
        )
    out = {}
    for band, edges in raw.items():
        lo, hi = (float("nan") if e is None else float(e) for e in edges)
        out[str(band)] = (lo, hi)
    return out


def classify_band(value: float, thresholds: dict[str, tuple[float, float]]) -> str | None:
    """Band whose ``[lo, hi)`` interval contains ``value`` (open ends allowed as NaN/inf)."""
    for band, (lo, hi) in thresholds.items():
        lo_ok = math.isnan(lo) or value >= lo
        hi_ok = math.isnan(hi) or value < hi
        if lo_ok and hi_ok:
            return band
    return None


@counts_results
def distance_to_threshold_plot(
    df: pd.DataFrame,
    *,
    site_col: str | None = None,
    value_col: str | None = None,
    indicator: str | None = None,
    band_thresholds: dict[str, tuple[float, float] | list[float]] | None = None,
    bottom_line: float | None = None,
    margin_pct: float = 10.0,
    log_scale: bool | None = None,
    palette: dict[str, str] | None = None,
    title: str | None = None,
    xlabel: str | None = None,
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Plot each site's value against the band edges, flagging sites close to a worse band.

    Bands are shaded behind a dot per site (sorted by value). A site is "at risk" when its
    value is within ``margin_pct`` % of the edge to the next-worse band; those dots get a
    ring and an annotation. The National Bottom Line, when known, is a dashed line.
    Which edge is "worse" follows the indicator's direction
    (``config.indicator_directions``).

    Required columns (config keys): ``site_col`` (``"site_id"``), ``value_col``
    (``"state_value"``). One indicator and period only: one row per site.

    Args:
        indicator: Indicator code used to look up ``config.band_thresholds``,
            ``config.bottom_lines`` and the direction. Inferred from the indicator column
            when it holds a single value.
        band_thresholds: ``{band: (lower, upper)}`` edges, overriding the config. Use
            ``None`` for an open end.
        bottom_line: National Bottom Line value, overriding ``config.bottom_lines``.
        margin_pct: Distance (in % of the edge value) that counts as "at risk".
        log_scale: Log x axis; default is log when values span more than 1.5 decades.

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "site_id")
    r_val = resolve_column(value_col, cfg, "state_value")
    validate_columns(df, [r_site, r_val], context="distance_to_threshold_plot")
    r_ind = cfg.columns.get("indicator")
    if indicator is None and r_ind in df.columns:
        uniq = df[r_ind].dropna().astype(str).unique()
        if len(uniq) > 1:
            raise ValueError(
                f"distance_to_threshold_plot: {len(uniq)} indicators in {r_ind!r}; "
                "filter to one indicator (band edges differ per indicator)."
            )
        indicator = str(uniq[0]) if len(uniq) else None
    if df[r_site].duplicated().any():
        raise ValueError(
            f"distance_to_threshold_plot: repeated sites in {r_site!r}; filter to one period."
        )

    thresholds = _resolve_thresholds(band_thresholds, indicator, cfg)
    nbl = bottom_line if bottom_line is not None else cfg.bottom_lines.get(indicator or "")
    higher_better = resolve_indicator_direction(indicator, cfg) == "higher_is_better"
    pal = resolve_palette(palette, cfg, "state_bands")

    work = df.copy()
    work["_v"] = pd.to_numeric(work[r_val], errors="coerce")
    work = work.dropna(subset=["_v"]).sort_values("_v", ascending=not higher_better)
    if work.empty:
        raise ValueError(f"distance_to_threshold_plot: no numeric values in {r_val!r}.")
    work = work.reset_index(drop=True)
    work["_band"] = [classify_band(v, thresholds) for v in work["_v"]]

    def _risk(v: float, band: str | None) -> float | None:
        """Relative distance to the worse edge, if within the margin."""
        if band is None:
            return None
        lo, hi = thresholds[band]
        edge = lo if higher_better else hi
        if math.isnan(edge) or math.isinf(edge) or edge == 0:
            return None
        dist = abs(edge - v) / abs(edge) * 100.0
        return dist if dist <= margin_pct else None

    work["_risk"] = [_risk(v, b) for v, b in zip(work["_v"], work["_band"], strict=True)]
    vals = work["_v"].to_numpy(dtype=float)
    positive = vals[vals > 0]
    if log_scale is None:
        log_scale = len(positive) == len(vals) and positive.max() / positive.min() > 10**1.5

    n = len(work)
    with mpl_theme(cfg):
        if ax is None:
            fig, ax = plt.subplots(figsize=figsize or (10.0, max(3.4, 0.3 * n + 1.8)))
        else:
            fig = ax.figure  # type: ignore[assignment]
        span_lo, span_hi = float(np.nanmin(vals)), float(np.nanmax(vals))
        pad = (span_hi - span_lo) * 0.08 or abs(span_hi) * 0.1 or 1.0
        x_lo = span_lo / 1.4 if log_scale else span_lo - pad
        x_hi = span_hi * 1.4 if log_scale else span_hi + pad
        finite_edges = [e for lo, hi in thresholds.values() for e in (lo, hi) if np.isfinite(e)]
        if finite_edges:
            x_hi = max(x_hi, max(finite_edges) * (1.05 if log_scale else 1.0))
        if log_scale:
            x_lo = max(x_lo, 1e-9)

        for band, (lo, hi) in thresholds.items():
            lo_d = x_lo if not np.isfinite(lo) else lo
            hi_d = x_hi if not np.isfinite(hi) else hi
            ax.axvspan(lo_d, hi_d, color=pal.get(band, cfg.theme.grid_color), alpha=0.22, lw=0)
            if np.isfinite(hi) and x_lo < hi < x_hi:
                ax.axvline(hi, color=cfg.theme.spine_color, lw=0.8, zorder=1)
        ys = np.arange(n)
        colors = [pal.get(b or "", cfg.theme.caption_color) for b in work["_band"]]
        ax.scatter(vals, ys, c=colors, s=54, edgecolors=cfg.theme.text_color, lw=0.6, zorder=3)
        risky = work["_risk"].notna().to_numpy()
        if risky.any():
            ax.scatter(
                vals[risky],
                ys[risky],
                s=170,
                facecolors="none",
                edgecolors=cfg.theme.text_color,
                lw=1.4,
                zorder=4,
            )
            for y, v, d in zip(ys[risky], vals[risky], work.loc[risky, "_risk"], strict=True):
                ax.annotate(
                    f"{d:.0f}% from next band",
                    (v, y),
                    xytext=(9, 0),
                    textcoords="offset points",
                    va="center",
                    fontsize=cfg.theme.caption_size - 0.5,
                    color=cfg.theme.text_color,
                )
        if nbl is not None:
            ax.axvline(nbl, color=cfg.theme.text_color, lw=1.6, ls="--", zorder=2)
        if log_scale:
            format_log_axis(ax, "x")
        ax.set_xlim(x_lo, x_hi)
        ax.set_yticks(ys)
        ax.set_yticklabels([resolve_label(str(s), cfg) for s in work[r_site]])
        ax.set_ylim(-0.7, n - 0.3)
        style_axes(
            ax,
            title=title,
            xlabel=xlabel if xlabel is not None else column_display_label(r_val, cfg),
            ylabel="",
            config=cfg,
        )
        ax.yaxis.grid(False)
        handles: list[Patch | Line2D] = [
            Patch(color=pal.get(b, cfg.theme.grid_color), alpha=0.5, label=f"Band {b}")
            for b in thresholds
        ]
        handles.append(
            Line2D(
                [0],
                [0],
                marker="o",
                ls="",
                mfc="none",
                mec=cfg.theme.text_color,
                ms=11,
                label=f"Within {margin_pct:g}% of a worse band",
            )
        )
        if nbl is not None:
            handles.append(
                Line2D([0], [0], color=cfg.theme.text_color, ls="--", label="National Bottom Line")
            )
        ax.legend(
            handles=handles,
            loc="upper left",
            bbox_to_anchor=(1.01, 1.0),
            frameon=False,
            fontsize=cfg.theme.legend_size,
        )
    return fig, ax
