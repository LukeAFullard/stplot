"""Styled summary tables for FMU vs Whole Region reporting."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from stplot.config import Config, ensure_config, resolve_palette


def _contrast_text_color(hex_color: str) -> str:
    """Return dark or white text color for legible contrast against ``hex_color``."""
    cleaned = hex_color.lstrip("#")
    if len(cleaned) != 6:
        return "#222222"
    r, g, b = int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16)
    luminance = 0.299 * r + 0.587 * g + 0.114 * b
    return "#111111" if luminance > 140 else "#ffffff"


def style_summary_table(
    table: pd.DataFrame,
    *,
    palette_key: str = "state_bands",
    palette: dict[str, str] | None = None,
    caption: str | None = None,
    index_name: str | None = None,
    config: str | Path | Config | None = None,
) -> Any:
    """Style an FMU vs Whole Region summary table with semantic column colors.

    Pairs with :func:`stplot.transform.build_fmu_vs_region_table` to produce color-coded
    tables suitable for notebooks, HTML dashboards, or downstream Word report assembly.

    Args:
        table: Summary DataFrame whose columns correspond to palette keys (e.g., ``A``–``E``
            or ``Improving`` / ``Indeterminate`` / ``Degrading``).
        palette_key: Key in ``config.palettes`` (default ``"state_bands"``).
        palette: Optional explicit category-to-hex color mapping override.
        caption: Optional table caption/title.
        index_name: Optional label displayed in the top-left corner cell.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        ``pandas.io.formats.style.Styler`` object.
    """
    cfg = ensure_config(config)
    resolved_palette = resolve_palette(palette, cfg, palette_key)

    work = table.copy()
    if index_name is not None:
        work.index.name = index_name

    def _style_column(col: pd.Series) -> list[str]:
        bg = resolved_palette.get(str(col.name), cfg.theme.background_color)
        fg = _contrast_text_color(bg)
        return [f"background-color: {bg}; color: {fg}; text-align: center;"] * len(col)

    styler = work.style.apply(_style_column, axis=0)

    header_styles: list[dict[str, Any]] = [
        {
            "selector": "table",
            "props": [
                ("border-collapse", "collapse"),
                ("font-family", f"{cfg.theme.font_family}, sans-serif"),
                ("font-size", f"{int(cfg.theme.label_size)}px"),
            ],
        },
        {
            "selector": "th, td",
            "props": [
                ("padding", "8px 14px"),
                ("border-bottom", f"1px solid {cfg.theme.spine_color}"),
            ],
        },
        {
            "selector": "th.row_heading, th.index_name",
            "props": [
                ("text-align", "left"),
                ("background-color", "#f7f7f7"),
                ("color", cfg.theme.text_color),
            ],
        },
    ]

    for idx, col_name in enumerate(work.columns):
        bg = resolved_palette.get(str(col_name), "#f0f0f0")
        fg = _contrast_text_color(bg)
        header_styles.append(
            {
                "selector": f"th.col_heading.level0.col{idx}",
                "props": [
                    ("background-color", bg),
                    ("color", fg),
                    ("font-weight", "bold"),
                    ("text-align", "center"),
                ],
            }
        )

    styler = styler.set_table_styles(header_styles)
    if caption:
        styler = styler.set_caption(caption)
    return styler
