"""Static-map background: land, sea, coastline and regional outlines.

The bundled ``nz`` background is Natural Earth 1:10m admin-1 (public domain), clipped to the
North and South Islands, simplified (~120 m) and stored in NZTM (EPSG:2193) so it draws
with matplotlib alone. Other CRSs are reprojected with ``pyproj`` when it is installed.
"""

from __future__ import annotations

import json
import warnings
from functools import lru_cache
from importlib import resources
from pathlib import Path
from typing import Any

from matplotlib.axes import Axes
from matplotlib.collections import LineCollection, PolyCollection

from stplot.config import Config, ensure_config

NZ_SOURCE = "Natural Earth 1:10m admin-1 (public domain)"


@lru_cache(maxsize=1)
def _nz_data() -> dict[str, Any]:
    text = resources.files("stplot.resources").joinpath("nz_regions.json").read_text("utf-8")
    return json.loads(text)


def nz_regions() -> list[str]:
    """Names of the regions in the bundled New Zealand background."""
    return [r["name"] for r in _nz_data()["regions"]]


def _transformer(crs: Any) -> Any:
    """Return a function mapping NZTM (x, y) arrays to ``crs`` or None when not needed."""
    text = str(crs).upper().replace(" ", "")
    if text in {"EPSG:2193", "2193", "NZTM", "NZGD2000/NZTM2000"}:
        return None
    try:
        from pyproj import Transformer
    except ImportError:
        warnings.warn(
            f"Map background is stored in NZTM; reprojecting to {crs} needs pyproj "
            '(pip install "stplot[geo]"). Background skipped.',
            stacklevel=3,
        )
        return False
    tr = Transformer.from_crs("EPSG:2193", crs, always_xy=True)
    return lambda xs, ys: tr.transform(xs, ys)


def _project(rings: list[list[list[float]]], tf: Any) -> list[list[tuple[float, float]]]:
    if tf is None:
        return [[(p[0], p[1]) for p in r] for r in rings]
    out = []
    for r in rings:
        xs, ys = tf([p[0] for p in r], [p[1] for p in r])
        out.append(list(zip(xs, ys, strict=True)))
    return out


def _file_rings(path: str | Path, crs: Any, cfg: Config) -> list[list[tuple[float, float]]]:
    from stplot.io.spatial import read_spatial

    gdf = read_spatial(path, crs=crs, config=cfg)
    rings: list[list[tuple[float, float]]] = []
    for geom in gdf.geometry.dropna():
        polys = getattr(geom, "geoms", [geom])
        for p in polys:
            ext = getattr(p, "exterior", None)
            if ext is not None:
                rings.append(list(ext.coords))
    return rings


def add_map_background(
    ax: Axes,
    *,
    background: str | Path | None = None,
    crs: str | int | None = None,
    regions: bool = True,
    keep_extent: bool = True,
    config: str | Path | Config | None = None,
) -> Axes:
    """Draw land, sea, coastline and (optionally) region outlines under a static map.

    Call after the map's data has set the axis limits: the current extent is kept
    (``keep_extent=True``) so the background never zooms the map out to all of New Zealand.

    Args:
        ax: Matplotlib axes holding map data in ``crs`` coordinates.
        background: ``"nz"`` (bundled NZ coastline and regional council outlines),
            ``"none"`` or a polygon file path (needs ``stplot[geo]``). Defaults to
            ``config.theme.map_background``.
        crs: Coordinate reference system of the axes (default ``config.columns["crs"]``,
            else EPSG:2193 NZTM).
        regions: Draw regional council boundaries as well as the coastline.
        keep_extent: Restore the axis limits after drawing.
        config: Config object or path; colours come from ``theme.map_*``.

    Returns:
        The axes.
    """
    cfg = ensure_config(config)
    t = cfg.theme
    choice = background if background is not None else getattr(t, "map_background", "nz")
    if choice is None or str(choice).strip().lower() in {"", "none", "off", "false"}:
        return ax
    crs = crs if crs is not None else cfg.columns.get("crs", "EPSG:2193")
    xlim, ylim = ax.get_xlim(), ax.get_ylim()
    if str(choice).strip().lower() == "nz":
        tf = _transformer(crs)
        if tf is False:
            return ax
        data = _nz_data()
        land = _project(data["land"], tf)
        region_rings = (
            [ring for r in data["regions"] for ring in _project(r["rings"], tf)] if regions else []
        )
    else:
        land = _file_rings(choice, crs, cfg)
        region_rings = []
    ax.set_facecolor(t.map_sea_color)
    ax.add_collection(
        PolyCollection(
            land,
            facecolors=t.map_land_color,
            edgecolors="none",
            zorder=0,
        ),
        autolim=False,
    )
    if region_rings:
        ax.add_collection(
            LineCollection(region_rings, colors=t.map_region_color, linewidths=0.5, zorder=0.2),
            autolim=False,
        )
    ax.add_collection(
        LineCollection(land, colors=t.map_coast_color, linewidths=0.7, zorder=0.3),
        autolim=False,
    )
    if keep_extent:
        ax.set_xlim(xlim)
        ax.set_ylim(ylim)
    return ax


__all__ = ["NZ_SOURCE", "add_map_background", "nz_regions"]
