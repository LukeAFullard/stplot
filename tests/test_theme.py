"""Tests for stplot.theme adapters."""

from __future__ import annotations

import matplotlib.pyplot as plt

from stplot.config import load_config
from stplot.theme import (
    build_legend_html,
    build_mpl_rcparams,
    build_plotly_template,
    get_folium_color_map,
    mpl_theme,
)


def test_mpl_theme_context_manager() -> None:
    cfg = load_config()
    params = build_mpl_rcparams(cfg)
    assert params["axes.titlesize"] == cfg.theme.title_size

    with mpl_theme(cfg):
        assert plt.rcParams["axes.titlesize"] == cfg.theme.title_size


def test_build_plotly_template() -> None:
    cfg = load_config()
    template = build_plotly_template(cfg)
    assert "layout" in template
    assert template["layout"]["title"]["font"]["size"] == cfg.theme.title_size
    assert template["layout"]["paper_bgcolor"] == cfg.theme.background_color


def test_folium_helpers() -> None:
    colors = get_folium_color_map("state_bands")
    assert "A" in colors
    html = build_legend_html("NOF Grade", colors, order=["A", "B", "C", "D"])
    assert "NOF Grade" in html
    assert colors["A"] in html
