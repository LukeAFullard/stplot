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
            'Reprojecting coordinates (e.g. NZTM EPSG:2193 -> WGS84) requires pyproj. '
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
            'font-weight:700;padding:6px 14px;border-radius:4px;'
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
