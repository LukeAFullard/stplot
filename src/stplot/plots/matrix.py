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
    facet_wrap: int | None = None,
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

    Each tile is one grade, so the data must hold one row per period and attribute
    (per facet); a ``ValueError`` names the repeated cells otherwise. ``facet_wrap``
    is the number of facet panels per row (default: up to 4), so many sites wrap
    onto several rows instead of being squeezed into one.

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

    cell = [resolved_period, resolved_attr] + ([facet_col] if facet_col is not None else [])
    repeated = work[work.duplicated(cell, keep=False)]
    if not repeated.empty:
        example = ", ".join(str(v) for v in repeated.iloc[0][cell].tolist())
        n_cells = repeated[cell].drop_duplicates().shape[0]
        raise ValueError(
            f"grade_matrix: each tile shows one grade, but {n_cells} "
            f"{'/'.join(cell)} cell(s) have several rows (e.g. {example}). "
            + (
                "Set facet_col (e.g. the site column) or filter "
                if facet_col is None
                else "Filter "
            )
            + "the data to one row per cell first."
        )

    if facet_col is not None:
        facets = ordered_levels(work[facet_col].astype(str), col=facet_col, data=work, config=cfg)
    else:
        facets = [None]

    n_facets = len(facets)
    n_cols = max(1, min(n_facets, facet_wrap or 4))
    n_rows = -(-n_facets // n_cols)
    many = n_facets > 1
    rotate = many or len(periods) > 10
    # Room for each tile and for the period labels under each row.
    panel_w = max(36 * len(periods) + 20, 150 if many else 0)
    row_h = 28 * len(attributes) + (90 if rotate else 40)
    fig = make_subplots(
        rows=n_rows,
        cols=n_cols,
        shared_yaxes=True,
        subplot_titles=[str(f) for f in facets] if facet_col is not None else None,
        horizontal_spacing=min(0.04, 0.4 / n_cols),
        vertical_spacing=min(0.25, 110 / (row_h * n_rows)) if n_rows > 1 else 0.1,
    )

    shown_in_legend: set[str] = set()
    for idx, facet_val in enumerate(facets):
        row_idx, col_idx = idx // n_cols + 1, idx % n_cols + 1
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
                row=row_idx,
                col=col_idx,
            )

        # Category axes always: Plotly guesses a numeric axis when a panel's first
        # trace is empty, and the tiles then vanish.
        fig.update_xaxes(
            type="category",
            categoryorder="array",
            categoryarray=periods,
            range=[-0.5, len(periods) - 0.5],
            showgrid=False,
            tickangle=90 if rotate else 0,
            title_text=xlabel if (xlabel and idx == n_facets - 1) else None,
            row=row_idx,
            col=col_idx,
        )
        fig.update_yaxes(
            type="category",
            categoryorder="array",
            categoryarray=attributes,
            showgrid=True,
            gridcolor=cfg.theme.grid_color,
            gridwidth=cfg.theme.grid_width,
            row=row_idx,
            col=col_idx,
        )
    for idx in range(n_facets, n_rows * n_cols):  # empty slots of the last row
        row_idx, col_idx = idx // n_cols + 1, idx % n_cols + 1
        fig.update_xaxes(visible=False, row=row_idx, col=col_idx)
        fig.update_yaxes(visible=False, row=row_idx, col=col_idx)
    # Long facet names: smaller titles so neighbours do not run together.
    longest = max((len(str(f)) for f in facets if f is not None), default=0)
    title_size = 12 if longest * 7 < panel_w else max(9, int(12 * panel_w / (longest * 7)))
    for ann in fig.layout.annotations:
        ann.font = {"size": title_size}

    auto_height = max(360, row_h * n_rows + 110 + (30 * n_rows if many else 0))
    auto_width = max(780, panel_w * n_cols + 300)
    fig.update_layout(
        template=build_plotly_template(cfg),
        title=f"<b>{title}</b>" if title else None,
        plot_bgcolor=cfg.theme.axes_facecolor,
        paper_bgcolor=cfg.theme.background_color,
        height=height or auto_height,
        width=width or auto_width,
        margin={"t": 70, "b": 90, "l": 190, "r": 70},
        legend={"traceorder": "normal"},
    )
    return fig
