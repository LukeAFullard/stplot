"""Interactive Plotly lollipop templates for state values and diverging trends."""

from __future__ import annotations

from pathlib import Path
from typing import Any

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
from stplot.transform.filters import derive_trend_direction_3level


def _import_plotly_go() -> Any:
    try:
        import plotly.graph_objects as go
    except ImportError as exc:
        raise ImportError(
            "Interactive Plotly charts require plotly. "
            'Install with: pip install "stplot[interactive]"'
        ) from exc
    return go


def state_lollipop(
    df: pd.DataFrame,
    *,
    site_col: str | None = None,
    value_col: str | None = None,
    band_col: str | None = None,
    sort_ascending: bool = True,
    palette: dict[str, str] | None = None,
    band_order: list[str] | None = None,
    title: str | None = None,
    xlabel: str | None = None,
    ylabel: str = "Site Name",
    legend_title: str = "NOF Grade",
    marker_size: int = 11,
    log_scale: bool = False,
    height: int | None = None,
    config: str | Path | Config | None = None,
) -> Any:
    """Create a sorted horizontal Plotly lollipop chart colored by state band.

    Required columns (resolved via ``config.columns`` unless explicitly overridden):
        - ``site_col`` (default key: ``"site_id"``)
        - ``value_col`` (default key: ``"state_value"``)
        - ``band_col`` (default key: ``"state_band"``)

    Returns:
        ``plotly.graph_objects.Figure`` instance.
    """
    from stplot.theme.plotly import build_plotly_log_axis

    go = _import_plotly_go()
    cfg = ensure_config(config)

    resolved_site = resolve_column(site_col, cfg, "site_id")
    resolved_val = resolve_column(value_col, cfg, "state_value")
    resolved_band = resolve_column(band_col, cfg, "state_band")
    validate_columns(df, [resolved_site, resolved_val, resolved_band], context="state_lollipop")

    resolved_palette = resolve_palette(palette, cfg, "state_bands")
    resolved_order = resolve_category_order(band_order, cfg, "state_bands")

    work = df[[resolved_site, resolved_val, resolved_band]].dropna(subset=[resolved_val]).copy()
    if log_scale:
        work = work[pd.to_numeric(work[resolved_val], errors="coerce") > 0].copy()
    # Sort so smallest/best values appear at top when y-axis is reversed (or vice versa)
    work = work.sort_values(by=resolved_val, ascending=not sort_ascending)

    fig = go.Figure()

    # Grey lollipop stems from baseline to value
    stem_base = (
        float(pd.to_numeric(work[resolved_val], errors="coerce").min()) * 0.5
        if (log_scale and not work.empty)
        else 0.0
    )
    stem_x: list[float | None] = []
    stem_y: list[str | None] = []
    for _, row in work.iterrows():
        stem_x.extend([stem_base, float(row[resolved_val]), None])
        stem_y.extend([str(row[resolved_site]), str(row[resolved_site]), None])

    fig.add_trace(
        go.Scatter(
            x=stem_x,
            y=stem_y,
            mode="lines",
            line={"color": "#b0b0b0", "width": 1.2},
            hoverinfo="skip",
            showlegend=False,
        )
    )

    present_bands = work[resolved_band].astype(str).unique().tolist()
    ordered_bands = [b for b in resolved_order if b in present_bands] + [
        b for b in present_bands if b not in resolved_order
    ]

    for band in ordered_bands:
        sub = work[work[resolved_band].astype(str) == band]
        fig.add_trace(
            go.Scatter(
                x=sub[resolved_val],
                y=sub[resolved_site].astype(str),
                mode="markers",
                name=f"Grade {band}" if len(band) == 1 else band,
                marker={
                    "size": marker_size,
                    "color": resolved_palette.get(band, "#999999"),
                    "line": {"color": "#333333", "width": 0.9},
                },
                hovertemplate=(
                    "<b>%{y}</b><br>"
                    f"{xlabel or resolved_val}: %{{x:.3g}}<br>"
                    f"{legend_title}: {band}<extra></extra>"
                ),
            )
        )

    auto_height = max(420, 24 * len(work) + 140)
    layout_kwargs: dict[str, Any] = {
        "template": build_plotly_template(cfg),
        "title": title,
        "xaxis_title": xlabel or resolved_val,
        "yaxis_title": ylabel,
        "height": height or auto_height,
        "legend": {
            "title": {"text": legend_title},
            "bordercolor": cfg.theme.spine_color,
            "borderwidth": 1,
        },
        "yaxis": {
            "categoryorder": "array",
            "categoryarray": work[resolved_site].astype(str).tolist(),
        },
    }
    if log_scale:
        layout_kwargs["xaxis"] = build_plotly_log_axis(
            work[resolved_val],
            title=xlabel or resolved_val,
            gridcolor=cfg.theme.grid_color,
            gridwidth=cfg.theme.grid_width,
        )
    fig.update_layout(**layout_kwargs)
    if not log_scale:
        fig.add_vline(x=0, line_width=1.2, line_color="#444444")
    return fig


def trend_lollipop(
    df: pd.DataFrame,
    *,
    site_col: str | None = None,
    value_col: str | None = None,
    direction_col: str | None = None,
    auto_derive_direction: bool = True,
    palette: dict[str, str] | None = None,
    direction_order: list[str] | None = None,
    title: str | None = None,
    subtitle: str | None = None,
    xlabel: str = "Percent annual change (%/year)",
    ylabel: str = "Site Name",
    legend_title: str = "Trend Direction",
    marker_size: int = 11,
    height: int | None = None,
    config: str | Path | Config | None = None,
) -> Any:
    """Create a diverging horizontal Plotly lollipop chart for site trends.

    Centers stems at ``0`` and sorts sites by ``value_col`` (typically
    ``Percent.annual.change``) colored by ``Improving`` / ``Indeterminate`` / ``Degrading``.

    Required columns (resolved via ``config.columns`` unless explicitly overridden):
        - ``site_col`` (default key: ``"site_id"``)
        - ``value_col`` (default key: ``"pct_annual_change"``)
        - ``direction_col`` (optional; if omitted and ``auto_derive_direction=True``,
          derived via :func:`stplot.transform.derive_trend_direction_3level`)

    Returns:
        ``plotly.graph_objects.Figure`` instance.
    """
    go = _import_plotly_go()
    cfg = ensure_config(config)

    resolved_site = resolve_column(site_col, cfg, "site_id")
    resolved_val = resolve_column(value_col, cfg, "pct_annual_change")
    validate_columns(df, [resolved_site, resolved_val], context="trend_lollipop")

    work = df.copy()
    if direction_col is not None:
        validate_columns(work, [direction_col], context="trend_lollipop")
        resolved_dir = direction_col
    elif auto_derive_direction and (
        cfg.columns.get("trend_confidence") in work.columns
        or cfg.columns.get("trend_category") in work.columns
    ):
        work = derive_trend_direction_3level(work, out_col="_stplot_trend_dir", config=cfg)
        resolved_dir = "_stplot_trend_dir"
    else:
        resolved_dir = resolve_column(None, cfg, "trend_direction")
        validate_columns(work, [resolved_dir], context="trend_lollipop")

    resolved_palette = resolve_palette(palette, cfg, "trend_directions")
    resolved_order = resolve_category_order(direction_order, cfg, "trend_directions")

    work = work[[resolved_site, resolved_val, resolved_dir]].dropna(subset=[resolved_val]).copy()
    # Sort descending so negative (improving for contaminants) appear at top
    work = work.sort_values(by=resolved_val, ascending=False)

    fig = go.Figure()

    stem_x: list[float | None] = []
    stem_y: list[str | None] = []
    for _, row in work.iterrows():
        stem_x.extend([0.0, float(row[resolved_val]), None])
        stem_y.extend([str(row[resolved_site]), str(row[resolved_site]), None])

    fig.add_trace(
        go.Scatter(
            x=stem_x,
            y=stem_y,
            mode="lines",
            line={"color": "#b0b0b0", "width": 1.2},
            hoverinfo="skip",
            showlegend=False,
        )
    )

    present_dirs = work[resolved_dir].astype(str).unique().tolist()
    ordered_dirs = [d for d in resolved_order if d in present_dirs] + [
        d for d in present_dirs if d not in resolved_order
    ]

    for direction in ordered_dirs:
        sub = work[work[resolved_dir].astype(str) == direction]
        fig.add_trace(
            go.Scatter(
                x=sub[resolved_val],
                y=sub[resolved_site].astype(str),
                mode="markers",
                name=direction,
                marker={
                    "size": marker_size,
                    "color": resolved_palette.get(direction, "#999999"),
                    "line": {"color": "#333333", "width": 0.9},
                },
                hovertemplate=(
                    "<b>%{y}</b><br>"
                    f"{xlabel}: %{{x:.2f}}<br>"
                    f"{legend_title}: {direction}<extra></extra>"
                ),
            )
        )

    full_title = title
    if title and subtitle:
        full_title = f"<b>{title}</b><br><sup>{subtitle}</sup>"

    auto_height = max(420, 24 * len(work) + 140)
    fig.update_layout(
        template=build_plotly_template(cfg),
        title=full_title,
        xaxis_title=xlabel,
        yaxis_title=ylabel,
        height=height or auto_height,
        legend={
            "title": {"text": legend_title},
            "bordercolor": cfg.theme.spine_color,
            "borderwidth": 1,
        },
        yaxis={"categoryorder": "array", "categoryarray": work[resolved_site].astype(str).tolist()},
    )
    fig.add_vline(x=0, line_width=1.4, line_color="#333333")
    return fig
