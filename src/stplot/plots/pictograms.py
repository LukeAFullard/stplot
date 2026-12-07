"""Infographic templates: FMU icon-array cards and the "then vs now" grade-shift strip."""

from __future__ import annotations

import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch, Patch
from matplotlib.path import Path as MplPath

from stplot.config import (
    Config,
    ensure_config,
    resolve_category_order,
    resolve_column,
    resolve_label,
    resolve_palette,
)
from stplot.theme.colors import contrast_text_color
from stplot.theme.mpl import mpl_theme
from stplot.transform.columns import validate_columns
from stplot.transform.ordering import ordered_levels
from stplot.transform.status import counts_results


def _drop_marker() -> MplPath:
    """A water-drop marker (point up), centred on the origin."""
    verts = [
        (0.0, 1.0),
        (0.15, 0.55),
        (0.62, 0.05),
        (0.62, -0.32),
        (0.62, -0.75),
        (0.32, -1.0),
        (0.0, -1.0),
        (-0.32, -1.0),
        (-0.62, -0.75),
        (-0.62, -0.32),
        (-0.62, 0.05),
        (-0.15, 0.55),
        (0.0, 1.0),
        (0.0, 1.0),
    ]
    codes = [MplPath.MOVETO] + [MplPath.CURVE4] * 12 + [MplPath.CLOSEPOLY]
    return MplPath(verts, codes)


@counts_results
def fmu_icon_array_card(
    df: pd.DataFrame,
    *,
    group_col: str | None = None,
    band_col: str | None = None,
    site_col: str | None = None,
    pass_values: list[str] | tuple[str, ...] = ("A", "B"),
    target_label: str | None = None,
    icon: str = "drop",
    icons_per_row: int = 10,
    ncols: int = 2,
    palette: dict[str, str] | None = None,
    title: str | None = None,
    figsize: tuple[float, float] | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, np.ndarray]:
    """Pictogram cards: "12 of 16 sites meet the target", one icon per site, per FMU.

    Each icon is a site, coloured by its band; sites not meeting the target are drawn
    hollow (outline in their band colour) so the split reads without relying on colour.

    Required columns (config keys): ``group_col`` (``"zone"``), ``band_col``
    (``"state_band"``). ``site_col`` (``"site_id"``) is used to count each site once when
    present. Filter to one indicator and period first.

    Args:
        pass_values: Bands that meet the target (``["Pass"]`` for One Plan).
        target_label: Text after the count; default ``"sites in band A/B"``.
        icon: ``"drop"`` (water drop) or ``"circle"``.

    Returns:
        Tuple of ``(fig, axes)``; one card per group, unused cells hidden.
    """
    cfg = ensure_config(config)
    r_grp = resolve_column(group_col, cfg, "zone")
    r_band = resolve_column(band_col, cfg, "state_band")
    validate_columns(df, [r_grp, r_band], context="fmu_icon_array_card")
    if icon not in ("drop", "circle"):
        raise ValueError(f"fmu_icon_array_card: icon must be 'drop' or 'circle', got {icon!r}.")
    r_site = site_col if site_col is not None else cfg.columns.get("site_id")
    work = df.dropna(subset=[r_band]).copy()
    if r_site and r_site in work.columns and work.duplicated(subset=[r_grp, r_site]).any():
        raise ValueError(
            "fmu_icon_array_card: several rows per site; filter to one indicator and period."
        )
    if work.empty:
        raise ValueError("fmu_icon_array_card: no graded rows.")

    good = {str(v).strip().lower() for v in pass_values}
    pal = resolve_palette(palette, cfg, "state_bands")
    order = [str(b) for b in resolve_category_order(None, cfg, "state_bands")]
    rank = {b: i for i, b in enumerate(order)}
    marker = _drop_marker() if icon == "drop" else "o"
    label = target_label or f"sites in band {'/'.join(str(v) for v in pass_values)}"
    groups = ordered_levels(
        work[r_grp].dropna().astype(str), col=r_grp, kind="groups", default="sorted", config=cfg
    )
    max_n = int(work.groupby(r_grp).size().max())
    rows_per_card = math.ceil(max_n / icons_per_row)
    ncols = max(1, min(ncols, len(groups)))
    nrows = math.ceil(len(groups) / ncols)
    card_h = 1.5 + 0.42 * rows_per_card

    with mpl_theme(cfg):
        fig, axes = plt.subplots(
            nrows,
            ncols,
            squeeze=False,
            figsize=figsize or (4.4 * ncols, card_h * nrows + (0.7 if title else 0.2)),
        )
        for ax, grp in zip(axes.ravel(), groups, strict=False):
            sub = work[work[r_grp].astype(str) == grp].copy()
            sub["_b"] = sub[r_band].astype(str)
            sub["_ok"] = sub["_b"].str.strip().str.lower().isin(good)
            sub["_r"] = sub["_b"].map(rank).fillna(len(rank))
            sub = sub.sort_values(["_ok", "_r"], ascending=[False, True])
            n, n_ok = len(sub), int(sub["_ok"].sum())

            ax.set_xlim(0, icons_per_row)
            ax.set_ylim(-rows_per_card - 0.2, 2.3)
            ax.axis("off")
            ax.add_patch(
                FancyBboxPatch(
                    (-0.15, -rows_per_card - 0.15),
                    icons_per_row + 0.3,
                    rows_per_card + 2.4,
                    boxstyle="round,pad=0.02,rounding_size=0.25",
                    facecolor=cfg.theme.axes_facecolor,
                    edgecolor=cfg.theme.spine_color,
                    clip_on=False,
                )
            )
            ax.text(
                0.15,
                1.85,
                resolve_label(grp, cfg),
                fontsize=cfg.theme.title_size - 1,
                fontweight="bold",
                color=cfg.theme.text_color,
                va="center",
            )
            ax.text(
                0.15,
                0.95,
                f"{n_ok} of {n}",
                fontsize=cfg.theme.title_size + 7,
                fontweight="bold",
                color=cfg.theme.text_color,
                va="center",
            )
            ax.text(
                0.15 + 0.38 * len(f"{n_ok} of {n}") + 0.6,
                0.95,
                label,
                fontsize=cfg.theme.label_size,
                color=cfg.theme.caption_color,
                va="center",
            )
            for k, (_, row) in enumerate(sub.iterrows()):
                x = 0.5 + k % icons_per_row
                y = -0.5 - k // icons_per_row
                color = pal.get(row["_b"], cfg.theme.caption_color)
                ax.scatter(
                    [x],
                    [y],
                    marker=marker,
                    s=260,
                    facecolors=color if row["_ok"] else "none",
                    edgecolors=color if not row["_ok"] else cfg.theme.text_color,
                    linewidths=1.8 if not row["_ok"] else 0.5,
                )
        for ax in axes.ravel()[len(groups) :]:
            ax.set_visible(False)

        present = [b for b in order if b in set(work[r_band].astype(str))]
        handles: list[Line2D | Patch] = [
            Line2D(
                [0],
                [0],
                marker=marker,
                ls="",
                ms=11,
                mfc=pal.get(b, "#999999"),
                mec=cfg.theme.text_color,
                label=f"Band {b}",
            )
            for b in present
        ]
        handles.append(
            Line2D(
                [0],
                [0],
                marker=marker,
                ls="",
                ms=11,
                mfc="none",
                mec=cfg.theme.caption_color,
                mew=1.8,
                label="Below target",
            )
        )
        fig.legend(
            handles=handles,
            loc="lower center",
            ncol=len(handles),
            frameon=False,
            fontsize=cfg.theme.legend_size,
        )
        if title:
            fig.suptitle(
                title,
                fontsize=cfg.theme.title_size + 1,
                fontweight=cfg.theme.title_weight,
                color=cfg.theme.text_color,
            )
        fig.tight_layout(rect=(0.0, 0.5 / fig.get_size_inches()[1], 1.0, 1.0))
    return fig, axes


@counts_results
def grade_shift_strip(
    df: pd.DataFrame,
    *,
    from_period: str,
    to_period: str,
    group_col: str | None = None,
    band_col: str | None = None,
    period_col: str | None = None,
    good_bands: list[str] | tuple[str, ...] = ("A", "B"),
    band_order: list[str] | None = None,
    palette: dict[str, str] | None = None,
    consistent_sites: bool = False,
    site_col: str | None = None,
    title: str | None = None,
    figsize: tuple[float, float] | None = None,
    ax: Axes | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Figure, Axes]:
    """Per group, the band mix in ``from_period`` stacked above ``to_period``, with net change.

    Each group gets two 100% bars (then above now). An arrow on the right shows the change
    in the share of sites in ``good_bands`` (percentage points), coloured with the trend
    palette's Improving / Degrading colours.

    Required columns (config keys): ``group_col`` (``"zone"``), ``band_col``
    (``"state_band"``), ``period_col`` (``"period"``). Filter to one indicator first.
    Boolean pass columns (One Plan ``SitePasses``) are shown as Pass / Fail; use
    ``good_bands=["Pass"]`` for them.

    Args:
        consistent_sites: Only compare sites (``site_col``, key ``"site_id"``) present in
            both periods, so network changes do not read as a change in state.

    Returns:
        Tuple of ``(fig, ax)``.
    """
    from stplot.transform.checks import filter_consistent_sites
    from stplot.transform.filters import is_pass_fail_like, pass_fail_labels

    cfg = ensure_config(config)
    r_grp = resolve_column(group_col, cfg, "zone")
    r_band = resolve_column(band_col, cfg, "state_band")
    r_per = resolve_column(period_col, cfg, "period")
    validate_columns(df, [r_grp, r_band, r_per], context="grade_shift_strip")
    if consistent_sites:
        df = filter_consistent_sites(
            df.dropna(subset=[r_band]),
            periods=[str(from_period), str(to_period)],
            site_col=site_col,
            period_col=r_per,
            config=cfg,
        )
    work = df.dropna(subset=[r_band]).copy()
    if is_pass_fail_like(work[r_band]):
        work[r_band] = pass_fail_labels(work[r_band])
    work["_p"] = work[r_per].astype(str)
    work["_b"] = work[r_band].astype(str)
    for p in (from_period, to_period):
        if not (work["_p"] == str(p)).any():
            raise ValueError(
                f"grade_shift_strip: no rows for period {p!r}; found "
                f"{sorted(work['_p'].unique().tolist())}."
            )
    work = work[work["_p"].isin([str(from_period), str(to_period)])]
    order = [str(b) for b in resolve_category_order(band_order, cfg, "state_bands")]
    present = [b for b in order if b in set(work["_b"])] + sorted(
        b for b in set(work["_b"]) if b not in order
    )
    pal = resolve_palette(palette, cfg, "state_bands")
    trend_pal = cfg.palettes.get("trend_directions", {})
    good = {str(b) for b in good_bands}
    groups = ordered_levels(
        work[r_grp].dropna().astype(str), col=r_grp, kind="groups", default="sorted", config=cfg
    )
    pct = (
        pd.crosstab([work[r_grp].astype(str), work["_p"]], work["_b"], normalize="index") * 100
    ).reindex(columns=present, fill_value=0.0)

    with mpl_theme(cfg):
        if ax is None:
            fig, ax = plt.subplots(figsize=figsize or (11.0, 1.15 * len(groups) + 1.6))
        else:
            fig = ax.figure  # type: ignore[assignment]
        yticks, ylabels = [], []
        for gi, grp in enumerate(groups[::-1]):
            base = gi * 2.6
            shares = {}
            for offset, per in ((1.0, str(from_period)), (0.0, str(to_period))):
                y = base + offset
                if (grp, per) not in pct.index:
                    ax.text(
                        1,
                        y,
                        f"{per}: no data",
                        va="center",
                        fontsize=cfg.theme.caption_size,
                        color=cfg.theme.caption_color,
                    )
                    continue
                row = pct.loc[(grp, per)]
                left = 0.0
                for b in present:
                    w = float(row[b])
                    if w <= 0:
                        continue
                    color = pal.get(b, cfg.theme.grid_color)
                    ax.barh(y, w, left=left, height=0.82, color=color, edgecolor="#ffffff", lw=0.8)
                    if w >= 8:
                        ax.text(
                            left + w / 2,
                            y,
                            f"{b} {w:.0f}%",
                            ha="center",
                            va="center",
                            fontsize=cfg.theme.caption_size - 0.5,
                            fontweight="bold",
                            color=contrast_text_color(color),
                        )
                    left += w
                ax.text(
                    -1.5,
                    y,
                    per,
                    ha="right",
                    va="center",
                    fontsize=cfg.theme.caption_size,
                    color=cfg.theme.caption_color,
                )
                shares[per] = float(row[[b for b in present if b in good]].sum())
            yticks.append(base + 0.5)
            ylabels.append(resolve_label(grp, cfg))
            if len(shares) == 2:
                delta = shares[str(to_period)] - shares[str(from_period)]
                color = trend_pal.get(
                    "Improving" if delta > 0 else "Degrading" if delta < 0 else "Indeterminate",
                    cfg.theme.caption_color,
                )
                symbol = "▲" if delta > 0 else "▼" if delta < 0 else "●"
                ax.text(
                    103,
                    base + 0.5,
                    f"{symbol} {delta:+.0f} pts",
                    va="center",
                    ha="left",
                    fontsize=cfg.theme.label_size,
                    fontweight="bold",
                    color=color,
                )
        ax.set_xlim(0, 100)
        ax.set_yticks(yticks, ylabels, fontweight="bold")
        ax.tick_params(axis="y", length=0, pad=78)
        ax.set_xlabel("Percentage of sites (%)")
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
        ax.grid(False)
        ax.set_title(
            title or f"Grade shift {from_period} → {to_period}",
            fontsize=cfg.theme.title_size,
            fontweight=cfg.theme.title_weight,
            color=cfg.theme.text_color,
            loc="left",
        )
        ax.text(
            1.0,
            1.01,
            f"Net change in % {'/'.join(good_bands)}",
            transform=ax.transAxes,
            ha="right",
            va="bottom",
            fontsize=cfg.theme.caption_size,
            color=cfg.theme.caption_color,
        )
    return fig, ax
