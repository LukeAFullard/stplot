"""Interactive Plotly NOF grade matrix (tile grid) template over rolling periods."""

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
from stplot.transform.ordering import ordered_levels
from stplot.transform.status import counts_results


def _import_plotly() -> tuple[Any, Any]:
    try:
        import plotly.graph_objects as go
        from plotly.subplots import make_subplots
    except ImportError as exc:
        raise ImportError(
            "Interactive Plotly charts require plotly. "
            'Install with: pip install "stplot[interactive]"'
        ) from exc
    return go, make_subplots


@counts_results
def grade_matrix(
    df: pd.DataFrame,
    *,
    period_col: str | None = None,
    attribute_col: str | None = None,
    band_col: str | None = None,
    facet_col: str | None = None,
    period_order: list[str] | None = None,
    attribute_order: list[str] | None = None,
    band_order: list[str] | None = None,
    palette: dict[str, str] | None = None,
    title: str | None = None,
    xlabel: str | None = None,
    marker_size: int = 22,
    height: int | None = None,
    width: int | None = None,
    config: str | Path | Config | None = None,
) -> Any:
    """Plot a Plotly tile grid of NOF grades across attributes and rolling periods.

    Supports both single-site grids (``facet_col=None``) and side-by-side multi-site
    faceted comparisons (e.g., ``facet_col="sID"``).

    Required columns (resolved via ``config.columns`` unless explicitly overridden):
        - ``period_col`` (default key: ``"period"``, e.g., ``"yearz"``)
        - ``attribute_col`` (default key: ``"attribute"``, e.g., ``"Attr"``)
        - ``band_col`` (default key: ``"state_band"``, e.g., ``"NOF_Grade"``)
        - ``facet_col`` (optional; e.g., ``"sID"`` for side-by-side site comparison)

    Returns:
        ``plotly.graph_objects.Figure`` instance.
    """
    go, make_subplots = _import_plotly()
    cfg = ensure_config(config)

    resolved_period = resolve_column(period_col, cfg, "period")
    resolved_attr = resolve_column(attribute_col, cfg, "attribute")
    resolved_band = resolve_column(band_col, cfg, "state_band")

    required = [resolved_period, resolved_attr, resolved_band]
    if facet_col is not None:
        required.append(facet_col)
    validate_columns(df, required, context="grade_matrix")

    resolved_palette = resolve_palette(palette, cfg, "state_bands")
    resolved_band_order = resolve_category_order(band_order, cfg, "state_bands")

    work = df.dropna(subset=[resolved_period, resolved_attr, resolved_band]).copy()
    work[resolved_period] = work[resolved_period].astype(str)
    work[resolved_attr] = work[resolved_attr].astype(str)
    work[resolved_band] = work[resolved_band].astype(str)

    periods = (
        list(period_order)
        if period_order is not None
        else ordered_levels(
            work[resolved_period], col=resolved_period, kind="periods", default="sorted", config=cfg
        )
    )
    attributes = (
        list(attribute_order)
        if attribute_order is not None
        else ordered_levels(
            work[resolved_attr], col=resolved_attr, kind="indicators", default="sorted", config=cfg
        )
    )

    present_bands = work[resolved_band].unique().tolist()
    ordered_bands = [
        b for b in resolved_band_order if b in present_bands or b in {"A", "B", "C", "D", "E"}
    ]

    if facet_col is not None:
        facets = ordered_levels(work[facet_col].astype(str), col=facet_col, data=work, config=cfg)
    else:
        facets = [None]

    n_facets = len(facets)
    fig = make_subplots(
        rows=1,
        cols=n_facets,
        shared_yaxes=True,
        subplot_titles=[str(f) for f in facets] if facet_col is not None else None,
        horizontal_spacing=0.03,
    )

    shown_in_legend: set[str] = set()
    for col_idx, facet_val in enumerate(facets, start=1):
        sub_facet = (
            work[work[facet_col].astype(str) == facet_val] if facet_col is not None else work
        )

        for band in ordered_bands:
            sub = sub_facet[sub_facet[resolved_band] == band]
            show_legend = band not in shown_in_legend
            if show_legend:
                shown_in_legend.add(band)

            x_vals = sub[resolved_period].tolist()
            y_vals = sub[resolved_attr].tolist()
            text_vals = [band] * len(sub)

            fig.add_trace(
                go.Scatter(
                    x=x_vals if x_vals else [None],
                    y=y_vals if y_vals else [None],
                    mode="markers+text",
                    name=band,
                    legendgroup=band,
                    showlegend=show_legend,
                    text=text_vals if text_vals else [None],
                    textposition="middle center",
                    textfont={"color": "#444444", "size": max(int(marker_size * 0.5), 9)},
                    marker={
                        "symbol": "square",
                        "size": marker_size,
                        "color": resolved_palette.get(band, "#bdbdbd"),
                        "line": {"width": 0},
                    },
                    hovertemplate=(
                        f"{(str(facet_val) + '<br>') if facet_val else ''}"
                        "<b>%{y}</b><br>"
                        "Period: %{x}<br>"
                        f"Grade: {band}<extra></extra>"
                    ),
                ),
                row=1,
                col=col_idx,
            )

        fig.update_xaxes(
            categoryorder="array",
            categoryarray=periods,
            showgrid=False,
            tickangle=90 if (n_facets > 1 or len(periods) > 10) else 0,
            title_text=xlabel if (xlabel and col_idx == n_facets) else None,
            row=1,
            col=col_idx,
        )
        fig.update_yaxes(
            categoryorder="array",
            categoryarray=attributes,
            showgrid=True,
            gridcolor=cfg.theme.grid_color,
            gridwidth=cfg.theme.grid_width,
            row=1,
            col=col_idx,
        )

    auto_height = max(360, 28 * len(attributes) + 150)
    auto_width = max(780, (36 * len(periods) + 200) * n_facets)
    fig.update_layout(
        template=build_plotly_template(cfg),
        title=f"<b>{title}</b>" if title else None,
        plot_bgcolor=cfg.theme.axes_facecolor,
        paper_bgcolor=cfg.theme.background_color,
        height=height or auto_height,
        width=width or min(auto_width, 1600),
        margin={"t": 70, "b": 90, "l": 190, "r": 70},
        legend={"traceorder": "normal"},
    )
    return fig
