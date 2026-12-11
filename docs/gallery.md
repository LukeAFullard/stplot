# stplot gallery

Every chart, map and infographic template in stplot 0.1.12, drawn from the
synthetic demo data of the [web app](https://lukeafullard.github.io/stplot/) (`webapp/sample_data.py`).
Each heading is the function name in `stplot.plots`; see the
[examples](../examples/README.md) for code, and the [README](../README.md) for the
options of each one. Interactive (Plotly / folium) templates are shown as a still
picture: open them in the web app to hover, zoom and pan.

Regenerate with `python webapp/make_gallery.py`.

## Contents

- [State & Compliance](#state--compliance)
- [Trends & Time Series](#trends--time-series)
- [Combined State + Trend](#combined-state--trend)
- [Discharges](#discharges)
- [Maps](#maps)
- [Scorecards & Infographics](#scorecards--infographics)
- [Multi-Domain Cards](#multi-domain-cards)

## State & Compliance

### `state_band_bar`

**State Band Stacked Bar**. Stacked state band counts or percentages by FMU/zone.

![State Band Stacked Bar](gallery/state_band_bar.png)

*NPS-FM demo*

### `pass_fail_bar`

**Pass / Fail Stacked Bar (One Plan)**. 100% stacked Pass/Fail bars by variable with n totals and % labels.

![Pass / Fail Stacked Bar (One Plan)](gallery/pass_fail_bar.png)

*One Plan demo*

### `pass_fail_donuts`

**Pass / Fail Donut Grid**. Small-multiple Pass/Fail donut charts with wrapped center labels.

![Pass / Fail Donut Grid](gallery/pass_fail_donuts.png)

*One Plan demo*

### `compliance_dot_matrix`

**Compliance Dot Matrix**. Site x Indicator compliance dot matrix encoding Pass/Fail and Interim status.

![Compliance Dot Matrix](gallery/compliance_dot_matrix.png)

*One Plan demo*

### `horizontal_proportion_bar`

**Horizontal Proportion Bar**. Sorted horizontal 100% stacked bar with (n = XX) labels.

![Horizontal Proportion Bar](gallery/horizontal_proportion_bar.png)

*NPS-FM demo*

### `state_distribution_plot`

**State Distribution (Box + Strip over NOF Bands)**. Box + strip distributions across groups overlaid on pastel NOF band shading.

![State Distribution (Box + Strip over NOF Bands)](gallery/state_distribution_plot.png)

*NPS-FM demo*

### `state_lollipop`

**State Lollipop (Interactive Plotly)**. Sorted horizontal state value lollipop colored by NOF grade.

![State Lollipop (Interactive Plotly)](gallery/state_lollipop.png)

*NPS-FM demo · Interactive Plotly chart (still picture)*

### `top_bottom_sites_plot`

**Best N & Worst N Sites Spotlight**. Best N and Worst N performing sites with Regional/FMU Median reference line.

![Best N & Worst N Sites Spotlight](gallery/top_bottom_sites_plot.png)

*NPS-FM demo*

### `style_summary_table`

**Styled FMU vs Region Summary Table**. Semantic color-coded FMU vs Whole Region HTML summary table.

![Styled FMU vs Region Summary Table](gallery/style_summary_table.png)

*NPS-FM demo · HTML table (still picture)*

### `distance_to_threshold_plot`

**Distance-to-Threshold Dot Plot**. Site values against band edges and the bottom line, flagging sites near a worse band.

![Distance-to-Threshold Dot Plot](gallery/distance_to_threshold_plot.png)

*NPS-FM demo*

### `monitoring_coverage_heatmap`

**Monitoring Coverage Heatmap**. Site x indicator grid of Full / Preliminary / Missing results.

![Monitoring Coverage Heatmap](gallery/monitoring_coverage_heatmap.png)

*NPS-FM demo*

### `criteria_ratio_plot`

**Result vs Own Limit (Ratio to Criterion)**. Each result as a multiple of its own site-specific limit (log scale, > 1× fails); one attribute → one row per site, several → one row per criterion.

![Result vs Own Limit (Ratio to Criterion)](gallery/criteria_ratio_plot.png)

*One Plan demo*

### `criteria_failure_ranking`

**Criteria Most Often Not Met**. One Plan criteria ranked by the number of sites not meeting them (Final results); Interim failures shown as a separate lighter bar.

![Criteria Most Often Not Met](gallery/criteria_failure_ranking.png)

*One Plan demo*

### `compliance_period_dots`

**Criteria Met by Period (Dots)**. Share of counted results meeting each criterion in every assessment period: one shape per period on each criterion's row, the latest a larger dark circle, with the change since the previous period.

![Criteria Met by Period (Dots)](gallery/compliance_period_dots.png)

*One Plan demo*

### `criteria_met_bars`

**Criteria Met (Final and Interim Shades)**. Share of counted results meeting each criterion as a 100% bar, worst first; Interim results in a lighter shade when they are counted (Step 4 → Results counted: Final + Interim).

![Criteria Met (Final and Interim Shades)](gallery/criteria_met_bars.png)

*One Plan demo*

### `criteria_met_donuts`

**Criteria Met Donuts (by Group)**. One donut per group (water body by default) plus an All results donut: the share of counted results meeting their criteria, Interim in a lighter shade.

![Criteria Met Donuts (by Group)](gallery/criteria_met_donuts.png)

*One Plan demo*

### `result_limit_lollipop`

**Result vs Limit by Site (Lollipop)**. Each site's statistic against its own limit, one panel per criterion, best sites first; hollow markers are Interim, grey are not counted.

![Result vs Limit by Site (Lollipop)](gallery/result_limit_lollipop.png)

*One Plan demo*

### `longitudinal_profile_plot`

**Longitudinal Profile (Upstream → Downstream)**. Sites along one river in upstream-to-downstream order (Step 3 → Display Order or the site_order column), each result ÷ its limit; sites below discharges marked.

![Longitudinal Profile (Upstream → Downstream)](gallery/longitudinal_profile_plot.png)

*One Plan demo*

### `criteria_failure_ranking_plotly`

**Criteria Most Often Not Met (Interactive)**. Interactive Plotly version of the most-failed criteria chart: hover for the counts behind each bar (Final and Interim).

![Criteria Most Often Not Met (Interactive)](gallery/criteria_failure_ranking_plotly.png)

*One Plan demo · Interactive Plotly chart (still picture)*


## Trends & Time Series

### `trend_diverging_bar`

**Trend Diverging Stacked Bar (LAWA-style)**. LAWA-style diverging trend stacked bars centered around 0%.

![Trend Diverging Stacked Bar (LAWA-style)](gallery/trend_diverging_bar.png)

*NPS-FM demo*

### `trend_lollipop`

**Trend Lollipop (Interactive Plotly)**. Diverging horizontal trend lollipop colored by 3-level trend direction.

![Trend Lollipop (Interactive Plotly)](gallery/trend_lollipop.png)

*NPS-FM demo · Interactive Plotly chart (still picture)*

### `trend_timeseries`

**Trend Time Series (Interactive Plotly)**. Observations (with censored markers) overlaid with pre-computed Sen slope & CI.

![Trend Time Series (Interactive Plotly)](gallery/trend_timeseries.png)

*NPS-FM demo · Interactive Plotly chart (still picture)*

### `barbell_plot`

**2-Period Barbell Plot**. Horizontal 2-node barbell comparing Start vs End values per site/group.

![2-Period Barbell Plot](gallery/barbell_plot.png)

*NPS-FM demo*

### `multi_node_barbell`

**Multi-Period Barbell Plot**. Multi-node horizontal barbell across 3+ historical periods.

![Multi-Period Barbell Plot](gallery/multi_node_barbell.png)

*NPS-FM demo*

### `slopegraph`

**2-Period Slopegraph**. Before/after slopegraph highlighting value and rank shifts.

![2-Period Slopegraph](gallery/slopegraph.png)

*NPS-FM demo*

### `grade_matrix`

**NOF Grade Matrix (Interactive Plotly)**. Single-site or faceted tile grid of NOF grades across attributes & rolling periods.

![NOF Grade Matrix (Interactive Plotly)](gallery/grade_matrix.png)

*From [example 10](../examples/10_grade_matrix_faceted/README.md)*

### `grade_summary_over_time`

**Grade Proportions Over Time (Interactive Plotly)**. 100% stacked NOF grade proportions across rolling periods with n totals.

![Grade Proportions Over Time (Interactive Plotly)](gallery/grade_summary_over_time.png)

*NPS-FM demo · Interactive Plotly chart (still picture)*

### `state_over_time`

**State Over Time Trajectory (Interactive Plotly)**. Rolling 5-year state trajectory over pastel NOF bands with grade markers.

![State Over Time Trajectory (Interactive Plotly)](gallery/state_over_time.png)

*NPS-FM demo · Interactive Plotly chart (still picture)*

### `state_over_time_comparison`

**Multi-Site State Over Time Comparison (Interactive Plotly)**. Side-by-side multi-site rolling 5-year state trajectories over NOF bands.

![Multi-Site State Over Time Comparison (Interactive Plotly)](gallery/state_over_time_comparison.png)

*NPS-FM demo · Interactive Plotly chart (still picture)*

### `grade_transition_sankey`

**Grade Transition Sankey (Interactive Plotly)**. Sankey flow diagram of site grade changes between two periods.

![Grade Transition Sankey (Interactive Plotly)](gallery/grade_transition_sankey.png)

*NPS-FM demo · Interactive Plotly chart (still picture)*

### `trend_forest_plot`

**Trend Forest Plot (Sen Slope ± CI)**. Per-site Sen slope with its pre-computed confidence interval, coloured by likelihood.

![Trend Forest Plot (Sen Slope ± CI)](gallery/trend_forest_plot.png)

*NPS-FM demo*

### `trend_likelihood_bar`

**Full-Likelihood Diverging Bar (9 Levels)**. LAWA-style diverging bar of all nine IPCC likelihood categories per indicator.

![Full-Likelihood Diverging Bar (9 Levels)](gallery/trend_likelihood_bar.png)

*NPS-FM demo*

### `grade_transition_heatmap`

**Grade Transition Matrix (From → To)**. Static from→to band heatmap of site counts between two periods.

![Grade Transition Matrix (From → To)](gallery/grade_transition_heatmap.png)

*NPS-FM demo*


## Combined State + Trend

### `state_trend_quadrant`

**State vs Trend Priority Quadrant**. 4-quadrant State vs Trend management prioritization scatter.

![State vs Trend Priority Quadrant](gallery/state_trend_quadrant.png)

*NPS-FM demo*

### `state_trend_butterfly`

**State & Trend Butterfly Chart**. Mirrored butterfly showing State bands (left) and Trend directions (right).

![State & Trend Butterfly Chart](gallery/state_trend_butterfly.png)

*NPS-FM demo*

### `state_trend_lollipop`

**State + Trend Velocity-Arrow Lollipop**. Site state lollipop with directional velocity arrows showing projected trend.

![State + Trend Velocity-Arrow Lollipop](gallery/state_trend_lollipop.png)

*NPS-FM demo*

### `state_trend_risk_matrix`

**State x Trend Risk Triage Matrix**. 2D management risk triage matrix crossing NOF State bands with Trend directions.

![State x Trend Risk Triage Matrix](gallery/state_trend_risk_matrix.png)

*NPS-FM demo*

### `state_trend_heatmap`

**State + Trend Overlay Heatmap**. FMU x Indicator pass-rate heatmap overlaid with net trend arrows.

![State + Trend Overlay Heatmap](gallery/state_trend_heatmap.png)

*NPS-FM demo*

### `state_trend_sparktable`

**State & Trend Sparkline Summary Table**. Publication table combining current grade pill, trend arrow, and inline sparklines.

![State & Trend Sparkline Summary Table](gallery/state_trend_sparktable.png)

*NPS-FM demo*


## Discharges

### `upstream_downstream_comparison`

**Upstream vs Downstream Paired Comparison**. Paired Upstream (▲) vs Downstream (▼) comparison with NOF grades inside markers.

![Upstream vs Downstream Paired Comparison](gallery/upstream_downstream_comparison.png)

*NPS-FM demo*

### `upstream_downstream_timeseries`

**Upstream vs Downstream Time Series**. Rolling-period Upstream vs Downstream trajectories over pastel NOF bands.

![Upstream vs Downstream Time Series](gallery/upstream_downstream_timeseries.png)

*NPS-FM demo*

### `discharge_impact_card`

**Consented Discharge Impact Card**. Executive impact card comparing Upstream vs Downstream grades per indicator.

![Consented Discharge Impact Card](gallery/discharge_impact_card.png)

*NPS-FM demo*

### `discharge_effect_chart`

**Discharge Effect vs Consent Limit**. One Plan discharge sheet: upstream → downstream change per discharge against its own consent limit, one panel per criterion.

![Discharge Effect vs Consent Limit](gallery/discharge_effect_chart.png)

*One Plan demo*

### `discharge_pair_matrix`

**Above vs Below Discharges (Site Pairs)**. River sites paired upstream (u/s) and downstream (d/s) of each discharge from their names: ▲ above and ▼ below for each criterion, shaded where a criterion met above is not met below. One period at a time.

![Above vs Below Discharges (Site Pairs)](gallery/discharge_pair_matrix.png)

*One Plan demo*

### `discharge_pair_dots`

**Above vs Below Discharges (Values vs Limit)**. The result above (circle) and below (diamond) each discharge against the limit, one panel per criterion; hollow markers are Interim, grey Insufficient. One period at a time.

![Above vs Below Discharges (Values vs Limit)](gallery/discharge_pair_dots.png)

*One Plan demo*

### `summary_stats_range_plot`

**Summary Statistics Range by Site**. Summary Stats sheet: p05 – p95 bar and median dot per site for one analyte; hollow where samples are insufficient.

![Summary Statistics Range by Site](gallery/summary_stats_range_plot.png)

*One Plan demo*


## Maps

### `fmu_state_map`

**Interactive FMU State Map (Folium)**. Interactive Leaflet/Folium map with automatic NZTM -> WGS84 reprojection.

![Interactive FMU State Map (Folium)](gallery/fmu_state_map.png)

*NPS-FM demo · Interactive folium map (still picture)*

### `fmu_state_map_plotly`

**Interactive FMU State Map (Plotly — Word PNG Capture)**. Interactive Plotly MapLibre map (or offline polygon map) with NZTM -> WGS84 reprojection & Word PNG capture.

![Interactive FMU State Map (Plotly — Word PNG Capture)](gallery/fmu_state_map_plotly.png)

*NPS-FM demo · Interactive Plotly chart (still picture)*

### `state_trend_map_plotly`

**Interactive State + Trend Map (Plotly — Word PNG Capture)**. Interactive Plotly map encoding State band (color) & Trend direction (size/hover) with Word PNG capture.

![Interactive State + Trend Map (Plotly — Word PNG Capture)](gallery/state_trend_map_plotly.png)

*NPS-FM demo · Interactive Plotly chart (still picture)*

### `static_fmu_map`

**Static Publication FMU Map (300 DPI)**. Static 300-DPI publication map (state circles or trend triangles) with north arrow & scale bar.

![Static Publication FMU Map (300 DPI)](gallery/static_fmu_map.png)

*NPS-FM demo*

### `state_trend_map`

**Combined State + Trend Map (Color + Shape)**. Publication map encoding State grade by color and Trend direction by marker shape.

![Combined State + Trend Map (Color + Shape)](gallery/state_trend_map.png)

*NPS-FM demo*

### `publication_map`

**Editorial Publication Map (with Context & Callouts)**. Editorial regional/FMU map with polygon highlighting, rivers, towns, and sites.

![Editorial Publication Map (with Context & Callouts)](gallery/publication_map.png)

*NPS-FM demo*

### `fmu_choropleth_map`

**FMU Choropleth (% of Sites Meeting Target)**. FMU polygons filled by the % of sites in the target bands, with n per FMU.

![FMU Choropleth (% of Sites Meeting Target)](gallery/fmu_choropleth_map.png)

*NPS-FM demo*

### `small_multiple_maps`

**Small-Multiple Map Grid (One Map per Indicator)**. One mini static map per indicator with a shared legend and extent.

![Small-Multiple Map Grid (One Map per Indicator)](gallery/small_multiple_maps.png)

*NPS-FM demo*

### `site_compliance_map`

**Site Compliance Map (Rings)**. Each site as a ring split into One Plan criteria met / not met (Final results), placed on NZTM coordinates; optional FMU boundary.

![Site Compliance Map (Rings)](gallery/site_compliance_map.png)

*One Plan demo*

### `site_network_map`

**Monitoring Network Map (Sites by Water Body)**. One dot per site coloured by water body (River SoE, River impact, Lake, Estuary, Coastal) on NZTM coordinates; optional FMU boundary.

![Monitoring Network Map (Sites by Water Body)](gallery/site_network_map.png)

*NPS-FM demo*

### `site_compliance_map_plotly`

**Site Compliance Map (Interactive)**. Interactive Plotly map: each site coloured by % of criteria met (Final) and sized by results assessed; hover for counts. Basemap off = offline-safe.

![Site Compliance Map (Interactive)](gallery/site_compliance_map_plotly.png)

*One Plan demo · Interactive Plotly chart (still picture)*


## Scorecards & Infographics

### `ecosystem_flower_plot`

**Ecosystem Health Flower Plot**. Petal/flower infographic showing multi-indicator health scores around a center grade.

![Ecosystem Health Flower Plot](gallery/ecosystem_flower_plot.png)

*NPS-FM demo*

### `water_quality_stripes`

**Water Quality Stripes**. Warming-stripes style timeline of NOF grades per site or FMU.

![Water Quality Stripes](gallery/water_quality_stripes.png)

*NPS-FM demo*

### `bullet_scorecard`

**Multi-Metric Bullet Scorecard**. Compact bullet chart comparing indicator values against target benchmarks.

![Multi-Metric Bullet Scorecard](gallery/bullet_scorecard.png)

*NPS-FM demo*

### `beeswarm_nof_plot`

**NOF Beeswarm Plot**. Non-overlapping site beeswarm overlaid on NOF band thresholds & NBL line.

![NOF Beeswarm Plot](gallery/beeswarm_nof_plot.png)

*NPS-FM demo*

### `rank_bump_chart`

**FMU / Site Rank Bump Chart**. Ranking trajectory across historical periods for FMUs or sites.

![FMU / Site Rank Bump Chart](gallery/rank_bump_chart.png)

*NPS-FM demo*

### `swim_season_calendar`

**Swim Season Suitability Calendar**. Season x Month recreational bathing suitability heatmap calendar.

![Swim Season Suitability Calendar](gallery/swim_season_calendar.png)

*NPS-FM demo*

### `intervention_spotlight_card`

**Intervention Before/After Spotlight Card**. Before-and-after executive card highlighting a catchment intervention outcome.

![Intervention Before/After Spotlight Card](gallery/intervention_spotlight_card.png)

*NPS-FM demo*

### `catchment_profile_infographic`

**Longitudinal Catchment Profile**. Headwaters-to-coast longitudinal river profile colored by NOF grade.

![Longitudinal Catchment Profile](gallery/catchment_profile_infographic.png)

*NPS-FM demo*

### `site_report_card`

**Single-Site Report Card**. Clean single-site scorecard showing all indicator grades, values, and trends.

![Single-Site Report Card](gallery/site_report_card.png)

*NPS-FM demo*

### `catchment_report_card`

**Catchment / FMU Report Card**. Multi-indicator catchment summary report card with band distributions.

![Catchment / FMU Report Card](gallery/catchment_report_card.png)

*NPS-FM demo*

### `waffle_infographic`

**10x10 Waffle Infographic**. 100-tile waffle chart showing proportional grade breakdown.

![10x10 Waffle Infographic](gallery/waffle_infographic.png)

*NPS-FM demo*

### `target_gauge_strip`

**Target Gauge Strip**. Row of semicircle compliance gauges against a target percentage.

![Target Gauge Strip](gallery/target_gauge_strip.png)

*NPS-FM demo*

### `kpi_summary_cards`

**KPI Summary Cards**. Executive headline KPI strip summarizing key network metrics.

![KPI Summary Cards](gallery/kpi_summary_cards.png)

*NPS-FM demo*

### `fmu_indicator_heatmap`

**FMU x Indicator Compliance Heatmap**. Color-coded matrix of pass rates or summary metrics across FMUs & indicators.

![FMU x Indicator Compliance Heatmap](gallery/fmu_indicator_heatmap.png)

*NPS-FM demo*

### `fmu_factsheet_panel`

**FMU One-Page Factsheet Panel**. Combined map + state + trend one-page executive factsheet for an FMU.

![FMU One-Page Factsheet Panel](gallery/fmu_factsheet_panel.png)

*NPS-FM demo*

### `regional_infographic_poster`

**Regional Infographic Poster**. Full-page regional poster combining KPIs, map, waffle chart, and key takeaways.

![Regional Infographic Poster](gallery/regional_infographic_poster.png)

*NPS-FM demo*

### `fmu_icon_array_card`

**FMU Icon-Array Cards (N of M Sites)**. Pictogram card per FMU: one icon per site, hollow when below target.

![FMU Icon-Array Cards (N of M Sites)](gallery/fmu_icon_array_card.png)

*NPS-FM demo*

### `grade_shift_strip`

**Then vs Now Grade-Shift Strip**. Per FMU, the band mix in the first period above the latest, with net change.

![Then vs Now Grade-Shift Strip](gallery/grade_shift_strip.png)

*NPS-FM demo*

### `one_plan_fmu_card`

**One Plan FMU Summary Card**. One page per FMU: % of criteria met (Final), Interim / Insufficient counts, change since the previous period, top failing criteria and a locator map.

![One Plan FMU Summary Card](gallery/one_plan_fmu_card.png)

*One Plan demo*


## Multi-Domain Cards

### `domain_summary_strip`

**Multi-Domain Summary Strip**. Executive horizontal strip comparing Rivers, Lakes, Estuaries, Coastal & Discharges.

![Multi-Domain Summary Strip](gallery/domain_summary_strip.png)

*NPS-FM demo*

### `lake_health_card`

**Lake Health & TLI Card**. Dedicated Lake scorecard with Trophic Level Index (TLI) gauge and NOF attributes.

![Lake Health & TLI Card](gallery/lake_health_card.png)

*NPS-FM demo*

### `estuary_coastal_card`

**Estuary / Coastal Health Card**. Dedicated Estuary or Coastal bathing scorecard with metric bars and swim strip.

![Estuary / Coastal Health Card](gallery/estuary_coastal_card.png)

*NPS-FM demo*
