"""Templated visualization, map, infographic, summary table, and export helpers."""

from stplot.plots.annotations import (
    add_callout,
    add_reference_band,
    add_reference_line,
    add_source_note,
    relabel,
)
from stplot.plots.background import add_map_background, nz_regions
from stplot.plots.barbell import barbell_plot, multi_node_barbell, slopegraph
from stplot.plots.batch import batch_export_by_group, slugify
from stplot.plots.choropleth import fmu_choropleth_map, small_multiple_maps
from stplot.plots.compliance import (
    compliance_period_dots,
    criteria_failure_ranking,
    criteria_met_bars,
    criteria_met_donuts,
    longitudinal_profile_plot,
    one_plan_fmu_card,
    site_compliance_map,
    site_network_map,
    summary_stats_range_plot,
)
from stplot.plots.compliance_plotly import (
    criteria_failure_ranking_plotly,
    site_compliance_map_plotly,
)
from stplot.plots.criteria import (
    criteria_ratio_plot,
    discharge_effect_chart,
    discharge_pair_dots,
    discharge_pair_matrix,
    result_limit_lollipop,
)
from stplot.plots.domains import (
    discharge_impact_card,
    domain_summary_strip,
    estuary_coastal_card,
    lake_health_card,
)
from stplot.plots.executive import (
    fmu_factsheet_panel,
    fmu_indicator_heatmap,
    grade_transition_sankey,
    kpi_summary_cards,
)
from stplot.plots.export import save_figure
from stplot.plots.facet import small_multiples
from stplot.plots.fmu_reports import FMU_FIGURES, export_one_plan_fmu_figures
from stplot.plots.infographics import (
    catchment_profile_infographic,
    catchment_report_card,
    regional_infographic_poster,
    site_report_card,
    target_gauge_strip,
    waffle_infographic,
)
from stplot.plots.lollipop import state_lollipop, trend_lollipop
from stplot.plots.maps import (
    fmu_state_map,
    fmu_state_map_plotly,
    publication_map,
    state_trend_map_plotly,
    static_fmu_map,
)
from stplot.plots.matrix import grade_matrix
from stplot.plots.one_plan import compliance_dot_matrix, pass_fail_bar, pass_fail_donuts
from stplot.plots.paired import (
    upstream_downstream_comparison,
    upstream_downstream_timeseries,
)
from stplot.plots.pictograms import fmu_icon_array_card, grade_shift_strip
from stplot.plots.scorecards import (
    beeswarm_nof_plot,
    bullet_scorecard,
    ecosystem_flower_plot,
    intervention_spotlight_card,
    rank_bump_chart,
    swim_season_calendar,
    top_bottom_sites_plot,
    water_quality_stripes,
)
from stplot.plots.state import (
    horizontal_proportion_bar,
    state_band_bar,
    state_distribution_plot,
)
from stplot.plots.state_trends import (
    state_trend_butterfly,
    state_trend_heatmap,
    state_trend_lollipop,
    state_trend_map,
    state_trend_risk_matrix,
    state_trend_sparktable,
)
from stplot.plots.tables import style_summary_table
from stplot.plots.thresholds import distance_to_threshold_plot
from stplot.plots.timeseries import (
    grade_summary_over_time,
    state_over_time,
    state_over_time_comparison,
    trend_timeseries,
)
from stplot.plots.transitions import grade_transition_heatmap, monitoring_coverage_heatmap
from stplot.plots.trend_detail import trend_forest_plot, trend_likelihood_bar
from stplot.plots.trends import state_trend_quadrant, trend_diverging_bar

__all__ = [
    "add_map_background",
    "nz_regions",
    "FMU_FIGURES",
    "export_one_plan_fmu_figures",
    "compliance_period_dots",
    "criteria_met_bars",
    "criteria_met_donuts",
    "criteria_failure_ranking",
    "criteria_failure_ranking_plotly",
    "site_compliance_map_plotly",
    "longitudinal_profile_plot",
    "one_plan_fmu_card",
    "site_compliance_map",
    "site_network_map",
    "summary_stats_range_plot",
    "add_callout",
    "add_reference_band",
    "add_reference_line",
    "add_source_note",
    "relabel",
    "criteria_ratio_plot",
    "discharge_effect_chart",
    "discharge_pair_dots",
    "discharge_pair_matrix",
    "fmu_choropleth_map",
    "small_multiple_maps",
    "fmu_icon_array_card",
    "grade_shift_strip",
    "distance_to_threshold_plot",
    "grade_transition_heatmap",
    "monitoring_coverage_heatmap",
    "trend_forest_plot",
    "trend_likelihood_bar",
    "barbell_plot",
    "batch_export_by_group",
    "beeswarm_nof_plot",
    "bullet_scorecard",
    "catchment_profile_infographic",
    "catchment_report_card",
    "compliance_dot_matrix",
    "discharge_impact_card",
    "domain_summary_strip",
    "ecosystem_flower_plot",
    "estuary_coastal_card",
    "fmu_factsheet_panel",
    "fmu_indicator_heatmap",
    "fmu_state_map",
    "fmu_state_map_plotly",
    "grade_matrix",
    "grade_summary_over_time",
    "grade_transition_sankey",
    "horizontal_proportion_bar",
    "intervention_spotlight_card",
    "kpi_summary_cards",
    "lake_health_card",
    "multi_node_barbell",
    "pass_fail_bar",
    "pass_fail_donuts",
    "publication_map",
    "rank_bump_chart",
    "regional_infographic_poster",
    "save_figure",
    "site_report_card",
    "small_multiples",
    "slopegraph",
    "slugify",
    "state_band_bar",
    "state_distribution_plot",
    "state_lollipop",
    "state_over_time",
    "state_over_time_comparison",
    "state_trend_butterfly",
    "state_trend_heatmap",
    "state_trend_lollipop",
    "state_trend_map",
    "state_trend_map_plotly",
    "state_trend_quadrant",
    "state_trend_risk_matrix",
    "state_trend_sparktable",
    "static_fmu_map",
    "style_summary_table",
    "swim_season_calendar",
    "target_gauge_strip",
    "top_bottom_sites_plot",
    "trend_diverging_bar",
    "trend_lollipop",
    "trend_timeseries",
    "upstream_downstream_comparison",
    "upstream_downstream_timeseries",
    "waffle_infographic",
    "water_quality_stripes",
    "result_limit_lollipop",
]
