"""Templated visualization, map, summary table, and export functions."""

from stplot.plots.export import save_figure
from stplot.plots.lollipop import state_lollipop, trend_lollipop
from stplot.plots.maps import fmu_state_map
from stplot.plots.matrix import grade_matrix
from stplot.plots.one_plan import pass_fail_bar
from stplot.plots.paired import (
    upstream_downstream_comparison,
    upstream_downstream_timeseries,
)
from stplot.plots.state import state_band_bar
from stplot.plots.tables import style_summary_table
from stplot.plots.timeseries import grade_summary_over_time, trend_timeseries

__all__ = [
    "fmu_state_map",
    "grade_matrix",
    "grade_summary_over_time",
    "pass_fail_bar",
    "save_figure",
    "state_band_bar",
    "state_lollipop",
    "style_summary_table",
    "trend_lollipop",
    "trend_timeseries",
    "upstream_downstream_comparison",
    "upstream_downstream_timeseries",
]
