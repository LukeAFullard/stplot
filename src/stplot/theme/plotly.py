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
    extra: dict[str, Any] = {"colorway": list(t.color_cycle)} if t.color_cycle else {}
    return {
        "layout": {
            **extra,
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


def build_plotly_log_axis(
    values: Any = None,
    *,
    title: str | None = None,
    showgrid: bool = True,
    gridcolor: str | None = None,
    gridwidth: float | None = None,
    min_val: float | None = None,
    max_val: float | None = None,
) -> dict[str, Any]:
    """Build a Plotly log-axis layout dict with clean plain-number decade ticks.

    Avoids Plotly's awkward ``10k`` / ``2`` / ``5`` / ``1e-3`` log ticks by generating
    explicit ``tickvals`` and plain ``ticktext`` (e.g., ``0.001``, ``0.01``, ``0.1``,
    ``1``, ``10``, ``100``, ``1,000``). Adds ``2×`` and ``5×`` intermediate ticks when
    the data spans fewer than 2 orders of magnitude.
    """
    import math

    import numpy as np

    from stplot.theme.mpl import format_log_value

    cfg_axis: dict[str, Any] = {
        "type": "log",
        "showgrid": showgrid,
        "zeroline": False,
        "minor": {"ticks": "outside", "showgrid": False},
    }
    if title is not None:
        cfg_axis["title"] = title
    if gridcolor is not None:
        cfg_axis["gridcolor"] = gridcolor
    if gridwidth is not None:
        cfg_axis["gridwidth"] = gridwidth

    pos_vals: list[float] = []
    if values is not None:
        arr = np.asarray(values, dtype=float)
        arr = arr[np.isfinite(arr) & (arr > 0)]
        pos_vals.extend(arr.tolist())
    if min_val is not None and min_val > 0:
        pos_vals.append(float(min_val))
    if max_val is not None and max_val > 0:
        pos_vals.append(float(max_val))

    if pos_vals:
        lo = min(pos_vals)
        hi = max(pos_vals)
        d_lo = math.floor(math.log10(lo))
        d_hi = math.ceil(math.log10(hi))
        span = d_hi - d_lo
        subs = (1.0, 2.0, 5.0) if span <= 2 else (1.0,)
        tickvals: list[float] = []
        for exp in range(d_lo, d_hi + 1):
            base = 10.0**exp
            for s in subs:
                v = base * s
                if lo * 0.5 <= v <= hi * 2.0:
                    tickvals.append(v)
        if not tickvals:
            tickvals = [10.0**exp for exp in range(d_lo, d_hi + 1)]
        cfg_axis["tickmode"] = "array"
        cfg_axis["tickvals"] = tickvals
        cfg_axis["ticktext"] = [format_log_value(v) for v in tickvals]

    return cfg_axis
