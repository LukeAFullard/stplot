"""Pure DataFrame preprocessing, spatial zone assignment, pairing, and grouping helpers."""

from stplot.transform.categories import order_categories
from stplot.transform.columns import apply_display_labels, standardize_columns, validate_columns
from stplot.transform.filters import (
    build_fmu_vs_region_table,
    derive_pass_fail,
    derive_trend_direction_3level,
    filter_sites,
    split_by_site_group,
)
from stplot.transform.merge import combine_period_dataframes, merge_state_and_trends
from stplot.transform.pairing import pair_upstream_downstream
from stplot.transform.qa import AuditReport, audit_results_data, split_full_and_preliminary
from stplot.transform.summaries import (
    TREND_LIKELIHOOD_LEVELS,
    build_attribute_band_table,
    build_grade_transition_matrix,
    build_monitoring_coverage,
    build_trend_likelihood_table,
    normalize_trend_likelihood,
    summarise_pass_rate,
)
from stplot.transform.tables import (
    build_data_sufficiency_table,
    build_exceedance_watchlist_table,
    build_grade_change_table,
    build_indicator_coverage_table,
    build_network_summary_table,
    build_site_master_table,
    build_top_movers_table,
    select_top_bottom_sites,
)
from stplot.transform.zones import (
    assign_zones,
    assign_zones_spatial,
    override_site_zones,
    summarise_by_group,
)

__all__ = [
    "summarise_pass_rate",
    "normalize_trend_likelihood",
    "build_trend_likelihood_table",
    "build_monitoring_coverage",
    "build_grade_transition_matrix",
    "build_attribute_band_table",
    "TREND_LIKELIHOOD_LEVELS",
    "AuditReport",
    "apply_display_labels",
    "assign_zones",
    "assign_zones_spatial",
    "audit_results_data",
    "build_data_sufficiency_table",
    "build_exceedance_watchlist_table",
    "build_fmu_vs_region_table",
    "build_grade_change_table",
    "build_indicator_coverage_table",
    "build_network_summary_table",
    "build_site_master_table",
    "build_top_movers_table",
    "combine_period_dataframes",
    "derive_pass_fail",
    "derive_trend_direction_3level",
    "filter_sites",
    "merge_state_and_trends",
    "order_categories",
    "override_site_zones",
    "pair_upstream_downstream",
    "select_top_bottom_sites",
    "split_by_site_group",
    "split_full_and_preliminary",
    "standardize_columns",
    "summarise_by_group",
    "validate_columns",
]
