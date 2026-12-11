"""Shared visual theme adapters for Matplotlib, Seaborn, Plotly, and Folium."""

from stplot.theme.colors import (
    WATER_BODY_MARKERS,
    category_hatches,
    contrast_ratio,
    contrast_text_color,
    relative_luminance,
    tint_color,
)
from stplot.theme.folium import build_legend_html, get_folium_color_map
from stplot.theme.mpl import (
    HEADER_HEIGHT_IN,
    REPORT_FIGURE_WIDTH_IN,
    apply_mpl_theme,
    build_mpl_rcparams,
    figure_header,
    format_log_axis,
    format_log_value,
    mpl_theme,
    style_axes,
)
from stplot.theme.plotly import build_plotly_log_axis, build_plotly_template

__all__ = [
    "HEADER_HEIGHT_IN",
    "REPORT_FIGURE_WIDTH_IN",
    "WATER_BODY_MARKERS",
    "apply_mpl_theme",
    "build_legend_html",
    "build_mpl_rcparams",
    "build_plotly_log_axis",
    "build_plotly_template",
    "category_hatches",
    "contrast_ratio",
    "contrast_text_color",
    "figure_header",
    "format_log_axis",
    "format_log_value",
    "get_folium_color_map",
    "mpl_theme",
    "relative_luminance",
    "style_axes",
    "tint_color",
]
