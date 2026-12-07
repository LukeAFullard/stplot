"""Polygon maps: FMU choropleth of aggregated state, and a small-multiple map grid."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from stplot.config import Config, ensure_config, resolve_column, resolve_label
from stplot.plots.background import add_map_background
from stplot.theme.colors import contrast_text_color
from stplot.transform.columns import validate_columns
from stplot.transform.status import counts_results
from stplot.transform.summaries import summarise_pass_rate


def _as_gdf(boundary: Any, crs: Any, cfg: Config) -> Any:
    """Load / reproject a boundary to ``crs`` (path, GeoDataFrame or GeoJSON dict)."""
    import geopandas as gpd

    from stplot.io.spatial import read_spatial

    if isinstance(boundary, (str, Path)):
        return read_spatial(boundary, crs=crs, config=cfg)
    if isinstance(boundary, dict):
        # Honour a legacy GeoJSON "crs" member (e.g. EPSG:2193); RFC 7946 default is WGS84.
        src_crs = boundary.get("crs", {}).get("properties", {}).get("name", "EPSG:4326")
        return gpd.GeoDataFrame.from_features(boundary["features"], crs=src_crs).to_crs(crs)
    if getattr(boundary, "crs", None) is None:
        return boundary.set_crs(crs)
    return boundary.to_crs(crs)


@counts_results
def fmu_choropleth_map(
    df: pd.DataFrame,
    boundary: Any,
    *,
    group_col: str | None = None,
    boundary_name_col: str | None = None,
    band_col: str | None = None,
    pass_values: list[str] | tuple[str, ...] = ("A", "B"),
    metric_label: str | None = None,
    cmap: str | None = None,
    min_sites: int = 1,
    annotate: bool = True,
    crs: str | int | None = None,
    title: str | None = None,
    figsize: tuple[float, float] | None = None,
    ax: Any = None,
    background: str | Path | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Any, Any]:
    """Fill each FMU polygon by the % of its sites in ``pass_values`` (e.g. bands A/B).

    Site results are aggregated with :func:`stplot.transform.summarise_pass_rate` and
    joined to ``boundary`` on ``boundary_name_col``. Polygons with fewer than
    ``min_sites`` graded sites (or none) are hatched grey and labelled "no data". Each
    polygon is annotated with its percentage and ``n``.

    Required columns (config keys): ``group_col`` (``"zone"``) and ``band_col``
    (``"state_band"``). Filter to one indicator and period first.

    Args:
        boundary: GeoDataFrame, path, or GeoJSON dict of FMU polygons.
        boundary_name_col: Polygon name column; defaults to ``group_col`` when present in
            ``boundary``, else ``"FMU"``.
        pass_values: Bands counted as achieving (``["Pass"]`` / ``[True]`` for One Plan).
        cmap: Matplotlib colormap name (default ``"Blues"``).
        background: Land / coastline / region background drawn under the map:
            ``"nz"`` (bundled New Zealand outline), ``"none"`` or a polygon file.
            Defaults to ``config.theme.map_background``.

    Returns:
        Tuple of ``(fig, ax)``.

    Raises:
        ImportError: If geopandas is missing (``pip install "stplot[geo]"``).
        ValueError: If no FMU name matches between the data and the boundary.
    """
    try:
        import geopandas  # noqa: F401
    except ImportError as exc:  # pragma: no cover - depends on environment
        raise ImportError(
            'Choropleth maps require geopandas. Install with: pip install "stplot[geo]"'
        ) from exc
    import matplotlib.pyplot as plt
    from matplotlib.cm import ScalarMappable
    from matplotlib.colors import Normalize

    from stplot.theme.mpl import mpl_theme

    cfg = ensure_config(config)
    r_grp = resolve_column(group_col, cfg, "zone")
    r_band = resolve_column(band_col, cfg, "state_band")
    validate_columns(df, [r_grp, r_band], context="fmu_choropleth_map")
    resolved_crs = crs if crs is not None else cfg.columns.get("crs", "EPSG:2193")
    poly = _as_gdf(boundary, resolved_crs, cfg)
    name_col = boundary_name_col or (r_grp if r_grp in poly.columns else "FMU")
    if name_col not in poly.columns:
        raise ValueError(
            f"fmu_choropleth_map: boundary has no column {name_col!r}; pass "
            f"boundary_name_col= (available: {list(poly.columns)})."
        )

    rates = summarise_pass_rate(
        df, group_col=r_grp, band_col=r_band, pass_values=pass_values, config=cfg
    )
    rates["_key"] = rates[r_grp].astype(str).str.strip()
    poly = poly.copy()
    poly["_key"] = poly[name_col].astype(str).str.strip()
    merged = poly.merge(rates.drop(columns=[r_grp]), on="_key", how="left")
    if merged["n"].notna().sum() == 0:
        raise ValueError(
            "fmu_choropleth_map: no FMU names match between data "
            f"{sorted(rates['_key'])[:6]} and boundary {sorted(poly['_key'])[:6]}."
        )
    has_data = merged["n"].fillna(0) >= min_sites
    label = metric_label or f"% of sites in {'/'.join(str(v) for v in pass_values)}"
    colormap = plt.get_cmap(cmap or "Blues")
    norm = Normalize(0, 100)

    with mpl_theme(cfg):
        if ax is None:
            fig, ax = plt.subplots(figsize=figsize or (8.0, 8.5))
        else:
            fig = ax.figure
        if (~has_data).any():
            merged[~has_data].plot(
                ax=ax, facecolor="#eceff1", edgecolor=cfg.theme.text_color, lw=0.9, hatch="///"
            )
        merged[has_data].plot(
            ax=ax,
            column="pct_pass",
            cmap=colormap,
            norm=norm,
            edgecolor=cfg.theme.text_color,
            lw=0.9,
        )
        if annotate:
            for _, row in merged.iterrows():
                pt = row.geometry.representative_point()
                if has_data.loc[_]:
                    face = colormap(norm(row["pct_pass"]))
                    text = (
                        f"{resolve_label(str(row[name_col]), cfg)}\n"
                        f"{row['pct_pass']:.0f}%  (n={int(row['n'])})"
                    )
                else:
                    face = (0.93, 0.94, 0.95, 1.0)
                    text = f"{resolve_label(str(row[name_col]), cfg)}\nno data"
                ax.text(
                    pt.x,
                    pt.y,
                    text,
                    ha="center",
                    va="center",
                    fontsize=cfg.theme.caption_size,
                    fontweight="bold",
                    color=contrast_text_color(face),
                )
        ax.set_aspect("equal")
        ax.autoscale_view()
        add_map_background(ax, background=background, crs=resolved_crs, config=cfg)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_xlabel("")
        ax.set_ylabel("")
        for spine in ax.spines.values():
            spine.set_visible(False)
        cbar = fig.colorbar(
            ScalarMappable(norm=norm, cmap=colormap), ax=ax, fraction=0.035, pad=0.02
        )
        cbar.set_label(label, fontsize=cfg.theme.label_size)
        cbar.outline.set_visible(False)
        if title:
            ax.set_title(
                title,
                fontsize=cfg.theme.title_size,
                fontweight=cfg.theme.title_weight,
                color=cfg.theme.text_color,
                pad=10,
            )
    return fig, ax


def small_multiple_maps(
    df: pd.DataFrame,
    *,
    boundary: Any = None,
    facet_col: str | None = None,
    mode: str = "state",
    ncols: int = 3,
    panel_size: tuple[float, float] = (4.2, 4.6),
    title: str | None = None,
    max_panels: int = 12,
    config: str | Path | Config | None = None,
    **map_kwargs: Any,
) -> tuple[Any, np.ndarray]:
    """One mini :func:`static_fmu_map` per indicator (or other facet) with a shared legend.

    A map-friendly wrapper around :func:`stplot.plots.small_multiples`: the north arrow
    and scale bar are drawn on the first panel only, and every panel shares the same
    boundary and extent so panels are directly comparable.

    Required columns (config keys): ``x``, ``y``, ``facet_col`` (``"indicator"``), and
    ``state_band`` (``mode="state"``) or the trend columns (``mode="trend"``).

    Returns:
        Tuple of ``(fig, axes)``.
    """
    from stplot.plots.facet import small_multiples
    from stplot.plots.maps import static_fmu_map

    cfg = ensure_config(config)
    r_facet = resolve_column(facet_col, cfg, "indicator")
    validate_columns(df, [r_facet], context="small_multiple_maps")
    if boundary is not None and isinstance(boundary, dict):
        boundary = _as_gdf(boundary, cfg.columns.get("crs", "EPSG:2193"), cfg)
    first = str(next(iter(df[r_facet].dropna().astype(str)), ""))

    def _panel(sub: pd.DataFrame, **kw: Any) -> Any:
        is_first = str(sub[r_facet].iloc[0]) == first if len(sub) else False
        return static_fmu_map(
            sub,
            show_north_arrow=is_first,
            show_scale_bar=is_first,
            marker_size=kw.pop("marker_size", 55.0),
            **kw,
        )

    _panel.__name__ = "static_fmu_map"
    _panel.__signature__ = __import__("inspect").signature(static_fmu_map)  # type: ignore[attr-defined]
    fig, axes = small_multiples(
        df,
        _panel,
        facet_col=r_facet,
        ncols=ncols,
        panel_size=panel_size,
        title=title,
        max_panels=max_panels,
        config=cfg,
        boundary=boundary,
        mode=mode,
        **map_kwargs,
    )
    # Same extent on every panel so they are comparable.
    visible = [a for a in axes.ravel() if a.get_visible()]
    for a in visible:
        a.set_xlabel("")
        a.set_ylabel("")
    if visible:
        xs = [a.get_xlim() for a in visible]
        ys = [a.get_ylim() for a in visible]
        for a in visible:
            a.set_xlim(min(x[0] for x in xs), max(x[1] for x in xs))
            a.set_ylim(min(y[0] for y in ys), max(y[1] for y in ys))
    return fig, axes
