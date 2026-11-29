"""Spatial data readers for local vector files and REST GeoJSON endpoints."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from stplot.config import Config, ensure_config


def _is_url(value: str) -> bool:
    return value.startswith(("http://", "https://"))


def read_spatial(
    source: str | Path,
    *,
    layer: str | None = None,
    crs: str | int | None = None,
    config: str | Path | Config | None = None,
    **kwargs: Any,
) -> Any:
    """Read a vector spatial dataset from a local file, REST GeoJSON URL, or config key.

    Args:
        source: One of:
            - A local path to a vector file (``.shp``, ``.gpkg``, ``.geojson``).
            - An HTTP/HTTPS URL returning GeoJSON (e.g., an ArcGIS REST FeatureServer query).
            - A named key in ``config.spatial_sources`` (e.g., ``"nz_regional_councils"`` or
              ``"horizons_fmu"``).
        layer: Optional layer name for multi-layer formats such as GeoPackage.
        crs: Optional target CRS (e.g., ``"EPSG:2193"`` or ``4326``) to reproject into.
        config: Optional Config object, preset name, or path to YAML/TOML config used to
            resolve named ``spatial_sources`` keys.
        **kwargs: Additional keyword arguments forwarded to ``geopandas.read_file``.

    Returns:
        ``geopandas.GeoDataFrame`` containing the loaded geometries and attributes.

    Raises:
        ImportError: If ``geopandas`` is not installed.
        FileNotFoundError: If ``source`` is a local file path that does not exist.
    """
    try:
        import geopandas as gpd
    except ImportError as exc:
        raise ImportError(
            'Spatial I/O requires geopandas. Install with: pip install "stplot[geo]"'
        ) from exc

    target: str | Path = source
    if isinstance(source, str) and not _is_url(source):
        cfg = ensure_config(config)
        if source in cfg.spatial_sources:
            target = cfg.spatial_sources[source]

    if isinstance(target, str) and _is_url(target):
        read_target: str | Path = target
    else:
        file_path = Path(target)
        if not file_path.exists():
            raise FileNotFoundError(f"Spatial file not found: {file_path}")
        read_target = file_path

    read_kwargs = dict(kwargs)
    if layer is not None:
        read_kwargs["layer"] = layer

    gdf = gpd.read_file(read_target, **read_kwargs)
    if crs is not None and gdf.crs is not None:
        gdf = gdf.to_crs(crs)
    return gdf
