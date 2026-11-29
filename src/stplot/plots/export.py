"""Unified figure and map export helpers across plotting backends."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from matplotlib.figure import Figure as MplFigure

from stplot.config import Config, ensure_config


def save_figure(
    fig: Any,
    path: str | Path,
    *,
    config: str | Path | Config | None = None,
    dpi: int | None = None,
    bbox_inches: str | None = None,
    transparent: bool | None = None,
    **kwargs: Any,
) -> Path:
    """Save a Matplotlib, Plotly, or Folium figure/map with consistent export settings.

    Automatically creates parent directories if they do not exist.

    Args:
        fig: Matplotlib ``Figure``, Plotly ``Figure``, or Folium ``Map``.
        path: Output file path (e.g., ``"outputs/state.png"``, ``"outputs/map.html"``).
        config: Optional Config object, preset name, or path to YAML/TOML config.
        dpi: DPI override for raster Matplotlib outputs. Defaults to ``config.export.dpi``.
        bbox_inches: Bounding box override for Matplotlib. Defaults to
            ``config.export.bbox_inches``.
        transparent: Transparency override for Matplotlib. Defaults to
            ``config.export.transparent``.
        **kwargs: Additional keyword arguments forwarded to the backend's save method.

    Returns:
        Resolved :class:`pathlib.Path` to the written file.

    Raises:
        TypeError: If ``fig`` is not a recognized figure or map object.
    """
    cfg = ensure_config(config)
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if isinstance(fig, MplFigure):
        fig.savefig(
            out_path,
            dpi=dpi if dpi is not None else cfg.export.dpi,
            bbox_inches=bbox_inches if bbox_inches is not None else cfg.export.bbox_inches,
            transparent=transparent if transparent is not None else cfg.export.transparent,
            **kwargs,
        )
        return out_path

    # Plotly Figure detection without requiring plotly at import time
    if hasattr(fig, "write_html") and hasattr(fig, "write_image"):
        if out_path.suffix.lower() == ".html":
            fig.write_html(str(out_path), **kwargs)
        else:
            fig.write_image(str(out_path), **kwargs)
        return out_path

    # Folium Map detection without requiring folium at import time
    if hasattr(fig, "save") and hasattr(fig, "get_root"):
        fig.save(str(out_path), **kwargs)
        return out_path

    raise TypeError(
        f"Unsupported figure type '{type(fig).__name__}'. "
        "Expected a Matplotlib Figure, Plotly Figure, or Folium Map."
    )
