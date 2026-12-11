"""Horizons One Plan Pass/Fail compliance bar chart template."""

from __future__ import annotations

import math
import textwrap
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

from stplot.config import Config, ensure_config, resolve_column, resolve_label, resolve_palette
from stplot.theme.colors import INTERIM_TINT, category_hatches, contrast_text_color, tint_color
from stplot.theme.mpl import mpl_theme, style_axes
from stplot.transform.columns import validate_columns
from stplot.transform.filters import _to_pass_bool
from stplot.transform.ordering import ordered_levels
from stplot.transform.status import (
    STATUS_EXCLUDED,
    STATUS_INSUFFICIENT,
    STATUS_INTERIM,
    _split_levels,
    active_result_selection,
    counts_results,
    flow_limited_mask,
    resolve_result_selection,
    result_status,
)


def _is_boolean_like(series: pd.Series) -> bool:
    """True for bool dtype or object columns holding only True/False (plus missing values).

    Real-world ``SitePasses`` columns with a blank cell load as ``object`` dtype
    (``True``/``False``/``None``), which ``is_bool_dtype`` does not recognise.
    """
    if pd.api.types.is_bool_dtype(series):
        return True
    if series.dtype != object:
        return False
    non_null = series.dropna()
    return not non_null.empty and non_null.map(lambda v: isinstance(v, (bool, np.bool_))).all()


def _keep_pass_fail_rows(
    work: pd.DataFrame,
    cat_col: str,
    pass_label: str,
    fail_label: str,
    *,
    source_col: str,
    context: str,
) -> pd.DataFrame:
    """Keep only Pass/Fail rows, raising a clear error if none exist."""
    kept = work[work[cat_col].isin([pass_label, fail_label])]
    if kept.empty:
        found = sorted(work[cat_col].dropna().astype(str).unique().tolist())[:10]
        raise ValueError(
            f"{context}: No {pass_label!r}/{fail_label!r} values found in column "
            f"{source_col!r} (found {found}). Run stplot.transform.derive_pass_fail() first, "
            "or pass result_col= pointing at a Pass/Fail or boolean column."
        )
    return kept


@counts_results(default_config="horizons_one_plan")
def pass_fail_bar(
    df: pd.DataFrame,
    *,
    group_col: str | None = None,
    result_col: str | None = None,
    pass_label: str = "Pass",
    fail_label: str = "Fail",
    min_label_pct: float = 4.0,
    show_n: bool = True,
    palette: dict[str, str] | None = None,
    title: str | None = None,
    subtitle: str | None = None,
    xlabel: str | None = "Variable and statistic type",
    ylabel: str | None = "Proportion of sites",
    legend_title: str | None = "Site result",
    x_rotation: float = 40.0,
    split_by: str | None = None,
    split_interim: bool = False,
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Plot a 100% stacked vertical Pass/Fail bar chart by variable or criteria.

    Matches the Horizons One Plan reporting style with ``n = XX`` totals above each bar,
    white bold percentage labels inside segments, a title + subtitle header, and a
    centered horizontal legend above the plot.

    Required columns (resolved via ``config.columns`` unless explicitly overridden):
        - ``group_col`` (default key: ``"attribute_label"`` if present, else ``"attribute"``)
        - ``result_col`` (default key: ``"state_band"``; boolean columns are automatically
          mapped to ``Pass`` / ``Fail`` via :func:`stplot.transform.derive_pass_fail`)

    Args:
        split_by: Draw one bar per group side by side for each criterion instead of one
            combined bar: a config column key (``"site_status"`` splits river SoE
            (RepSite) from Impact sites) or a column name. Groups follow
            ``config.category_orders`` and are told apart by hatching; their legend
            names come from ``config.labels`` (RepSite → "SoE").
        split_interim: Draw counted Interim results in a lighter shade of the pass /
            fail colour (Final pass at the bottom, then Interim pass, Interim fail,
            Final fail). Interim results are only present when they are counted
            (``count_statuses=["Final", "Interim"]`` or ``config.result_filter``).

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config if config is not None else "horizons_one_plan")

    if group_col is not None:
        resolved_group = group_col
    elif "attribute_label" in cfg.columns and cfg.columns["attribute_label"] in df.columns:
        resolved_group = cfg.columns["attribute_label"]
    else:
        resolved_group = resolve_column(None, cfg, "attribute")

    resolved_result = resolve_column(result_col, cfg, "state_band")
    validate_columns(df, [resolved_group, resolved_result], context="pass_fail_bar")

    work = df.copy()
    # Same label for "Ammoniacal-N (Mean)" and "Ammoniacal-N (Mean) ".
    work[resolved_group] = work[resolved_group].map(
        lambda v: v if pd.isna(v) else " ".join(str(v).split())
    )
    if _is_boolean_like(work[resolved_result]):
        # The rows were already chosen by status (count_statuses / config.result_filter),
        # so Interim results that are counted keep their pass / fail here.
        work["_stplot_result"] = (
            work[resolved_result]
            .map(_to_pass_bool)
            .map({True: pass_label, False: fail_label})
            .astype(object)
        )
        cat_col = "_stplot_result"
    else:
        cat_col = resolved_result

    work = _keep_pass_fail_rows(
        work, cat_col, pass_label, fail_label, source_col=resolved_result, context="pass_fail_bar"
    )
    if split_by:
        work["_split"], levels = _split_levels(work, split_by, cfg, context="pass_fail_bar")
    else:
        work["_split"], levels = "_all", ["_all"]
    criteria = sorted(work[resolved_group].dropna().unique().tolist(), key=str)
    work["_interim"] = False
    if split_interim:
        _, fl = active_result_selection()
        work["_interim"] = (
            result_status(work, flow_limited=fl, config=cfg) == STATUS_INTERIM
        ).to_numpy()
    show_interim = bool(work["_interim"].any())

    def _tally(rows: pd.DataFrame) -> pd.DataFrame:
        out = pd.crosstab(rows[resolved_group], rows[cat_col]).reindex(criteria, fill_value=0)
        for col_name in (pass_label, fail_label):
            if col_name not in out.columns:
                out[col_name] = 0
        return out[[pass_label, fail_label]]

    per_level: list[tuple[pd.Series, ...]] = []
    for level in levels:
        sub = work[work["_split"] == level]
        counts = _tally(sub)
        interim = _tally(sub[sub["_interim"]])
        totals = counts.sum(axis=1)
        denom = totals.replace(0, pd.NA)
        pcts = counts.div(denom, axis=0).mul(100.0).fillna(0.0)
        i_pcts = interim.div(denom, axis=0).mul(100.0).fillna(0.0)
        per_level.append(
            (pcts[pass_label], pcts[fail_label], totals, i_pcts[pass_label], i_pcts[fail_label])
        )

    resolved_palette = resolve_palette(palette, cfg, "state_bands")
    colors = [
        resolved_palette.get(pass_label, "#2e8b57"),
        resolved_palette.get(fail_label, "#d95f59"),
    ]
    n_crit, k = len(criteria), len(levels)
    n_bars = n_crit * k
    hatches = category_hatches(k)
    slot = 0.8 / k if k > 1 else 0.72
    bar_w = slot * (0.92 if k > 1 else 1.0)
    font = max(cfg.theme.tick_size - 1, 8) if n_bars <= 24 else max(cfg.theme.tick_size - 2, 7)

    with mpl_theme(cfg):
        if ax is None:
            # Widen the figure for long criteria lists so bars and n labels stay legible.
            width = max(12.0, 0.45 * n_crit * (1 + 0.6 * (k - 1)) + 3)
            fig, ax = plt.subplots(figsize=figsize or (width, 6.2))
        else:
            fig = ax.figure  # type: ignore[assignment]

        x_positions = range(n_crit)
        # With many bars, "n = 12" labels collide; show just the number.
        n_fmt = "n = {}" if n_bars <= 14 else "{}"
        show_pct = n_bars <= 40
        light = [tint_color(c, INTERIM_TINT) for c in colors]
        for j, (pass_s, fail_s, totals, i_pass_s, i_fail_s) in enumerate(per_level):
            xs = np.arange(n_crit) + (j - (k - 1) / 2) * slot
            pass_vals = pass_s.to_numpy(float)
            fail_vals = fail_s.to_numpy(float)
            n_vals = totals.to_numpy()
            has = n_vals > 0
            if show_interim:
                i_pass, i_fail = i_pass_s.to_numpy(float), i_fail_s.to_numpy(float)
                segments = (
                    (pass_vals - i_pass, None, colors[0], f"{pass_label} (Final)"),
                    (i_pass, pass_vals - i_pass, light[0], f"{pass_label} (Interim)"),
                    (i_fail, pass_vals, light[1], f"{fail_label} (Interim)"),
                    (fail_vals - i_fail, pass_vals + i_fail, colors[1], f"{fail_label} (Final)"),
                )
            else:
                segments = (
                    (pass_vals, None, colors[0], pass_label),
                    (fail_vals, pass_vals, colors[1], fail_label),
                )
            for vals, bottom, color, lab in segments:
                ax.bar(
                    xs[has],
                    vals[has],
                    bottom=None if bottom is None else bottom[has],
                    color=color,
                    width=bar_w,
                    edgecolor=cfg.theme.background_color,
                    linewidth=0.8,
                    hatch=hatches[j] or None,
                    label=lab if j == 0 else None,
                )
            for idx in range(n_crit):
                if not has[idx]:
                    continue
                p_val, f_val = pass_vals[idx], fail_vals[idx]
                if show_pct and p_val >= min_label_pct * k:
                    ax.text(
                        xs[idx],
                        p_val / 2.0,
                        f"{p_val:.0f}%",
                        ha="center",
                        va="center",
                        color=contrast_text_color(colors[0]),
                        fontsize=font,
                        fontweight="bold",
                        rotation=90 if k > 1 else 0,
                    )
                if show_pct and f_val >= min_label_pct * k:
                    ax.text(
                        xs[idx],
                        p_val + f_val / 2.0,
                        f"{f_val:.0f}%",
                        ha="center",
                        va="center",
                        color=contrast_text_color(colors[1]),
                        fontsize=font,
                        fontweight="bold",
                        rotation=90 if k > 1 else 0,
                    )
                if show_n:
                    ax.text(
                        xs[idx],
                        102.0,
                        n_fmt.format(int(n_vals[idx])),
                        ha="center",
                        va="bottom",
                        color=cfg.theme.text_color,
                        fontsize=font,
                    )

        ax.set_xticks(list(x_positions))
        ax.set_xticklabels(
            [str(label) for label in criteria],
            rotation=x_rotation,
            ha="right" if x_rotation else "center",
        )
        ax.set_ylim(0, 108 if show_n else 102)
        # 10% steps, or 20% / 25% when the axis is short (chosen when drawn).
        ax.yaxis.set_major_locator(mtick.MaxNLocator(nbins="auto", steps=[1, 2, 2.5]))
        ax.yaxis.set_major_formatter(mtick.PercentFormatter(xmax=100, decimals=0))

        style_axes(ax, title=None, xlabel=xlabel, ylabel=ylabel, config=cfg)
        ax.xaxis.grid(False)

        handles, labels = ax.get_legend_handles_labels()
        if k > 1:
            for level, hatch in zip(levels, hatches, strict=True):
                handles.append(
                    Patch(
                        facecolor=cfg.theme.background_color,
                        edgecolor=cfg.theme.text_color,
                        hatch=hatch or None,
                        label=resolve_label(level, cfg),
                    )
                )
                labels.append(resolve_label(level, cfg))
        # Legend, title and subtitle stacked above the "n =" labels, spaced in points
        # (not axes fractions) so they keep clear of each other at any figure size.
        n_pts = (font + 6) if show_n else 2
        leg = ax.legend(
            handles,
            labels,
            title=legend_title,
            loc="lower center",
            bbox_to_anchor=(0.5, 1.0),
            borderaxespad=n_pts / cfg.theme.legend_size,
            ncol=len(handles),
            frameon=False,
            fontsize=cfg.theme.legend_size,
            title_fontsize=cfg.theme.legend_size,
        )
        anchor: Any = leg  # each line sits 4 pt above the one below, at draw time
        for text, size, extra in (
            (subtitle, cfg.theme.subtitle_size, {}),
            (title, cfg.theme.title_size, {"fontweight": cfg.theme.title_weight}),
        ):
            if not text:
                continue
            anchor = ax.annotate(
                text,
                xy=(0.5, 1.0),
                xycoords=anchor,
                xytext=(0, 4),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=size,
                color=cfg.theme.text_color,
                annotation_clip=False,
                **extra,
            )

    return fig, ax


@counts_results(default_config="horizons_one_plan")
def pass_fail_donuts(
    df: pd.DataFrame,
    *,
    group_col: str | None = None,
    result_col: str | None = None,
    pass_label: str = "Pass",
    fail_label: str = "Fail",
    ncols: int = 3,
    palette_key: str = "one_plan_report",
    palette: dict[str, str] | None = None,
    title: str | None = None,
    caption: str | None = None,
    small_slice_pct: float = 8.0,
    split_interim: bool = False,
    figsize: tuple[float, float] | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, list[Axes]]:
    """Plot a small-multiple grid of Pass/Fail donut charts with centered indicator labels.

    Matches the Horizons One Plan executive report style: cyan/dark-slate donuts,
    wrapped indicator names centered inside each ring, bold white percentage labels
    inside large wedges and outside callouts for small wedges, plus a shared legend.

    With ``split_interim=True`` counted Interim results are drawn in a lighter shade of
    the pass / fail colour (Final pass, Interim pass, Interim fail, Final fail); the
    percentages still give all counted results. Interim results are only present when
    they are counted (``count_statuses=["Final", "Interim"]`` or
    ``config.result_filter``); the status comes from ``config.columns["filter_ok"]``.

    Returns:
        Tuple of ``(fig, axes_list)``.
    """
    cfg = ensure_config(config if config is not None else "horizons_one_plan")

    if group_col is not None:
        resolved_group = group_col
    elif "attribute_label" in cfg.columns and cfg.columns["attribute_label"] in df.columns:
        resolved_group = cfg.columns["attribute_label"]
    else:
        resolved_group = resolve_column(None, cfg, "attribute")

    resolved_result = resolve_column(result_col, cfg, "state_band")
    validate_columns(df, [resolved_group, resolved_result], context="pass_fail_donuts")

    work = df.copy()
    # Same label for "Ammoniacal-N (Mean)" and "Ammoniacal-N (Mean) ".
    work[resolved_group] = work[resolved_group].map(
        lambda v: v if pd.isna(v) else " ".join(str(v).split())
    )
    if _is_boolean_like(work[resolved_result]):
        # The rows were already chosen by status (count_statuses / config.result_filter),
        # so Interim results that are counted keep their pass / fail here.
        work["_stplot_result"] = (
            work[resolved_result]
            .map(_to_pass_bool)
            .map({True: pass_label, False: fail_label})
            .astype(object)
        )
        cat_col = "_stplot_result"
    else:
        cat_col = resolved_result

    work = _keep_pass_fail_rows(
        work,
        cat_col,
        pass_label,
        fail_label,
        source_col=resolved_result,
        context="pass_fail_donuts",
    )
    counts = pd.crosstab(work[resolved_group], work[cat_col])
    for col_name in (pass_label, fail_label):
        if col_name not in counts.columns:
            counts[col_name] = 0
    counts = counts[[pass_label, fail_label]]
    interim_counts = pd.DataFrame(0, index=counts.index, columns=counts.columns)
    if split_interim:
        _, fl = active_result_selection()
        is_interim = result_status(work, flow_limited=fl, config=cfg) == STATUS_INTERIM
        if is_interim.any():
            sub = work[is_interim.to_numpy()]
            interim_counts = (
                pd.crosstab(sub[resolved_group], sub[cat_col])
                .reindex(index=counts.index, columns=counts.columns)
                .fillna(0)
                .astype(int)
            )
    show_interim = bool(interim_counts.to_numpy().sum())

    resolved_palette = (
        dict(palette)
        if palette is not None
        else cfg.palettes.get(palette_key, resolve_palette(None, cfg, "state_bands"))
    )
    pass_color = resolved_palette.get(pass_label, "#009ec2")
    fail_color = resolved_palette.get(fail_label, "#263742")
    pass_light = tint_color(pass_color, INTERIM_TINT)
    fail_light = tint_color(fail_color, INTERIM_TINT)

    groups = list(counts.index)
    n_groups = len(groups)
    n_cols = min(ncols, max(n_groups, 1))
    n_rows = math.ceil(n_groups / n_cols)

    with mpl_theme(cfg):
        fig_size = figsize or (3.6 * n_cols, 3.6 * n_rows + (0.7 if caption else 0.3))
        fig, axes_grid = plt.subplots(n_rows, n_cols, figsize=fig_size)
        fig.patch.set_facecolor(cfg.theme.background_color)
        axes_flat: list[Axes] = (
            list(np.asarray(axes_grid).ravel()) if n_groups > 1 else [axes_grid]  # type: ignore[list-item]
        )

        for idx, ax in enumerate(axes_flat):
            if idx >= n_groups:
                ax.axis("off")
                continue

            grp = groups[idx]
            n_pass = float(counts.loc[grp, pass_label])
            n_fail = float(counts.loc[grp, fail_label])
            total = n_pass + n_fail
            pct_pass = 100.0 * n_pass / total if total > 0 else 0.0
            pct_fail = 100.0 * n_fail / total if total > 0 else 0.0

            i_pass = float(interim_counts.loc[grp, pass_label])
            i_fail = float(interim_counts.loc[grp, fail_label])
            # (share, colour, pass/fail) in drawing order; Interim next to the boundary.
            parts = [
                (n_pass - i_pass, pass_color, "pass"),
                (i_pass, pass_light, "pass"),
                (i_fail, fail_light, "fail"),
                (n_fail - i_fail, fail_color, "fail"),
            ]
            parts = [(100.0 * v / total, c, k) for v, c, k in parts if v > 0 and total > 0]

            wedges, _ = ax.pie(
                [v for v, _, _ in parts],
                colors=[c for _, c, _ in parts],
                startangle=90,
                counterclock=False,
                wedgeprops={"width": 0.36, "edgecolor": "none"},
            )

            # One label per pass / fail span (its wedges are next to each other).
            spans = []
            for kind, pct, w_col in (
                ("pass", pct_pass, pass_color),
                ("fail", pct_fail, fail_color),
            ):
                angles = [
                    a
                    for w, (_, _, k) in zip(wedges, parts, strict=True)
                    if k == kind
                    for a in (w.theta1, w.theta2)
                ]
                if angles and pct > 0:
                    spans.append(((min(angles) + max(angles)) / 2.0, pct, w_col))
            for mid, pct, w_col in spans:
                angle = math.radians(mid)
                label_txt = (
                    f"{pct:.0f}%" if pct >= 99.95 or abs(pct - round(pct)) < 0.05 else f"{pct:.1f}%"
                )
                if pct < small_slice_pct:
                    x_pos, y_pos = 1.15 * math.cos(angle), 1.15 * math.sin(angle)
                    ax.text(
                        x_pos,
                        y_pos,
                        label_txt,
                        ha="center",
                        va="center",
                        fontsize=cfg.theme.tick_size - 1,
                        color=cfg.theme.text_color,
                    )
                else:
                    r_mid = 0.82
                    x_pos, y_pos = r_mid * math.cos(angle), r_mid * math.sin(angle)
                    ax.text(
                        x_pos,
                        y_pos,
                        label_txt,
                        ha="center",
                        va="center",
                        fontsize=cfg.theme.tick_size - 1,
                        fontweight="bold",
                        color=contrast_text_color(w_col),
                    )

            wrapped = "\n".join(textwrap.wrap(str(grp), width=16))
            ax.text(
                0.0,
                0.0,
                wrapped,
                ha="center",
                va="center",
                fontsize=cfg.theme.label_size - 0.5,
                fontweight="bold",
                color=cfg.theme.text_color,
            )
            ax.set_aspect("equal")

        legend_items = [(fail_label, fail_color), (pass_label, pass_color)]
        if show_interim:
            legend_items = [
                (f"{fail_label} (Final)", fail_color),
                (f"{fail_label} (Interim)", fail_light),
                (f"{pass_label} (Interim)", pass_light),
                (f"{pass_label} (Final)", pass_color),
            ]
        handles = [
            Line2D(
                [0],
                [0],
                marker="o",
                color="w",
                label=name,
                markerfacecolor=colour,
                markersize=11,
            )
            for name, colour in legend_items
        ]
        fig.legend(
            handles=handles,
            loc="lower right",
            bbox_to_anchor=(0.98, 0.14 if caption else 0.04),
            frameon=False,
            fontsize=cfg.theme.legend_size,
        )

        if title:
            fig.suptitle(
                title,
                fontsize=cfg.theme.title_size,
                fontweight=cfg.theme.title_weight,
                color=cfg.theme.text_color,
                y=0.98,
            )
        if caption:
            fig.text(
                0.5,
                0.02,
                caption,
                ha="center",
                va="bottom",
                fontsize=cfg.theme.caption_size,
                color=cfg.theme.caption_color,
            )

        fig.tight_layout(rect=(0.0, 0.08 if caption else 0.0, 0.94, 0.94 if title else 0.98))

    return fig, axes_flat


def compliance_dot_matrix(
    df: pd.DataFrame,
    *,
    site_col: str | None = None,
    indicator_col: str | None = None,
    result_col: str | None = None,
    interim_col: str | None = None,
    pass_values: list[Any] | tuple[Any, ...] | None = None,
    site_order: list[str] | None = None,
    indicator_order: list[str] | None = None,
    palette_key: str = "one_plan_report",
    palette: dict[str, str] | None = None,
    title: str | None = None,
    caption: str | None = None,
    marker_size: float = 380.0,
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    flow_limited: str | None = None,
    pattern_cues: bool | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Plot a Site × Indicator compliance dot matrix encoding Pass/Fail and Final/Interim.

    Filled circles are Final results and hollow ringed circles Interim (preliminary)
    results, classified from the ``filter_ok`` column by
    :func:`stplot.transform.classify_data_status` (``nOK = "Final" / "Interim" /
    "Insufficient"``, legacy ``"OK"``, or boolean ``FilterOK``). Insufficient results are
    never shown as a pass or fail: they get a small grey dash. A boolean ``interim_col``
    (True = interim) overrides the classification.

    Results whose flow record was insufficient (config key ``"flow_ok"``, One Plan
    ``FlowOK`` False) are drawn as squares. ``flow_limited`` (default
    ``config.result_filter["flow_limited"]``): ``"count"`` keeps their status,
    ``"interim"`` draws a Final one as Interim and ``"exclude"`` leaves them out. Every
    status is shown, so ``count_statuses`` does not apply here.

    ``result_col`` must hold Pass/Fail (or boolean / ``1``/``0``) values. To plot grade
    letters instead, pass ``pass_values`` (e.g. ``["A", "B"]``): those count as Pass and
    every other non-missing value as Fail. Otherwise a ``ValueError`` is raised rather
    than silently drawing every result as Fail.

    ``pattern_cues`` (default ``config.theme.pattern_cues``) adds a cross to every Fail
    dot, so results never depend on colour alone.

    Returns:
        Tuple of ``(fig, ax)``.
    """
    cfg = ensure_config(config if config is not None else "horizons_one_plan")
    resolved_site = resolve_column(site_col, cfg, "site_id")
    if indicator_col is not None:
        resolved_ind = indicator_col
    elif "attribute_label" in cfg.columns and cfg.columns["attribute_label"] in df.columns:
        resolved_ind = cfg.columns["attribute_label"]
    else:
        resolved_ind = resolve_column(None, cfg, "indicator")
    resolved_res = resolve_column(result_col, cfg, "state_band")

    validate_columns(
        df, [resolved_site, resolved_ind, resolved_res], context="compliance_dot_matrix"
    )

    resolved_palette = (
        dict(palette)
        if palette is not None
        else cfg.palettes.get(palette_key, resolve_palette(None, cfg, "state_bands"))
    )
    pass_color = resolved_palette.get("Pass", "#009ec2")
    fail_color = resolved_palette.get("Fail", "#263742")
    cues = cfg.theme.pattern_cues if pattern_cues is None else bool(pattern_cues)

    work = df.copy()
    # Same column for "Ammoniacal-N (Mean)" and "Ammoniacal-N (Mean) ".
    work[resolved_ind] = work[resolved_ind].map(
        lambda v: v if pd.isna(v) else " ".join(str(v).split())
    )
    pass_set = {str(v).strip().lower() for v in pass_values} if pass_values is not None else None
    if pass_set is None and not _is_boolean_like(work[resolved_res]):
        tokens = work[resolved_res].dropna().astype(str).str.strip().str.lower()
        unknown = sorted(set(tokens) - {"pass", "fail", "true", "false", "1", "0"})
        if tokens.empty or unknown:
            raise ValueError(
                f"compliance_dot_matrix: column {resolved_res!r} must hold Pass/Fail or "
                f"boolean values (found {unknown[:10]}). Pass pass_values=[...] to count "
                "categories such as grade letters as Pass, or run "
                "stplot.transform.derive_pass_fail() first."
            )
    sites = (
        list(site_order)
        if site_order is not None
        else ordered_levels(
            work[resolved_site].dropna().astype(str),
            col=resolved_site,
            kind="sites",
            default="sorted",
            data=work,
            config=cfg,
        )
    )
    indicators = (
        list(indicator_order)
        if indicator_order is not None
        else ordered_levels(
            work[resolved_ind].dropna().astype(str), col=resolved_ind, kind="indicators", config=cfg
        )
    )

    # First site in the order is the top row (reads top-down like a table).
    site_to_y = {s: len(sites) - 1 - idx for idx, s in enumerate(sites)}
    ind_to_x = {ind: idx for idx, ind in enumerate(indicators)}

    ok_col = interim_col if interim_col is not None else cfg.columns.get("filter_ok")

    has_interim_pass = False
    has_interim_fail = False
    has_insufficient = False
    status = None
    work["_stplot_flow"] = flow_limited_mask(work, config=cfg).to_numpy()
    if ok_col and ok_col in work.columns and interim_col is None:
        status = result_status(work, filter_col=ok_col, flow_limited=flow_limited, config=cfg)
        work["_stplot_status"] = status.to_numpy()
        work = work[work["_stplot_status"] != STATUS_EXCLUDED]
    elif resolve_result_selection(None, flow_limited, cfg)[1] == "exclude":
        work = work[~work["_stplot_flow"]]
    has_flow = bool(work["_stplot_flow"].any())

    with mpl_theme(cfg):
        if ax is None:
            fig_w = max(7.5, 0.85 * len(indicators) + 3.8)
            fig_h = max(4.8, 0.55 * len(sites) + 2.8)
            fig, ax = plt.subplots(figsize=figsize or (fig_w, fig_h))
        else:
            fig = ax.figure  # type: ignore[assignment]

        ax.set_facecolor(cfg.theme.background_color)

        for _, row in work.iterrows():
            s_val = str(row[resolved_site])
            i_val = str(row[resolved_ind])
            if s_val not in site_to_y or i_val not in ind_to_x:
                continue

            if status is not None and row["_stplot_status"] == STATUS_INSUFFICIENT:
                has_insufficient = True
                ax.scatter(
                    ind_to_x[i_val],
                    site_to_y[s_val],
                    s=marker_size * 0.5,
                    marker="_",
                    color=cfg.theme.caption_color,
                    linewidths=2.0,
                    zorder=4,
                )
                continue
            raw_res = row[resolved_res]
            if pd.isna(raw_res):
                continue
            if pass_set is not None:
                is_pass = str(raw_res).strip().lower() in pass_set
            elif isinstance(raw_res, (bool, np.bool_)):
                is_pass = bool(raw_res)
            else:
                is_pass = str(raw_res).strip().lower() in {"pass", "true", "1"}

            is_interim = False
            if status is not None:
                is_interim = row["_stplot_status"] == STATUS_INTERIM
            elif ok_col and ok_col in work.columns and pd.notna(row[ok_col]):
                is_interim = bool(_to_pass_bool(row[ok_col]) is True)

            color = pass_color if is_pass else fail_color
            if is_interim:
                if is_pass:
                    has_interim_pass = True
                else:
                    has_interim_fail = True
                ax.scatter(
                    ind_to_x[i_val],
                    site_to_y[s_val],
                    s=marker_size,
                    marker="s" if row["_stplot_flow"] else "o",
                    facecolors=cfg.theme.background_color,
                    edgecolors=color,
                    linewidths=2.2,
                    zorder=4,
                )
            else:
                ax.scatter(
                    ind_to_x[i_val],
                    site_to_y[s_val],
                    s=marker_size,
                    marker="s" if row["_stplot_flow"] else "o",
                    facecolors=color,
                    edgecolors=color,
                    linewidths=1.0,
                    zorder=4,
                )
            if cues and not is_pass:  # a cross as well as the colour (not colour alone)
                ax.scatter(
                    ind_to_x[i_val],
                    site_to_y[s_val],
                    s=marker_size * 0.42,
                    marker="x",
                    c=fail_color if is_interim else cfg.theme.background_color,
                    linewidths=2.0,
                    zorder=5,
                )

        ax.set_xticks(range(len(indicators)))
        ax.set_xticklabels(indicators, rotation=270, ha="center", va="top")
        ax.set_yticks(range(len(sites)))
        ax.set_yticklabels(sites[::-1])
        ax.set_xlim(-0.7, len(indicators) - 0.3)
        ax.set_ylim(-0.7, len(sites) - 0.3)
        ax.tick_params(length=0, pad=8)
        ax.grid(False)
        for spine in ax.spines.values():
            spine.set_visible(False)

        if title:
            ax.set_title(
                title,
                fontsize=cfg.theme.title_size,
                fontweight=cfg.theme.title_weight,
                color=cfg.theme.text_color,
                pad=14,
            )

        handles = [
            Line2D(
                [0],
                [0],
                marker="o",
                color="w",
                label="Pass (Final)",
                markerfacecolor=pass_color,
                markeredgecolor=pass_color,
                markersize=12,
            ),
        ]
        if has_interim_pass:
            handles.append(
                Line2D(
                    [0],
                    [0],
                    marker="o",
                    color="w",
                    label="Pass (Interim)",
                    markerfacecolor=cfg.theme.background_color,
                    markeredgecolor=pass_color,
                    markeredgewidth=2.0,
                    markersize=12,
                )
            )
        handles.append(
            Line2D(
                [0],
                [0],
                marker="o",
                color="w",
                label="Fail (Final)",
                markerfacecolor=fail_color,
                markeredgecolor=fail_color,
                markersize=12,
            )
        )
        if has_interim_fail:
            handles.append(
                Line2D(
                    [0],
                    [0],
                    marker="o",
                    color="w",
                    label="Fail (Interim)",
                    markerfacecolor=cfg.theme.background_color,
                    markeredgecolor=fail_color,
                    markeredgewidth=2.0,
                    markersize=12,
                )
            )

        if has_flow:
            handles.append(
                Line2D(
                    [0],
                    [0],
                    marker="s",
                    color="w",
                    label="Flow data insufficient",
                    markerfacecolor=cfg.theme.caption_color,
                    markeredgecolor=cfg.theme.caption_color,
                    markersize=11,
                )
            )
        if has_insufficient:
            handles.append(
                Line2D(
                    [0],
                    [0],
                    marker="_",
                    color="w",
                    label="Insufficient data",
                    markeredgecolor=cfg.theme.caption_color,
                    markeredgewidth=2.0,
                    markersize=12,
                )
            )
        labels = [h.get_label() for h in handles]
        if cues:  # draw the cross on the not-met legend keys too
            from matplotlib.legend_handler import HandlerTuple

            def _crossed(h: Line2D) -> tuple[Line2D, Line2D]:
                hollow = h.get_markerfacecolor() != h.get_markeredgecolor()
                cross = Line2D(
                    [0],
                    [0],
                    marker="x",
                    color="w",
                    markeredgecolor=fail_color if hollow else cfg.theme.background_color,
                    markeredgewidth=2.0,
                    markersize=7,
                )
                return (h, cross)

            handles = [_crossed(h) if h.get_label().startswith("Fail") else h for h in handles]
        ax.legend(
            handles=handles,
            labels=labels,
            handler_map={tuple: HandlerTuple(ndivide=1)} if cues else None,
            loc="upper left",
            bbox_to_anchor=(-0.48, -0.08),
            frameon=False,
            fontsize=cfg.theme.legend_size,
            labelspacing=0.9,
        )

        if caption:
            fig.text(
                0.5,
                0.01,
                caption,
                ha="center",
                va="bottom",
                fontsize=cfg.theme.caption_size,
                color=cfg.theme.caption_color,
            )

    return fig, ax
