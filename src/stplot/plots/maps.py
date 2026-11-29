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
from stplot.theme.folium import build_legend_html
from stplot.transform.columns import validate_columns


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
    config: str | Path | Config | None = None,
) -> tuple[Any, Any]:
    """Create a 300-DPI static publication map using GeoPandas and Matplotlib.

    Supports both ``mode="state"`` (grade-colored circles ``A``–``E``) and
    ``mode="trend"`` (upward ``▲`` Improving, circle ``●`` Indeterminate, downward ``▼``
    Degrading) with optional boundary polygon overlay, north arrow, and km scale bar.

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
