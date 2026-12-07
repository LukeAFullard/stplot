"""Executive report graphics: KPI cards, grade Sankey, regional heatmap, and FMU fact sheet."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.gridspec import GridSpec
from matplotlib.patches import FancyBboxPatch

from stplot.config import (
    Config,
    ensure_config,
    resolve_category_order,
    resolve_column,
    resolve_palette,
)
from stplot.plots.maps import publication_map
from stplot.plots.state import state_band_bar
from stplot.plots.trends import trend_diverging_bar
from stplot.theme.mpl import mpl_theme, style_axes
from stplot.theme.plotly import build_plotly_template
from stplot.transform.columns import validate_columns
from stplot.transform.status import counts_results


def _hex_to_rgba(hex_color: str, alpha: float = 0.45) -> str:
    cleaned = hex_color.lstrip("#")
    if len(cleaned) != 6:
        return f"rgba(150, 150, 150, {alpha})"
    r, g, b = int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16)
    return f"rgba({r}, {g}, {b}, {alpha})"


def kpi_summary_cards(
    metrics: list[dict[str, Any]],
    *,
    title: str | None = None,
    figsize: tuple[float, float] | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, list[Axes]]:
    """Render a horizontal strip of executive KPI summary cards for report headers.

    Args:
        metrics: List of card dictionaries, each containing:
            - ``"value"`` (str): Main headline metric (e.g., ``"53"`` or ``"73%"``).
            - ``"label"`` (str): Metric label (e.g., ``"Sites Monitored"``).
            - ``"subtitle"`` (optional str): Secondary context (e.g., ``"Manawatu FMU"``).
            - ``"color"`` (optional str): Hex color for the top accent bar.
        title: Optional banner heading above the card strip.
        figsize: Optional ``(width, height)`` override.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Tuple of ``(fig, axes_list)``.
    """
    if not metrics:
        raise ValueError("kpi_summary_cards: 'metrics' must contain at least one card dict.")

    cfg = ensure_config(config)
    n_cards = len(metrics)

    with mpl_theme(cfg):
        fig_size = figsize or (2.8 * n_cards, 2.25 if title else 1.85)
        fig, axes_raw = plt.subplots(1, n_cards, figsize=fig_size)
        fig.patch.set_facecolor(cfg.theme.background_color)
        axes_list: list[Axes] = list(np.asarray(axes_raw).ravel()) if n_cards > 1 else [axes_raw]  # type: ignore[list-item]

        for ax, card in zip(axes_list, metrics, strict=True):
            ax.set_xlim(0, 1)
            ax.set_ylim(0, 1)
            ax.axis("off")

            accent = str(card.get("color") or cfg.theme.accent_color)
            box = FancyBboxPatch(
                (0.03, 0.06),
                0.94,
                0.88,
                boxstyle="round,pad=0.02,rounding_size=0.06",
                facecolor="#f8fafc",
                edgecolor=cfg.theme.spine_color,
                linewidth=1.1,
            )
            ax.add_patch(box)

            # Top accent strip
            top_bar = FancyBboxPatch(
                (0.03, 0.86),
                0.94,
                0.08,
                boxstyle="round,pad=0.02,rounding_size=0.04",
                facecolor=accent,
                edgecolor="none",
            )
            ax.add_patch(top_bar)

            ax.text(
                0.5,
                0.58,
                str(card["value"]),
                ha="center",
                va="center",
                fontsize=22,
                fontweight="bold",
                color=cfg.theme.text_color,
            )
            ax.text(
                0.5,
                0.30,
                str(card["label"]),
                ha="center",
                va="center",
                fontsize=cfg.theme.label_size - 0.5,
                fontweight="bold",
                color=cfg.theme.text_color,
            )
            if card.get("subtitle"):
                ax.text(
                    0.5,
                    0.15,
                    str(card["subtitle"]),
                    ha="center",
                    va="center",
                    fontsize=cfg.theme.caption_size - 0.5,
                    color=cfg.theme.caption_color,
                )

        if title:
            fig.suptitle(
                title,
                fontsize=cfg.theme.title_size,
                fontweight=cfg.theme.title_weight,
                color=cfg.theme.text_color,
                y=0.98,
            )
        fig.tight_layout(rect=(0.0, 0.0, 1.0, 0.86 if title else 1.0))

    return fig, axes_list


def grade_transition_sankey(
    df: pd.DataFrame,
    *,
    from_col: str = "BaselineGrade",
    to_col: str = "CurrentGrade",
    from_label: str = "Baseline",
    to_label: str = "Current",
    band_order: list[str] | None = None,
    palette: dict[str, str] | None = None,
    title: str | None = None,
    height: int = 480,
    width: int = 820,
    config: str | Path | Config | None = None,
) -> Any:
    """Create an interactive Plotly Sankey diagram of NPS-FM grade transitions between two periods.

    Args:
        df: DataFrame with one row per site and its grade in two periods.
        from_col: Column containing starting/baseline grades (e.g., ``"A"``–``"E"``).
        to_col: Column containing ending/current grades (e.g., ``"A"``–``"E"``).
        from_label: Period label for left-hand nodes (e.g., ``"2015–2019"``).
        to_label: Period label for right-hand nodes (e.g., ``"2021–2025"``).
        band_order: Optional canonical band ordering override.
        palette: Optional state band color palette override.
        title: Optional chart title.
        height: Figure height in pixels.
        width: Figure width in pixels.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        ``plotly.graph_objects.Figure`` instance.
    """
    try:
        import plotly.graph_objects as go
    except ImportError as exc:
        raise ImportError(
            "Interactive Sankey diagrams require plotly. "
            'Install with: pip install "stplot[interactive]"'
        ) from exc

    cfg = ensure_config(config)
    validate_columns(df, [from_col, to_col], context="grade_transition_sankey")

    resolved_pal = resolve_palette(palette, cfg, "state_bands")
    resolved_ord = resolve_category_order(band_order, cfg, "state_bands")

    work = df[[from_col, to_col]].dropna().copy()
    work[from_col] = work[from_col].astype(str)
    work[to_col] = work[to_col].astype(str)

    present_from = [b for b in resolved_ord if b in set(work[from_col])]
    present_to = [b for b in resolved_ord if b in set(work[to_col])]

    labels = [f"{from_label}: Band {b}" for b in present_from] + [
        f"{to_label}: Band {b}" for b in present_to
    ]
    node_colors = [resolved_pal.get(b, "#bdbdbd") for b in present_from] + [
        resolved_pal.get(b, "#bdbdbd") for b in present_to
    ]

    from_idx = {b: i for i, b in enumerate(present_from)}
    to_idx = {b: len(present_from) + i for i, b in enumerate(present_to)}

    grouped = work.groupby([from_col, to_col]).size().reset_index(name="count")
    sources = [from_idx[r[from_col]] for _, r in grouped.iterrows() if r[from_col] in from_idx]
    targets = [to_idx[r[to_col]] for _, r in grouped.iterrows() if r[to_col] in to_idx]
    values = [int(r["count"]) for _, r in grouped.iterrows()]
    link_colors = [
        _hex_to_rgba(resolved_pal.get(str(r[from_col]), "#bdbdbd"), alpha=0.45)
        for _, r in grouped.iterrows()
    ]

    fig = go.Figure(
        data=[
            go.Sankey(
                arrangement="snap",
                node={
                    "pad": 18,
                    "thickness": 22,
                    "line": {"color": "#333333", "width": 0.6},
                    "label": labels,
                    "color": node_colors,
                },
                link={
                    "source": sources,
                    "target": targets,
                    "value": values,
                    "color": link_colors,
                },
            )
        ]
    )

    fig.update_layout(
        template=build_plotly_template(cfg),
        title=f"<b>{title}</b>" if title else None,
        height=height,
        width=width,
        margin={"t": 60, "b": 30, "l": 25, "r": 25},
    )
    return fig


@counts_results
def fmu_indicator_heatmap(
    df: pd.DataFrame,
    *,
    fmu_col: str | None = None,
    indicator_col: str | None = None,
    value_col: str | None = None,
    pass_values: list[Any] | tuple[Any, ...] | None = None,
    vmin: float = 0.0,
    vmax: float = 100.0,
    cmap: str = "YlGnBu",
    fmt: str = ".0f",
    suffix: str = "%",
    title: str | None = None,
    subtitle: str | None = None,
    xlabel: str | None = None,
    ylabel: str | None = None,
    colorbar_label: str = "Sites achieving target (%)",
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Plot a regional FMU × Indicator scorecard heatmap with annotated percentage cells.

    Works with:
    1. **Pre-aggregated percentages** (e.g., numeric ``value_col="PctGood"``),
    2. **Raw One Plan Pass/Fail rows** (boolean ``SitePasses`` or ``"Pass"``/``"Fail"`` strings),
       automatically computing ``% Passing`` per ``(FMU, Indicator)``, or
    3. **Raw NPS-FM NOF Grade rows** by passing ``pass_values=["A", "B"]`` (computes
       ``% in Band A or B`` per cell).

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    resolved_fmu = resolve_column(fmu_col, cfg, "fmu")
    if indicator_col is not None:
        resolved_ind = indicator_col
    elif "attribute_label" in cfg.columns and cfg.columns["attribute_label"] in df.columns:
        resolved_ind = cfg.columns["attribute_label"]
    else:
        resolved_ind = resolve_column(None, cfg, "indicator")

    if value_col is not None:
        resolved_val = value_col
    elif "PctGood" in df.columns:
        resolved_val = "PctGood"
    else:
        resolved_val = resolve_column(None, cfg, "state_band")

    validate_columns(
        df, [resolved_fmu, resolved_ind, resolved_val], context="fmu_indicator_heatmap"
    )

    work = df[[resolved_fmu, resolved_ind, resolved_val]].dropna().copy()
    val_series = work[resolved_val]

    if pass_values is not None:
        allowed = set(pass_values)
        work["_metric"] = val_series.isin(allowed).astype(float) * 100.0
        agg_col = "_metric"
    elif pd.api.types.is_bool_dtype(val_series):
        work["_metric"] = val_series.astype(float) * 100.0
        agg_col = "_metric"
    elif not pd.api.types.is_numeric_dtype(val_series):
        # String Pass/Fail column (e.g., derived One Plan ComplianceResult)
        normalized = val_series.astype(str).str.strip().str.lower()
        if not normalized.isin({"pass", "fail", "true", "false", "1", "0"}).any():
            found = sorted(val_series.astype(str).unique().tolist())[:8]
            raise ValueError(
                f"fmu_indicator_heatmap: column {resolved_val!r} holds {found}, not Pass/Fail "
                "values, so '% achieving target' is undefined. Pass pass_values= listing the "
                "categories that count as achieving the target (e.g. pass_values=['A', 'B'])."
            )
        work["_metric"] = (
            val_series.astype(str).str.strip().str.lower().isin({"pass", "true", "1"}).astype(float)
            * 100.0
        )
        agg_col = "_metric"
    else:
        agg_col = resolved_val

    pivot = work.pivot_table(
        index=resolved_fmu,
        columns=resolved_ind,
        values=agg_col,
        aggfunc="mean",
    )

    with mpl_theme(cfg):
        if ax is None:
            fig_w = max(7.5, 1.15 * len(pivot.columns) + 2.8)
            fig_h = max(4.2, 0.65 * len(pivot.index) + 1.8)
            fig, ax = plt.subplots(figsize=figsize or (fig_w, fig_h))
        else:
            fig = ax.figure  # type: ignore[assignment]

        data = pivot.to_numpy(dtype=float)
        im = ax.imshow(data, cmap=cmap, vmin=vmin, vmax=vmax, aspect="auto")

        # White cell gridlines
        ax.set_xticks(np.arange(len(pivot.columns)))
        ax.set_yticks(np.arange(len(pivot.index)))
        ax.set_xticklabels([str(c) for c in pivot.columns], rotation=30, ha="right")
        ax.set_yticklabels([str(r) for r in pivot.index])
        ax.set_xticks(np.arange(-0.5, len(pivot.columns), 1), minor=True)
        ax.set_yticks(np.arange(-0.5, len(pivot.index), 1), minor=True)
        ax.grid(which="minor", color="#ffffff", linestyle="-", linewidth=2.0)
        ax.grid(which="major", visible=False)
        ax.tick_params(which="minor", length=0)

        midpoint = (vmin + vmax) / 2.0
        for r_idx in range(data.shape[0]):
            for c_idx in range(data.shape[1]):
                val = data[r_idx, c_idx]
                if np.isnan(val):
                    ax.text(
                        c_idx,
                        r_idx,
                        "—",
                        ha="center",
                        va="center",
                        color=cfg.theme.caption_color,
                        fontsize=cfg.theme.tick_size,
                    )
                else:
                    txt_color = "#ffffff" if val >= midpoint else "#1e2a38"
                    ax.text(
                        c_idx,
                        r_idx,
                        f"{val:{fmt}}{suffix}",
                        ha="center",
                        va="center",
                        color=txt_color,
                        fontsize=cfg.theme.tick_size,
                        fontweight="bold",
                    )

        cbar = fig.colorbar(im, ax=ax, fraction=0.035, pad=0.03)
        cbar.set_label(colorbar_label, fontsize=cfg.theme.tick_size, color=cfg.theme.text_color)

        full_title = title if not subtitle else f"{title}\n{subtitle}" if title else subtitle
        style_axes(ax, title=full_title, xlabel=xlabel, ylabel=ylabel, config=cfg)
        ax.grid(which="major", visible=False)
        for spine in ax.spines.values():
            spine.set_visible(False)

    return fig, ax


def fmu_factsheet_panel(
    state_df: pd.DataFrame,
    trend_df: pd.DataFrame,
    fmu_polygons: Any,
    *,
    context_polygons: Any = None,
    rivers: Any = None,
    towns: pd.DataFrame | None = None,
    fmu_name_col: str | None = None,
    highlight_fmu: str | None = None,
    title: str = "FMU Water Quality Fact Sheet",
    subtitle: str | None = None,
    figsize: tuple[float, float] = (14.5, 8.2),
    config: str | Path | Config | None = None,
) -> tuple[Figure, dict[str, Axes]]:
    """Build a 1-page multi-panel FMU Fact Sheet combining map, state bar, and trend bar.

    Layout:
        - Left column: Editorial FMU map (:func:`publication_map`)
        - Top-right: NPS-FM state band breakdown (:func:`state_band_bar`)
        - Bottom-right: Diverging 10-year trend summary (:func:`trend_diverging_bar`)

    Returns:
        Tuple of ``(fig, {"map": ax_map, "state": ax_state, "trend": ax_trend})``.
    """
    cfg = ensure_config(config)

    with mpl_theme(cfg):
        fig = plt.figure(figsize=figsize)
        fig.patch.set_facecolor(cfg.theme.background_color)
        gs = GridSpec(2, 2, figure=fig, width_ratios=[1.05, 1.25], wspace=0.28, hspace=0.44)

        ax_map = fig.add_subplot(gs[:, 0])
        ax_state = fig.add_subplot(gs[0, 1])
        ax_trend = fig.add_subplot(gs[1, 1])

        publication_map(
            fmu_polygons,
            context_polygons=context_polygons,
            rivers=rivers,
            towns=towns,
            sites_df=state_df,
            fmu_name_col=fmu_name_col,
            highlight_fmu=highlight_fmu,
            title="Monitoring Site State Grades",
            ax=ax_map,
            config=cfg,
        )

        state_band_bar(
            state_df,
            group_col=resolve_column(None, cfg, "indicator"),
            title="State Bands by Indicator",
            xlabel=None,
            ax=ax_state,
            config=cfg,
        )

        trend_diverging_bar(
            trend_df,
            title="10-Year Trend Summary by Indicator",
            ax=ax_trend,
            config=cfg,
        )

        fig.suptitle(
            title,
            fontsize=cfg.theme.title_size + 3,
            fontweight=cfg.theme.title_weight,
            color=cfg.theme.text_color,
            y=0.98,
        )
        if subtitle:
            fig.text(
                0.5,
                0.935,
                subtitle,
                ha="center",
                va="top",
                fontsize=cfg.theme.subtitle_size,
                color=cfg.theme.caption_color,
            )

        fig.subplots_adjust(top=0.87, bottom=0.08, left=0.04, right=0.92)

    return fig, {"map": ax_map, "state": ax_state, "trend": ax_trend}
