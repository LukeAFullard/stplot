"""One Plan compliance views: longitudinal profile, summary-statistics ranges, most-failed
criteria, site compliance map and the FMU summary card.

Which results count towards "met" / "failed" follows ``config.result_filter`` or the
``count_statuses=`` / ``flow_limited=`` arguments (Final results only when nothing is set).
Results not counted are shown separately (hollow markers or a lighter bar) and results
whose flow record was insufficient (config key ``"flow_ok"``) are flagged.
"""

from __future__ import annotations

import math
import warnings
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Wedge

from stplot.config import Config, ensure_config, resolve_column, resolve_label
from stplot.plots.background import add_map_background
from stplot.theme.colors import (
    INTERIM_TINT,
    MARKER_AREA_SCALE,
    WATER_BODY_MARKERS,
    category_hatches,
    tint_color,
)
from stplot.theme.mpl import mpl_theme, style_axes
from stplot.transform.columns import validate_columns
from stplot.transform.compliance import (
    _column_or_key,
    _counts,
    _limit_ratio,
    _with_status,
    counted_label,
    summarise_compliance_by_period,
    summarise_compliance_change,
    summarise_criteria_failures,
    summarise_met_by_status,
    summarise_site_compliance,
)
from stplot.transform.ordering import ordered_levels
from stplot.transform.status import (
    STATUS_EXCLUDED,
    STATUS_FINAL,
    STATUS_INSUFFICIENT,
    _split_levels,
    site_type_filter,
)


def _colors(cfg: Config) -> dict[str, str]:
    bands = cfg.palettes.get("state_bands", {})
    status = cfg.palettes.get("data_status", {})
    t = cfg.theme
    return {
        "pass": bands.get("Pass", t.accent_color),
        "fail": bands.get("Fail", t.text_color),
        "none": bands.get("Insufficient data", t.spine_color),
        "interim": status.get("Interim", t.caption_color),
        "text": t.text_color,
        "muted": t.caption_color,
        "line": t.spine_color,
    }


def _legend_below(ax: Axes, fig: Figure, cfg: Config, handles=None, labels=None) -> None:
    """Legend under the axis title, clear of the bars (bars can fill the whole axis)."""
    from matplotlib.transforms import offset_copy

    if handles is None:
        handles, labels = ax.get_legend_handles_labels()
    elif labels is None:
        labels = [h.get_label() for h in handles]
    ax.legend(
        handles,
        labels,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.0),
        bbox_transform=offset_copy(
            ax.transAxes, fig=fig, y=-2.8 * cfg.theme.label_size, units="points"
        ),
        ncol=max(len(handles), 1),
        frameon=False,
        fontsize=cfg.theme.legend_size,
    )


def _figsize(cfg: Config, key: str, fallback: tuple[float, float]) -> tuple[float, float]:
    return tuple(cfg.figure_sizes.get(key, fallback))  # type: ignore[return-value]


_ratio = _limit_ratio  # result as a multiple of its limit (>1 fails)


# ---------------------------------------------------------------------------
# Longitudinal profile
# ---------------------------------------------------------------------------
@site_type_filter
def longitudinal_profile_plot(
    df: pd.DataFrame,
    *,
    catchment: str | None = None,
    attributes: list[str] | None = None,
    site_col: str | None = None,
    attribute_col: str | None = None,
    catchment_col: str | None = None,
    value_col: str | None = None,
    criteria_col: str | None = None,
    below_passes_col: str | None = None,
    result_col: str | None = None,
    filter_col: str | None = None,
    status_col: str | None = None,
    impact_values: list[str] | tuple[str, ...] = ("Impact",),
    site_order: list[str] | None = None,
    max_attributes: int = 6,
    palette: dict[str, str] | None = None,
    title: str | None = None,
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Sites along a river, upstream to downstream, with each result as a multiple of its
    limit (log scale; above 1 fails). One line per criterion.

    Sites below a point-source discharge (``status_col`` value in ``impact_values``, One
    Plan ``Status == "Impact"``) get a marker on the x-axis. Dots are coloured by the
    reported pass flag; results not counted (by default Interim) are hollow; Insufficient
    results are left out unless counted. Results whose flow record was insufficient
    (config key ``"flow_ok"``, One Plan ``FlowOK`` False) are drawn as squares.

    Site order: ``site_order``, then ``config.category_orders`` (``"sites"`` or the site
    column), then the numeric ``config.columns["site_order"]`` column. If none of these
    is set, sites keep their order in the data and a warning says so.

    Required columns (config keys): ``site_col`` (``"site_id"``), ``attribute_col``
    (``"attribute"``), ``value_col`` (``"state_value"``), ``criteria_col``
    (``"criteria_value"``). Used when present: ``catchment_col`` (``"catchment"``),
    ``below_passes_col`` (``"below_passes"``), ``result_col`` (``"state_band"``),
    ``filter_col`` (``"filter_ok"``), ``status_col`` (``"site_status"``).

    Args:
        df: One Plan results.
        catchment: Keep only this catchment (recommended: one river system).
        attributes: Criteria to draw (default: the ``max_attributes`` with most sites).
        impact_values: ``status_col`` values marking sites below a discharge.
        site_order: Explicit upstream-to-downstream site list.
        count_statuses: Statuses counted (default ``config.result_filter``, else Final).
        flow_limited: ``"count"`` / ``"interim"`` / ``"exclude"`` for flow-limited results.
        palette: Line colours (default ``config.palettes["criteria_lines"]``): a criterion
            code (or label) maps to its colour; other criteria take the remaining colours
            in turn.

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "site_id")
    r_attr = resolve_column(attribute_col, cfg, "attribute")
    r_val = resolve_column(value_col, cfg, "state_value")
    r_crit = resolve_column(criteria_col, cfg, "criteria_value")
    validate_columns(df, [r_site, r_attr, r_val, r_crit], context="longitudinal_profile_plot")
    r_cat = catchment_col or cfg.columns.get("catchment")
    r_below = below_passes_col or cfg.columns.get("below_passes")
    r_res = result_col or cfg.columns.get("state_band")
    r_status = status_col or cfg.columns.get("site_status")
    colors = _colors(cfg)

    work = df
    catchment = catchment or None
    if catchment is not None:
        if not r_cat or r_cat not in df.columns:
            raise ValueError(
                f"longitudinal_profile_plot: catchment column {r_cat!r} not in the data."
            )
        work = df[df[r_cat].astype(str).str.strip() == str(catchment).strip()]
        if work.empty:
            raise ValueError(f"longitudinal_profile_plot: no rows for catchment {catchment!r}.")
    res_col = r_res if r_res and r_res in work.columns else r_val
    work = _with_status(
        work, res_col, filter_col, cfg, count_statuses=count_statuses, flow_limited=flow_limited
    )
    if not (r_res and r_res in work.columns):
        work["_pass"] = pd.NA
        work["_counted"] = work["_status"] == STATUS_FINAL
    keep = (work["_status"] != STATUS_EXCLUDED) & (
        (work["_status"] != STATUS_INSUFFICIENT) | work["_counted"]
    )
    work = work[keep].copy()
    work["_ratio"] = _ratio(work, r_val, r_crit, r_below)
    work = work.dropna(subset=["_ratio"])
    if work.empty:
        raise ValueError("longitudinal_profile_plot: no results with a value and a limit.")

    if attributes is None:
        counts = work.groupby(r_attr)[r_site].nunique().sort_values(ascending=False)
        attributes = counts.index[:max_attributes].tolist()
    work = work[work[r_attr].isin(attributes)]
    if work.empty:
        raise ValueError(f"longitudinal_profile_plot: none of {attributes} found.")

    rank_col = cfg.columns.get("site_order")
    has_rank = bool(
        rank_col
        and rank_col in work.columns
        and pd.to_numeric(work[rank_col], errors="coerce").notna().any()
    )
    has_cfg = "sites" in cfg.category_orders or r_site in cfg.category_orders
    if site_order is None and not has_rank and not has_cfg:
        warnings.warn(
            "longitudinal_profile_plot: no upstream-to-downstream order found (site_order, "
            f"category_orders['sites'] or a filled {rank_col!r} column); sites are shown "
            "in data order.",
            stacklevel=2,
        )
    sites = ordered_levels(
        work[r_site].astype(str), col=r_site, kind="sites", order=site_order, data=work, config=cfg
    )
    if site_order is not None:
        sites = [s for s in sites if s in {str(v) for v in site_order}]
    x_of = {s: i for i, s in enumerate(sites)}
    work["_x"] = work[r_site].astype(str).map(x_of)
    work = work.dropna(subset=["_x"])

    label_col = cfg.columns.get("attribute_label")
    n = len(sites)
    size = figsize or _figsize(cfg, "longitudinal_profile", (max(7.0, 0.65 * n + 3), 5.2))
    with mpl_theme(cfg):
        if ax is None:
            fig, ax = plt.subplots(figsize=size)
        else:
            fig = ax.figure
        line_pal = dict(palette if palette is not None else cfg.palettes.get("criteria_lines", {}))
        cycle = [c for k, c in line_pal.items() if k not in {str(a) for a in attributes}]
        if not cycle:
            cmap = plt.get_cmap("tab10")
            cycle = [cmap(i) for i in range(10)]
        n_cycled = 0
        for attr in attributes:
            sub = work[work[r_attr] == attr].sort_values("_x")
            if sub.empty:
                continue
            name = attr
            if label_col and label_col in sub.columns and sub[label_col].notna().any():
                name = " ".join(str(sub[label_col].dropna().iloc[0]).split())
            name = resolve_label(name, cfg)
            line_c = line_pal.get(str(attr), line_pal.get(name))
            if line_c is None:
                line_c = cycle[n_cycled % len(cycle)]
                n_cycled += 1
            ax.plot(sub["_x"], sub["_ratio"], "-", color=line_c, lw=1.4, alpha=0.8, label=name)
            for _, row in sub.iterrows():
                p = row["_pass"]
                face = colors["pass"] if p is True else colors["fail"] if p is False else line_c
                hollow = not bool(row["_counted"]) and not pd.isna(p)
                ax.scatter(
                    row["_x"],
                    row["_ratio"],
                    s=46,
                    marker="s" if row["_flow_limited"] else "o",
                    facecolor="white" if hollow else face,
                    edgecolor=face,
                    linewidth=1.6,
                    zorder=4,
                )
        ax.set_yscale("log")
        # 0.5×, 1×, 2× rather than 2×10⁰; minor ticks labelled at 2 and 5 only
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.2g}×"))
        ax.yaxis.set_minor_formatter(
            plt.FuncFormatter(lambda v, _: f"{v:.2g}×" if f"{v:.1e}"[0] in "25" and v > 0 else "")
        )
        ax.axhline(1.0, color=colors["text"], ls="--", lw=1.1, zorder=3)
        ax.text(
            1.0,
            1.0,
            " limit ",
            transform=ax.get_yaxis_transform(),
            ha="right",
            va="bottom",
            fontsize=cfg.theme.caption_size,
            color=colors["text"],
        )
        ax.set_xticks(range(n))
        ax.set_xticklabels(sites, rotation=40, ha="right")
        ax.set_xlim(-0.5, n - 0.5)

        impact_sites: set[str] = set()
        if r_status and r_status in work.columns:
            vals = {str(v).strip().lower() for v in impact_values}
            imp = work[work[r_status].astype(str).str.strip().str.lower().isin(vals)]
            impact_sites = set(imp[r_site].astype(str))
        for s in impact_sites:
            ax.axvline(x_of[s], color=colors["muted"], ls=":", lw=1, zorder=1)
            ax.plot(
                x_of[s],
                0,
                marker="v",
                ms=9,
                color=colors["muted"],
                transform=ax.get_xaxis_transform(),
                clip_on=False,
                zorder=5,
            )

        handles, _ = ax.get_legend_handles_labels()
        extra = [
            Line2D([], [], marker="o", ls="", color=colors["pass"], label="Met"),
            Line2D([], [], marker="o", ls="", color=colors["fail"], label="Not met"),
            Line2D(
                [], [], marker="o", ls="", mfc="white", mec=colors["muted"], label="Not counted"
            ),
        ]
        if work["_flow_limited"].any():
            extra.append(
                Line2D(
                    [], [], marker="s", ls="", color=colors["muted"], label="Flow data insufficient"
                )
            )
        if impact_sites:
            extra.append(
                Line2D([], [], marker="v", ls="", color=colors["muted"], label="Below discharge")
            )
        ax.legend(
            handles=handles + extra,
            loc="upper left",
            bbox_to_anchor=(1.01, 1.0),
            frameon=False,
        )
        style_axes(
            ax,
            title=title
            or (f"Longitudinal profile: {catchment}" if catchment else "Longitudinal profile"),
            xlabel="Upstream → downstream",
            ylabel="Result ÷ limit (above 1 = not met)",
            config=cfg,
        )
    return fig, ax


# ---------------------------------------------------------------------------
# Summary statistics range plot
# ---------------------------------------------------------------------------
def summary_stats_range_plot(
    stats_df: pd.DataFrame,
    *,
    analyte: str | None = None,
    site_col: str | None = None,
    analyte_col: str | None = None,
    stat_col: str | None = None,
    value_col: str | None = None,
    flag_col: str | None = None,
    lower: str = "p05",
    middle: str = "median",
    upper: str = "p95",
    limit: float | dict[str, float] | None = None,
    sort: str = "median",
    max_sites: int = 40,
    log_scale: bool | None = None,
    title: str | None = None,
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """One row per site: a bar from the lower to the upper percentile with the median.

    Reads the long "Summary Stats - All Sites" sheet (one row per site, analyte and
    statistic). Sites whose ``flag_col`` mentions "insufficient" are drawn hollow.

    Required columns (config keys): ``site_col`` (``"stats_site"``), ``analyte_col``
    (``"stats_analyte"``), ``stat_col`` (``"stats_type"``), ``value_col``
    (``"stats_value"``); ``flag_col`` (``"stats_flag"``) is used when present.

    Args:
        stats_df: Summary statistics in long form.
        analyte: Analyte to plot (required when the sheet holds several).
        lower, middle, upper: Names of the statistics in ``stat_col``.
        limit: A single limit (vertical line) or ``{site: limit}`` (tick per site).
        sort: ``"median"`` (highest first), ``"upper"`` or ``"order"`` (configured
            site order, see :func:`stplot.transform.ordered_levels`).
        max_sites: Keep the first N sites after sorting.
        log_scale: Log x-axis; default when the values span more than 50×.

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "stats_site")
    r_an = resolve_column(analyte_col, cfg, "stats_analyte")
    r_stat = resolve_column(stat_col, cfg, "stats_type")
    r_val = resolve_column(value_col, cfg, "stats_value")
    validate_columns(stats_df, [r_site, r_an, r_stat, r_val], context="summary_stats_range_plot")
    r_flag = flag_col or cfg.columns.get("stats_flag")
    if sort not in ("median", "upper", "order"):
        raise ValueError("summary_stats_range_plot: sort must be 'median', 'upper' or 'order'.")
    analytes = stats_df[r_an].dropna().astype(str).unique().tolist()
    if not analyte:
        if len(analytes) != 1:
            raise ValueError(
                f"summary_stats_range_plot: pass analyte=...; found {sorted(analytes)[:15]}."
            )
        analyte = analytes[0]
    work = stats_df[stats_df[r_an].astype(str) == str(analyte)].copy()
    if work.empty:
        raise ValueError(f"summary_stats_range_plot: no rows for analyte {analyte!r}.")
    work["_v"] = pd.to_numeric(work[r_val], errors="coerce")
    wide = work.pivot_table(index=r_site, columns=r_stat, values="_v", aggfunc="first")
    missing = [s for s in (lower, middle, upper) if s not in wide.columns]
    if missing:
        raise ValueError(
            f"summary_stats_range_plot: statistics {missing} not in {r_stat!r} "
            f"(found {list(wide.columns)})."
        )
    wide = wide.dropna(subset=[middle])
    if r_flag and r_flag in work.columns:
        flags = work.groupby(r_site)[r_flag].first().astype(str).str.lower()
        wide["_insufficient"] = flags.reindex(wide.index).str.contains("insufficient")
    else:
        wide["_insufficient"] = False
    if sort == "order":
        order = ordered_levels(
            list(wide.index), col=r_site, kind="sites", default="sorted", config=cfg
        )
        wide = wide.reindex(order)
    else:
        wide = wide.sort_values(middle if sort == "median" else upper, ascending=False)
    wide = wide.iloc[:max_sites].iloc[::-1]  # first row at the top
    if wide.empty:
        raise ValueError("summary_stats_range_plot: no sites with a median value.")

    colors = _colors(cfg)
    vals = wide[[lower, middle, upper]].to_numpy(dtype=float)
    pos = vals[np.isfinite(vals) & (vals > 0)]
    if log_scale is None:
        log_scale = bool(pos.size and pos.max() / pos.min() > 50)
    n = len(wide)
    size = figsize or _figsize(cfg, "summary_stats_range", (8.0, max(3.0, 0.28 * n + 1.4)))
    with mpl_theme(cfg):
        if ax is None:
            fig, ax = plt.subplots(figsize=size)
        else:
            fig = ax.figure
        y = np.arange(n)
        for i, (site, row) in enumerate(wide.iterrows()):
            hollow = bool(row["_insufficient"])
            c = colors["muted"] if hollow else colors["text"]
            ax.plot(
                [row[lower], row[upper]],
                [i, i],
                color=colors["line"],
                lw=5,
                zorder=2,
                solid_capstyle="round",
            )
            ax.scatter(
                row[middle],
                i,
                s=44,
                facecolor="white" if hollow else c,
                edgecolor=c,
                linewidth=1.5,
                zorder=4,
            )
            if isinstance(limit, dict) and site in limit:
                ax.plot(limit[site], i, marker="|", ms=14, mew=2.2, color=colors["fail"], zorder=5)
        if isinstance(limit, (int, float)):
            ax.axvline(float(limit), color=colors["fail"], ls="--", lw=1.3, zorder=3)
            ax.text(
                float(limit),
                1.0,
                " limit",
                transform=ax.get_xaxis_transform(),
                ha="left",
                va="bottom",
                fontsize=cfg.theme.caption_size,
                color=colors["fail"],
            )
        ax.set_yticks(y)
        ax.set_yticklabels([str(s) for s in wide.index])
        ax.set_ylim(-0.7, n - 0.3)
        if log_scale:
            ax.set_xscale("log")
        handles = [
            Line2D([], [], color=colors["line"], lw=5, label=f"{lower} – {upper}"),
            Line2D([], [], marker="o", ls="", color=colors["text"], label=middle),
        ]
        if wide["_insufficient"].any():
            handles.append(
                Line2D(
                    [],
                    [],
                    marker="o",
                    ls="",
                    mfc="white",
                    mec=colors["muted"],
                    label=f"{middle} (insufficient samples)",
                )
            )
        if limit is not None:
            handles.append(Line2D([], [], color=colors["fail"], ls="--", label="Limit"))
        ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(1.01, 1.0), frameon=False)
        style_axes(
            ax,
            title=title or f"{resolve_label(str(analyte), cfg)}: range by site",
            xlabel=resolve_label(str(analyte), cfg),
            config=cfg,
        )
    return fig, ax


# ---------------------------------------------------------------------------
# Most-failed criteria
# ---------------------------------------------------------------------------
@site_type_filter
def criteria_failure_ranking(
    df: pd.DataFrame,
    *,
    attribute_col: str | None = None,
    label_col: str | None = None,
    result_col: str | None = None,
    filter_col: str | None = None,
    top_n: int = 15,
    measure: str = "count",
    title: str | None = None,
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    split_by: str | None = None,
    palette: dict[str, str] | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Criteria ranked by how many sites fail them (counted results, by default Final),
    with Interim failures that are not counted shown as a separate lighter bar.

    Data come from :func:`stplot.transform.summarise_criteria_failures`.

    Required columns (config keys): ``attribute_col`` (``"attribute"``), ``result_col``
    (``"state_band"``); ``label_col`` (``"attribute_label"``) and ``filter_col``
    (``"filter_ok"``) are used when present.

    Args:
        top_n: Number of criteria to show.
        measure: ``"count"`` (sites not meeting) or ``"percent"`` (% of counted results).
        count_statuses: Statuses counted (default ``config.result_filter``, else Final).
        flow_limited: ``"count"`` / ``"interim"`` / ``"exclude"`` for flow-limited results.
        split_by: Show one bar per group for each criterion instead of one combined bar:
            a config column key (``"site_status"`` splits river SoE (RepSite) from Impact
            sites) or a column name. Criteria are ranked by the groups' total; Interim
            failures are given in the bar labels.
        palette: Group colours for ``split_by`` (default ``config.palettes`` entry named
            after ``split_by``, e.g. ``"site_status"``; groups without a colour use the
            fail colour with hatching).

    Returns:
        Tuple of ``(fig, ax)``.
    """
    if measure not in ("count", "percent"):
        raise ValueError("criteria_failure_ranking: measure must be 'count' or 'percent'.")
    cfg = ensure_config(config)
    if split_by:
        return _criteria_failure_ranking_split(
            df,
            split_by=split_by,
            palette=palette,
            attribute_col=attribute_col,
            label_col=label_col,
            result_col=result_col,
            filter_col=filter_col,
            top_n=top_n,
            measure=measure,
            title=title,
            figsize=figsize,
            ax=ax,
            count_statuses=count_statuses,
            flow_limited=flow_limited,
            cfg=cfg,
        )
    table = summarise_criteria_failures(
        df,
        attribute_col=attribute_col,
        label_col=label_col,
        result_col=result_col,
        filter_col=filter_col,
        count_statuses=count_statuses,
        flow_limited=flow_limited,
        config=cfg,
    )
    lbl = counted_label(count_statuses, cfg)
    if measure == "percent":
        table = table[table["n_counted"] > 0].sort_values(
            ["pct_failed", "n_failed"], ascending=False, kind="stable"
        )
    table = table[(table["n_failed"] > 0) | (table["n_interim_failed"] > 0)].head(top_n)
    if table.empty:
        raise ValueError("criteria_failure_ranking: no failed criteria to show.")
    table = table.iloc[::-1].reset_index(drop=True)
    colors = _colors(cfg)
    n = len(table)
    size = figsize or _figsize(cfg, "criteria_failure_ranking", (8.5, max(3.0, 0.42 * n + 1.3)))
    with mpl_theme(cfg):
        if ax is None:
            fig, ax = plt.subplots(figsize=size)
        else:
            fig = ax.figure
        y = np.arange(n)
        # Counted Interim failures (Interim counted): the lighter part of each bar.
        counted_i = (table["n_interim_counted"] - table["n_interim_met"]).to_numpy(float)
        if measure == "count" and counted_i.any():
            final_v = table["n_failed"].to_numpy(float) - counted_i
            fail_light = tint_color(colors["fail"], INTERIM_TINT)
            ax.barh(y, final_v, height=0.66, color=colors["fail"], label="Not met (Final)")
            ax.barh(
                y, counted_i, left=final_v, height=0.66, color=fail_light, label="Not met (Interim)"
            )
            for i, row in table.iterrows():
                k = int(counted_i[i])
                ax.text(
                    row["n_failed"],
                    i,
                    f" {int(row['n_failed'])} of {int(row['n_counted'])}"
                    + (f" ({k} interim)" if k else ""),
                    va="center",
                    fontsize=cfg.theme.caption_size,
                    color=colors["text"],
                )
            xlabel = "Results not meeting the criterion (one per site)"
        elif measure == "count":
            final_v = table["n_failed"].to_numpy(float)
            interim_v = table["n_interim_failed"].to_numpy(float)
            show_interim = bool(interim_v.any())
            h = 0.38 if show_interim else 0.6
            off = h / 2 if show_interim else 0.0
            ax.barh(y + off, final_v, height=h, color=colors["fail"], label=f"{lbl}: not met")
            if show_interim:
                ax.barh(
                    y - h / 2,
                    interim_v,
                    height=h,
                    color=colors["interim"],
                    label="Interim (not counted): not met",
                )
            for i, row in table.iterrows():
                ax.text(
                    row["n_failed"],
                    i + off,
                    f" {int(row['n_failed'])} of {int(row['n_counted'])}",
                    va="center",
                    fontsize=cfg.theme.caption_size,
                    color=colors["text"],
                )
            xlabel = "Results not meeting the criterion (one per site)"
        else:
            final_v = table["pct_failed"].fillna(0).to_numpy(float)
            ax.barh(y, final_v, height=0.6, color=colors["fail"], label=f"{lbl}: % not met")
            for i, row in table.iterrows():
                extra = (
                    f" (+{int(row['n_interim_failed'])} interim)" if row["n_interim_failed"] else ""
                )
                ax.text(
                    final_v[i],
                    i,
                    f" {final_v[i]:.0f}% of {int(row['n_counted'])}{extra}",
                    va="center",
                    fontsize=cfg.theme.caption_size,
                    color=colors["text"],
                )
            ax.set_xlim(0, 115)
            xlabel = f"% of {lbl} results not meeting the criterion"
        ax.set_yticks(y)
        ax.set_yticklabels(table["Label"].map(lambda v: resolve_label(str(v), cfg)))
        ax.margins(x=0.15)
        if measure == "count":
            from matplotlib.ticker import MaxNLocator

            ax.xaxis.set_major_locator(MaxNLocator(integer=True))  # whole sites only
        _legend_below(ax, fig, cfg)
        style_axes(ax, title=title or "Criteria most often not met", xlabel=xlabel, config=cfg)
    return fig, ax


def _criteria_failure_ranking_split(
    df: pd.DataFrame,
    *,
    split_by: str,
    palette: dict[str, str] | None,
    top_n: int,
    measure: str,
    title: str | None,
    figsize: tuple[float, float] | None,
    ax: Axes | None,
    count_statuses: Any,
    flow_limited: str | None,
    cfg: Config,
    **cols: Any,
) -> tuple[Figure, Axes]:
    """``criteria_failure_ranking`` with one bar per ``split_by`` group per criterion."""
    groups, levels = _split_levels(df, split_by, cfg, context="criteria_failure_ranking")
    tables = []
    for level in levels:
        t = summarise_criteria_failures(
            df[groups == level],
            count_statuses=count_statuses,
            flow_limited=flow_limited,
            config=cfg,
            **cols,
        )
        tables.append(
            t.set_index("Label")[
                ["n_failed", "n_counted", "n_interim_failed", "n_interim_counted", "n_interim_met"]
            ]
        )
    labels = list(dict.fromkeys(lab for t in tables for lab in t.index))
    tables = [t.reindex(labels, fill_value=0) for t in tables]
    failed = sum(t["n_failed"] for t in tables)
    counted = sum(t["n_counted"] for t in tables)
    interim = sum(t["n_interim_failed"] for t in tables)
    rank = pd.DataFrame({"failed": failed, "counted": counted, "interim": interim})
    rank["pct"] = rank["failed"] / rank["counted"].where(rank["counted"] > 0) * 100
    rank = rank[(rank["failed"] > 0) | (rank["interim"] > 0)]
    if measure == "percent":
        rank = rank[rank["counted"] > 0]
        rank = rank.sort_values(["pct", "failed"], ascending=False, kind="stable")
    else:
        rank = rank.sort_values(["failed", "interim"], ascending=False, kind="stable")
    rank = rank.head(top_n)
    if rank.empty:
        raise ValueError("criteria_failure_ranking: no failed criteria to show.")
    order = rank.index[::-1].tolist()
    lbl = counted_label(count_statuses, cfg)
    colors = _colors(cfg)
    # Without a group palette: every group in the fail colours, Interim lighter, and the
    # group named in each bar's label ("SoE: 12 of 40").
    shaded = palette is None
    pal = dict(palette) if palette is not None else dict(cfg.palettes.get(split_by, {}))
    # Groups without a palette colour share the fail colour, so all of them are hatched.
    hatches = category_hatches(len(levels) + 1)[1:]
    tables = [t.reindex(order) for t in tables]
    # Only groups with results for a criterion get a bar there, packed around its centre.
    has_rows = [(t["n_counted"] > 0) | (t["n_interim_failed"] > 0) for t in tables]
    present = [[j for j, h in enumerate(has_rows) if h.loc[lab]] for lab in order]
    n, k = len(order), max(len(p) for p in present)
    slot = 0.84 / k
    size = figsize or _figsize(
        cfg, "criteria_failure_ranking", (8.5, max(3.0, (0.3 + 0.22 * k) * n + 1.3))
    )
    with mpl_theme(cfg):
        if ax is None:
            fig, ax = plt.subplots(figsize=size)
        else:
            fig = ax.figure
        y = np.arange(n)
        labelled: set[str] = set()
        pos = np.full((len(levels), n), np.nan)
        for i, groups_here in enumerate(present):
            for r, j in enumerate(groups_here):
                # First group on top within each criterion.
                pos[j, i] = i + ((len(groups_here) - 1) / 2 - r) * slot
        for j, (level, t) in enumerate(zip(levels, tables, strict=True)):
            has = ~np.isnan(pos[j])
            if not has.any():
                continue
            if measure == "count":
                vals = t["n_failed"].to_numpy(float)
            else:
                vals = (
                    (t["n_failed"] / t["n_counted"].where(t["n_counted"] > 0) * 100)
                    .fillna(0)
                    .to_numpy(float)
                )
            counted_i = (t["n_interim_counted"] - t["n_interim_met"]).to_numpy(float)
            if shaded:
                n_f = t["n_failed"].to_numpy(float)
                share = np.divide(counted_i, n_f, out=np.zeros(len(vals)), where=n_f > 0)
                interim_w = vals * share  # the Interim part of the bar (count or %)
                for part, left, colour, name in (
                    (vals - interim_w, None, colors["fail"], "Not met (Final)"),
                    (
                        interim_w,
                        vals - interim_w,
                        tint_color(colors["fail"], INTERIM_TINT),
                        "Not met (Interim)",
                    ),
                ):
                    show = name not in labelled and bool(part[has].any())
                    ax.barh(
                        pos[j][has],
                        part[has],
                        left=None if left is None else left[has],
                        height=slot * 0.84,
                        color=colour,
                        label=name if show else None,
                    )
                    if show:
                        labelled.add(name)
            else:
                color = pal.get(level) or pal.get(resolve_label(level, cfg)) or colors["fail"]
                ax.barh(
                    pos[j][has],
                    vals[has],
                    height=slot * 0.9,
                    color=color,
                    hatch=None if color != colors["fail"] else hatches[j],
                    edgecolor=cfg.theme.background_color,
                    linewidth=0.6,
                    label=resolve_label(level, cfg),
                )
            prefix = f"{resolve_label(level, cfg)}: " if shaded else ""
            for i, (v, row) in enumerate(zip(vals, t.itertuples(), strict=True)):
                if not has[i]:
                    continue
                k = int(counted_i[i])
                extra = (
                    f" ({k} interim)"
                    if k
                    else f" (+{int(row.n_interim_failed)} interim)"
                    if row.n_interim_failed
                    else ""
                )
                text = (
                    f" {prefix}{int(row.n_failed)} of {int(row.n_counted)}{extra}"
                    if measure == "count"
                    else f" {prefix}{v:.0f}% of {int(row.n_counted)}{extra}"
                )
                ax.text(
                    v,
                    pos[j, i],
                    text,
                    va="center",
                    fontsize=cfg.theme.caption_size,
                    color=colors["text"],
                )
        if measure == "percent":
            ax.set_xlim(0, 115)
            xlabel = f"% of {lbl} results not meeting the criterion"
        else:
            xlabel = "Results not meeting the criterion (one per site)"
        ax.set_yticks(y)
        ax.set_yticklabels([resolve_label(str(v), cfg) for v in order])
        ax.margins(x=0.3 if shaded else 0.18)  # room for "Impact: 12 of 27 (3 interim)"
        handles, names = ax.get_legend_handles_labels()
        if measure == "count":
            from matplotlib.ticker import MaxNLocator

            ax.xaxis.set_major_locator(MaxNLocator(integer=True))  # whole sites only
        _legend_below(ax, fig, cfg, handles, names)
        style_axes(ax, title=title or "Criteria most often not met", xlabel=xlabel, config=cfg)
    return fig, ax


# ---------------------------------------------------------------------------
# Change by period: one dot per period on each criterion's row
# ---------------------------------------------------------------------------
PERIOD_MARKERS = ("D", "s", "^", "o")


def _period_colors(periods: list[str], palette: Any, cfg: Config) -> dict[str, str]:
    """Period → colour: ``palette`` (dict or list), else ``config.palettes["periods"]``,
    else a ramp from a tint of the theme text colour (oldest) to the text colour."""
    from matplotlib.colors import LinearSegmentedColormap, to_hex, to_rgb

    given = palette if palette is not None else cfg.palettes.get("periods")
    if isinstance(given, dict) and all(p in given for p in periods):
        return {p: given[p] for p in periods}
    if isinstance(given, (list, tuple)) and len(given) >= len(periods):
        return dict(zip(periods, given[-len(periods) :], strict=True))
    dark = np.array(to_rgb(cfg.theme.text_color))
    light = 0.45 * dark + 0.55 * np.array(to_rgb(cfg.theme.background_color))
    cmap = LinearSegmentedColormap.from_list("periods", [tuple(light), tuple(dark)])
    n = len(periods)
    return {p: to_hex(cmap(i / max(n - 1, 1))) for i, p in enumerate(periods)}


@site_type_filter
def compliance_period_dots(
    df: pd.DataFrame,
    *,
    group_col: str | None = None,
    attribute_col: str | None = None,
    period_col: str | None = None,
    result_col: str | None = None,
    filter_col: str | None = None,
    periods: list[str] | None = None,
    group_order: list[str] | None = None,
    min_n: int = 5,
    markers: list[str] | tuple[str, ...] | None = None,
    latest_scale: float = 1.9,
    show_change: bool = True,
    palette: dict[str, str] | list[str] | None = None,
    title: str | None = None,
    xlabel: str | None = None,
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Share of counted results meeting each criterion in every assessment period: one
    row per criterion (or other group), one dot per period on the row's line.

    Each period has its own shape and shade (oldest light, latest dark); the latest is
    a larger circle drawn on top. The latest % met and the change since the previous
    period are written at the right of each row. Rows are sorted worst first by the
    latest period. Dots resting on fewer than ``min_n`` results are faded. Data come
    from :func:`stplot.transform.summarise_compliance_by_period`.

    Required columns (config keys): ``period_col`` (``"period"``), ``result_col``
    (``"state_band"``); ``group_col`` defaults to the criterion label
    (``"attribute_label"``) when present, else ``"attribute"``. ``filter_col``
    (``"filter_ok"``) is used when present.

    Args:
        group_col: Column giving the rows, e.g. ``config.columns["zone"]`` for FMUs.
        attribute_col: Criterion column (``"attribute"``), needed unless ``group_col``
            is given; rows use the criterion label column when the data have one.
        periods: Periods to show, oldest first (default: every period, in the configured
            or sorted order).
        group_order: Row order, top first (default: worst first in the latest period).
        min_n: Dots resting on fewer counted results are faded.
        markers: One marker per period, oldest first (default diamond, square,
            triangle, circle; the latest period always gets the last).
        latest_scale: Size of the latest period's dot relative to the others.
        show_change: Write the latest % met and the change since the previous period.
        palette: Period colours (dict or list, oldest first; default
            ``config.palettes["periods"]``, else shades of the theme text colour).
        count_statuses: Statuses counted (default ``config.result_filter``, else Final).
        flow_limited: ``"count"`` / ``"interim"`` / ``"exclude"`` for flow-limited results.

    Returns:
        Tuple of ``(fig, ax)``.
    """
    import textwrap

    from matplotlib.transforms import offset_copy

    cfg = ensure_config(config)
    r_per = resolve_column(period_col, cfg, "period")
    table = summarise_compliance_by_period(
        df,
        group_col=group_col,
        attribute_col=attribute_col,
        period_col=r_per,
        result_col=result_col,
        filter_col=filter_col,
        count_statuses=count_statuses,
        flow_limited=flow_limited,
        config=cfg,
    )
    if table.empty:
        raise ValueError(
            "compliance_period_dots: no counted results to plot. It needs met / not met "
            "results (Pass / Fail or True / False) with a counted status."
        )
    r_grp = table.columns[0]
    have = table[r_per].unique().tolist()
    if periods is None:
        periods = ordered_levels(
            pd.Series(have), col=r_per, kind="periods", default="sorted", config=cfg
        )
    else:
        periods = [str(p) for p in periods]
    shown = [p for p in periods if p in set(have)]
    if not shown:
        raise ValueError(
            f"compliance_period_dots: none of the periods {periods} has counted results."
        )
    table = table[table[r_per].isin(shown)]
    latest = periods[-1]
    prev = periods[-2] if len(periods) > 1 else None
    pct = table.pivot(index=r_grp, columns=r_per, values="pct_met")
    num = table.pivot(index=r_grp, columns=r_per, values="n_counted")
    if group_order is not None:
        groups = [g for g in group_order if g in pct.index]
    else:
        last = pct[latest] if latest in pct.columns else pd.Series(dtype=float)
        groups = sorted(
            pct.index,
            key=lambda g: (pd.isna(last.get(g)), last.get(g, 0) or 0, str(g)),
        )
    mk = list(markers or PERIOD_MARKERS)
    if len(mk) < len(periods):
        mk = [mk[0]] * (len(periods) - len(mk)) + mk
    marker_of = dict(zip(periods, mk[-len(periods) :], strict=True))
    color_of = _period_colors(periods, palette, cfg)
    colors = _colors(cfg)
    t = cfg.theme
    base = 56.0
    n_rows = len(groups)
    size = figsize or _figsize(cfg, "compliance_period_dots", (8.0, 1.6 + 0.42 * n_rows))
    lbl = counted_label(count_statuses, cfg)
    with mpl_theme(cfg):
        if ax is None:
            fig, ax = plt.subplots(figsize=size)
        else:
            fig = ax.figure
        band = t.grid_color
        for i, g in enumerate(groups):
            if i % 2 == 0:
                ax.axhspan(i - 0.5, i + 0.5, color=band, alpha=0.35, zorder=0, lw=0)
            row = pct.loc[g]
            xs = [row[p] for p in shown if pd.notna(row.get(p))]
            if len(xs) > 1:
                ax.plot([min(xs), max(xs)], [i, i], color=colors["line"], lw=1.6, zorder=1)
            for p in shown:
                if pd.isna(row.get(p)):
                    continue
                is_last = p == latest
                ax.scatter(
                    row[p],
                    i,
                    s=base * (latest_scale if is_last else 1.0),
                    marker=marker_of[p],
                    color=color_of[p],
                    edgecolor=t.background_color,
                    linewidth=1.2 if is_last else 0.6,
                    alpha=1.0 if num.loc[g, p] >= min_n else 0.3,
                    zorder=4 if is_last else 3,
                )
            if not show_change:
                continue
            text_kw = {"clip_on": False, "va": "center", "fontsize": t.caption_size}
            if pd.notna(row.get(latest)):
                ax.text(
                    104,
                    i - (0.14 if prev else 0),
                    f"{row[latest]:.0f}% of {int(num.loc[g, latest])}",
                    color=colors["text"],
                    **text_kw,
                )
                if prev is not None and pd.notna(row.get(prev)):
                    d = round(row[latest] - row[prev])
                    word = "no change" if d == 0 else f"{d:+d} pt" + ("" if abs(d) == 1 else "s")
                    ax.text(
                        104,
                        i + 0.22,
                        f"{word} since {prev}",
                        color=colors["muted"]
                        if d == 0
                        else colors["pass"]
                        if d > 0
                        else colors["fail"],
                        **{**text_kw, "fontsize": t.caption_size * 0.85},
                    )
            else:
                ax.text(104, i, f"none in {latest}", color=colors["muted"], **text_kw)
        ax.set_yticks(
            range(n_rows),
            [textwrap.fill(resolve_label(str(g), cfg), 34) for g in groups],
        )
        ax.set_ylim(n_rows - 0.5, -0.5)
        ax.set_xlim(-3, 103)
        ax.set_xticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
        handles = [
            Line2D(
                [],
                [],
                marker=marker_of[p],
                ls="",
                color=color_of[p],
                markeredgecolor=t.background_color,
                markersize=10 if p == latest else 7,
                label=p,
            )
            for p in shown
        ]
        handles.append(
            Line2D(
                [],
                [],
                marker="o",
                ls="",
                color=colors["muted"],
                alpha=0.3,
                ms=7,
                label=f"Faded: fewer than {min_n} results",
            )
        )
        ax.legend(
            handles=handles,
            loc="upper center",
            bbox_to_anchor=(0.5, 0.0),
            bbox_transform=offset_copy(
                ax.transAxes, fig=fig, y=-2.6 * t.label_size, units="points"
            ),
            ncol=min(len(handles), 5),
            frameon=False,
            fontsize=t.legend_size,
        )
        style_axes(
            ax,
            title="Criteria met by period" if title is None else title,
            xlabel=xlabel or f"Share of counted results meeting the criterion ({lbl})",
            config=cfg,
        )
        ax.yaxis.grid(False)
    return fig, ax


# ---------------------------------------------------------------------------
# Met / not met bars with Interim in a lighter shade
# ---------------------------------------------------------------------------


def _met_shades(pass_color: str, fail_color: str) -> dict[str, str]:
    """Colours of the four segments: Final met, Interim met, Interim not met, Final not met."""
    return {
        "final_met": pass_color,
        "interim_met": tint_color(pass_color, INTERIM_TINT),
        "interim_failed": tint_color(fail_color, INTERIM_TINT),
        "final_failed": fail_color,
    }


def _met_segments(row: pd.Series, shades: dict[str, str]) -> list[tuple[float, str]]:
    """(count, colour) in drawing order for one row of ``summarise_met_by_status``."""
    i_met = float(row["n_interim_met"])
    i_failed = float(row["n_interim_counted"]) - i_met
    f_met = float(row["n_final_met"])
    f_failed = float(row["n_final_counted"]) - f_met
    return [
        (f_met, shades["final_met"]),
        (i_met, shades["interim_met"]),
        (i_failed, shades["interim_failed"]),
        (f_failed, shades["final_failed"]),
    ]


def _met_handles(
    shades: dict[str, str], *, interim: bool, met: str = "Met", not_met: str = "Not met"
) -> list[Patch]:
    if not interim:
        return [
            Patch(facecolor=shades["final_met"], label=met),
            Patch(facecolor=shades["final_failed"], label=not_met),
        ]
    return [
        Patch(facecolor=shades["final_met"], label=f"{met} (Final)"),
        Patch(facecolor=shades["interim_met"], label=f"{met} (Interim)"),
        Patch(facecolor=shades["interim_failed"], label=f"{not_met} (Interim)"),
        Patch(facecolor=shades["final_failed"], label=f"{not_met} (Final)"),
    ]


@site_type_filter
def criteria_met_bars(
    df: pd.DataFrame,
    *,
    group_col: str | None = None,
    split_by: str | None = None,
    attribute_col: str | None = None,
    result_col: str | None = None,
    filter_col: str | None = None,
    group_order: list[str] | None = None,
    interim_shade: bool = True,
    wrap_width: int = 34,
    palette: dict[str, str] | None = None,
    title: str | None = None,
    xlabel: str | None = None,
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Horizontal 100% bars of counted results met / not met, one row per criterion (or
    FMU, water body, ...), worst at the top.

    Interim results are drawn in a lighter shade of the met / not-met colour, so a bar
    reads Final met, Interim met, Interim not met, Final not met from left to right. The
    % met, the number of results and how many were Interim are written at the right.
    Interim results only appear when they are counted (``count_statuses=["Final",
    "Interim"]`` or ``config.result_filter``). Data come from
    :func:`stplot.transform.summarise_met_by_status`.

    Required columns (config keys): ``result_col`` (``"state_band"``); ``group_col`` (a
    column or config key) defaults to the criterion label (``"attribute_label"``) when
    present, else ``"attribute"``. ``filter_col`` (``"filter_ok"``) is used when present.

    Args:
        group_col: Rows, e.g. ``"zone"`` for one bar per FMU.
        split_by: Draw a thin bar per group inside each row, e.g. ``"site_status"``
            (SoE / impact sites) or ``"period"``; order from ``config.category_orders``.
        group_order: Row order, top first (default: lowest % met first).
        interim_shade: ``False`` draws Interim results in the Final colours.
        wrap_width: Characters per line of the row labels.
        palette: ``{"Pass": colour, "Fail": colour}`` (default: the state-band colours).

    Returns:
        Tuple of ``(fig, ax)``.
    """
    import textwrap

    cfg = ensure_config(config)
    work = df
    by: list[str] = []
    levels: list[str] = []
    if split_by:
        work = df.copy()
        work["_split"], levels = _split_levels(work, split_by, cfg, context="criteria_met_bars")
        by = ["_split"]
    kw = {
        "attribute_col": attribute_col,
        "result_col": result_col,
        "filter_col": filter_col,
        "count_statuses": count_statuses,
        "flow_limited": flow_limited,
        "site_types": "all",
        "config": cfg,
    }
    table = summarise_met_by_status(work, group_col=group_col, by=by or None, **kw)
    if table.empty:
        raise ValueError(
            "criteria_met_bars: no counted results to plot. It needs met / not met results "
            "(Pass / Fail or True / False) with a counted status."
        )
    r_grp = table.columns[0]
    overall = summarise_met_by_status(work, group_col=r_grp, **kw)
    if group_order is not None:
        wanted = [" ".join(str(g).split()) for g in group_order]
        groups = [g for g in wanted if g in set(overall[r_grp])]
    else:
        groups = overall.sort_values(["pct_met", r_grp], kind="stable")[r_grp].tolist()
    if split_by:
        levels = [lv for lv in levels if lv in set(table["_split"])]
    splits: list[str | None] = list(levels) if len(levels) > 1 else [None]
    if split_by and len(levels) == 1:
        table = table[table["_split"] == levels[0]]

    colors = _colors(cfg)
    pal = palette or {}
    shades = _met_shades(pal.get("Pass", colors["pass"]), pal.get("Fail", colors["fail"]))
    if not interim_shade:
        shades["interim_met"], shades["interim_failed"] = (
            shades["final_met"],
            shades["final_failed"],
        )
    show_interim = interim_shade and bool(table["n_interim_counted"].sum())
    t = cfg.theme
    lbl = counted_label(count_statuses, cfg)
    k = len(splits)
    bar_h = 0.8 / k
    n_rows = len(groups)
    size = figsize or _figsize(cfg, "criteria_met_bars", (8.0, 1.6 + (0.21 * k + 0.14) * n_rows))
    with mpl_theme(cfg):
        if ax is None:
            fig, ax = plt.subplots(figsize=size)
        else:
            fig = ax.figure
        text_kw = {"clip_on": False, "va": "center", "ha": "left", "fontsize": t.caption_size}
        for i, g in enumerate(groups):
            if i % 2 == 0:
                ax.axhspan(i - 0.5, i + 0.5, color=t.grid_color, alpha=0.35, zorder=0, lw=0)
            for j, level in enumerate(splits):
                y = i + (j - (k - 1) / 2) * bar_h
                sel = table[table[r_grp] == g]
                if level is not None:
                    sel = sel[sel["_split"] == level]
                prefix = f"{resolve_label(level, cfg)}: " if level is not None else ""
                if sel.empty:
                    ax.text(101.5, y, f"{prefix}none", color=colors["muted"], **text_kw)
                    continue
                row = sel.iloc[0]
                n = float(row["n_counted"])
                left = 0.0
                for count, colour in _met_segments(row, shades):
                    width = 100.0 * count / n
                    if width > 0:
                        ax.barh(y, width, left=left, height=bar_h * 0.84, color=colour, zorder=2)
                    left += width
                n_i = int(row["n_interim_counted"])
                note = f" ({n_i} interim)" if n_i and show_interim else ""
                ax.text(
                    101.5,
                    y,
                    f"{prefix}{100 * row['n_met'] / n:.0f}% of {int(n)}{note}",
                    color=colors["text"],
                    **text_kw,
                )
        ax.set_yticks(
            range(n_rows),
            [textwrap.fill(resolve_label(str(g), cfg), wrap_width) for g in groups],
        )
        ax.set_ylim(n_rows - 0.5, -0.5)
        ax.set_xlim(0, 100)
        ax.set_xticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
        ax.axvline(50, color=t.background_color, lw=0.8, ls=":", zorder=3)
        _legend_below(ax, fig, cfg, _met_handles(shades, interim=show_interim))
        style_axes(
            ax,
            title="Criteria met" if title is None else title,
            xlabel=xlabel or f"Share of counted results meeting the criterion ({lbl})",
            config=cfg,
        )
        ax.grid(False)
        ax.tick_params(axis="y", length=0)
    return fig, ax


def _met_donut(
    ax: Axes, row: pd.Series | None, shades: dict[str, str], cfg: Config, *, big: bool
) -> None:
    """One ring (Final met, Interim met, Interim not met, Final not met) with % met inside."""
    t = cfg.theme
    colors = _colors(cfg)
    ax.set_aspect("equal")
    ax.axis("off")
    ring = {"width": 0.28, "edgecolor": t.background_color, "linewidth": 1.2}
    n = 0 if row is None else int(row["n_counted"])
    if n == 0:
        ax.pie([1], colors=[t.grid_color], radius=1, wedgeprops=ring)
        ax.text(
            0,
            0,
            "no\nresults",
            ha="center",
            va="center",
            fontsize=t.caption_size - 1,
            color=colors["muted"],
        )
        return
    segs = [(v, c) for v, c in _met_segments(row, shades) if v > 0]
    ax.pie(
        [v for v, _ in segs],
        colors=[c for _, c in segs],
        startangle=90,
        counterclock=False,
        radius=1,
        wedgeprops=ring,
    )
    met = int(row["n_met"])
    ax.text(
        0,
        0.13 if big else 0.1,
        f"{100 * met / n:.0f}%",
        ha="center",
        va="center",
        fontsize=t.title_size + 4 if big else t.label_size + 1,
        fontweight="bold",
        color=colors["text"],
    )
    n_i = int(row["n_interim_counted"])
    sub = (f"{met:,} of {n:,}" + (f"\nincl. {n_i} interim" if n_i else "")) if big else f"n = {n:,}"
    ax.text(
        0,
        -0.33 if big else -0.3,
        sub,
        ha="center",
        va="center",
        fontsize=t.caption_size if big else t.caption_size - 1.5,
        color=colors["muted"],
        linespacing=1.1,
    )


@site_type_filter
def criteria_met_donuts(
    df: pd.DataFrame,
    *,
    group_col: str | None = None,
    column_col: str | None = None,
    order: list[str] | None = None,
    columns: list[str] | None = None,
    total: str | None = "All results",
    ncols: int = 3,
    result_col: str | None = None,
    filter_col: str | None = None,
    interim_shade: bool = True,
    palette: dict[str, str] | None = None,
    title: str | None = None,
    figsize: tuple[float, float] | None = None,
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, list[Axes]]:
    """Donuts of the share of counted results meeting their criteria: one per group (e.g.
    water body) plus an overall donut, or a grid of groups (rows) × ``column_col`` (e.g.
    period) when that is given.

    Each ring reads Final met, Interim met (lighter), Interim not met (lighter), Final not
    met, clockwise from the top. The % met is written large in the centre with "x of n"
    and how many were Interim underneath (matrix cells show "n = ..."). Counts come from
    :func:`stplot.transform.summarise_met_by_status`.

    Required columns (config keys): ``group_col`` (a column or config key, default the
    water body ``"water_body"``, added with :func:`stplot.transform.assign_water_body`
    when missing) and ``result_col`` (``"state_band"``); ``filter_col`` (``"filter_ok"``)
    is used when present.

    Args:
        column_col: Matrix columns (a column or config key, e.g. ``"period"``).
        order: Groups in order (default ``config.category_orders``, else sorted).
        columns: Matrix columns in order (default sorted).
        total: Title of the extra donut over every result (grid mode); ``None`` for none.
        ncols: Donuts per row (grid mode).
        interim_shade: ``False`` draws Interim results in the Final colours.
        palette: ``{"Pass": colour, "Fail": colour}`` (default: the state-band colours).

    Returns:
        Tuple of ``(fig, axes)`` (the visible donut axes, row by row).
    """
    import textwrap

    from stplot.transform.status import assign_water_body

    cfg = ensure_config(config)
    work = df
    if group_col is None:
        group_col = cfg.columns.get("water_body") or "Water body"
        if group_col not in work.columns:
            work = assign_water_body(work, out_col=group_col, config=cfg)
    else:
        group_col = _column_or_key(group_col, work, cfg)
    if column_col is not None:
        column_col = _column_or_key(column_col, work, cfg)
        work = work.assign(**{column_col: work[column_col].astype(str)})
    kw = {
        "result_col": result_col,
        "filter_col": filter_col,
        "count_statuses": count_statuses,
        "flow_limited": flow_limited,
        "site_types": "all",
        "config": cfg,
    }
    by = [column_col] if column_col else None
    table = summarise_met_by_status(work, group_col=group_col, by=by, **kw)
    if table.empty:
        raise ValueError(
            "criteria_met_donuts: no counted results to plot. It needs met / not met results "
            "(Pass / Fail or True / False) with a counted status."
        )
    present = list(dict.fromkeys(table[group_col]))
    if order is not None:
        wanted = [" ".join(str(g).split()) for g in order]
        groups = [g for g in wanted if g in present]
    else:
        keys = [k for k, v in cfg.columns.items() if v == group_col]
        groups = ordered_levels(
            pd.Series(present),
            col=group_col,
            kind=keys[0] if keys else group_col,
            default="sorted",
            config=cfg,
        )
    colors = _colors(cfg)
    pal = palette or {}
    shades = _met_shades(pal.get("Pass", colors["pass"]), pal.get("Fail", colors["fail"]))
    if not interim_shade:
        shades["interim_met"], shades["interim_failed"] = (
            shades["final_met"],
            shades["final_failed"],
        )
    show_interim = interim_shade and bool(table["n_interim_counted"].sum())
    t = cfg.theme
    width = 160 / 25.4  # the print width of a report figure
    head = 0.85  # inches above the donuts for the title and legend
    with mpl_theme(cfg):
        if column_col is None:
            idx = table.set_index(group_col)
            items: list[tuple[str, pd.Series | None]] = [
                (resolve_label(g, cfg), idx.loc[g]) for g in groups
            ]
            if total:
                allrow = summarise_met_by_status(
                    work.assign(_all="all"), group_col="_all", **kw
                ).iloc[0]
                items.append((total, allrow))
            nc = max(1, min(ncols, len(items)))
            nr = int(np.ceil(len(items) / nc))
            size = figsize or _figsize(cfg, "criteria_met_donuts", (width, 2.25 * nr + head))
            fig, grid = plt.subplots(nr, nc, figsize=size, squeeze=False)
            axes = list(grid.ravel()[: len(items)])
            for ax, (name, row) in zip(axes, items, strict=True):
                _met_donut(ax, row, shades, cfg, big=True)
                ax.set_title(
                    name, fontsize=t.label_size, fontweight="bold", color=colors["text"], pad=3
                )
            for ax in grid.ravel()[len(items) :]:
                ax.set_visible(False)
            h = size[1]
            fig.subplots_adjust(
                left=0.02, right=0.98, top=1 - head / h, bottom=0.02, hspace=0.3, wspace=0.1
            )
        else:
            idx = table.set_index([group_col, column_col])
            cols = list(columns) if columns is not None else sorted(set(table[column_col]))
            cols = [str(c) for c in cols]
            label_in = 1.25
            cell = min(1.2, (width - label_in) / max(len(cols), 1))
            size = figsize or _figsize(
                cfg, "criteria_met_donuts_matrix", (width, cell * len(groups) + head + 0.3)
            )
            fig, grid = plt.subplots(len(groups), len(cols), figsize=size, squeeze=False)
            axes = list(grid.ravel())
            for i, g in enumerate(groups):
                for j, c in enumerate(cols):
                    row = idx.loc[(g, c)] if (g, c) in idx.index else None
                    _met_donut(grid[i, j], row, shades, cfg, big=False)
                    if i == 0:
                        grid[i, j].set_title(
                            c, fontsize=t.label_size, fontweight="bold", color=colors["text"], pad=4
                        )
            h = size[1]
            fig.subplots_adjust(
                left=label_in / size[0],
                right=0.99,
                top=1 - (head + 0.3) / h,
                bottom=0.01,
                hspace=0.1,
                wspace=0.05,
            )
            for i, g in enumerate(groups):
                box = grid[i, 0].get_position()
                fig.text(
                    box.x0 - 0.01,
                    (box.y0 + box.y1) / 2,
                    textwrap.fill(resolve_label(g, cfg), 12) or g,
                    ha="right",
                    va="center",
                    fontsize=t.label_size,
                    fontweight="bold",
                    color=colors["text"],
                )
        h = fig.get_figheight()
        fig.text(
            0.0,
            1 - 0.04 / h,
            "Criteria met" if title is None else title,
            ha="left",
            va="top",
            fontsize=t.title_size,
            fontweight="bold",
            color=colors["text"],
        )
        handles = _met_handles(shades, interim=show_interim)
        fig.legend(
            handles=handles,
            loc="upper left",
            bbox_to_anchor=(0.0, 1 - 0.38 / h),
            ncol=len(handles),
            frameon=False,
            fontsize=t.legend_size,
            handlelength=1.2,
            handletextpad=0.4,
            columnspacing=1.3,
            borderaxespad=0,
            borderpad=0,
        )
    return fig, axes


# ---------------------------------------------------------------------------
# Site compliance map
# ---------------------------------------------------------------------------
def _load_boundary(boundary: Any, cfg: Config) -> Any:
    if boundary is None:
        return None
    try:
        import geopandas  # noqa: F401
    except ImportError as exc:
        raise ImportError(
            'Drawing a boundary requires geopandas. Install with: pip install "stplot[geo]"'
        ) from exc
    from stplot.io.spatial import read_spatial

    crs = cfg.columns.get("crs", "EPSG:2193")
    gdf = boundary if hasattr(boundary, "geometry") else read_spatial(boundary, config=cfg)
    if gdf.crs is not None and str(gdf.crs) != str(crs):
        gdf = gdf.to_crs(crs)
    return gdf


def _boundary_area(gdf: Any, area: str | None, name_col: str | None, cfg: Config) -> Any:
    """Polygons of ``gdf`` named ``area`` (``None`` when not asked for or not found)."""
    if area is None:
        return None
    if gdf is None:
        warnings.warn(
            f"zoom_to_area={area!r} needs a boundary; using the usual map extent.",
            stacklevel=3,
        )
        return None
    from stplot.transform.zones import guess_zone_name_column, select_area

    col = name_col
    try:
        col = col or guess_zone_name_column(gdf, cfg)
        return select_area(gdf, area, zone_col=col, config=cfg)
    except (KeyError, ValueError):
        warnings.warn(
            f"zoom_to_area: no boundary polygon has {col!r} = {area!r}; "
            "using the usual map extent.",
            stacklevel=3,
        )
        return None


def _ring(
    ax: Axes,
    x: float,
    y: float,
    r: float,
    parts: list[tuple[float, str] | tuple[float, str, str | None]],
    *,
    width: float,
    edge: str,
    z: int = 4,
) -> None:
    """Ring of wedges; each part is ``(value, colour)`` or ``(value, colour, hatch)``
    (the hatch is drawn in ``edge``)."""
    total = sum(p[0] for p in parts)
    start = 90.0
    for part in parts:
        v, c = part[0], part[1]
        hatch = part[2] if len(part) > 2 else None
        if v <= 0:
            continue
        sweep = 360.0 * v / total
        ax.add_patch(
            Wedge(
                (x, y),
                r,
                start - sweep,
                start,
                width=width,
                facecolor=c,
                edgecolor=edge,
                linewidth=0.5,
                hatch=hatch,
                zorder=z,
            )
        )
        start -= sweep


@site_type_filter
def site_compliance_map(
    df: pd.DataFrame,
    *,
    site_col: str | None = None,
    x_col: str | None = None,
    y_col: str | None = None,
    result_col: str | None = None,
    filter_col: str | None = None,
    boundary: Any = None,
    background: str | Path | None = None,
    highlight_sites: list[str] | None = None,
    zoom_to_highlight: bool = False,
    zoom_to_area: str | None = None,
    boundary_name_col: str | None = None,
    ring_size: float = 0.018,
    label_sites: bool = False,
    title: str | None = None,
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    pattern_cues: bool | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Map of sites drawn as rings split into criteria met / not met (counted results,
    by default Final; see ``count_statuses`` / ``flow_limited`` and
    ``config.result_filter``).

    Sites with only uncounted Interim results get a grey dashed ring; sites with no
    counted or Interim result a small grey dot. Coordinates are NZTM
    (``config.columns["x"]`` / ``["y"]``).

    Required columns (config keys): ``site_col`` (``"site_id"``), ``x_col`` (``"x"``),
    ``y_col`` (``"y"``), ``result_col`` (``"state_band"``); ``filter_col``
    (``"filter_ok"``) is used when present.

    Args:
        boundary: Optional GeoDataFrame or file of FMU / region outlines (needs
            ``stplot[geo]``); reprojected to ``config.columns["crs"]``.
        background: Land / coastline / region background: ``"nz"`` (bundled New
            Zealand outline), ``"none"`` or a polygon file. Defaults to
            ``config.theme.map_background``.
        highlight_sites: Draw only these sites in colour; others become grey dots
            (used by the FMU card's locator map).
        zoom_to_highlight: Fit the map to the highlighted sites (others still drawn grey
            where they fall inside), e.g. for a per-FMU map.
        zoom_to_area: Name of a polygon in ``boundary`` (e.g. an FMU) to fit the map to;
            the whole polygon is framed and its outline drawn darker. Names match
            ignoring case, spaces and macrons. With ``zoom_to_highlight`` the frame
            also takes in the highlighted sites. Warns and falls back to the usual
            extent when no polygon has that name.
        boundary_name_col: Polygon attribute holding the names for ``zoom_to_area``
            (default ``config.columns["boundary_name"]``, else guessed).
        ring_size: Ring radius as a fraction of the larger map extent.
        label_sites: Write each site name next to its ring.
        count_statuses: Statuses counted (default ``config.result_filter``, else Final).
        flow_limited: ``"count"`` / ``"interim"`` / ``"exclude"`` for flow-limited results.
        pattern_cues: Hatch the not-met part of each ring as well as colouring it
            (default ``config.theme.pattern_cues``).

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "site_id")
    r_x = resolve_column(x_col, cfg, "x")
    r_y = resolve_column(y_col, cfg, "y")
    r_res = resolve_column(result_col, cfg, "state_band")
    validate_columns(df, [r_site, r_x, r_y, r_res], context="site_compliance_map")
    sites = summarise_site_compliance(
        df,
        site_col=r_site,
        result_col=r_res,
        filter_col=filter_col,
        extra_cols=[r_x, r_y],
        count_statuses=count_statuses,
        flow_limited=flow_limited,
        config=cfg,
    )
    lbl = counted_label(count_statuses, cfg)
    sites["_x"] = pd.to_numeric(sites[r_x], errors="coerce")
    sites["_y"] = pd.to_numeric(sites[r_y], errors="coerce")
    n_no_xy = int(sites[["_x", "_y"]].isna().any(axis=1).sum())
    sites = sites.dropna(subset=["_x", "_y"])
    if sites.empty:
        raise ValueError("site_compliance_map: no sites with coordinates.")
    gdf = _load_boundary(boundary, cfg)
    colors = _colors(cfg)
    t = cfg.theme
    fail_hatch = "////" if (t.pattern_cues if pattern_cues is None else pattern_cues) else None
    size = figsize or _figsize(cfg, "site_compliance_map", (7.5, 8.5))
    with mpl_theme(cfg):
        if ax is None:
            fig, ax = plt.subplots(figsize=size)
        else:
            fig = ax.figure
        if gdf is not None:
            gdf.plot(ax=ax, facecolor="none", edgecolor=colors["muted"], linewidth=0.8, zorder=1)
        area_gdf = _boundary_area(gdf, zoom_to_area, boundary_name_col, cfg)
        if area_gdf is not None:
            area_gdf.plot(
                ax=ax, facecolor="none", edgecolor=colors["text"], linewidth=1.4, zorder=1
            )
        hl_mask = (
            sites[r_site].astype(str).isin({str(s) for s in highlight_sites})
            if zoom_to_highlight and highlight_sites is not None
            else None
        )
        if hl_mask is not None and hl_mask.any():
            xs, ys = sites.loc[hl_mask, "_x"], sites.loc[hl_mask, "_y"]
        else:
            xs, ys = sites["_x"], sites["_y"]
        if area_gdf is not None:
            minx, miny, maxx, maxy = area_gdf.total_bounds
            if hl_mask is not None and hl_mask.any():
                minx, maxx = min(minx, xs.min()), max(maxx, xs.max())
                miny, maxy = min(miny, ys.min()), max(maxy, ys.max())
        elif gdf is not None and not (hl_mask is not None and hl_mask.any()):
            minx, miny, maxx, maxy = gdf.total_bounds
            minx, maxx = min(minx, xs.min()), max(maxx, xs.max())
            miny, maxy = min(miny, ys.min()), max(maxy, ys.max())
        else:
            minx, maxx, miny, maxy = xs.min(), xs.max(), ys.min(), ys.max()
        span = max(maxx - minx, maxy - miny, 1.0)
        if area_gdf is None and hl_mask is not None and hl_mask.any():
            # Keep a sensible minimum extent around a small FMU (10 km in NZTM metres).
            span = max(span, 10_000.0)
            cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
            minx, maxx, miny, maxy = cx - span / 2, cx + span / 2, cy - span / 2, cy + span / 2
        r = ring_size * span
        pad = 3 * r
        hl = {str(s) for s in highlight_sites} if highlight_sites is not None else None
        for _, row in sites.iterrows():
            x, y = row["_x"], row["_y"]
            if hl is not None and str(row[r_site]) not in hl:
                ax.plot(x, y, "o", ms=3, color=colors["none"], zorder=2)
                continue
            if row["n_counted"] > 0:
                _ring(
                    ax,
                    x,
                    y,
                    r,
                    [
                        (row["n_met"], colors["pass"]),
                        (row["n_failed"], colors["fail"], fail_hatch),
                    ],
                    width=0.45 * r,
                    edge=t.background_color,
                )
            elif row["n_interim"] > 0:
                ax.add_patch(
                    Wedge(
                        (x, y),
                        r,
                        0,
                        360,
                        width=0.3 * r,
                        facecolor="none",
                        edgecolor=colors["interim"],
                        linestyle="--",
                        linewidth=1,
                        zorder=3,
                    )
                )
            else:
                ax.plot(x, y, "o", ms=3, color=colors["none"], zorder=2)
            if label_sites:
                ax.text(
                    x + 1.2 * r,
                    y,
                    str(row[r_site]),
                    fontsize=t.caption_size * 0.85,
                    color=colors["text"],
                    va="center",
                    zorder=5,
                )
        ax.set_xlim(minx - pad, maxx + pad)
        ax.set_ylim(miny - pad, maxy + pad)
        ax.set_aspect("equal")
        add_map_background(ax, background=background, config=cfg)
        ax.set_xlabel("")  # geopandas labels projected axes "Easting [metre]"
        ax.set_ylabel("")
        ax.set_xticks([])
        ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_visible(False)
        handles = [
            Patch(color=colors["pass"], label=f"Criteria met ({lbl})"),
            Patch(
                facecolor=colors["fail"],
                edgecolor=t.background_color if fail_hatch else colors["fail"],
                hatch=fail_hatch,
                label=f"Criteria not met ({lbl})",
            ),
            Line2D(
                [],
                [],
                marker="o",
                ls="",
                mfc="none",
                mec=colors["interim"],
                ms=9,
                label="Interim results only",
            ),
            Line2D([], [], marker="o", ls="", color=colors["none"], ms=4, label="No result"),
        ]
        ax.legend(
            handles=handles,
            loc="upper center",
            bbox_to_anchor=(0.5, 0.0),
            ncol=2,
            frameon=False,
            fontsize=t.legend_size,
        )
        style_axes(
            ax,
            title="Criteria met at each site" if title is None else title,
            config=cfg,
        )
        ax.grid(False)
        if n_no_xy:
            ax.text(
                0.99,
                0.01,
                f"{n_no_xy} site(s) without coordinates not shown",
                transform=ax.transAxes,
                ha="right",
                va="bottom",
                fontsize=t.caption_size,
                color=colors["muted"],
            )
    return fig, ax


def site_network_map(
    df: pd.DataFrame,
    *,
    category_col: str | None = None,
    site_col: str | None = None,
    x_col: str | None = None,
    y_col: str | None = None,
    boundary: Any = None,
    background: str | Path | None = None,
    palette: dict[str, str] | None = None,
    markers: dict[str, str] | None = None,
    marker_size: float = 34.0,
    title: str | None = None,
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Map of the monitoring network: one dot per site, coloured by its category
    (by default the water body: River SoE, River impact, Lake, Estuary, Coastal).

    Required columns (config keys): ``site_col`` (``"site_id"``), ``x_col`` (``"x"``),
    ``y_col`` (``"y"``) in NZTM. ``category_col`` defaults to the water-body column
    (``config.columns["water_body"]``), added with
    :func:`stplot.transform.assign_water_body` when missing.

    Args:
        boundary: Optional FMU / region outlines (GeoDataFrame or file; needs
            ``stplot[geo]``).
        background: ``"nz"``, ``"none"`` or a polygon file (default
            ``config.theme.map_background``).
        palette: Category → colour (default ``config.palettes`` entry for the category
            key, e.g. ``"water_body"``, else the theme's colour cycle).

    Returns:
        Tuple of ``(fig, ax)``.
    """
    from stplot.transform.status import assign_water_body

    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "site_id")
    r_x = resolve_column(x_col, cfg, "x")
    r_y = resolve_column(y_col, cfg, "y")
    validate_columns(df, [r_site, r_x, r_y], context="site_network_map")
    key = None
    if category_col is None:
        key = "water_body"
        category_col = cfg.columns.get("water_body") or "Water body"
        if category_col not in df.columns:
            df = assign_water_body(df, out_col=category_col, config=cfg)
    else:
        validate_columns(df, [category_col], context="site_network_map")
        keys = [k for k, v in cfg.columns.items() if v == category_col]
        key = keys[0] if keys else category_col
    sites = df.drop_duplicates(subset=[r_site])[[r_site, r_x, r_y, category_col]].copy()
    sites["_x"] = pd.to_numeric(sites[r_x], errors="coerce")
    sites["_y"] = pd.to_numeric(sites[r_y], errors="coerce")
    n_no_xy = int(sites[["_x", "_y"]].isna().any(axis=1).sum())
    sites = sites.dropna(subset=["_x", "_y"])
    if sites.empty:
        raise ValueError("site_network_map: no sites with coordinates.")
    sites["_cat"] = sites[category_col].map(lambda v: "Unknown" if pd.isna(v) else str(v))
    levels = ordered_levels(sites["_cat"], col=category_col, kind=key, default="sorted", config=cfg)
    gdf = _load_boundary(boundary, cfg)
    colors = _colors(cfg)
    t = cfg.theme
    size = figsize or _figsize(cfg, "site_network_map", (7.5, 8.5))
    with mpl_theme(cfg):
        cycle = plt.rcParams["axes.prop_cycle"].by_key().get("color", ["#22303c"])
        pal = dict(palette) if palette is not None else dict(cfg.palettes.get(key or "", {}))
        for i, lvl in enumerate(levels):
            pal.setdefault(lvl, cycle[i % len(cycle)])
        if ax is None:
            fig, ax = plt.subplots(figsize=size)
        else:
            fig = ax.figure
        if gdf is not None:
            gdf.plot(ax=ax, facecolor="none", edgecolor=colors["muted"], linewidth=0.8, zorder=1)
            minx, miny, maxx, maxy = gdf.total_bounds
            minx, maxx = min(minx, sites["_x"].min()), max(maxx, sites["_x"].max())
            miny, maxy = min(miny, sites["_y"].min()), max(maxy, sites["_y"].max())
        else:
            minx, maxx = sites["_x"].min(), sites["_x"].max()
            miny, maxy = sites["_y"].min(), sites["_y"].max()
        pad = 0.04 * max(maxx - minx, maxy - miny, 1.0)
        shapes = dict(WATER_BODY_MARKERS) if key == "water_body" else {}
        shapes.update(markers or {})
        handles = []
        for z, lvl in enumerate(levels):
            sub = sites[sites["_cat"] == lvl]
            mk = shapes.get(lvl) or shapes.get(resolve_label(lvl, cfg)) or "o"
            ax.scatter(
                sub["_x"],
                sub["_y"],
                s=marker_size * MARKER_AREA_SCALE.get(mk, 1.0),
                marker=mk,
                color=pal[lvl],
                edgecolor=t.background_color,
                linewidth=0.6,
                zorder=3 + z,
            )
            handles.append(
                Line2D(
                    [],
                    [],
                    marker=mk,
                    ls="",
                    color=pal[lvl],
                    markeredgecolor=t.background_color,
                    ms=8,
                    label=f"{resolve_label(lvl, cfg)} ({len(sub)})",
                )
            )
        ax.set_xlim(minx - pad, maxx + pad)
        ax.set_ylim(miny - pad, maxy + pad)
        ax.set_aspect("equal")
        add_map_background(ax, background=background, config=cfg)
        ax.set_xlabel("")
        ax.set_ylabel("")
        ax.set_xticks([])
        ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_visible(False)
        ax.legend(
            handles=handles,
            loc="upper center",
            bbox_to_anchor=(0.5, 0.0),
            ncol=min(len(handles), 3),
            frameon=False,
            fontsize=t.legend_size,
        )
        style_axes(ax, title="Monitoring sites" if title is None else title, config=cfg)
        ax.grid(False)
        if n_no_xy:
            ax.text(
                0.99,
                0.01,
                f"{n_no_xy} site(s) without coordinates not shown",
                transform=ax.transAxes,
                ha="right",
                va="bottom",
                fontsize=t.caption_size,
                color=colors["muted"],
            )
    return fig, ax


# ---------------------------------------------------------------------------
# FMU summary card
# ---------------------------------------------------------------------------
def _period_sort_key(p: Any) -> tuple[int, str]:
    import re

    m = re.search(r"(\d{4})", str(p))
    return (int(m.group(1)) if m else 0, str(p))


@site_type_filter
def one_plan_fmu_card(
    df: pd.DataFrame,
    fmu: str,
    *,
    fmu_col: str | None = None,
    period_col: str | None = None,
    period: str | None = None,
    previous_period: str | None = None,
    site_col: str | None = None,
    attribute_col: str | None = None,
    label_col: str | None = None,
    result_col: str | None = None,
    filter_col: str | None = None,
    x_col: str | None = None,
    y_col: str | None = None,
    boundary: Any = None,
    top_n: int = 3,
    consistent_sites: bool = True,
    title: str | None = None,
    figsize: tuple[float, float] | None = None,
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """One-page summary for one FMU: headline % of criteria met (counted results, by
    default Final), the results not counted, how many counted results had an
    insufficient flow record, change since the previous period, the criteria most often
    not met and a locator map of the FMU's sites.

    Required columns (config keys): ``fmu_col`` (``"zone"``), ``site_col``
    (``"site_id"``), ``attribute_col`` (``"attribute"``), ``result_col``
    (``"state_band"``). Used when present: ``period_col`` (``"period"``),
    ``filter_col`` (``"filter_ok"``), ``label_col`` (``"attribute_label"``), ``x_col`` /
    ``y_col`` (``"x"`` / ``"y"``) for the map.

    Args:
        df: One Plan results for all FMUs (other FMUs are drawn grey on the map).
        fmu: The FMU to summarise.
        period: Period to report (default: the latest in ``period_col``).
        previous_period: Period to compare with (default: the one before ``period``).
        boundary: Optional FMU / region outlines for the map (needs ``stplot[geo]``).
        top_n: Number of criteria listed as most often not met.
        consistent_sites: Score the change since the previous period on the same
            site × criterion results only (counted in both periods), so sites joining or
            leaving the network do not show up as a change. The card states the basis.
            See :func:`stplot.transform.summarise_compliance_change`.
        count_statuses: Statuses counted (default ``config.result_filter``, else Final).
        flow_limited: ``"count"`` / ``"interim"`` / ``"exclude"`` for results whose flow
            record was insufficient (config key ``"flow_ok"``).

    Returns:
        Tuple of ``(fig, ax)`` where ``ax`` is the headline panel.
    """
    cfg = ensure_config(config)
    r_fmu = resolve_column(fmu_col, cfg, "zone")
    r_site = resolve_column(site_col, cfg, "site_id")
    r_attr = resolve_column(attribute_col, cfg, "attribute")
    r_res = resolve_column(result_col, cfg, "state_band")
    validate_columns(df, [r_fmu, r_site, r_attr, r_res], context="one_plan_fmu_card")
    r_per = period_col or cfg.columns.get("period")
    r_x = x_col or cfg.columns.get("x")
    r_y = y_col or cfg.columns.get("y")
    t = cfg.theme
    colors = _colors(cfg)

    fmu_mask = df[r_fmu].astype(str).str.strip() == str(fmu).strip()
    if not fmu_mask.any():
        raise ValueError(
            f"one_plan_fmu_card: FMU {fmu!r} not found in {r_fmu!r} "
            f"(have {sorted(df[r_fmu].dropna().astype(str).unique())[:10]})."
        )
    cur_all, prev_all = df, None
    if r_per and r_per in df.columns:
        periods = sorted(df[r_per].dropna().astype(str).unique(), key=_period_sort_key)
        if period is None:
            period = periods[-1] if periods else None
        if period is not None:
            cur_all = df[df[r_per].astype(str) == str(period)]
            if previous_period is None and str(period) in periods:
                i = periods.index(str(period))
                previous_period = periods[i - 1] if i > 0 else None
            if previous_period is not None:
                prev_all = df[df[r_per].astype(str) == str(previous_period)]
    cur = cur_all[cur_all[r_fmu].astype(str).str.strip() == str(fmu).strip()]
    if cur.empty:
        raise ValueError(f"one_plan_fmu_card: no rows for FMU {fmu!r} in period {period!r}.")

    sel = {"count_statuses": count_statuses, "flow_limited": flow_limited}
    lbl = counted_label(count_statuses, cfg)

    def _headline(frame: pd.DataFrame) -> dict[str, Any]:
        w = _with_status(frame, r_res, filter_col, cfg, **sel)
        tot = _counts(w.assign(_all="all"), ["_all"]).iloc[0]
        n = int(tot["n_counted"])
        return {
            "n_counted": n,
            "n_met": int(tot["n_met"]),
            "n_interim": int(tot["n_interim"]),
            "n_interim_counted": int(tot["n_interim_counted"]),
            "n_interim_met": int(tot["n_interim_met"]),
            "n_insufficient": int(tot["n_insufficient"]),
            "n_excluded": int(tot["n_excluded"]),
            "n_flow_limited": int(tot["n_flow_limited"]),
            "n_sites": int(frame[r_site].nunique()),
            "pct": 100.0 * int(tot["n_met"]) / n if n else float("nan"),
        }

    h = _headline(cur)
    change = None
    if prev_all is not None and r_per:
        fmu_rows = df[fmu_mask]
        if (fmu_rows[r_per].astype(str) == str(previous_period)).any():
            tab = summarise_compliance_change(
                fmu_rows,
                period=str(period),
                previous_period=str(previous_period),
                group_col="",
                site_col=r_site,
                attribute_col=r_attr,
                period_col=r_per,
                result_col=r_res,
                filter_col=filter_col,
                consistent=consistent_sites,
                config=cfg,
                **sel,
            )
            if not tab.empty and pd.notna(tab["change_pts"].iloc[0]):
                change = tab.iloc[0]
    fails = summarise_criteria_failures(
        cur,
        attribute_col=r_attr,
        label_col=label_col,
        result_col=r_res,
        filter_col=filter_col,
        config=cfg,
        **sel,
    )
    fails = fails[fails["n_failed"] > 0].head(top_n)
    has_map = bool(r_x and r_y and r_x in df.columns and r_y in df.columns)

    size = figsize or _figsize(cfg, "fmu_card", (11.0, 6.2))
    with mpl_theme(cfg):
        fig = plt.figure(figsize=size)
        gs = fig.add_gridspec(
            2,
            2,
            width_ratios=[1.25, 1] if has_map else [1, 0.001],
            height_ratios=[1, 1.1],
            wspace=0.08,
            hspace=0.25,
        )
        ax_head = fig.add_subplot(gs[0, 0])
        ax_top = fig.add_subplot(gs[1, 0])
        for a in (ax_head, ax_top):
            a.set_axis_off()

        fig.suptitle(
            title or f"{fmu} FMU" + (f" · {period}" if period else ""),
            x=0.02,
            ha="left",
            fontsize=t.title_size * 1.15,
            fontweight=t.title_weight,
            color=colors["text"],
        )
        pct = h["pct"]
        ax_head.text(
            0.0,
            0.95,
            "One Plan criteria met",
            fontsize=t.label_size,
            color=colors["muted"],
            va="top",
            transform=ax_head.transAxes,
        )
        big = "–" if math.isnan(pct) else f"{pct:.0f}%"
        ax_head.text(
            0.0,
            0.78,
            big,
            fontsize=t.title_size * 3.2,
            fontweight="bold",
            color=colors["pass"] if not math.isnan(pct) and pct >= 50 else colors["fail"],
            va="top",
            transform=ax_head.transAxes,
        )
        ax_head.text(
            0.0,
            0.22,
            f"{h['n_met']} of {h['n_counted']} {lbl} results at {h['n_sites']} "
            + ("site" if h["n_sites"] == 1 else "sites"),
            fontsize=t.label_size,
            color=colors["text"],
            transform=ax_head.transAxes,
        )
        not_counted = []
        if h["n_interim"]:
            not_counted.append(f"{h['n_interim']} Interim")
        if h["n_insufficient"]:
            not_counted.append(f"{h['n_insufficient']} Insufficient")
        if h["n_excluded"]:
            not_counted.append(f"{h['n_excluded']} flow-limited")
        notes = []
        if h["n_interim_counted"]:
            n_fin = h["n_counted"] - h["n_interim_counted"]
            m_fin = h["n_met"] - h["n_interim_met"]
            notes.append(
                f"Final {m_fin} of {n_fin} met · Interim {h['n_interim_met']} of "
                f"{h['n_interim_counted']} met"
            )
        if not_counted:
            notes.append("Not counted: " + " · ".join(not_counted))
        if h["n_flow_limited"]:
            notes.append(
                f"{h['n_flow_limited']} of {h['n_counted']} counted results had "
                "insufficient flow data"
            )
        for k, note in enumerate(notes):
            ax_head.text(
                0.0,
                0.08 - 0.12 * k,
                note,
                fontsize=t.caption_size,
                color=colors["muted"],
                transform=ax_head.transAxes,
            )
        if change is not None:
            d = float(change["change_pts"])
            arrow = "▲" if d > 0.5 else "▼" if d < -0.5 else "■"
            c = colors["pass"] if d > 0.5 else colors["fail"] if d < -0.5 else colors["muted"]
            ax_head.text(
                0.62,
                0.62,
                f"{arrow} {d:+.0f} pts" if abs(d) >= 0.5 else f"{arrow} no change",
                fontsize=t.title_size * 1.3,
                fontweight="bold",
                color=c,
                transform=ax_head.transAxes,
                va="center",
            )
            ax_head.text(
                0.62,
                0.45,
                f"since {previous_period}: {change['pct_met_previous']:.0f}% → "
                f"{change['pct_met']:.0f}%",
                fontsize=t.caption_size,
                color=colors["muted"],
                transform=ax_head.transAxes,
                va="center",
            )
            basis = (
                f"same {int(change['n_sites'])} site{'' if int(change['n_sites']) == 1 else 's'}, "
                f"{int(change['n_results'])} results"
                if consistent_sites
                else "all results in each period"
            )
            ax_head.text(
                0.62,
                0.33,
                basis,
                fontsize=t.caption_size,
                color=colors["muted"],
                transform=ax_head.transAxes,
                va="center",
            )

        ax_top.text(
            0.0,
            1.0,
            f"Criteria most often not met (top {top_n})",
            fontsize=t.label_size,
            fontweight="bold",
            color=colors["text"],
            va="top",
            transform=ax_top.transAxes,
        )
        if fails.empty:
            ax_top.text(
                0.0,
                0.75,
                f"All {lbl} results met their criteria.",
                fontsize=t.label_size,
                color=colors["pass"],
                transform=ax_top.transAxes,
            )
        max_n = max(int(fails["n_counted"].max()) if not fails.empty else 1, 1)
        for i, (_, row) in enumerate(fails.iterrows()):
            yy = 0.78 - i * 0.26
            label = resolve_label(str(row["Label"]), cfg)
            ax_top.text(
                0.0,
                yy,
                label,
                fontsize=t.label_size,
                color=colors["text"],
                transform=ax_top.transAxes,
                va="bottom",
            )
            frac_total = row["n_counted"] / max_n
            frac_fail = row["n_failed"] / max_n
            ax_top.add_patch(
                plt.Rectangle(
                    (0.0, yy - 0.09),
                    0.75 * frac_total,
                    0.07,
                    transform=ax_top.transAxes,
                    color=colors["line"],
                )
            )
            ax_top.add_patch(
                plt.Rectangle(
                    (0.0, yy - 0.09),
                    0.75 * frac_fail,
                    0.07,
                    transform=ax_top.transAxes,
                    color=colors["fail"],
                )
            )
            ax_top.text(
                0.77,
                yy - 0.055,
                f"{int(row['n_failed'])} of {int(row['n_counted'])} "
                + ("site" if int(row["n_counted"]) == 1 else "sites"),
                fontsize=t.caption_size,
                color=colors["text"],
                va="center",
                transform=ax_top.transAxes,
            )

        if has_map:
            ax_map = fig.add_subplot(gs[:, 1])
            fmu_sites = cur[r_site].dropna().astype(str).unique().tolist()
            site_compliance_map(
                cur_all,
                site_col=r_site,
                x_col=r_x,
                y_col=r_y,
                result_col=r_res,
                filter_col=filter_col,
                boundary=boundary,
                highlight_sites=fmu_sites,
                ring_size=0.022,
                title="",
                ax=ax_map,
                config=cfg,
                **sel,
            )
            leg = ax_map.get_legend()
            if leg is not None:
                leg.remove()
            ax_map.set_title(
                "Sites in this FMU", fontsize=t.label_size, color=colors["muted"], loc="left"
            )
    return fig, ax_head
