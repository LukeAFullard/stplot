"""Shared visual theme adapters for Matplotlib, Seaborn, Plotly, and Folium."""

from stplot.theme.folium import build_legend_html, get_folium_color_map
from stplot.theme.mpl import apply_mpl_theme, build_mpl_rcparams, mpl_theme, style_axes
from stplot.theme.plotly import build_plotly_template

__all__ = [
    "apply_mpl_theme",
    "build_legend_html",
    "build_mpl_rcparams",
    "build_plotly_template",
    "get_folium_color_map",
    "mpl_theme",
    "style_axes",
]
