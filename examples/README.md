# `stplot` Examples Gallery

Self-contained examples for every plot, map, infographic, summary table, QA helper, and report template in `stplot`. Each folder contains a runnable `example.py` using synthetic data, its generated output, and a `README.md` with the embedded preview.

For one picture of every chart with its function name, see the [Gallery](../docs/gallery.md).

## Contents
- [1. Regional Overview & Multi-Domain](#1-regional-overview--multi-domain)
- [2. Sub-Regional / FMU & Catchment](#2-sub-regional--fmu--catchment)
- [3. Site-Level & Domain Cards](#3-site-level--domain-cards)
- [4. Site Comparisons & Discharges](#4-site-comparisons--discharges)
- [5. Reports, HTML Companions & Data QA](#5-reports-html-companions--data-qa)

---

## 1. Regional Overview & Multi-Domain

| # | Example | Function | Backend | Docs & Plot |
|---|---|---|---|---|
| 01 | NPS-FM State Band Stacked Bar | `stplot.plots.state_band_bar` | `matplotlib` | [01_state_band_bar](01_state_band_bar/README.md) |
| 02 | Horizons One Plan Pass/Fail Bar | `stplot.plots.pass_fail_bar` | `matplotlib` | [02_pass_fail_bar](02_pass_fail_bar/README.md) |
| 07 | Interactive FMU State Map | `stplot.plots.fmu_state_map` | `folium` | [07_fmu_state_map](07_fmu_state_map/README.md) |
| 12 | Regional NOF Grade Summary Over Time | `stplot.plots.grade_summary_over_time` | `plotly` | [12_grade_summary_over_time](12_grade_summary_over_time/README.md) |
| 13 | Small-Multiple Pass/Fail Donut Grid | `stplot.plots.pass_fail_donuts` | `matplotlib` | [13_pass_fail_donuts](13_pass_fail_donuts/README.md) |
| 20 | Diverging Trend Summary Stacked Bar | `stplot.plots.trend_diverging_bar` | `matplotlib` | [20_trend_diverging_bar](20_trend_diverging_bar/README.md) |
| 22 | Static Publication FMU Map (300 DPI) | `stplot.plots.static_fmu_map` | `geopandas` | [22_static_fmu_map](22_static_fmu_map/README.md) |
| 24 | Editorial Publication Map (Horizons Style) | `stplot.plots.publication_map` | `geopandas` | [24_publication_map](24_publication_map/README.md) |
| 25 | Executive KPI Summary Cards | `stplot.plots.kpi_summary_cards` | `matplotlib` | [25_kpi_summary_cards](25_kpi_summary_cards/README.md) |
| 26 | NPS-FM Grade Transition Sankey | `stplot.plots.grade_transition_sankey` | `plotly` | [26_grade_transition_sankey](26_grade_transition_sankey/README.md) |
| 27 | Regional FMU × Indicator Scorecard Heatmap | `stplot.plots.fmu_indicator_heatmap` | `matplotlib` | [27_fmu_indicator_heatmap](27_fmu_indicator_heatmap/README.md) |
| 32 | 10×10 Waffle Infographic | `stplot.plots.waffle_infographic` | `matplotlib` | [32_waffle_infographic](32_waffle_infographic/README.md) |
| 33 | Target Progress Gauge Strip | `stplot.plots.target_gauge_strip` | `matplotlib` | [33_target_gauge_strip](33_target_gauge_strip/README.md) |
| 34 | 1-Page Regional Infographic Poster (A4) | `stplot.plots.regional_infographic_poster` | `geopandas` / `matplotlib` | [34_regional_infographic_poster](34_regional_infographic_poster/README.md) |
| 36 | Water Quality Stripes ("River Stripes") | `stplot.plots.water_quality_stripes` | `matplotlib` | [36_water_quality_stripes](36_water_quality_stripes/README.md) |
| 37 | Multi-Metric Bullet Chart Scorecard | `stplot.plots.bullet_scorecard` | `matplotlib` | [37_bullet_scorecard](37_bullet_scorecard/README.md) |
| 39 | FMU / Catchment Rank Bump Chart | `stplot.plots.rank_bump_chart` | `matplotlib` | [39_rank_bump_chart](39_rank_bump_chart/README.md) |
| 42 | State + Trend Paired Butterfly Chart | `stplot.plots.state_trend_butterfly` | `matplotlib` | [42_state_trend_butterfly](42_state_trend_butterfly/README.md) |
| 44 | Combined State + Trend Publication Map | `stplot.plots.state_trend_map` | `geopandas` | [44_state_trend_map](44_state_trend_map/README.md) |
| 45 | State × Trend Management Risk Matrix | `stplot.plots.state_trend_risk_matrix` | `matplotlib` | [45_state_trend_risk_matrix](45_state_trend_risk_matrix/README.md) |
| 46 | FMU × Indicator State + Trend Overlay Heatmap | `stplot.plots.state_trend_heatmap` | `matplotlib` | [46_state_trend_heatmap](46_state_trend_heatmap/README.md) |
| 48 | Multi-Domain Regional Overview Strip | `stplot.plots.domain_summary_strip` | `matplotlib` | [48_domain_summary_strip](48_domain_summary_strip/README.md) |
| 62 | One Plan Criteria Met by Period (Dot Chart) | `stplot.plots.compliance_period_dots` | `matplotlib` | [62_compliance_period_dots](62_compliance_period_dots/README.md) |
| 65 | One Plan Criteria Most Often Not Met | `stplot.plots.criteria_failure_ranking` | `matplotlib` | [65_criteria_failure_ranking](65_criteria_failure_ranking/README.md) |
| 66 | Results as a Multiple of Their One Plan Limit | `stplot.plots.criteria_ratio_plot` | `matplotlib` | [66_criteria_ratio_plot](66_criteria_ratio_plot/README.md) |
| 72 | Final and Interim Results in Two Shades | `stplot.plots.criteria_met_bars` | `matplotlib` | [72_final_interim_shades](72_final_interim_shades/README.md) |

---

## 2. Sub-Regional / FMU & Catchment

| # | Example | Function | Backend | Docs & Plot |
|---|---|---|---|---|
| 08 | FMU vs Whole Region Styled Summary Table | `stplot.plots.style_summary_table` | `pandas.Styler` | [08_summary_table](08_summary_table/README.md) |
| 19 | Site Value Distribution with NOF Bands | `stplot.plots.state_distribution_plot` | `matplotlib` | [19_state_distribution](19_state_distribution/README.md) |
| 21 | State vs Trend Prioritization Quadrant | `stplot.plots.state_trend_quadrant` | `matplotlib` | [21_state_trend_quadrant](21_state_trend_quadrant/README.md) |
| 28 | Multi-Panel FMU Fact Sheet | `stplot.plots.fmu_factsheet_panel` | `geopandas` / `matplotlib` | [28_fmu_factsheet_panel](28_fmu_factsheet_panel/README.md) |
| 29 | Mountains-to-Sea Catchment Profile | `stplot.plots.catchment_profile_infographic` | `matplotlib` | [29_catchment_profile](29_catchment_profile/README.md) |
| 31 | Catchment / FMU Report Card Infographic | `stplot.plots.catchment_report_card` | `matplotlib` | [31_catchment_report_card](31_catchment_report_card/README.md) |
| 35 | Ecosystem Health Flower / Petal Plot | `stplot.plots.ecosystem_flower_plot` | `matplotlib` | [35_ecosystem_flower](35_ecosystem_flower/README.md) |
| 38 | Beeswarm Distribution with NOF Bands | `stplot.plots.beeswarm_nof_plot` | `matplotlib` | [38_beeswarm_nof_plot](38_beeswarm_nof_plot/README.md) |
| 63 | One Plan FMU Summary Card | `stplot.plots.one_plan_fmu_card` | `matplotlib` | [63_one_plan_fmu_card](63_one_plan_fmu_card/README.md) |
| 64 | Site Compliance Map (Region and Zoomed FMU) | `stplot.plots.site_compliance_map` | `geopandas` | [64_site_compliance_map](64_site_compliance_map/README.md) |
| 67 | Upstream-to-Downstream Longitudinal Profile | `stplot.plots.longitudinal_profile_plot` | `matplotlib` | [67_longitudinal_profile_plot](67_longitudinal_profile_plot/README.md) |
| 69 | Monitoring Network Map | `stplot.plots.site_network_map` | `geopandas` | [69_site_network_map](69_site_network_map/README.md) |

---

## 3. Site-Level & Domain Cards

| # | Example | Function | Backend | Docs & Plot |
|---|---|---|---|---|
| 09 | Single-Site NOF Grade Matrix | `stplot.plots.grade_matrix` | `plotly` | [09_grade_matrix_single](09_grade_matrix_single/README.md) |
| 11 | Monitoring Time Series + Sen Slope Overlay | `stplot.plots.trend_timeseries` | `plotly` | [11_trend_timeseries](11_trend_timeseries/README.md) |
| 30 | Site Report Card Infographic | `stplot.plots.site_report_card` | `matplotlib` | [30_site_report_card](30_site_report_card/README.md) |
| 40 | Swim Season / Monthly Calendar Strip | `stplot.plots.swim_season_calendar` | `matplotlib` | [40_swim_season_calendar](40_swim_season_calendar/README.md) |
| 41 | Before-and-After Intervention Spotlight Card | `stplot.plots.intervention_spotlight_card` | `matplotlib` | [41_intervention_spotlight](41_intervention_spotlight/README.md) |
| 50 | Lake Health & Trophic Status Card | `stplot.plots.lake_health_card` | `matplotlib` | [50_lake_health_card](50_lake_health_card/README.md) |
| 51 | Estuary & Coastal Health Card | `stplot.plots.estuary_coastal_card` | `matplotlib` | [51_estuary_coastal_card](51_estuary_coastal_card/README.md) |
| 56 | Single-Site State Over Time | `stplot.plots.state_over_time` | `plotly` | [56_state_over_time](56_state_over_time/README.md) |

---

## 4. Site Comparisons & Discharges

| # | Example | Function | Backend | Docs & Plot |
|---|---|---|---|---|
| 03 | Interactive State Lollipop | `stplot.plots.state_lollipop` | `plotly` | [03_state_lollipop](03_state_lollipop/README.md) |
| 04 | Interactive Diverging Trend Lollipop | `stplot.plots.trend_lollipop` | `plotly` | [04_trend_lollipop](04_trend_lollipop/README.md) |
| 05 | Paired Upstream vs Downstream Comparison | `stplot.plots.upstream_downstream_comparison` | `matplotlib` | [05_upstream_downstream_comparison](05_upstream_downstream_comparison/README.md) |
| 06 | Upstream vs Downstream Rolling-Period Series | `stplot.plots.upstream_downstream_timeseries` | `matplotlib` | [06_upstream_downstream_timeseries](06_upstream_downstream_timeseries/README.md) |
| 10 | Faceted Multi-Site NOF Grade Matrix | `stplot.plots.grade_matrix` | `plotly` | [10_grade_matrix_faceted](10_grade_matrix_faceted/README.md) |
| 14 | Site × Indicator Compliance Dot Matrix | `stplot.plots.compliance_dot_matrix` | `matplotlib` | [14_compliance_dot_matrix](14_compliance_dot_matrix/README.md) |
| 15 | Horizontal 100% Stacked Proportion Bar | `stplot.plots.horizontal_proportion_bar` | `matplotlib` | [15_horizontal_proportion_bar](15_horizontal_proportion_bar/README.md) |
| 16 | 2-Node Barbell (Dumbbell) Plot | `stplot.plots.barbell_plot` | `matplotlib` | [16_barbell_plot](16_barbell_plot/README.md) |
| 17 | Multi-Node Barbell Over Time | `stplot.plots.multi_node_barbell` | `matplotlib` | [17_multi_node_barbell](17_multi_node_barbell/README.md) |
| 18 | 2-Period Slopegraph | `stplot.plots.slopegraph` | `matplotlib` | [18_slopegraph](18_slopegraph/README.md) |
| 43 | State Lollipop with Trend Velocity Arrows | `stplot.plots.state_trend_lollipop` | `matplotlib` | [43_state_trend_lollipop](43_state_trend_lollipop/README.md) |
| 47 | State Badge + Sparkline Trend Table | `stplot.plots.state_trend_sparktable` | `matplotlib` | [47_state_trend_sparktable](47_state_trend_sparktable/README.md) |
| 49 | Point-Source Discharge Impact Card | `stplot.plots.discharge_impact_card` | `matplotlib` | [49_discharge_impact_card](49_discharge_impact_card/README.md) |
| 57 | Multi-Site State Over Time Comparison | `stplot.plots.state_over_time_comparison` | `plotly` | [57_state_over_time_comparison](57_state_over_time_comparison/README.md) |
| 60 | Best N & Worst N Sites Spotlight Plot | `stplot.plots.top_bottom_sites_plot` | `matplotlib` | [60_top_bottom_sites_plot](60_top_bottom_sites_plot/README.md) |
| 68 | Above vs Below Discharge Pairs | `stplot.plots.discharge_pair_matrix` / `discharge_effect_chart` | `matplotlib` | [68_discharge_charts](68_discharge_charts/README.md) |
| 70 | Range of Results at Each Site (Summary Stats) | `stplot.plots.summary_stats_range_plot` | `matplotlib` | [70_summary_stats_range_plot](70_summary_stats_range_plot/README.md) |
| 73 | Above vs Below Discharges Against the Limit | `stplot.plots.discharge_pair_dots` | `matplotlib` | [73_discharge_pair_dots](73_discharge_pair_dots/README.md) |
| 75 | One Plan Report Charts (Donuts, Result vs Limit) and Data Rules | `stplot.plots.criteria_met_donuts` / `result_limit_lollipop`, `stplot.reporting.one_plan_data_rules` | `matplotlib` | [75_report_charts](75_report_charts/README.md) |

---

## 5. Reports, HTML Companions & Data QA

| # | Example | Function | Backend | Docs & Output |
|---|---|---|---|---|
| 23 | Starter Word (`.docx`) Report Template | `stplot.reporting.render_docx_report` | `docxtpl` | [23_word_report_template](23_word_report_template/README.md) |
| 52 | NPS-FM Regional + FMU Word Report (`.docx`) | `stplot.reporting.create_npsfm_report_template` | `docxtpl` | [52_npsfm_regional_report](52_npsfm_regional_report/README.md) |
| 53 | Horizons One Plan Regional + FMU/WMS Word Report (`.docx`) | `stplot.reporting.create_one_plan_report_template` | `docxtpl` | [53_one_plan_regional_report](53_one_plan_regional_report/README.md) |
| 54 | Pre-Flight Data QA Audit & Full vs Preliminary Split | `stplot.transform.audit_results_data` | `pandas` | [54_data_qa_and_splitting](54_data_qa_and_splitting/README.md) |
| 55 | Interactive HTML Companion Pack | `stplot.reporting.build_html_companion` | `html` / `plotly` / `folium` | [55_html_companion_pack](55_html_companion_pack/README.md) |
| 58 | Automated Captions & Monitoring Network Tables | `stplot.reporting.CaptionTracker` | `pandas` / `docxtpl` | [58_captions_and_network_tables](58_captions_and_network_tables/README.md) |
| 59 | Report Summary Tables (Watchlist, Master, Shifts, Movers) | `stplot.transform.build_exceedance_watchlist_table` | `pandas` | [59_report_summary_tables](59_report_summary_tables/README.md) |
| 61 | Merging State + Trends & Multi-Period Historical Files | `stplot.io.merge_period_files` / `merge_state_and_trends` | `pandas` / `openpyxl` | [61_merge_state_trends_and_periods](61_merge_state_trends_and_periods/README.md) |
| 71 | Export Every FMU's One Plan Figures at Once | `stplot.plots.export_one_plan_fmu_figures` | `matplotlib` | [71_export_one_plan_fmu_figures](71_export_one_plan_fmu_figures/README.md) |
| 74 | Best-to-Worst Site Order & Smaller Word Reports | `stplot.transform.order_sites_by_compliance` / `stplot.reporting.compress_docx_images` | `pandas` / `docx` | [74_site_order_and_word_cleanup](74_site_order_and_word_cleanup/README.md) |
