"""Templated visualization, map, summary table, and export functions."""

from stplot.plots.export import save_figure
from stplot.plots.lollipop import state_lollipop, trend_lollipop
from stplot.plots.maps import fmu_state_map
from stplot.plots.one_plan import pass_fail_bar
from stplot.plots.paired import (
    upstream_downstream_comparison,
    upstream_downstream_timeseries,
)
from stplot.plots.state import state_band_bar
from stplot.plots.tables import style_summary_table

__all__ = [
    "fmu_state_map",
    "pass_fail_bar",
    "save_figure",
    "state_band_bar",
    "state_lollipop",
    "style_summary_table",
    "trend_lollipop",
    "upstream_downstream_comparison",
    "upstream_downstream_timeseries",
]
