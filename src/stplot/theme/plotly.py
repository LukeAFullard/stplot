"""Plotly theme template builder."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from stplot.config import Config, ensure_config


def build_plotly_template(config: str | Path | Config | None = None) -> dict[str, Any]:
    """Build a reusable Plotly template dictionary from ``config.theme``.

    The returned dictionary can be passed directly to ``fig.update_layout(template=...)``
    or registered with ``plotly.io.templates``.

    Args:
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Plotly template dictionary with a ``"layout"`` specification.
    """
    cfg = ensure_config(config)
    t = cfg.theme
    return {
        "layout": {
            "font": {
                "family": t.font_family,
                "size": t.label_size,
                "color": t.text_color,
            },
            "title": {
                "font": {
                    "family": t.font_family,
                    "size": t.title_size,
                    "color": t.text_color,
                },
                "x": 0.0,
                "xanchor": "left",
            },
            "paper_bgcolor": t.background_color,
            "plot_bgcolor": t.axes_facecolor,
            "xaxis": {
                "showgrid": t.show_grid,
                "gridcolor": t.grid_color,
                "gridwidth": t.grid_width,
                "linecolor": t.spine_color,
                "tickfont": {"size": t.tick_size, "color": t.text_color},
            },
            "yaxis": {
                "showgrid": t.show_grid,
                "gridcolor": t.grid_color,
                "gridwidth": t.grid_width,
                "linecolor": t.spine_color,
                "tickfont": {"size": t.tick_size, "color": t.text_color},
            },
            "legend": {
                "font": {"size": t.legend_size, "color": t.text_color},
            },
        }
    }
