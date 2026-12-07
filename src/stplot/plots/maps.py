"""Interactive Folium map templates for FMU state and trends visualization."""

from __future__ import annotations

from html import escape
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
from stplot.io.spatial import read_spatial
from stplot.plots.background import add_map_background
from stplot.theme.folium import build_legend_html
from stplot.transform.columns import validate_columns
from stplot.transform.status import counts_results


def _to_wgs84(
    x: pd.Series,
    y: pd.Series,
    crs: str | int,
) -> tuple[pd.Series, pd.Series]:
    """Convert x/y coordinates from ``crs`` to WGS84 (lon, lat)."""
    crs_str = str(crs).upper()
    if crs_str in {"EPSG:4326", "4326", "WGS84"}:
        return x.astype(float), y.astype(float)

    try:
        from pyproj import Transformer
    except ImportError as exc:
        raise ImportError(
            "Reprojecting coordinates (e.g. NZTM EPSG:2193 -> WGS84) requires pyproj. "
            'Install with: pip install "stplot[geo]"'
        ) from exc

    transformer = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
    lon, lat = transformer.transform(x.to_numpy(dtype=float), y.to_numpy(dtype=float))
    return pd.Series(lon, index=x.index), pd.Series(lat, index=y.index)


@counts_results
def fmu_state_map(
    df: pd.DataFrame,
    *,
    site_col: str | None = None,
    band_col: str | None = None,
    x_col: str | None = None,
    y_col: str | None = None,
    crs: str | int | None = None,
    boundary: Any = None,
    boundary_filter_col: str | None = None,
    boundary_filter_value: str | None = None,
    palette: dict[str, str] | None = None,
    band_order: list[str] | None = None,
    title: str | None = None,
    legend_title: str = "Legend",
    tiles: str = (
        "https://server.arcgisonline.com/ArcGIS/rest/services/"
        "Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}"
    ),
    attr: str | None = "Tiles &copy; Esri &mdash; Esri, DeLorme, NAVTEQ",
    marker_radius: float = 7.0,
    zoom_start: int = 9,
    config: str | Path | Config | None = None,
) -> Any:
    """Create an interactive Folium map of monitoring sites colored by state band.

    Matches the Horizons FMU map style: light grey Esri basemap, black boundary outline,
    colored circular markers with dark borders, floating top-left title badge,
    bottom-right legend, and scale bar.

    Required columns (resolved via ``config.columns`` unless explicitly overridden):
        - ``site_col`` (default key: ``"site_id"``)
        - ``band_col`` (default key: ``"state_band"``)
        - ``x_col`` (default key: ``"x"``, e.g., ``"NZTM.X"``)
        - ``y_col`` (default key: ``"y"``, e.g., ``"NZTM.Y"``)

    Args:
        df: Pre-computed state results DataFrame.
        site_col: Site name/ID column override.
        band_col: State band column override.
        x_col: Easting/longitude column override.
        y_col: Northing/latitude column override.
        crs: CRS of ``x_col``/``y_col`` (defaults to ``config.columns["crs"]`` or ``"EPSG:2193"``).
        boundary: Optional boundary layer — a ``GeoDataFrame``, local file path, REST GeoJSON
            URL, or named key in ``config.spatial_sources`` (e.g., ``"horizons_fmu"``).
        boundary_filter_col: Optional attribute column on ``boundary`` to filter by.
        boundary_filter_value: Optional attribute value to filter ``boundary`` to a single FMU.
        palette: Optional state band color mapping override.
        band_order: Optional state band legend order override.
        title: Optional title shown in a floating top-left badge (e.g., ``"E. coli"``).
        legend_title: Heading for the bottom-right legend box.
        tiles: Folium tile layer name or XYZ URL (defaults to Esri World Light Gray Base).
        attr: Tile attribution string required when ``tiles`` is a custom URL.
        marker_radius: CircleMarker radius in pixels.
        zoom_start: Initial zoom level when no boundary bounds are fitted.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        ``folium.Map`` instance.
    """
    try:
        import folium
    except ImportError as exc:
        raise ImportError(
            'Interactive maps require folium. Install with: pip install "stplot[geo]"'
        ) from exc

    cfg = ensure_config(config)
    resolved_site = resolve_column(site_col, cfg, "site_id")
    resolved_band = resolve_column(band_col, cfg, "state_band")
    resolved_x = resolve_column(x_col, cfg, "x")
    resolved_y = resolve_column(y_col, cfg, "y")
    resolved_crs = crs if crs is not None else cfg.columns.get("crs", "EPSG:2193")

    validate_columns(
        df,
        [resolved_site, resolved_band, resolved_x, resolved_y],
        context="fmu_state_map",
    )

    resolved_palette = resolve_palette(palette, cfg, "state_bands")
    resolved_order = resolve_category_order(band_order, cfg, "state_bands")

    work = df.dropna(subset=[resolved_x, resolved_y]).copy()
    if work.empty:
        raise ValueError("fmu_state_map: No rows with valid coordinates remain after dropping NAs.")

    lon, lat = _to_wgs84(work[resolved_x], work[resolved_y], resolved_crs)
    work["_lon"] = lon
    work["_lat"] = lat

    center = [float(work["_lat"].mean()), float(work["_lon"].mean())]
    map_kwargs: dict[str, Any] = {
        "location": center,
        "zoom_start": zoom_start,
        "tiles": tiles,
        "control_scale": True,
    }
    if tiles.startswith(("http://", "https://")) and attr:
        map_kwargs["attr"] = attr
    fmap = folium.Map(**map_kwargs)

    # Optional boundary polygon overlay
    if boundary is not None:
        gdf = (
            read_spatial(boundary, crs="EPSG:4326", config=cfg)
            if isinstance(boundary, (str, Path))
            else boundary.to_crs("EPSG:4326")
            if getattr(boundary, "crs", None) is not None
            else boundary
        )
        if boundary_filter_col and boundary_filter_value is not None:
            gdf = gdf[gdf[boundary_filter_col] == boundary_filter_value]
        if len(gdf) > 0:
            folium.GeoJson(
                gdf,
                name="Boundary",
                style_function=lambda _feat: {
                    "fillColor": "#ffffff",
                    "fillOpacity": 0.15,
                    "color": "#111111",
                    "weight": 2.0,
                },
            ).add_to(fmap)
            minx, miny, maxx, maxy = gdf.total_bounds
            fmap.fit_bounds([[float(miny), float(minx)], [float(maxy), float(maxx)]])

    # Site CircleMarkers
    for _, row in work.iterrows():
        band = str(row[resolved_band])
        color = resolved_palette.get(band, "#999999")
        site_name = str(row[resolved_site])
        popup_html = f"<b>{escape(site_name)}</b><br>{escape(resolved_band)}: {escape(band)}"
        folium.CircleMarker(
            location=[float(row["_lat"]), float(row["_lon"])],
            radius=marker_radius,
            color="#222222",
            weight=1.0,
            fill=True,
            fill_color=color,
            fill_opacity=0.92,
            tooltip=f"{site_name} ({band})",
            popup=folium.Popup(popup_html, max_width=260),
        ).add_to(fmap)

    # Floating top-left title badge
    if title:
        title_html = (
            '<div style="position:fixed;top:12px;left:54px;z-index:9999;'
            f"background:{escape(cfg.theme.background_color)};color:{escape(cfg.theme.text_color)};"
            f"font-family:{escape(cfg.theme.font_family)},sans-serif;font-size:15px;"
            "font-weight:700;padding:6px 14px;border-radius:4px;"
            'box-shadow:0 1px 5px rgba(0,0,0,0.25);">'
            f"{escape(title)}</div>"
        )
        fmap.get_root().html.add_child(folium.Element(title_html))

    # Bottom-right legend matching active bands (or canonical order)
    present_bands = set(work[resolved_band].astype(str).unique())
    core_bands = {"A", "B", "C", "D", "E"}
    display_order = [b for b in resolved_order if b in present_bands or b in core_bands]
    legend_palette = {
        (f"Grade {b}" if len(b) == 1 else b): resolved_palette.get(b, "#999999")
        for b in display_order
        if b in resolved_palette
    }
    legend_html = build_legend_html(legend_title, legend_palette, config=cfg).replace(
        "left:30px;", "right:20px;"
    )
    fmap.get_root().html.add_child(folium.Element(legend_html))

    return fmap


@counts_results
def static_fmu_map(
    df: pd.DataFrame,
    *,
    boundary: Any = None,
    boundary_filter_col: str | None = None,
    boundary_filter_value: str | None = None,
    mode: str = "state",
    site_col: str | None = None,
    category_col: str | None = None,
    x_col: str | None = None,
    y_col: str | None = None,
    crs: str | int | None = None,
    palette: dict[str, str] | None = None,
    category_order: list[str] | None = None,
    title: str | None = None,
    subtitle: str | None = None,
    legend_title: str | None = None,
    show_north_arrow: bool = True,
    show_scale_bar: bool = True,
    marker_size: float = 110.0,
    figsize: tuple[float, float] | None = None,
    ax: Any = None,
    background: str | Path | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Any, Any]:
    """Create a 300-DPI static publication map using GeoPandas and Matplotlib.

    Supports both ``mode="state"`` (grade-colored circles ``A``–``E``) and
    ``mode="trend"`` (upward ``▲`` Improving, circle ``●`` Indeterminate, downward ``▼``
    Degrading) with optional boundary polygon overlay, north arrow, and km scale bar.

    Args:
        background: Land / coastline / region background drawn under the map:
            ``"nz"`` (bundled New Zealand outline), ``"none"`` or a polygon file.
            Defaults to ``config.theme.map_background``.

    Returns:
        Tuple of ``(fig, ax)``.
    """
    try:
        import geopandas as gpd
    except ImportError as exc:
        raise ImportError(
            'Static maps require geopandas. Install with: pip install "stplot[geo]"'
        ) from exc

    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    from stplot.theme.mpl import mpl_theme
    from stplot.transform.filters import derive_trend_direction_3level

    cfg = ensure_config(config)
    resolved_x = resolve_column(x_col, cfg, "x")
    resolved_y = resolve_column(y_col, cfg, "y")
    resolved_crs = crs if crs is not None else cfg.columns.get("crs", "EPSG:2193")

    work = df.copy()
    if mode == "trend":
        if category_col is not None:
            resolved_cat = category_col
        elif (
            cfg.columns.get("trend_confidence") in work.columns
            or cfg.columns.get("trend_category") in work.columns
        ):
            work = derive_trend_direction_3level(work, out_col="_stplot_trend_dir", config=cfg)
            resolved_cat = "_stplot_trend_dir"
        else:
            resolved_cat = resolve_column(None, cfg, "trend_direction")
        palette_key = "trend_directions"
        order_key = "trend_directions"
        default_legend = "Trend Direction"
    else:
        resolved_cat = resolve_column(category_col, cfg, "state_band")
        palette_key = "state_bands"
        order_key = "state_bands"
        default_legend = "NOF Grade"

    validate_columns(work, [resolved_x, resolved_y, resolved_cat], context="static_fmu_map")

    work = work.dropna(subset=[resolved_x, resolved_y, resolved_cat]).copy()
    if work.empty:
        raise ValueError("static_fmu_map: No rows with valid coordinates remain.")

    pts_gdf = gpd.GeoDataFrame(
        work,
        geometry=gpd.points_from_xy(work[resolved_x], work[resolved_y]),
        crs=resolved_crs,
    )

    resolved_palette = resolve_palette(palette, cfg, palette_key)
    resolved_order = resolve_category_order(category_order, cfg, order_key)

    with mpl_theme(cfg):
        if ax is None:
            fig, ax = plt.subplots(figsize=figsize or (8.0, 8.5))
        else:
            fig = ax.figure

        ax.set_facecolor(cfg.theme.axes_facecolor)

        if boundary is not None:
            poly = (
                read_spatial(boundary, crs=resolved_crs, config=cfg)
                if isinstance(boundary, (str, Path))
                else boundary.to_crs(resolved_crs)
                if getattr(boundary, "crs", None) is not None
                else boundary.set_crs(resolved_crs)
            )
            if boundary_filter_col and boundary_filter_value is not None:
                poly = poly[poly[boundary_filter_col] == boundary_filter_value]
            if len(poly) > 0:
                poly.plot(
                    ax=ax,
                    facecolor="#ffffff",
                    edgecolor=cfg.theme.text_color,
                    linewidth=1.4,
                    zorder=1,
                )

        present = set(pts_gdf[resolved_cat].astype(str).unique())
        display_cats = [c for c in resolved_order if c in present] + [
            c for c in sorted(present) if c not in resolved_order
        ]

        marker_map = {"Improving": "^", "Indeterminate": "o", "Degrading": "v"}
        handles: list[Line2D] = []

        for cat in display_cats:
            sub = pts_gdf[pts_gdf[resolved_cat].astype(str) == cat]
            color = resolved_palette.get(cat, "#999999")
            marker = marker_map.get(cat, "o") if mode == "trend" else "o"
            sub.plot(
                ax=ax,
                color=color,
                edgecolor="#222222",
                linewidth=0.9,
                marker=marker,
                markersize=marker_size,
                zorder=4,
            )
            label = f"Grade {cat}" if (mode == "state" and len(cat) == 1) else cat
            handles.append(
                Line2D(
                    [0],
                    [0],
                    marker=marker,
                    color="w",
                    label=label,
                    markerfacecolor=color,
                    markeredgecolor="#222222",
                    markersize=9.5,
                )
            )

        ax.set_aspect("equal")
        ax.autoscale_view()
        add_map_background(ax, background=background, crs=resolved_crs, config=cfg)
        ax.set_xlabel("")
        ax.set_ylabel("")
        ax.set_xticks([])
        ax.set_yticks([])
        for spine in ax.spines.values():
            spine.set_edgecolor(cfg.theme.spine_color)
            spine.set_linewidth(0.8)

        # North arrow (top-right)
        if show_north_arrow:
            ax.annotate(
                "N",
                xy=(0.95, 0.95),
                xytext=(0.95, 0.87),
                xycoords="axes fraction",
                textcoords="axes fraction",
                ha="center",
                va="center",
                fontsize=11,
                fontweight="bold",
                color=cfg.theme.text_color,
                arrowprops={
                    "arrowstyle": "-|>",
                    "color": cfg.theme.text_color,
                    "lw": 1.6,
                },
            )

        # Metric scale bar (bottom-left) when projected in metres (e.g., EPSG:2193)
        if show_scale_bar and str(resolved_crs).upper() not in {"EPSG:4326", "4326", "WGS84"}:
            xmin, xmax = ax.get_xlim()
            ymin, ymax = ax.get_ylim()
            width_m = xmax - xmin
            if width_m > 0:
                target_km = max(1, round((width_m * 0.2) / 1000.0 / 5.0) * 5) or 1
                bar_m = target_km * 1000.0
                x0 = xmin + width_m * 0.05
                y0 = ymin + (ymax - ymin) * 0.05
                ax.plot([x0, x0 + bar_m], [y0, y0], color=cfg.theme.text_color, lw=2.5, zorder=6)
                ax.text(
                    x0 + bar_m / 2.0,
                    y0 + (ymax - ymin) * 0.015,
                    f"{target_km} km",
                    ha="center",
                    va="bottom",
                    fontsize=cfg.theme.caption_size,
                    color=cfg.theme.text_color,
                    fontweight="bold",
                    zorder=6,
                )

        ax.legend(
            handles=handles,
            title=legend_title or default_legend,
            loc="lower right",
            frameon=True,
            facecolor=cfg.theme.background_color,
            edgecolor=cfg.theme.spine_color,
            fontsize=cfg.theme.legend_size,
            title_fontsize=cfg.theme.legend_size,
        )

        if title:
            ax.set_title(
                title if not subtitle else f"{title}\n{subtitle}",
                fontsize=cfg.theme.title_size,
                fontweight=cfg.theme.title_weight,
                color=cfg.theme.text_color,
                pad=12,
            )

    return fig, ax


@counts_results
def publication_map(
    fmu_polygons: Any,
    *,
    context_polygons: Any = None,
    rivers: Any = None,
    towns: pd.DataFrame | None = None,
    sites_df: pd.DataFrame | None = None,
    mode: str = "state",
    fmu_name_col: str | None = None,
    highlight_fmu: str | None = None,
    site_category_col: str | None = None,
    x_col: str | None = None,
    y_col: str | None = None,
    town_name_col: str = "Name",
    town_x_col: str | None = None,
    town_y_col: str | None = None,
    crs: str | int | None = None,
    context_color: str = "#2b3d4f",
    fmu_facecolor: str = "#ffffff",
    highlight_color: str = "#e6f5fa",
    fmu_edgecolor: str = "#263742",
    river_color: str = "#9ecae1",
    town_color: str = "#e74c3c",
    ocean_color: str = "#ffffff",
    palette: dict[str, str] | None = None,
    title: str | None = None,
    subtitle: str | None = None,
    legend_title: str | None = None,
    show_north_arrow: bool = True,
    show_scale_bar: bool = True,
    marker_size: float = 95.0,
    figsize: tuple[float, float] | None = None,
    ax: Any = None,
    background: str | Path | None = None,
    config: str | Path | Config | None = None,
) -> tuple[Any, Any]:
    """Create a styled editorial/publication static map with high-contrast regional context.

    Follows the clean Horizons print cartographic style: deep slate neighbouring landmass
    (``context_polygons``), crisp white FMU polygons with dark slate outlines, optional
    pale-blue river network, red town dots with haloed bold labels, and optional site
    monitoring markers (state grades or trend arrows).

    Args:
        background: Land / coastline / region background drawn under the map:
            ``"nz"`` (bundled New Zealand outline), ``"none"`` or a polygon file.
            Defaults to ``config.theme.map_background``.

    Returns:
        Tuple of ``(fig, ax)``.
    """
    try:
        import geopandas as gpd
    except ImportError as exc:
        raise ImportError(
            'Publication maps require geopandas. Install with: pip install "stplot[geo]"'
        ) from exc

    import matplotlib.patheffects as pe
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    from stplot.theme.mpl import mpl_theme
    from stplot.transform.filters import derive_trend_direction_3level

    cfg = ensure_config(config)
    resolved_crs = crs if crs is not None else cfg.columns.get("crs", "EPSG:2193")
    resolved_x = resolve_column(x_col, cfg, "x")
    resolved_y = resolve_column(y_col, cfg, "y")

    def _load_gdf(src: Any) -> Any:
        if isinstance(src, (str, Path)):
            return read_spatial(src, crs=resolved_crs, config=cfg)
        if getattr(src, "crs", None) is not None:
            return src.to_crs(resolved_crs)
        return src.set_crs(resolved_crs)

    fmu_gdf = _load_gdf(fmu_polygons)
    minx, miny, maxx, maxy = fmu_gdf.total_bounds
    pad_x = (maxx - minx) * 0.14
    pad_y = (maxy - miny) * 0.08

    with mpl_theme(cfg):
        if ax is None:
            fig, ax = plt.subplots(figsize=figsize or (8.2, 9.2))
        else:
            fig = ax.figure

        ax.set_facecolor(ocean_color)

        # 1. Surrounding neighbouring regions in deep slate navy
        if context_polygons is not None:
            ctx_gdf = _load_gdf(context_polygons)
            ctx_gdf.plot(
                ax=ax,
                facecolor=context_color,
                edgecolor="#3d5166",
                linewidth=0.5,
                zorder=1,
            )

        # 2. Target FMU polygons in crisp white with dark slate boundaries
        fmu_gdf.plot(
            ax=ax,
            facecolor=fmu_facecolor,
            edgecolor=fmu_edgecolor,
            linewidth=1.6,
            zorder=2,
        )
        if highlight_fmu and fmu_name_col and fmu_name_col in fmu_gdf.columns:
            hl = fmu_gdf[fmu_gdf[fmu_name_col].astype(str) == str(highlight_fmu)]
            if len(hl) > 0:
                hl.plot(
                    ax=ax,
                    facecolor=highlight_color,
                    edgecolor=fmu_edgecolor,
                    linewidth=2.0,
                    zorder=2.5,
                )

        # 3. Optional delicate river network
        if rivers is not None:
            riv_gdf = _load_gdf(rivers)
            riv_gdf.plot(ax=ax, color=river_color, linewidth=0.8, alpha=0.9, zorder=3)

        # 4. Optional reference towns with coral dots and crisp white-haloed labels
        if towns is not None and not towns.empty:
            tx = town_x_col or resolved_x
            ty = town_y_col or resolved_y
            validate_columns(towns, [town_name_col, tx, ty], context="publication_map(towns)")
            ax.scatter(
                towns[tx],
                towns[ty],
                s=32,
                color=town_color,
                edgecolors="none",
                zorder=5,
            )
            label_offset = (maxy - miny) * 0.014
            for _, trow in towns.iterrows():
                ax.text(
                    float(trow[tx]),
                    float(trow[ty]) + label_offset,
                    str(trow[town_name_col]),
                    ha="center",
                    va="bottom",
                    fontsize=cfg.theme.tick_size - 0.8,
                    fontweight="bold",
                    color="#1a252f",
                    path_effects=[pe.withStroke(linewidth=2.8, foreground="#ffffff")],
                    zorder=6,
                )

        # 5. Optional monitoring sites overlay (state or trend)
        handles: list[Line2D] = []
        default_legend = "NOF Grade"
        if sites_df is not None and not sites_df.empty:
            work = sites_df.copy()
            if mode == "trend":
                if site_category_col is not None:
                    cat_col = site_category_col
                elif (
                    cfg.columns.get("trend_confidence") in work.columns
                    or cfg.columns.get("trend_category") in work.columns
                ):
                    work = derive_trend_direction_3level(
                        work, out_col="_stplot_trend_dir", config=cfg
                    )
                    cat_col = "_stplot_trend_dir"
                else:
                    cat_col = resolve_column(None, cfg, "trend_direction")
                pal_key, ord_key, default_legend = (
                    "trend_directions",
                    "trend_directions",
                    "Trend Direction",
                )
            else:
                cat_col = resolve_column(site_category_col, cfg, "state_band")
                pal_key, ord_key, default_legend = "state_bands", "state_bands", "NOF Grade"

            validate_columns(work, [resolved_x, resolved_y, cat_col], context="publication_map")
            work = work.dropna(subset=[resolved_x, resolved_y, cat_col])
            resolved_pal = resolve_palette(palette, cfg, pal_key)
            resolved_ord = resolve_category_order(None, cfg, ord_key)

            pts = gpd.GeoDataFrame(
                work,
                geometry=gpd.points_from_xy(work[resolved_x], work[resolved_y]),
                crs=resolved_crs,
            )
            present = set(pts[cat_col].astype(str).unique())
            display_cats = [c for c in resolved_ord if c in present] + [
                c for c in sorted(present) if c not in resolved_ord
            ]
            marker_map = {"Improving": "^", "Indeterminate": "o", "Degrading": "v"}

            for cat in display_cats:
                sub = pts[pts[cat_col].astype(str) == cat]
                color = resolved_pal.get(cat, "#999999")
                marker = marker_map.get(cat, "o") if mode == "trend" else "o"
                sub.plot(
                    ax=ax,
                    color=color,
                    edgecolor="#1a252f",
                    linewidth=0.9,
                    marker=marker,
                    markersize=marker_size,
                    zorder=7,
                )
                lbl = f"Grade {cat}" if (mode == "state" and len(cat) == 1) else cat
                handles.append(
                    Line2D(
                        [0],
                        [0],
                        marker=marker,
                        color="w",
                        label=lbl,
                        markerfacecolor=color,
                        markeredgecolor="#1a252f",
                        markersize=9.0,
                    )
                )

        ax.set_xlim(minx - pad_x, maxx + pad_x)
        ax.set_ylim(miny - pad_y, maxy + pad_y)
        ax.set_aspect("equal")
        if context_polygons is None:
            add_map_background(ax, background=background, crs=resolved_crs, config=cfg)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_xlabel("")
        ax.set_ylabel("")
        for spine in ax.spines.values():
            spine.set_visible(False)

        if show_north_arrow:
            ax.annotate(
                "N",
                xy=(0.94, 0.96),
                xytext=(0.94, 0.89),
                xycoords="axes fraction",
                textcoords="axes fraction",
                ha="center",
                va="center",
                fontsize=10.5,
                fontweight="bold",
                color="#1a252f",
                path_effects=[pe.withStroke(linewidth=2.5, foreground="#ffffff")],
                arrowprops={"arrowstyle": "-|>", "color": "#1a252f", "lw": 1.6},
                zorder=8,
            )

        if show_scale_bar and str(resolved_crs).upper() not in {"EPSG:4326", "4326", "WGS84"}:
            xmin_v, xmax_v = ax.get_xlim()
            ymin_v, ymax_v = ax.get_ylim()
            width_m = xmax_v - xmin_v
            if width_m > 0:
                target_km = max(1, round((width_m * 0.18) / 1000.0 / 5.0) * 5) or 1
                bar_m = target_km * 1000.0
                x0 = xmin_v + width_m * 0.04
                y0 = ymin_v + (ymax_v - ymin_v) * 0.04
                ax.plot(
                    [x0, x0 + bar_m],
                    [y0, y0],
                    color="#1a252f",
                    lw=2.6,
                    path_effects=[pe.withStroke(linewidth=4.5, foreground="#ffffff")],
                    zorder=8,
                )
                ax.text(
                    x0 + bar_m / 2.0,
                    y0 + (ymax_v - ymin_v) * 0.015,
                    f"{target_km} km",
                    ha="center",
                    va="bottom",
                    fontsize=cfg.theme.caption_size,
                    fontweight="bold",
                    color="#1a252f",
                    path_effects=[pe.withStroke(linewidth=2.5, foreground="#ffffff")],
                    zorder=8,
                )

        if handles:
            ax.legend(
                handles=handles,
                title=legend_title or default_legend,
                loc="lower left",
                bbox_to_anchor=(1.02, 0.0),
                frameon=True,
                facecolor="#ffffff",
                edgecolor=cfg.theme.spine_color,
                fontsize=cfg.theme.legend_size,
                title_fontsize=cfg.theme.legend_size,
            )

        if title:
            ax.set_title(
                title if not subtitle else f"{title}\n{subtitle}",
                fontsize=cfg.theme.title_size,
                fontweight=cfg.theme.title_weight,
                color=cfg.theme.text_color,
                pad=10,
            )

    return fig, ax


def _load_boundary_for_plotly(
    boundary: Any,
    *,
    boundary_filter_col: str | None,
    boundary_filter_value: str | None,
    target_crs: str | int | None,
    cfg: Config,
) -> Any:
    """Resolve optional boundary GeoDataFrame / path / GeoJSON dict for Plotly maps."""
    if boundary is None:
        return None
    if isinstance(boundary, dict) and boundary.get("type") == "FeatureCollection":
        return boundary
    gdf = boundary if hasattr(boundary, "geometry") else read_spatial(boundary, config=cfg)
    if boundary_filter_col and boundary_filter_value is not None:
        gdf = gdf[gdf[boundary_filter_col].astype(str) == str(boundary_filter_value)]
    if target_crs is not None and getattr(gdf, "crs", None) is not None:
        gdf = gdf.to_crs(target_crs)
    return gdf


def _add_offline_polygons(fig: Any, go: Any, gdf: Any) -> None:
    """Draw polygon outlines as plain Plotly Scatter traces for offline basemap=False maps."""
    if gdf is None or not hasattr(gdf, "geometry"):
        return
    xs: list[float | None] = []
    ys: list[float | None] = []
    for geom in gdf.geometry:
        if geom is None or geom.is_empty:
            continue
        polys = [geom] if geom.geom_type == "Polygon" else list(getattr(geom, "geoms", []))
        for poly in polys:
            if not hasattr(poly, "exterior"):
                continue
            coords = list(poly.exterior.coords)
            xs.extend([c[0] for c in coords] + [None])
            ys.extend([c[1] for c in coords] + [None])
    if xs:
        fig.add_trace(
            go.Scatter(
                x=xs,
                y=ys,
                mode="lines",
                fill="toself",
                fillcolor="rgba(236, 240, 241, 0.55)",
                line={"color": "#444444", "width": 1.2},
                hoverinfo="skip",
                showlegend=False,
                name="Boundary",
            )
        )


@counts_results
def fmu_state_map_plotly(
    df: pd.DataFrame,
    *,
    site_col: str | None = None,
    band_col: str | None = None,
    x_col: str | None = None,
    y_col: str | None = None,
    value_col: str | None = None,
    crs: str | int | None = None,
    boundary: Any = None,
    boundary_filter_col: str | None = None,
    boundary_filter_value: str | None = None,
    palette: dict[str, str] | None = None,
    band_order: list[str] | None = None,
    basemap: bool = True,
    map_style: str = "carto-positron",
    marker_size: int = 12,
    zoom: float = 7.5,
    title: str | None = None,
    legend_title: str = "State Band",
    height: int = 580,
    config: str | Path | Config | None = None,
) -> Any:
    """Create an interactive Plotly map of monitoring sites colored by state band.

    Uses MapLibre GL (``go.Scattermap``) with a CORS-friendly light basemap by default
    so charts can also be captured cleanly to PNG via ``Plotly.toImage``, or draws
    projected polygon + site traces when ``basemap=False`` (100% offline-safe).

    Required columns (resolved via ``config.columns`` unless explicitly overridden):
        - ``site_col`` (default key: ``"site_id"``)
        - ``band_col`` (default key: ``"state_band"``)
        - ``x_col`` (default key: ``"x"``)
        - ``y_col`` (default key: ``"y"``)

    Returns:
        ``plotly.graph_objects.Figure`` instance.
    """
    try:
        import json as _json

        import plotly.graph_objects as go
    except ImportError as exc:
        raise ImportError(
            "Interactive Plotly maps require plotly. "
            'Install with: pip install "stplot[interactive]"'
        ) from exc

    from stplot.theme.plotly import build_plotly_template

    cfg = ensure_config(config)
    resolved_site = resolve_column(site_col, cfg, "site_id")
    resolved_band = resolve_column(band_col, cfg, "state_band")
    resolved_x = resolve_column(x_col, cfg, "x")
    resolved_y = resolve_column(y_col, cfg, "y")
    resolved_val = value_col or cfg.columns.get("value")
    resolved_crs = crs if crs is not None else cfg.columns.get("crs", "EPSG:2193")

    validate_columns(
        df,
        [resolved_site, resolved_band, resolved_x, resolved_y],
        context="fmu_state_map_plotly",
    )

    work = df.copy().dropna(subset=[resolved_x, resolved_y, resolved_band])
    pal = resolve_palette(palette, cfg, "state_bands")
    order = resolve_category_order(band_order, cfg, "state_bands")
    present = list(dict.fromkeys(work[resolved_band].astype(str).tolist()))
    ordered_bands = [b for b in order if b in present] + [b for b in present if b not in order]

    fig = go.Figure()
    if basemap:
        lon, lat = _to_wgs84(work[resolved_x], work[resolved_y], resolved_crs)
        work["_lon"] = lon
        work["_lat"] = lat
        scatter_cls = getattr(go, "Scattermap", None)
        is_new_map = scatter_cls is not None
        if scatter_cls is None:
            scatter_cls = go.Scattermapbox

        for band in ordered_bands:
            sub = work[work[resolved_band].astype(str) == band]
            hover_texts = []
            for _, row in sub.iterrows():
                txt = f"<b>{row[resolved_site]}</b><br>{legend_title}: {band}"
                if resolved_val and resolved_val in sub.columns and pd.notna(row[resolved_val]):
                    txt += f"<br>{resolved_val}: {row[resolved_val]}"
                hover_texts.append(txt)
            fig.add_trace(
                scatter_cls(
                    lat=sub["_lat"],
                    lon=sub["_lon"],
                    mode="markers",
                    name=str(band),
                    marker={"size": marker_size, "color": pal.get(str(band), "#666666")},
                    text=hover_texts,
                    hovertemplate="%{text}<extra></extra>",
                )
            )

        center = {
            "lat": float(work["_lat"].mean()) if len(work) else -40.35,
            "lon": float(work["_lon"].mean()) if len(work) else 175.6,
        }
        layers = []
        bnd = _load_boundary_for_plotly(
            boundary,
            boundary_filter_col=boundary_filter_col,
            boundary_filter_value=boundary_filter_value,
            target_crs="EPSG:4326",
            cfg=cfg,
        )
        if bnd is not None:
            geojson_obj = bnd if isinstance(bnd, dict) else _json.loads(bnd.to_json())
            layers.append(
                {
                    "sourcetype": "geojson",
                    "source": geojson_obj,
                    "type": "line",
                    "color": "#222222",
                    "line": {"width": 1.6},
                }
            )

        map_cfg = {"style": map_style, "center": center, "zoom": zoom}
        if layers:
            map_cfg["layers"] = layers
        layout_key = "map" if is_new_map else "mapbox"
        fig.update_layout(
            template=build_plotly_template(cfg),
            title=title,
            height=height,
            legend={"title": {"text": legend_title}},
            margin={"l": 10, "r": 10, "t": 48 if title else 12, "b": 10},
            **{layout_key: map_cfg},
        )
    else:
        bnd = _load_boundary_for_plotly(
            boundary,
            boundary_filter_col=boundary_filter_col,
            boundary_filter_value=boundary_filter_value,
            target_crs=resolved_crs,
            cfg=cfg,
        )
        _add_offline_polygons(fig, go, bnd)
        for band in ordered_bands:
            sub = work[work[resolved_band].astype(str) == band]
            fig.add_trace(
                go.Scatter(
                    x=sub[resolved_x],
                    y=sub[resolved_y],
                    mode="markers",
                    name=str(band),
                    marker={
                        "size": marker_size,
                        "color": pal.get(str(band), "#666666"),
                        "line": {"color": "#222222", "width": 1.0},
                    },
                    text=sub[resolved_site],
                    hovertemplate=f"<b>%{{text}}</b><br>{legend_title}: {band}<extra></extra>",
                )
            )
        fig.update_layout(
            template=build_plotly_template(cfg),
            title=title,
            height=height,
            legend={"title": {"text": legend_title}},
            xaxis={"visible": False},
            yaxis={"visible": False, "scaleanchor": "x", "scaleratio": 1},
            margin={"l": 10, "r": 10, "t": 48 if title else 12, "b": 10},
        )

    return fig


@counts_results
def state_trend_map_plotly(
    df: pd.DataFrame,
    *,
    site_col: str | None = None,
    band_col: str | None = None,
    trend_col: str | None = None,
    x_col: str | None = None,
    y_col: str | None = None,
    crs: str | int | None = None,
    boundary: Any = None,
    boundary_filter_col: str | None = None,
    boundary_filter_value: str | None = None,
    palette: dict[str, str] | None = None,
    band_order: list[str] | None = None,
    auto_derive_direction: bool = True,
    basemap: bool = True,
    map_style: str = "carto-positron",
    marker_size: int = 13,
    zoom: float = 7.5,
    title: str | None = "State & Trend Interactive Map",
    height: int = 580,
    config: str | Path | Config | None = None,
) -> Any:
    """Create an interactive Plotly map encoding State grade (color) and Trend direction.

    Required columns (resolved via ``config.columns`` unless explicitly overridden):
        - ``site_col`` (default key: ``"site_id"``)
        - ``band_col`` (default key: ``"state_band"``)
        - ``trend_col`` (default key: ``"trend_confidence"``)
        - ``x_col`` (default key: ``"x"``)
        - ``y_col`` (default key: ``"y"``)

    Returns:
        ``plotly.graph_objects.Figure`` instance.
    """
    try:
        import json as _json

        import plotly.graph_objects as go
    except ImportError as exc:
        raise ImportError(
            "Interactive Plotly maps require plotly. "
            'Install with: pip install "stplot[interactive]"'
        ) from exc

    from stplot.theme.plotly import build_plotly_template
    from stplot.transform import derive_trend_direction_3level

    cfg = ensure_config(config)
    resolved_site = resolve_column(site_col, cfg, "site_id")
    resolved_band = resolve_column(band_col, cfg, "state_band")
    resolved_trend = resolve_column(trend_col, cfg, "trend_confidence")
    resolved_x = resolve_column(x_col, cfg, "x")
    resolved_y = resolve_column(y_col, cfg, "y")
    resolved_crs = crs if crs is not None else cfg.columns.get("crs", "EPSG:2193")

    validate_columns(
        df,
        [resolved_site, resolved_band, resolved_trend, resolved_x, resolved_y],
        context="state_trend_map_plotly",
    )

    work = df.copy().dropna(subset=[resolved_x, resolved_y, resolved_band])
    if auto_derive_direction:
        work = derive_trend_direction_3level(
            work, category_col=resolved_trend, out_col="_trend_3", config=cfg
        )
        t_col = "_trend_3"
    else:
        t_col = resolved_trend

    pal = resolve_palette(palette, cfg, "state_bands")
    order = resolve_category_order(band_order, cfg, "state_bands")
    present = list(dict.fromkeys(work[resolved_band].astype(str).tolist()))
    ordered_bands = [b for b in order if b in present] + [b for b in present if b not in order]
    trend_arrows = {
        "Improving": "▲ Improving",
        "Degrading": "▼ Degrading",
        "Indeterminate": "● Indeterminate",
    }
    size_map = {
        "Improving": marker_size + 3,
        "Degrading": marker_size + 3,
        "Indeterminate": marker_size - 2,
    }

    fig = go.Figure()
    if basemap:
        lon, lat = _to_wgs84(work[resolved_x], work[resolved_y], resolved_crs)
        work["_lon"] = lon
        work["_lat"] = lat
        scatter_cls = getattr(go, "Scattermap", None)
        is_new_map = scatter_cls is not None
        if scatter_cls is None:
            scatter_cls = go.Scattermapbox

        for band in ordered_bands:
            sub = work[work[resolved_band].astype(str) == band]
            sizes = [size_map.get(str(v), marker_size) for v in sub[t_col]]
            hover_texts = [
                f"<b>{r[resolved_site]}</b><br>State: {band}"
                f"<br>Trend: {trend_arrows.get(str(r[t_col]), str(r[t_col]))}"
                for _, r in sub.iterrows()
            ]
            fig.add_trace(
                scatter_cls(
                    lat=sub["_lat"],
                    lon=sub["_lon"],
                    mode="markers",
                    name=f"Grade {band}",
                    marker={"size": sizes, "color": pal.get(str(band), "#666666")},
                    text=hover_texts,
                    hovertemplate="%{text}<extra></extra>",
                )
            )

        center = {
            "lat": float(work["_lat"].mean()) if len(work) else -40.35,
            "lon": float(work["_lon"].mean()) if len(work) else 175.6,
        }
        layers = []
        bnd = _load_boundary_for_plotly(
            boundary,
            boundary_filter_col=boundary_filter_col,
            boundary_filter_value=boundary_filter_value,
            target_crs="EPSG:4326",
            cfg=cfg,
        )
        if bnd is not None:
            geojson_obj = bnd if isinstance(bnd, dict) else _json.loads(bnd.to_json())
            layers.append(
                {
                    "sourcetype": "geojson",
                    "source": geojson_obj,
                    "type": "line",
                    "color": "#222222",
                    "line": {"width": 1.6},
                }
            )
        map_cfg = {"style": map_style, "center": center, "zoom": zoom}
        if layers:
            map_cfg["layers"] = layers
        layout_key = "map" if is_new_map else "mapbox"
        fig.update_layout(
            template=build_plotly_template(cfg),
            title=title,
            height=height,
            legend={"title": {"text": "State Band"}},
            margin={"l": 10, "r": 10, "t": 48 if title else 12, "b": 10},
            **{layout_key: map_cfg},
        )
    else:
        bnd = _load_boundary_for_plotly(
            boundary,
            boundary_filter_col=boundary_filter_col,
            boundary_filter_value=boundary_filter_value,
            target_crs=resolved_crs,
            cfg=cfg,
        )
        _add_offline_polygons(fig, go, bnd)
        symbol_map = {
            "Improving": "triangle-up",
            "Degrading": "triangle-down",
            "Indeterminate": "circle",
        }
        for band in ordered_bands:
            sub = work[work[resolved_band].astype(str) == band]
            symbols = [symbol_map.get(str(v), "circle") for v in sub[t_col]]
            hover_texts = [
                f"<b>{r[resolved_site]}</b><br>State: {band}"
                f"<br>Trend: {trend_arrows.get(str(r[t_col]), str(r[t_col]))}"
                for _, r in sub.iterrows()
            ]
            fig.add_trace(
                go.Scatter(
                    x=sub[resolved_x],
                    y=sub[resolved_y],
                    mode="markers",
                    name=f"Grade {band}",
                    marker={
                        "size": marker_size,
                        "symbol": symbols,
                        "color": pal.get(str(band), "#666666"),
                        "line": {"color": "#222222", "width": 1.0},
                    },
                    text=hover_texts,
                    hovertemplate="%{text}<extra></extra>",
                )
            )
        fig.update_layout(
            template=build_plotly_template(cfg),
            title=title,
            height=height,
            legend={"title": {"text": "State Band"}},
            xaxis={"visible": False},
            yaxis={"visible": False, "scaleanchor": "x", "scaleratio": 1},
            margin={"l": 10, "r": 10, "t": 48 if title else 12, "b": 10},
        )

    return fig
