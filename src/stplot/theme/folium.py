"""Folium color-mapping and HTML legend helpers."""

from __future__ import annotations

from html import escape
from pathlib import Path

from stplot.config import Config, ensure_config, resolve_palette


def get_folium_color_map(
    palette_key: str = "state_bands",
    *,
    palette: dict[str, str] | None = None,
    config: str | Path | Config | None = None,
) -> dict[str, str]:
    """Return a category-to-hex color mapping for Folium layers."""
    cfg = ensure_config(config)
    return resolve_palette(palette, cfg, palette_key)


def build_legend_html(
    title: str,
    palette: dict[str, str],
    *,
    order: list[str] | None = None,
    config: str | Path | Config | None = None,
) -> str:
    """Build a theme-consistent HTML legend snippet for a Folium map.

    Args:
        title: Legend heading text.
        palette: Mapping of category labels to CSS/hex color strings.
        order: Optional display order for legend items. Defaults to ``palette`` key order.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        HTML string suitable for embedding via ``folium.Element`` / ``branca.element.MacroElement``.
    """
    cfg = ensure_config(config)
    t = cfg.theme
    keys = [k for k in order if k in palette] if order is not None else list(palette.keys())

    items_html = "\n".join(
        f'<div style="display:flex;align-items:center;margin:3px 0;">'
        f'<span style="display:inline-block;width:12px;height:12px;margin-right:6px;'
        f'background:{escape(palette[k])};border:1px solid {escape(t.spine_color)};"></span>'
        f"<span>{escape(str(k))}</span>"
        f"</div>"
        for k in keys
    )

    return (
        f'<div style="position:fixed;bottom:30px;left:30px;z-index:9999;'
        f"background:{escape(t.background_color)};color:{escape(t.text_color)};"
        f"font-family:{escape(t.font_family)},sans-serif;font-size:{int(t.legend_size)}px;"
        f'padding:10px 12px;border:1px solid {escape(t.spine_color)};border-radius:4px;'
        f'box-shadow:0 1px 4px rgba(0,0,0,0.15);">'
        f'<div style="font-weight:600;margin-bottom:6px;">{escape(title)}</div>'
        f"{items_html}"
        f"</div>"
    )
