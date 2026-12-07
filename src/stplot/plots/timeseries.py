"""Interactive Plotly time-series templates for pre-computed trends and grade summaries."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from stplot.config import (
    Config,
    column_display_label,
    ensure_config,
    resolve_category_order,
    resolve_column,
    resolve_palette,
)
from stplot.theme.plotly import build_plotly_log_axis, build_plotly_template
from stplot.transform.columns import validate_columns, validate_unique_keys
from stplot.transform.ordering import ordered_levels
from stplot.transform.status import counts_results
from stplot.transform.zones import summarise_by_group


def _import_plotly_go() -> Any:
    try:
        import plotly.graph_objects as go
    except ImportError as exc:
        raise ImportError(
            "Interactive Plotly charts require plotly. "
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
        yaxis=(
            build_plotly_log_axis(
                work[value_col],
                gridcolor=cfg.theme.grid_color,
                gridwidth=cfg.theme.grid_width,
            )
            if log_scale
            else {
                "type": "linear",
                "showgrid": True,
                "gridcolor": cfg.theme.grid_color,
                "gridwidth": cfg.theme.grid_width,
            }
        ),
    )
    return fig


@counts_results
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


@counts_results
def state_over_time(
    df: pd.DataFrame,
    *,
    period_col: str | None = None,
    value_col: str | None = None,
    band_col: str | None = None,
    site_col: str | None = None,
    sites: list[str] | None = None,
    thresholds: list[tuple[str, float, float]] | None = None,
    period_order: list[str] | None = None,
    site_markers: dict[str, str] | None = None,
    palette: dict[str, str] | None = None,
    log_y: bool = False,
    title: str | None = None,
    xlabel: str = "",
    ylabel: str | None = None,
    height: int = 470,
    width: int | None = 960,
    config: str | Path | Config | None = None,
) -> Any:
    """Plot rolling-period state values over time over pastel NPS-FM NOF Band zones (Plotly).

    Displays one or more monitoring sites as large charcoal markers (``▲`` for the first site,
    ``▼`` for the second, then ``●`` / ``◆`` / ``■``) with the white NOF Grade letter centered
    inside each marker, laid over horizontal NOF Band background shading (``A``–``E``).

    Works seamlessly for both single-site history (1 site) and multi-site comparison (2+ sites).

    Args:
        df: DataFrame with rolling-period state results.
        period_col: Rolling period column (defaults to ``config.columns["period"]``).
        value_col: Numeric state metric column (defaults to ``config.columns["state_value"]``).
        band_col: State band/grade column (defaults to ``config.columns["state_band"]``).
        site_col: Site name column (defaults to ``config.columns["site_id"]``).
        sites: Optional ordered subset of site names to plot.
        thresholds: Optional list of ``(band_label, y_low, y_high)`` tuples defining horizontal
            NOF band background zones.
        period_order: Optional explicit chronological ordering of period labels.
        site_markers: Optional mapping ``{site_name: plotly_marker_symbol}``.
        palette: Optional state band hex color mapping override.
        log_y: If True, use a logarithmic y-axis.
        title: Optional chart title (auto-generated from site name(s) if omitted).
        xlabel: Optional x-axis label.
        ylabel: Optional y-axis label (defaults to ``value_col``).
        height: Figure height in pixels.
        width: Figure width in pixels (or None for responsive width).
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        ``plotly.graph_objects.Figure`` instance.
    """
    go = _import_plotly_go()
    cfg = ensure_config(config)
    r_period = resolve_column(period_col, cfg, "period")
    r_val = resolve_column(value_col, cfg, "state_value")
    r_band = resolve_column(band_col, cfg, "state_band")
    r_site = resolve_column(site_col, cfg, "site_id")
    validate_columns(df, [r_period, r_val, r_band, r_site], context="state_over_time")

    work = df.copy()
    work["_val"] = pd.to_numeric(work[r_val], errors="coerce")
    work = work.dropna(subset=["_val", r_period]).reset_index(drop=True)
    if work.empty:
        raise ValueError("state_over_time: No valid numeric rows to plot.")

    work["_site"] = work[r_site].astype(str)
    work["_period"] = work[r_period].astype(str)
    work["_band"] = work[r_band].astype(str)
    validate_unique_keys(work, ["_site", "_period"], context="state_over_time")

    if sites is not None:
        site_list = [str(s) for s in sites]
        work = work[work["_site"].isin(site_list)].copy()
        if work.empty:
            raise ValueError(
                f"state_over_time: None of the requested sites {site_list} were found."
            )
    else:
        site_list = ordered_levels(work["_site"], col=r_site, kind="sites", data=work, config=cfg)

    periods = (
        list(period_order)
        if period_order is not None
        else ordered_levels(
            work["_period"], col=r_period, kind="periods", default="sorted", config=cfg
        )
    )
    resolved_pal = resolve_palette(palette, cfg, "state_bands")
    default_symbols = ["triangle-up", "triangle-down", "circle", "diamond", "square"]

    fig = go.Figure()

    # Determine y range
    y_max_data = float(work["_val"].max())
    y_min_data = float(work["_val"].min())
    y_top = y_max_data * 1.08
    if thresholds:
        y_top = max(y_top, max(high for _, _, high in thresholds))

    # Horizontal pastel NOF band background rectangles
    band_legend_keys: list[str] = []
    if thresholds:
        for b_name, low, high in thresholds:
            b_col = resolved_pal.get(str(b_name), "#d9dee6")
            if str(b_name) not in band_legend_keys:
                band_legend_keys.append(str(b_name))
            fig.add_hrect(
                y0=low,
                y1=high,
                fillcolor=b_col,
                opacity=0.45,
                line_width=0,
                layer="below",
            )
    else:
        band_order = resolve_category_order(None, cfg, "state_bands")
        present = set(work["_band"].unique())
        band_legend_keys = [b for b in band_order if b in present]

    # Plot each site with its own marker shape & white grade letter inside
    for s_idx, s_name in enumerate(site_list):
        sub = (
            work[work["_site"] == s_name]
            .set_index("_period")
            .reindex(periods)
            .dropna(subset=["_val"])
            .reset_index()
        )
        if sub.empty:
            continue
        symbol = (
            site_markers[s_name]
            if (site_markers and s_name in site_markers)
            else default_symbols[s_idx % len(default_symbols)]
        )
        fig.add_trace(
            go.Scatter(
                x=sub["_period"],
                y=sub["_val"],
                mode="markers+text",
                name=s_name,
                text=sub["_band"],
                textposition="middle center",
                textfont={"color": "#ffffff", "size": 10, "family": "Arial, sans-serif"},
                marker={
                    "symbol": symbol,
                    "size": 22,
                    "color": "rgba(72, 68, 62, 0.78)",
                    "line": {"color": "rgba(255, 255, 255, 0.35)", "width": 0.6},
                },
                customdata=np.column_stack([sub["_site"], sub["_band"]]),
                hovertemplate=(
                    "<b>%{customdata[0]}</b><br>"
                    "Period: %{x}<br>"
                    f"{ylabel or column_display_label(r_val, cfg)}: %{{y:.4g}}<br>"
                    "NOF Grade: %{customdata[1]}<extra></extra>"
                ),
            )
        )

    # Legend-only square swatches for NOF Bands (matching reference style)
    for b_name in band_legend_keys:
        b_col = resolved_pal.get(str(b_name), "#d9dee6")
        fig.add_trace(
            go.Scatter(
                x=[None],
                y=[None],
                mode="markers",
                name=str(b_name),
                marker={"symbol": "square", "size": 9, "color": b_col},
                showlegend=True,
                hoverinfo="skip",
            )
        )

    if title is None:
        if len(site_list) == 1:
            resolved_title = site_list[0]
        else:
            resolved_title = "  -- and --  ".join(site_list[:3])
    else:
        resolved_title = title

    if log_y:
        from stplot.theme.plotly import build_plotly_log_axis

        y_axis_cfg = build_plotly_log_axis(
            work["_val"],
            showgrid=True,
            gridcolor="rgba(255, 255, 255, 0.65)",
            gridwidth=1.1,
            max_val=y_top,
        )
    else:
        y_axis_cfg = {
            "showgrid": True,
            "gridcolor": "rgba(255, 255, 255, 0.65)",
            "gridwidth": 1.1,
            "zeroline": False,
            "range": [min(0.0, y_min_data), y_top],
        }

    fig.update_layout(
        template=build_plotly_template(cfg),
        title={"text": f"<b>{resolved_title}</b>", "x": 0.01, "xanchor": "left"},
        xaxis_title=xlabel or None,
        yaxis_title=ylabel or column_display_label(r_val, cfg),
        plot_bgcolor="#eceef1",
        paper_bgcolor=cfg.theme.background_color,
        height=height,
        width=width,
        margin={"t": 72, "b": 105, "l": 72, "r": 185},
        xaxis={
            "type": "category",
            "categoryorder": "array",
            "categoryarray": periods,
            "tickangle": 90,
            "showgrid": False,
        },
        yaxis=y_axis_cfg,
        legend={
            "x": 1.02,
            "y": 0.98,
            "xanchor": "left",
            "yanchor": "top",
            "bgcolor": "rgba(255,255,255,0)",
            "traceorder": "normal",
        },
    )
    return fig


def state_over_time_comparison(
    df: pd.DataFrame,
    *,
    sites: list[str] | None = None,
    period_col: str | None = None,
    value_col: str | None = None,
    band_col: str | None = None,
    site_col: str | None = None,
    thresholds: list[tuple[str, float, float]] | None = None,
    period_order: list[str] | None = None,
    site_markers: dict[str, str] | None = None,
    palette: dict[str, str] | None = None,
    log_y: bool = False,
    title: str | None = None,
    xlabel: str = "",
    ylabel: str | None = None,
    height: int = 470,
    width: int | None = 980,
    config: str | Path | Config | None = None,
) -> Any:
    """Compare rolling-period state values over time for two or more sites on one chart (Plotly).

    Convenience wrapper around :func:`state_over_time` tailored for multi-site comparison
    (e.g., upstream vs downstream or two focal catchment sites) using contrasting triangle
    orientations (``▲`` vs ``▼``) with NOF Grade letters inside each marker.

    Returns:
        ``plotly.graph_objects.Figure`` instance.
    """
    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "site_id")
    validate_columns(df, [r_site], context="state_over_time_comparison")
    unique_sites = (
        [str(s) for s in sites]
        if sites is not None
        else ordered_levels(
            df[r_site].dropna().astype(str), col=r_site, kind="sites", data=df, config=cfg
        )
    )
    if len(unique_sites) < 2:
        raise ValueError(
            "state_over_time_comparison requires at least 2 distinct sites. "
            "Use state_over_time() for a single site."
        )
    return state_over_time(
        df,
        period_col=period_col,
        value_col=value_col,
        band_col=band_col,
        site_col=site_col,
        sites=sites,
        thresholds=thresholds,
        period_order=period_order,
        site_markers=site_markers,
        palette=palette,
        log_y=log_y,
        title=title,
        xlabel=xlabel,
        ylabel=ylabel,
        height=height,
        width=width,
        config=cfg,
    )
