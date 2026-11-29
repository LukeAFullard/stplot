"""Interactive Plotly time-series templates for pre-computed trends and grade summaries."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from stplot.config import (
    Config,
    ensure_config,
    resolve_category_order,
    resolve_column,
    resolve_palette,
)
from stplot.theme.plotly import build_plotly_template
from stplot.transform.columns import validate_columns
from stplot.transform.zones import summarise_by_group


def _import_plotly_go() -> Any:
    try:
        import plotly.graph_objects as go
    except ImportError as exc:
        raise ImportError(
            'Interactive Plotly charts require plotly. '
            'Install with: pip install "stplot[interactive]"'
        ) from exc
    return go


def trend_timeseries(
    obs_df: pd.DataFrame,
    *,
    date_col: str = "Date",
    value_col: str = "Value",
    censored_col: str | None = None,
    slope: float | None = None,
    slope_lci: float | None = None,
    slope_uci: float | None = None,
    median: float | None = None,
    trend_start: str | pd.Timestamp | None = None,
    trend_end: str | pd.Timestamp | None = None,
    log_scale: bool = True,
    title: str | None = None,
    xlabel: str = "date",
    ylabel: str | None = None,
    obs_color: str = "#9be2dc",
    censored_color: str = "#f28b82",
    height: int = 420,
    config: str | Path | Config | None = None,
) -> Any:
    """Plot monitoring observations overlaid with a pre-computed Sen-slope trend line and CIs.

    This function does **not** compute statistical trends; it renders pre-computed trend
    parameters (e.g., ``AnnualSenSlope``, ``Sen_Lci``, ``Sen_Uci``, ``Median`` from LWP /
    TimeTrends outputs) alongside raw monitoring observations.

    Args:
        obs_df: Observations DataFrame containing dates, values, and optional censor flags.
        date_col: Date/timestamp column name in ``obs_df``.
        value_col: Numeric observation value column name in ``obs_df``.
        censored_col: Optional column indicating censored observations (e.g., ``"<"`` / ``"left"``
            for left-censored or ``">"`` / ``"right"`` for right-censored; uncensored rows
            should be ``""``, ``None``, ``"none"``, or ``False``).
        slope: Pre-computed annual Sen slope (units per year).
        slope_lci: Pre-computed lower confidence interval slope (units per year).
        slope_uci: Pre-computed upper confidence interval slope (units per year).
        median: Anchor median value at the midpoint of the trend window. If omitted, uses
            the median of observations within ``[trend_start, trend_end]``.
        trend_start: Start date of the trend window (defaults to first observation date).
        trend_end: End date of the trend window (defaults to last observation date).
        log_scale: If True, use a logarithmic y-axis.
        title: Optional chart title (e.g.,
            ``"Site : with 10 year trend (Extremely likely improving)"``).
        xlabel: X-axis label (default ``"date"``).
        ylabel: Y-axis label (e.g., ``"E. coli [MPN/100mL]"``).
        obs_color: Marker color for uncensored observations.
        censored_color: Marker color for left/right-censored observations.
        height: Figure height in pixels.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        ``plotly.graph_objects.Figure`` instance.
    """
    go = _import_plotly_go()
    cfg = ensure_config(config)
    validate_columns(obs_df, [date_col, value_col], context="trend_timeseries")

    work = obs_df.copy()
    work[date_col] = pd.to_datetime(work[date_col])
    work = work.dropna(subset=[date_col, value_col]).sort_values(by=date_col)

    fig = go.Figure()

    if censored_col and censored_col in work.columns:
        c_str = work[censored_col].fillna("").astype(str).str.strip().str.lower()
        left_mask = c_str.isin({"<", "left", "l", "lt", "left-censored"})
        right_mask = c_str.isin({">", "right", "r", "gt", "right-censored"})
        uncensored_mask = ~(left_mask | right_mask)
    else:
        left_mask = pd.Series(False, index=work.index)
        right_mask = pd.Series(False, index=work.index)
        uncensored_mask = pd.Series(True, index=work.index)

    uncensored = work[uncensored_mask]
    if not uncensored.empty:
        fig.add_trace(
            go.Scatter(
                x=uncensored[date_col],
                y=uncensored[value_col],
                mode="markers",
                name="Observed",
                marker={"symbol": "triangle-up", "size": 9, "color": obs_color},
                showlegend=False,
            )
        )

    left_cens = work[left_mask]
    if not left_cens.empty:
        fig.add_trace(
            go.Scatter(
                x=left_cens[date_col],
                y=left_cens[value_col],
                mode="markers",
                name="Left-censored (<DL)",
                marker={"symbol": "triangle-up", "size": 9, "color": censored_color},
                showlegend=False,
            )
        )

    right_cens = work[right_mask]
    if not right_cens.empty:
        fig.add_trace(
            go.Scatter(
                x=right_cens[date_col],
                y=right_cens[value_col],
                mode="markers",
                name="Right-censored (>AL)",
                marker={"symbol": "triangle-down", "size": 9, "color": censored_color},
                showlegend=False,
            )
        )

    # Pre-computed Sen-slope line and CI envelope over [trend_start, trend_end]
    if slope is not None and not work.empty:
        t0 = pd.to_datetime(trend_start) if trend_start is not None else work[date_col].min()
        t1 = pd.to_datetime(trend_end) if trend_end is not None else work[date_col].max()
        t_mid = t0 + (t1 - t0) / 2

        if median is not None:
            anchor_val = float(median)
        else:
            in_win = work[(work[date_col] >= t0) & (work[date_col] <= t1)][value_col]
            anchor_val = float(in_win.median() if not in_win.empty else work[value_col].median())

        x_line = pd.date_range(t0, t1, periods=50)
        dt_years = (x_line - t_mid).total_seconds() / (365.25 * 86400.0)

        def _line_y(s: float) -> np.ndarray:
            vals = anchor_val + s * np.asarray(dt_years, dtype=float)
            return np.where(vals > 0, vals, np.nan) if log_scale else vals

        fig.add_trace(
            go.Scatter(
                x=x_line,
                y=_line_y(slope),
                mode="lines",
                name="Sen slope",
                line={"color": "#111111", "width": 3.0},
                showlegend=False,
            )
        )
        for ci_slope, ci_name in ((slope_lci, "Lower CI"), (slope_uci, "Upper CI")):
            if ci_slope is not None:
                fig.add_trace(
                    go.Scatter(
                        x=x_line,
                        y=_line_y(ci_slope),
                        mode="lines",
                        name=ci_name,
                        line={"color": "#ffa000", "width": 1.8, "dash": "dash"},
                        showlegend=False,
                    )
                )

    fig.update_layout(
        template=build_plotly_template(cfg),
        title=f"<b>{title}</b>" if title else None,
        xaxis_title=xlabel,
        yaxis_title=ylabel or value_col,
        plot_bgcolor=cfg.theme.axes_facecolor,
        paper_bgcolor=cfg.theme.background_color,
        height=height,
        xaxis={"showgrid": False},
        yaxis={
            "type": "log" if log_scale else "linear",
            "showgrid": True,
            "gridcolor": cfg.theme.grid_color,
            "gridwidth": cfg.theme.grid_width,
        },
    )
    return fig


def grade_summary_over_time(
    df: pd.DataFrame,
    *,
    period_col: str | None = None,
    band_col: str | None = None,
    period_order: list[str] | None = None,
    band_order: list[str] | None = None,
    palette: dict[str, str] | None = None,
    show_n: bool = True,
    title: str | None = None,
    ylabel: str = "Percentage",
    height: int = 580,
    width: int = 720,
    config: str | Path | Config | None = None,
) -> Any:
    """Plot a 100% stacked Plotly bar chart of NOF grades over rolling periods with site counts.

    Required columns (resolved via ``config.columns`` unless explicitly overridden):
        - ``period_col`` (default key: ``"period"``, e.g., ``"yearz"``)
        - ``band_col`` (default key: ``"state_band"``, e.g., ``"NOF_Grade"``)

    Returns:
        ``plotly.graph_objects.Figure`` instance.
    """
    go = _import_plotly_go()
    cfg = ensure_config(config)

    resolved_period = resolve_column(period_col, cfg, "period")
    resolved_band = resolve_column(band_col, cfg, "state_band")
    validate_columns(df, [resolved_period, resolved_band], context="grade_summary_over_time")

    resolved_palette = resolve_palette(palette, cfg, "state_bands")
    resolved_order = resolve_category_order(band_order, cfg, "state_bands")

    counts = summarise_by_group(
        df,
        group_col=resolved_period,
        category_col=resolved_band,
        normalize=False,
        config=cfg,
    )
    periods = (
        list(period_order)
        if period_order is not None
        else sorted(counts.index.astype(str).tolist())
    )
    counts.index = counts.index.astype(str)
    counts = counts.reindex(periods).fillna(0)
    totals = counts.sum(axis=1)
    pcts = counts.div(totals.replace(0, pd.NA), axis=0).mul(100.0).fillna(0.0)

    present_bands = set(counts.columns.astype(str))
    core_bands = {"A", "B", "C", "D", "E"}
    ordered_bands = [b for b in resolved_order if b in present_bands or b in core_bands]

    fig = go.Figure()
    for band in ordered_bands:
        y_vals = pcts[band].tolist() if band in pcts.columns else [0.0] * len(periods)
        fig.add_trace(
            go.Bar(
                x=periods,
                y=y_vals,
                name=band,
                marker_color=resolved_palette.get(band, "#bdbdbd"),
                hovertemplate=f"<b>%{{x}}</b><br>Grade {band}: %{{y:.1f}}%<extra></extra>",
            )
        )

    if show_n:
        for period, n_total in zip(periods, totals.tolist(), strict=True):
            fig.add_annotation(
                x=period,
                y=104.5,
                text=str(int(n_total)),
                showarrow=False,
                font={"size": 11, "color": "#555555"},
            )

    html_title = f"<b>{title.replace(chr(10), '<br>')}</b>" if title else None
    fig.update_layout(
        template=build_plotly_template(cfg),
        barmode="stack",
        title={"text": html_title, "x": 0.01, "xanchor": "left"} if html_title else None,
        yaxis_title=ylabel,
        plot_bgcolor=cfg.theme.axes_facecolor,
        paper_bgcolor=cfg.theme.background_color,
        height=height,
        width=width,
        margin={"t": 95, "b": 85, "l": 65, "r": 70},
        xaxis={"showgrid": False, "tickangle": 30},
        yaxis={
            "range": [0, 110 if show_n else 102],
            "tickvals": [0, 20, 40, 60, 80, 100],
            "showgrid": True,
            "gridcolor": cfg.theme.grid_color,
            "gridwidth": cfg.theme.grid_width,
        },
        legend={"traceorder": "normal"},
    )
    return fig
