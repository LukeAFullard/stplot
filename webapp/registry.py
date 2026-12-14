"""Central registry of stplot public APIs for the stlite browser application.

Every public symbol in ``stplot.io``, ``stplot.transform``, ``stplot.plots``, and
``stplot.reporting`` must appear either in one of the registries below or in
``NOT_APPLICABLE`` (with a reason). ``tests/test_webapp_registry.py`` enforces
this invariant so new library features are never silently omitted from the app.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ColumnParam:
    """Mapping from a function's column keyword argument to a config key."""

    param: str
    config_key: str | None = None
    label: str = ""
    optional: bool = True


@dataclass(frozen=True)
class PlotSpec:
    """Declarative specification for a plot, map, infographic, or styled table."""

    name: str
    label: str
    category: str
    backend: str  # "matplotlib" | "plotly" | "folium" | "table"
    description: str
    data_kind: str = "state"  # "state" | "trend" | "paired" | "timeseries" | "spatial" | "custom"
    col_params: tuple[ColumnParam, ...] = ()
    extra_params: dict[str, Any] = field(default_factory=dict)


PLOT_SPECS: dict[str, PlotSpec] = {
    # ------------------------------------------------------------------
    # State & Compliance
    # ------------------------------------------------------------------
    "state_band_bar": PlotSpec(
        name="state_band_bar",
        label="State Band Stacked Bar",
        category="State & Compliance",
        backend="matplotlib",
        description="Stacked state band counts or percentages by FMU/zone.",
        col_params=(
            ColumnParam("group_col", "zone", "Group / FMU column", optional=False),
            ColumnParam("band_col", "state_band", "State band column", optional=False),
        ),
        extra_params={"normalize": True, "horizontal": False, "hatch": False},
    ),
    "pass_fail_bar": PlotSpec(
        name="pass_fail_bar",
        label="Pass / Fail Stacked Bar (One Plan)",
        category="State & Compliance",
        backend="matplotlib",
        description="100% stacked Pass/Fail bars by variable with n totals and % labels.",
        col_params=(
            ColumnParam("group_col", "indicator", "Group / Indicator column", optional=False),
            ColumnParam("result_col", "state_band", "Pass/Fail column", optional=False),
        ),
        extra_params={"show_n": True, "split_interim": False},
    ),
    "pass_fail_donuts": PlotSpec(
        name="pass_fail_donuts",
        label="Pass / Fail Donut Grid",
        category="State & Compliance",
        backend="matplotlib",
        description="Small-multiple Pass/Fail donut charts with wrapped center labels.",
        col_params=(
            ColumnParam("group_col", "indicator", "Group / Indicator column", optional=False),
            ColumnParam("result_col", "state_band", "Pass/Fail column", optional=False),
        ),
        extra_params={"ncols": 3, "split_interim": False},
    ),
    "compliance_dot_matrix": PlotSpec(
        name="compliance_dot_matrix",
        label="Compliance Dot Matrix",
        category="State & Compliance",
        backend="matplotlib",
        description="Site x Indicator compliance dot matrix encoding Pass/Fail and Interim status.",
        col_params=(
            ColumnParam("site_col", "site_id", "Site column", optional=False),
            ColumnParam("indicator_col", "indicator", "Indicator column", optional=False),
            ColumnParam("result_col", "state_band", "Result / Band column", optional=False),
            ColumnParam("interim_col", None, "Interim flag column (optional)", optional=True),
        ),
    ),
    "horizontal_proportion_bar": PlotSpec(
        name="horizontal_proportion_bar",
        label="Horizontal Proportion Bar",
        category="State & Compliance",
        backend="matplotlib",
        description="Sorted horizontal 100% stacked bar with (n = XX) labels.",
        col_params=(
            ColumnParam("group_col", "zone", "Group column", optional=False),
            ColumnParam("category_col", "state_band", "Category / Band column", optional=False),
        ),
        extra_params={"show_n_in_label": True},
    ),
    "state_distribution_plot": PlotSpec(
        name="state_distribution_plot",
        label="State Distribution (Box + Strip over NOF Bands)",
        category="State & Compliance",
        backend="matplotlib",
        description="Box + strip distributions across groups overlaid on pastel NOF band shading.",
        col_params=(
            ColumnParam("group_col", "zone", "Group / FMU column", optional=False),
            ColumnParam("value_col", "value", "Numeric value column", optional=False),
            ColumnParam("band_col", "state_band", "State band column", optional=True),
        ),
        extra_params={"log_scale": False},
    ),
    "state_lollipop": PlotSpec(
        name="state_lollipop",
        label="State Lollipop (Interactive Plotly)",
        category="State & Compliance",
        backend="plotly",
        description="Sorted horizontal state value lollipop colored by NOF grade.",
        col_params=(
            ColumnParam("site_col", "site_id", "Site column", optional=False),
            ColumnParam("value_col", "value", "Numeric value column", optional=False),
            ColumnParam("band_col", "state_band", "State band column", optional=False),
        ),
        extra_params={"sort_ascending": True, "log_scale": False},
    ),
    "top_bottom_sites_plot": PlotSpec(
        name="top_bottom_sites_plot",
        label="Best N & Worst N Sites Spotlight",
        category="State & Compliance",
        backend="matplotlib",
        description="Best N and Worst N performing sites with Regional/FMU Median reference line.",
        col_params=(
            ColumnParam("site_col", "site_id", "Site column", optional=False),
            ColumnParam("value_col", "value", "Numeric value column", optional=False),
            ColumnParam("band_col", "state_band", "State band column", optional=True),
            ColumnParam("trend_col", "trend_confidence", "Trend column (optional)", optional=True),
            ColumnParam("indicator_col", "indicator", "Indicator column", optional=True),
        ),
        extra_params={"n": 5, "log_scale": False, "show_median_line": True},
    ),
    "style_summary_table": PlotSpec(
        name="style_summary_table",
        label="Styled FMU vs Region Summary Table",
        category="State & Compliance",
        backend="table",
        description="Semantic color-coded FMU vs Whole Region HTML summary table.",
    ),
    # ------------------------------------------------------------------
    # Trends & Time Series
    # ------------------------------------------------------------------
    "trend_diverging_bar": PlotSpec(
        name="trend_diverging_bar",
        label="Trend Diverging Stacked Bar (LAWA-style)",
        category="Trends & Time Series",
        backend="matplotlib",
        description="LAWA-style diverging trend stacked bars centered around 0%.",
        data_kind="trend",
        col_params=(
            ColumnParam("group_col", "zone", "Group / FMU column", optional=False),
            ColumnParam("direction_col", "trend_confidence", "Trend column", optional=False),
        ),
        extra_params={"auto_derive_direction": True, "show_n": True},
    ),
    "trend_lollipop": PlotSpec(
        name="trend_lollipop",
        label="Trend Lollipop (Interactive Plotly)",
        category="Trends & Time Series",
        backend="plotly",
        description="Diverging horizontal trend lollipop colored by 3-level trend direction.",
        data_kind="trend",
        col_params=(
            ColumnParam("site_col", "site_id", "Site column", optional=False),
            ColumnParam("value_col", "trend_slope", "Slope / % change column", optional=False),
            ColumnParam("direction_col", "trend_confidence", "Trend column", optional=False),
        ),
        extra_params={"auto_derive_direction": True},
    ),
    "trend_timeseries": PlotSpec(
        name="trend_timeseries",
        label="Trend Time Series (Interactive Plotly)",
        category="Trends & Time Series",
        backend="plotly",
        description="Observations (with censored markers) overlaid with pre-computed Sen slope & CI.",
        data_kind="timeseries",
        col_params=(
            ColumnParam("date_col", None, "Date column", optional=False),
            ColumnParam("value_col", "value", "Value column", optional=False),
            ColumnParam("censored_col", None, "Censored flag column (optional)", optional=True),
        ),
        extra_params={"log_scale": True},
    ),
    "barbell_plot": PlotSpec(
        name="barbell_plot",
        label="2-Period Barbell Plot",
        category="Trends & Time Series",
        backend="matplotlib",
        description="Horizontal 2-node barbell comparing Start vs End values per site/group.",
        data_kind="paired",
        col_params=(
            ColumnParam("label_col", "site_id", "Label / Site column", optional=False),
            ColumnParam("start_col", None, "Start value column", optional=False),
            ColumnParam("end_col", None, "End value column", optional=False),
        ),
        extra_params={"show_delta": True},
    ),
    "multi_node_barbell": PlotSpec(
        name="multi_node_barbell",
        label="Multi-Period Barbell Plot",
        category="Trends & Time Series",
        backend="matplotlib",
        description="Multi-node horizontal barbell across 3+ historical periods.",
        col_params=(
            ColumnParam("label_col", "site_id", "Label / Site column", optional=False),
            ColumnParam("period_col", "period", "Period column", optional=False),
            ColumnParam("value_col", "value", "Numeric value column", optional=False),
        ),
        extra_params={"log_scale": False},
    ),
    "slopegraph": PlotSpec(
        name="slopegraph",
        label="2-Period Slopegraph",
        category="Trends & Time Series",
        backend="matplotlib",
        description="Before/after slopegraph highlighting value and rank shifts.",
        data_kind="paired",
        col_params=(
            ColumnParam("label_col", "site_id", "Label / Site column", optional=False),
            ColumnParam("start_col", None, "Start value column", optional=False),
            ColumnParam("end_col", None, "End value column", optional=False),
        ),
        extra_params={"higher_is_better": False},
    ),
    "grade_matrix": PlotSpec(
        name="grade_matrix",
        label="NOF Grade Matrix (Interactive Plotly)",
        category="Trends & Time Series",
        backend="plotly",
        description="Single-site or faceted tile grid of NOF grades across attributes & rolling periods.",
        col_params=(
            ColumnParam("period_col", "period", "Period column", optional=False),
            ColumnParam(
                "attribute_col", "indicator", "Attribute / Indicator column", optional=False
            ),
            ColumnParam("band_col", "state_band", "State band column", optional=False),
            ColumnParam("facet_col", "site_id", "Facet column (optional)", optional=True),
        ),
    ),
    "grade_summary_over_time": PlotSpec(
        name="grade_summary_over_time",
        label="Grade Proportions Over Time (Interactive Plotly)",
        category="Trends & Time Series",
        backend="plotly",
        description="100% stacked NOF grade proportions across rolling periods with n totals.",
        col_params=(
            ColumnParam("period_col", "period", "Period column", optional=False),
            ColumnParam("band_col", "state_band", "State band column", optional=False),
        ),
        extra_params={"show_n": True},
    ),
    "state_over_time": PlotSpec(
        name="state_over_time",
        label="State Over Time Trajectory (Interactive Plotly)",
        category="Trends & Time Series",
        backend="plotly",
        description="Rolling 5-year state trajectory over pastel NOF bands with grade markers.",
        col_params=(
            ColumnParam("period_col", "period", "Period column", optional=False),
            ColumnParam("value_col", "value", "Numeric value column", optional=False),
            ColumnParam("band_col", "state_band", "State band column", optional=False),
            ColumnParam("site_col", "site_id", "Site column", optional=True),
        ),
        extra_params={"log_y": False},
    ),
    "state_over_time_comparison": PlotSpec(
        name="state_over_time_comparison",
        label="Multi-Site State Over Time Comparison (Interactive Plotly)",
        category="Trends & Time Series",
        backend="plotly",
        description="Side-by-side multi-site rolling 5-year state trajectories over NOF bands.",
        col_params=(
            ColumnParam("period_col", "period", "Period column", optional=False),
            ColumnParam("value_col", "value", "Numeric value column", optional=False),
            ColumnParam("band_col", "state_band", "State band column", optional=False),
            ColumnParam("site_col", "site_id", "Site column", optional=False),
        ),
        extra_params={"log_y": False},
    ),
    "grade_transition_sankey": PlotSpec(
        name="grade_transition_sankey",
        label="Grade Transition Sankey (Interactive Plotly)",
        category="Trends & Time Series",
        backend="plotly",
        description="Sankey flow diagram of site grade changes between two periods.",
        data_kind="paired",
        col_params=(
            ColumnParam("from_col", None, "Baseline grade column", optional=False),
            ColumnParam("to_col", None, "Current grade column", optional=False),
        ),
    ),
    # ------------------------------------------------------------------
    # Combined State + Trend
    # ------------------------------------------------------------------
    "state_trend_quadrant": PlotSpec(
        name="state_trend_quadrant",
        label="State vs Trend Priority Quadrant",
        category="Combined State + Trend",
        backend="matplotlib",
        description="4-quadrant State vs Trend management prioritization scatter.",
        data_kind="trend",
        col_params=(
            ColumnParam("state_col", "value", "State value column", optional=False),
            ColumnParam("trend_col", "trend_slope", "Trend slope column", optional=False),
            ColumnParam("band_col", "state_band", "State band column", optional=True),
            ColumnParam("label_col", "site_id", "Site label column", optional=True),
        ),
        extra_params={"log_x": False},
    ),
    "state_trend_butterfly": PlotSpec(
        name="state_trend_butterfly",
        label="State & Trend Butterfly Chart",
        category="Combined State + Trend",
        backend="matplotlib",
        description="Mirrored butterfly showing State bands (left) and Trend directions (right).",
        data_kind="trend",
        col_params=(
            ColumnParam("group_col", "zone", "Group / FMU column", optional=False),
            ColumnParam("band_col", "state_band", "State band column", optional=False),
            ColumnParam("trend_col", "trend_confidence", "Trend column", optional=False),
        ),
    ),
    "state_trend_lollipop": PlotSpec(
        name="state_trend_lollipop",
        label="State + Trend Velocity-Arrow Lollipop",
        category="Combined State + Trend",
        backend="matplotlib",
        description="Site state lollipop with directional velocity arrows showing projected trend.",
        data_kind="trend",
        col_params=(
            ColumnParam("site_col", "site_id", "Site column", optional=False),
            ColumnParam("value_col", "value", "State value column", optional=False),
            ColumnParam("band_col", "state_band", "State band column", optional=False),
            ColumnParam("slope_col", "trend_slope", "Trend slope column", optional=False),
            ColumnParam("trend_col", "trend_confidence", "Trend direction column", optional=True),
        ),
        extra_params={"horizon_years": 5.0},
    ),
    "state_trend_risk_matrix": PlotSpec(
        name="state_trend_risk_matrix",
        label="State x Trend Risk Triage Matrix",
        category="Combined State + Trend",
        backend="matplotlib",
        description="2D management risk triage matrix crossing NOF State bands with Trend directions.",
        data_kind="trend",
        col_params=(
            ColumnParam("band_col", "state_band", "State band column", optional=False),
            ColumnParam("trend_col", "trend_confidence", "Trend column", optional=False),
        ),
    ),
    "state_trend_heatmap": PlotSpec(
        name="state_trend_heatmap",
        label="State + Trend Overlay Heatmap",
        category="Combined State + Trend",
        backend="matplotlib",
        description="FMU x Indicator pass-rate heatmap overlaid with net trend arrows.",
        data_kind="trend",
        col_params=(
            ColumnParam("group_col", "zone", "Group / FMU column", optional=False),
            ColumnParam("indicator_col", "indicator", "Indicator column", optional=False),
            ColumnParam("band_col", "state_band", "State band column", optional=False),
            ColumnParam("trend_col", "trend_confidence", "Trend column", optional=False),
        ),
    ),
    "state_trend_sparktable": PlotSpec(
        name="state_trend_sparktable",
        label="State & Trend Sparkline Summary Table",
        category="Combined State + Trend",
        backend="matplotlib",
        description="Publication table combining current grade pill, trend arrow, and inline sparklines.",
        data_kind="timeseries",
        col_params=(
            ColumnParam("label_col", "site_id", "Site / Label column", optional=False),
            ColumnParam("band_col", "state_band", "State band column", optional=False),
            ColumnParam("value_col", "value", "Value column", optional=False),
            ColumnParam("slope_col", "trend_slope", "Trend slope column", optional=False),
            ColumnParam("trend_col", "trend_confidence", "Trend direction column", optional=False),
            ColumnParam("period_col", "period", "Period column", optional=False),
        ),
    ),
    # ------------------------------------------------------------------
    # Discharges (Upstream / Downstream)
    # ------------------------------------------------------------------
    "upstream_downstream_comparison": PlotSpec(
        name="upstream_downstream_comparison",
        label="Upstream vs Downstream Paired Comparison",
        category="Discharges",
        backend="matplotlib",
        description="Paired Upstream (▲) vs Downstream (▼) comparison with NOF grades inside markers.",
        data_kind="paired",
        col_params=(
            ColumnParam("site_col", None, "Discharge site column", optional=False),
            ColumnParam("upstream_val_col", None, "Upstream value column", optional=False),
            ColumnParam("downstream_val_col", None, "Downstream value column", optional=False),
            ColumnParam("upstream_grade_col", None, "Upstream grade column", optional=True),
            ColumnParam("downstream_grade_col", None, "Downstream grade column", optional=True),
            ColumnParam("group_col", "zone", "District / Group column (optional)", optional=True),
        ),
        extra_params={"log_scale": True},
    ),
    "upstream_downstream_timeseries": PlotSpec(
        name="upstream_downstream_timeseries",
        label="Upstream vs Downstream Time Series",
        category="Discharges",
        backend="matplotlib",
        description="Rolling-period Upstream vs Downstream trajectories over pastel NOF bands.",
        data_kind="paired",
        col_params=(
            ColumnParam("period_col", "period", "Period column", optional=False),
            ColumnParam("upstream_val_col", None, "Upstream value column", optional=False),
            ColumnParam("downstream_val_col", None, "Downstream value column", optional=False),
            ColumnParam("upstream_grade_col", None, "Upstream grade column", optional=True),
            ColumnParam("downstream_grade_col", None, "Downstream grade column", optional=True),
        ),
        extra_params={"log_scale": True},
    ),
    "discharge_impact_card": PlotSpec(
        name="discharge_impact_card",
        label="Consented Discharge Impact Card",
        category="Discharges",
        backend="matplotlib",
        description="Executive impact card comparing Upstream vs Downstream grades per indicator.",
        data_kind="paired",
        col_params=(
            ColumnParam("indicator_col", "indicator", "Indicator column", optional=False),
            ColumnParam("upstream_grade_col", None, "Upstream grade column", optional=False),
            ColumnParam("downstream_grade_col", None, "Downstream grade column", optional=False),
            ColumnParam("upstream_value_col", None, "Upstream value column", optional=True),
            ColumnParam("downstream_value_col", None, "Downstream value column", optional=True),
        ),
        extra_params={
            "discharge_name": "Consented Discharge",
            "receiving_water": "Receiving River",
        },
    ),
    # ------------------------------------------------------------------
    # Maps
    # ------------------------------------------------------------------
    "fmu_state_map": PlotSpec(
        name="fmu_state_map",
        label="Interactive FMU State Map (Folium)",
        category="Maps",
        backend="folium",
        description="Interactive Leaflet/Folium map with automatic NZTM -> WGS84 reprojection.",
        data_kind="spatial",
        col_params=(
            ColumnParam("site_col", "site_id", "Site column", optional=False),
            ColumnParam("band_col", "state_band", "State band column", optional=False),
            ColumnParam("x_col", "x", "X / Easting / Lon column", optional=False),
            ColumnParam("y_col", "y", "Y / Northing / Lat column", optional=False),
        ),
    ),
    "fmu_state_map_plotly": PlotSpec(
        name="fmu_state_map_plotly",
        label="Interactive FMU State Map (Plotly — Word PNG Capture)",
        category="Maps",
        backend="plotly",
        description="Interactive Plotly MapLibre map (or offline polygon map) with NZTM -> WGS84 reprojection & Word PNG capture.",
        data_kind="spatial",
        col_params=(
            ColumnParam("site_col", "site_id", "Site column", optional=False),
            ColumnParam("band_col", "state_band", "State band column", optional=False),
            ColumnParam("x_col", "x", "X / Easting / Lon column", optional=False),
            ColumnParam("y_col", "y", "Y / Northing / Lat column", optional=False),
            ColumnParam("value_col", "value", "Hover value column (optional)", optional=True),
        ),
        extra_params={"basemap": True, "map_style": "carto-positron", "marker_size": 12},
    ),
    "state_trend_map_plotly": PlotSpec(
        name="state_trend_map_plotly",
        label="Interactive State + Trend Map (Plotly — Word PNG Capture)",
        category="Maps",
        backend="plotly",
        description="Interactive Plotly map encoding State band (color) & Trend direction (size/hover) with Word PNG capture.",
        data_kind="spatial",
        col_params=(
            ColumnParam("site_col", "site_id", "Site column", optional=False),
            ColumnParam("band_col", "state_band", "State band column", optional=False),
            ColumnParam("trend_col", "trend_confidence", "Trend column", optional=False),
            ColumnParam("x_col", "x", "X / Easting / Lon column", optional=False),
            ColumnParam("y_col", "y", "Y / Northing / Lat column", optional=False),
        ),
        extra_params={
            "basemap": True,
            "auto_derive_direction": True,
            "map_style": "carto-positron",
        },
    ),
    "static_fmu_map": PlotSpec(
        name="static_fmu_map",
        label="Static Publication FMU Map (300 DPI)",
        category="Maps",
        backend="matplotlib",
        description="Static 300-DPI publication map (state circles or trend triangles) with north arrow & scale bar.",
        data_kind="spatial",
        col_params=(
            ColumnParam("site_col", "site_id", "Site column", optional=False),
            ColumnParam("category_col", "state_band", "Category / Band column", optional=False),
            ColumnParam("x_col", "x", "X / Easting column", optional=False),
            ColumnParam("y_col", "y", "Y / Northing column", optional=False),
        ),
        extra_params={"mode": "state", "show_north_arrow": True, "show_scale_bar": True},
    ),
    "state_trend_map": PlotSpec(
        name="state_trend_map",
        label="Combined State + Trend Map (Color + Shape)",
        category="Maps",
        backend="matplotlib",
        description="Publication map encoding State grade by color and Trend direction by marker shape.",
        data_kind="spatial",
        col_params=(
            ColumnParam("x_col", "x", "X / Easting column", optional=False),
            ColumnParam("y_col", "y", "Y / Northing column", optional=False),
            ColumnParam("band_col", "state_band", "State band column", optional=False),
            ColumnParam("trend_col", "trend_confidence", "Trend column", optional=False),
        ),
    ),
    "publication_map": PlotSpec(
        name="publication_map",
        label="Editorial Publication Map (with Context & Callouts)",
        category="Maps",
        backend="matplotlib",
        description="Editorial regional/FMU map with polygon highlighting, rivers, towns, and sites.",
        data_kind="spatial",
        col_params=(
            ColumnParam("site_category_col", "state_band", "Site category column", optional=True),
            ColumnParam("x_col", "x", "X / Easting column", optional=True),
            ColumnParam("y_col", "y", "Y / Northing column", optional=True),
        ),
        extra_params={"mode": "state"},
    ),
    # ------------------------------------------------------------------
    # Scorecards, Infographics & Executive Panels
    # ------------------------------------------------------------------
    "ecosystem_flower_plot": PlotSpec(
        name="ecosystem_flower_plot",
        label="Ecosystem Health Flower Plot",
        category="Scorecards & Infographics",
        backend="matplotlib",
        description="Petal/flower infographic showing multi-indicator health scores around a center grade.",
        col_params=(
            ColumnParam("indicator_col", "indicator", "Indicator column", optional=False),
            ColumnParam("score_col", "value", "Score (0-100) column", optional=True),
            ColumnParam("grade_col", "state_band", "Grade column", optional=True),
        ),
    ),
    "water_quality_stripes": PlotSpec(
        name="water_quality_stripes",
        label="Water Quality Stripes",
        category="Scorecards & Infographics",
        backend="matplotlib",
        description="Warming-stripes style timeline of NOF grades per site or FMU.",
        col_params=(
            ColumnParam("period_col", "period", "Period column", optional=False),
            ColumnParam("band_col", "state_band", "State band column", optional=False),
            ColumnParam("entity_col", "site_id", "Site / Entity column", optional=False),
        ),
        extra_params={"minimal": False, "show_legend": True},
    ),
    "bullet_scorecard": PlotSpec(
        name="bullet_scorecard",
        label="Multi-Metric Bullet Scorecard",
        category="Scorecards & Infographics",
        backend="matplotlib",
        description="Compact bullet chart comparing indicator values against target benchmarks.",
        col_params=(
            ColumnParam("indicator_col", "indicator", "Indicator column", optional=False),
            ColumnParam("value_col", "value", "Value column", optional=False),
            ColumnParam("target_col", None, "Target column (optional)", optional=True),
        ),
        extra_params={"max_rows": 25},
    ),
    "beeswarm_nof_plot": PlotSpec(
        name="beeswarm_nof_plot",
        label="NOF Beeswarm Plot",
        category="Scorecards & Infographics",
        backend="matplotlib",
        description="Non-overlapping site beeswarm overlaid on NOF band thresholds & NBL line.",
        col_params=(
            ColumnParam("value_col", "value", "Numeric value column", optional=False),
            ColumnParam("group_col", "zone", "Group / FMU column", optional=True),
            ColumnParam("band_col", "state_band", "State band column", optional=True),
            ColumnParam("site_col", "site_id", "Site column", optional=True),
        ),
        extra_params={"log_scale": False},
    ),
    "rank_bump_chart": PlotSpec(
        name="rank_bump_chart",
        label="FMU / Site Rank Bump Chart",
        category="Scorecards & Infographics",
        backend="matplotlib",
        description="Ranking trajectory across historical periods for FMUs or sites.",
        col_params=(
            ColumnParam("entity_col", "zone", "Entity / FMU column", optional=False),
            ColumnParam("period_col", "period", "Period column", optional=False),
            ColumnParam("value_col", "value", "Value / Rank column", optional=False),
        ),
        extra_params={"higher_is_better": True},
    ),
    "swim_season_calendar": PlotSpec(
        name="swim_season_calendar",
        label="Swim Season Suitability Calendar",
        category="Scorecards & Infographics",
        backend="matplotlib",
        description="Season x Month recreational bathing suitability heatmap calendar.",
        data_kind="custom",
        col_params=(
            ColumnParam("season_col", None, "Season column", optional=False),
            ColumnParam("month_col", None, "Month column", optional=False),
            ColumnParam("status_col", "state_band", "Status / Grade column", optional=False),
        ),
        extra_params={"show_season_summary": True},
    ),
    "intervention_spotlight_card": PlotSpec(
        name="intervention_spotlight_card",
        label="Intervention Before/After Spotlight Card",
        category="Scorecards & Infographics",
        backend="matplotlib",
        description="Before-and-after executive card highlighting a catchment intervention outcome.",
        data_kind="custom",
        extra_params={
            "site_name": "Demo Site",
            "intervention_title": "Riparian Planting & Upgrade",
            "indicator_label": "E. coli",
            "before_grade": "D",
            "after_grade": "B",
            "before_value": 620.0,
            "after_value": 180.0,
            "unit": "cfu/100mL",
        },
    ),
    "catchment_profile_infographic": PlotSpec(
        name="catchment_profile_infographic",
        label="Longitudinal Catchment Profile",
        category="Scorecards & Infographics",
        backend="matplotlib",
        description="Headwaters-to-coast longitudinal river profile colored by NOF grade.",
        col_params=(
            ColumnParam("site_col", "site_id", "Site column", optional=False),
            ColumnParam("order_col", None, "Distance / Order column", optional=False),
            ColumnParam("band_col", "state_band", "State band column", optional=False),
            ColumnParam("value_col", "value", "Value column", optional=True),
        ),
    ),
    "site_report_card": PlotSpec(
        name="site_report_card",
        label="Single-Site Report Card",
        category="Scorecards & Infographics",
        backend="matplotlib",
        description="Clean single-site scorecard showing all indicator grades, values, and trends.",
        col_params=(
            ColumnParam("indicator_col", "indicator", "Indicator column", optional=False),
            ColumnParam("band_col", "state_band", "State band column", optional=False),
            ColumnParam("trend_col", "trend_confidence", "Trend column", optional=True),
            ColumnParam("value_col", "value", "Value column", optional=True),
        ),
        extra_params={"site_name": "Site A", "fmu_name": "FMU", "period": "2020-2025"},
    ),
    "catchment_report_card": PlotSpec(
        name="catchment_report_card",
        label="Catchment / FMU Report Card",
        category="Scorecards & Infographics",
        backend="matplotlib",
        description="Multi-indicator catchment summary report card with band distributions.",
        col_params=(
            ColumnParam("indicator_col", "indicator", "Indicator column", optional=False),
            ColumnParam("band_col", "state_band", "State band column", optional=False),
            ColumnParam("site_col", "site_id", "Site column", optional=True),
        ),
        extra_params={"catchment_name": "Catchment Summary", "period": "2020-2025"},
    ),
    "waffle_infographic": PlotSpec(
        name="waffle_infographic",
        label="10x10 Waffle Infographic",
        category="Scorecards & Infographics",
        backend="matplotlib",
        description="100-tile waffle chart showing proportional grade breakdown.",
        data_kind="custom",
        extra_params={"rows": 10, "cols": 10},
    ),
    "target_gauge_strip": PlotSpec(
        name="target_gauge_strip",
        label="Target Gauge Strip",
        category="Scorecards & Infographics",
        backend="matplotlib",
        description="Row of semicircle compliance gauges against a target percentage.",
        data_kind="custom",
        extra_params={"target_pct": 80.0},
    ),
    "kpi_summary_cards": PlotSpec(
        name="kpi_summary_cards",
        label="KPI Summary Cards",
        category="Scorecards & Infographics",
        backend="matplotlib",
        description="Executive headline KPI strip summarizing key network metrics.",
        data_kind="custom",
    ),
    "fmu_indicator_heatmap": PlotSpec(
        name="fmu_indicator_heatmap",
        label="FMU x Indicator Compliance Heatmap",
        category="Scorecards & Infographics",
        backend="matplotlib",
        description="Color-coded matrix of pass rates or summary metrics across FMUs & indicators.",
        col_params=(
            ColumnParam("fmu_col", "zone", "FMU column", optional=False),
            ColumnParam("indicator_col", "indicator", "Indicator column", optional=False),
            ColumnParam("value_col", "state_band", "Band / Value column", optional=False),
        ),
    ),
    "fmu_factsheet_panel": PlotSpec(
        name="fmu_factsheet_panel",
        label="FMU One-Page Factsheet Panel",
        category="Scorecards & Infographics",
        backend="matplotlib",
        description="Combined map + state + trend one-page executive factsheet for an FMU.",
        data_kind="spatial",
    ),
    "regional_infographic_poster": PlotSpec(
        name="regional_infographic_poster",
        label="Regional Infographic Poster",
        category="Scorecards & Infographics",
        backend="matplotlib",
        description="Full-page regional poster combining KPIs, map, waffle chart, and key takeaways.",
        data_kind="spatial",
    ),
    # ------------------------------------------------------------------
    # Multi-Domain Reporting Cards
    # ------------------------------------------------------------------
    "domain_summary_strip": PlotSpec(
        name="domain_summary_strip",
        label="Multi-Domain Summary Strip",
        category="Multi-Domain Cards",
        backend="matplotlib",
        description="Executive horizontal strip comparing Rivers, Lakes, Estuaries, Coastal & Discharges.",
        data_kind="custom",
    ),
    "lake_health_card": PlotSpec(
        name="lake_health_card",
        label="Lake Health & TLI Card",
        category="Multi-Domain Cards",
        backend="matplotlib",
        description="Dedicated Lake scorecard with Trophic Level Index (TLI) gauge and NOF attributes.",
        col_params=(
            ColumnParam("indicator_col", "indicator", "Indicator column", optional=False),
            ColumnParam("band_col", "state_band", "State band column", optional=False),
            ColumnParam("value_col", "value", "Value column", optional=True),
            ColumnParam("trend_col", "trend_confidence", "Trend column", optional=True),
        ),
        extra_params={"lake_name": "Lake Horowhenua", "fmu_name": "Horowhenua", "tli_score": 5.4},
    ),
    "estuary_coastal_card": PlotSpec(
        name="estuary_coastal_card",
        label="Estuary / Coastal Health Card",
        category="Multi-Domain Cards",
        backend="matplotlib",
        description="Dedicated Estuary or Coastal bathing scorecard with metric bars and swim strip.",
        col_params=(
            ColumnParam("metric_col", "indicator", "Metric column", optional=False),
            ColumnParam("score_col", "value", "Score (0-100) column", optional=True),
            ColumnParam("grade_col", "state_band", "Grade column", optional=True),
        ),
        extra_params={
            "site_name": "Manawatū Estuary",
            "domain_type": "Estuary",
            "overall_grade": "C",
        },
    ),
    # ------------------------------------------------------------------
    # Audit §4 additions
    # ------------------------------------------------------------------
    "trend_forest_plot": PlotSpec(
        name="trend_forest_plot",
        label="Trend Forest Plot (Sen Slope ± CI)",
        category="Trends & Time Series",
        backend="matplotlib",
        description="Per-site Sen slope with its pre-computed confidence interval, coloured by likelihood.",
        data_kind="trend",
        col_params=(
            ColumnParam("site_col", "site_id", "Site column", optional=False),
            ColumnParam("value_col", "sen_slope", "Slope column", optional=False),
            ColumnParam("lci_col", "trend_lci", "Lower CI column", optional=False),
            ColumnParam("uci_col", "trend_uci", "Upper CI column", optional=False),
            ColumnParam("likelihood_col", "trend_confidence", "Likelihood column", optional=True),
        ),
        extra_params={"max_rows": 40},
    ),
    "trend_likelihood_bar": PlotSpec(
        name="trend_likelihood_bar",
        label="Full-Likelihood Diverging Bar (9 Levels)",
        category="Trends & Time Series",
        backend="matplotlib",
        description="LAWA-style diverging bar of all nine IPCC likelihood categories per indicator.",
        data_kind="trend",
        col_params=(
            ColumnParam("group_col", "indicator", "Group column", optional=False),
            ColumnParam("likelihood_col", "trend_confidence", "Likelihood column", optional=False),
        ),
        extra_params={"show_not_analysed": False},
    ),
    "grade_transition_heatmap": PlotSpec(
        name="grade_transition_heatmap",
        label="Grade Transition Matrix (From → To)",
        category="Trends & Time Series",
        backend="matplotlib",
        description="Static from→to band heatmap of site counts between two periods.",
        col_params=(
            ColumnParam("site_col", "site_id", "Site column", optional=False),
            ColumnParam("band_col", "state_band", "State band column", optional=False),
        ),
    ),
    "distance_to_threshold_plot": PlotSpec(
        name="distance_to_threshold_plot",
        label="Distance-to-Threshold Dot Plot",
        category="State & Compliance",
        backend="matplotlib",
        description="Site values against band edges and the bottom line, flagging sites near a worse band.",
        col_params=(
            ColumnParam("site_col", "site_id", "Site column", optional=False),
            ColumnParam("value_col", "state_value", "Value column", optional=False),
        ),
        extra_params={"margin_pct": 10.0},
    ),
    "monitoring_coverage_heatmap": PlotSpec(
        name="monitoring_coverage_heatmap",
        label="Monitoring Coverage Heatmap",
        category="State & Compliance",
        backend="matplotlib",
        description="Site x indicator grid of Full / Preliminary / Missing results.",
        col_params=(
            ColumnParam("site_col", "site_id", "Site column", optional=False),
            ColumnParam("indicator_col", "indicator", "Indicator column", optional=False),
            ColumnParam("filter_col", "filter_ok", "Data sufficiency column", optional=True),
        ),
        extra_params={"max_sites": 60},
    ),
    "fmu_choropleth_map": PlotSpec(
        name="fmu_choropleth_map",
        label="FMU Choropleth (% of Sites Meeting Target)",
        category="Maps",
        backend="matplotlib",
        description="FMU polygons filled by the % of sites in the target bands, with n per FMU.",
        data_kind="spatial",
        col_params=(
            ColumnParam("group_col", "zone", "FMU / zone column", optional=False),
            ColumnParam("band_col", "state_band", "State band column", optional=False),
        ),
        extra_params={"min_sites": 1},
    ),
    "small_multiple_maps": PlotSpec(
        name="small_multiple_maps",
        label="Small-Multiple Map Grid (One Map per Indicator)",
        category="Maps",
        backend="matplotlib",
        description="One mini static map per indicator with a shared legend and extent.",
        data_kind="spatial",
        col_params=(
            ColumnParam("facet_col", "indicator", "Panel (facet) column", optional=False),
            ColumnParam("x_col", "x", "X / Easting column", optional=False),
            ColumnParam("y_col", "y", "Y / Northing column", optional=False),
        ),
        extra_params={"mode": "state", "ncols": 3},
    ),
    "fmu_icon_array_card": PlotSpec(
        name="fmu_icon_array_card",
        label="FMU Icon-Array Cards (N of M Sites)",
        category="Scorecards & Infographics",
        backend="matplotlib",
        description="Pictogram card per FMU: one icon per site, hollow when below target.",
        col_params=(
            ColumnParam("group_col", "zone", "FMU / zone column", optional=False),
            ColumnParam("band_col", "state_band", "State band column", optional=False),
        ),
        extra_params={"icon": "drop", "ncols": 2},
    ),
    "grade_shift_strip": PlotSpec(
        name="grade_shift_strip",
        label="Then vs Now Grade-Shift Strip",
        category="Scorecards & Infographics",
        backend="matplotlib",
        description="Per FMU, the band mix in the first period above the latest, with net change.",
        col_params=(
            ColumnParam("group_col", "zone", "FMU / zone column", optional=False),
            ColumnParam("band_col", "state_band", "State band column", optional=False),
        ),
        extra_params={"consistent_sites": False},
    ),
    "criteria_ratio_plot": PlotSpec(
        name="criteria_ratio_plot",
        label="Result vs Own Limit (Ratio to Criterion)",
        category="State & Compliance",
        backend="matplotlib",
        description=(
            "Each result as a multiple of its own site-specific limit (log scale, > 1× fails);"
            " one attribute → one row per site, several → one row per criterion."
        ),
        col_params=(
            ColumnParam("value_col", "state_value", "Statistic column", optional=False),
            ColumnParam("criteria_col", "criteria_value", "Limit column", optional=False),
            ColumnParam("site_col", "site_id", "Site column", optional=False),
            ColumnParam("attribute_col", "attribute", "Criterion column", optional=False),
        ),
        extra_params={"max_rows": 40, "show_interim": True},
    ),
    "discharge_effect_chart": PlotSpec(
        name="discharge_effect_chart",
        label="Discharge Effect vs Consent Limit",
        category="Discharges",
        backend="matplotlib",
        description=(
            "One Plan discharge sheet: upstream → downstream change per discharge against its"
            " own consent limit, one panel per criterion."
        ),
        data_kind="discharge",
        col_params=(
            ColumnParam("site_col", "discharge_site", "Discharge column", optional=False),
            ColumnParam("criteria_col", "discharge_criteria", "Criterion column", optional=False),
            ColumnParam("stat_col", "discharge_stat", "Statistic column", optional=False),
            ColumnParam("limit_col", "discharge_limit", "Limit column", optional=False),
        ),
        extra_params={"ncols": 2, "annotate": False},
    ),
    "criteria_failure_ranking": PlotSpec(
        name="criteria_failure_ranking",
        label="Criteria Most Often Not Met",
        category="State & Compliance",
        backend="matplotlib",
        description=(
            "One Plan criteria ranked by the number of sites not meeting them (Final results);"
            " Interim failures shown as a separate lighter bar."
        ),
        col_params=(
            ColumnParam("attribute_col", "attribute", "Criterion column", optional=False),
            ColumnParam("result_col", "state_band", "Pass/fail column", optional=False),
        ),
        extra_params={"top_n": 15, "measure": "count"},
    ),
    "compliance_period_dots": PlotSpec(
        name="compliance_period_dots",
        label="Criteria Met by Period (Dots)",
        category="State & Compliance",
        backend="matplotlib",
        description=(
            "Share of counted results meeting each criterion in every assessment period: one"
            " shape per period on each criterion's row, the latest a larger dark circle, with"
            " the change since the previous period."
        ),
        col_params=(
            ColumnParam("attribute_col", "attribute", "Criterion column", optional=False),
            ColumnParam("period_col", "period", "Period column", optional=False),
            ColumnParam("result_col", "state_band", "Pass/fail column", optional=False),
        ),
        extra_params={"min_n": 5},
    ),
    "criteria_met_bars": PlotSpec(
        name="criteria_met_bars",
        label="Criteria Met (Final and Interim Shades)",
        category="State & Compliance",
        backend="matplotlib",
        description=(
            "Share of counted results meeting each criterion as a 100% bar, worst first;"
            " Interim results in a lighter shade when they are counted (Step 4 → Results"
            " counted: Final + Interim)."
        ),
        col_params=(
            ColumnParam("attribute_col", "attribute", "Criterion column", optional=False),
            ColumnParam("result_col", "state_band", "Pass/fail column", optional=False),
        ),
        extra_params={"interim_shade": True},
    ),
    "criteria_met_donuts": PlotSpec(
        name="criteria_met_donuts",
        label="Criteria Met Donuts (by Group)",
        category="State & Compliance",
        backend="matplotlib",
        description=(
            "One donut per group (water body by default) plus an All results donut: the"
            " share of counted results meeting their criteria, Interim in a lighter shade."
        ),
        col_params=(
            ColumnParam("group_col", "site_type", "Group column"),
            ColumnParam("result_col", "state_band", "Pass/fail column", optional=False),
        ),
        extra_params={"interim_shade": True, "ncols": 3},
    ),
    "result_limit_lollipop": PlotSpec(
        name="result_limit_lollipop",
        label="Result vs Limit by Site (Lollipop)",
        category="State & Compliance",
        backend="matplotlib",
        description=(
            "Each site's statistic against its own limit, one panel per criterion, best"
            " sites first; hollow markers are Interim, grey are not counted."
        ),
        col_params=(
            ColumnParam("site_col", "site_id", "Site column", optional=False),
            ColumnParam("value_col", "state_value", "Statistic column", optional=False),
            ColumnParam("limit_col", "criteria_value", "Limit column", optional=False),
            ColumnParam("result_col", "state_band", "Pass/fail column", optional=False),
        ),
    ),
    "longitudinal_profile_plot": PlotSpec(
        name="longitudinal_profile_plot",
        label="Longitudinal Profile (Upstream → Downstream)",
        category="State & Compliance",
        backend="matplotlib",
        description=(
            "Sites along one river in upstream-to-downstream order (Step 3 → Display Order or"
            " the site_order column), each result ÷ its limit; sites below discharges marked."
        ),
        col_params=(
            ColumnParam("site_col", "site_id", "Site column", optional=False),
            ColumnParam("attribute_col", "attribute", "Criterion column", optional=False),
            ColumnParam("value_col", "state_value", "Statistic column", optional=False),
            ColumnParam("criteria_col", "criteria_value", "Limit column", optional=False),
        ),
        extra_params={"catchment": "", "max_attributes": 4},
    ),
    "site_compliance_map": PlotSpec(
        name="site_compliance_map",
        label="Site Compliance Map (Rings)",
        category="Maps",
        backend="matplotlib",
        description=(
            "Each site as a ring split into One Plan criteria met / not met (Final results),"
            " placed on NZTM coordinates; optional FMU boundary."
        ),
        col_params=(
            ColumnParam("site_col", "site_id", "Site column", optional=False),
            ColumnParam("x_col", "x", "X (easting) column", optional=False),
            ColumnParam("y_col", "y", "Y (northing) column", optional=False),
            ColumnParam("result_col", "state_band", "Pass/fail column", optional=False),
        ),
        extra_params={"label_sites": False},
    ),
    "site_network_map": PlotSpec(
        name="site_network_map",
        label="Monitoring Network Map (Sites by Water Body)",
        category="Maps",
        backend="matplotlib",
        description=(
            "One dot per site coloured by water body (River SoE, River impact, Lake, Estuary,"
            " Coastal) on NZTM coordinates; optional FMU boundary."
        ),
        col_params=(
            ColumnParam("site_col", "site_id", "Site column", optional=False),
            ColumnParam("x_col", "x", "X (easting) column", optional=False),
            ColumnParam("y_col", "y", "Y (northing) column", optional=False),
        ),
    ),
    "discharge_pair_matrix": PlotSpec(
        name="discharge_pair_matrix",
        label="Above vs Below Discharges (Site Pairs)",
        category="Discharges",
        backend="matplotlib",
        description=(
            "River sites paired upstream (u/s) and downstream (d/s) of each discharge from"
            " their names: ▲ above and ▼ below for each criterion, shaded where a criterion"
            " met above is not met below. One period at a time."
        ),
        extra_params={"max_criteria": 12},
    ),
    "discharge_pair_dots": PlotSpec(
        name="discharge_pair_dots",
        label="Above vs Below Discharges (Values vs Limit)",
        category="Discharges",
        backend="matplotlib",
        description=(
            "The result above (circle) and below (diamond) each discharge against the limit,"
            " one panel per criterion; hollow markers are Interim, grey Insufficient. One"
            " period at a time."
        ),
        extra_params={"max_criteria": 4},
    ),
    "criteria_failure_ranking_plotly": PlotSpec(
        name="criteria_failure_ranking_plotly",
        label="Criteria Most Often Not Met (Interactive)",
        category="State & Compliance",
        backend="plotly",
        description=(
            "Interactive Plotly version of the most-failed criteria chart: hover for the"
            " counts behind each bar (Final and Interim)."
        ),
        col_params=(
            ColumnParam("attribute_col", "attribute", "Criterion column", optional=False),
            ColumnParam("result_col", "state_band", "Pass/fail column", optional=False),
        ),
        extra_params={"top_n": 15, "measure": "count"},
    ),
    "site_compliance_map_plotly": PlotSpec(
        name="site_compliance_map_plotly",
        label="Site Compliance Map (Interactive)",
        category="Maps",
        backend="plotly",
        description=(
            "Interactive Plotly map: each site coloured by % of criteria met (Final) and"
            " sized by results assessed; hover for counts. Basemap off = offline-safe."
        ),
        col_params=(
            ColumnParam("site_col", "site_id", "Site column", optional=False),
            ColumnParam("x_col", "x", "X (easting) column", optional=False),
            ColumnParam("y_col", "y", "Y (northing) column", optional=False),
            ColumnParam("result_col", "state_band", "Pass/fail column", optional=False),
        ),
        extra_params={"basemap": True, "map_style": "carto-positron", "zoom": 7.5},
    ),
    "one_plan_fmu_card": PlotSpec(
        name="one_plan_fmu_card",
        label="One Plan FMU Summary Card",
        category="Scorecards & Infographics",
        backend="matplotlib",
        description=(
            "One page per FMU: % of criteria met (Final), Interim / Insufficient counts,"
            " change since the previous period, top failing criteria and a locator map."
        ),
        col_params=(
            ColumnParam("fmu_col", "zone", "FMU column", optional=False),
            ColumnParam("site_col", "site_id", "Site column", optional=False),
            ColumnParam("attribute_col", "attribute", "Criterion column", optional=False),
            ColumnParam("result_col", "state_band", "Pass/fail column", optional=False),
        ),
        extra_params={"fmu": "", "top_n": 3},
    ),
    "summary_stats_range_plot": PlotSpec(
        name="summary_stats_range_plot",
        label="Summary Statistics Range by Site",
        category="Discharges",
        backend="matplotlib",
        description=(
            "Summary Stats sheet: p05 – p95 bar and median dot per site for one analyte;"
            " hollow where samples are insufficient."
        ),
        data_kind="stats",
        col_params=(
            ColumnParam("site_col", "stats_site", "Site column", optional=False),
            ColumnParam("analyte_col", "stats_analyte", "Analyte column", optional=False),
            ColumnParam("stat_col", "stats_type", "Statistic-name column", optional=False),
            ColumnParam("value_col", "stats_value", "Value column", optional=False),
        ),
        extra_params={"analyte": "", "max_sites": 40, "sort": "median"},
    ),
}

# Public API registries for non-plot subpackages (used by coverage test & app steps)
IO_REGISTRY: dict[str, str] = {
    "read_results": "Step 2 — Upload CSV / Excel / Parquet results",
    "merge_period_files": "Step 2 — Multi-period file uploader & merger",
    "read_spatial": "Step 2 — Upload GeoJSON / GeoPackage / Shapefile boundary",
    "read_one_plan_workbook": "Step 2 — One Plan workbook: read the One Plan sheets",
    "restore_pass_flags": "Step 2 — Single-file uploads: 1.0 / 0.0 pass flags back to True / False",
    "label_unassigned_sites": "Step 2 — One Plan workbook: label sites with no FMU (warns)",
}

TRANSFORM_REGISTRY: dict[str, str] = {
    "audit_results_data": "Step 3 — Pre-flight QA audit panel",
    "split_full_and_preliminary": "Step 3 — Full vs Preliminary split toggle",
    "filter_sites": "Step 3 — Interactive multi-facet filter controls",
    "split_by_site_group": "Step 3 — Split dataset by site type or status",
    "merge_state_and_trends": "Step 2 — Separate State + Trend file merger",
    "combine_period_dataframes": "Step 2 — Multi-period DataFrame stacker",
    "assign_zones": "Step 3 — Assign zones via lookup table upload",
    "assign_zones_spatial": "Step 3 — Assign zones via spatial boundary join",
    "override_site_zones": "Step 3 — Per-site manual zone override editor",
    "guess_zone_name_column": "Load data → Match sites to these FMUs: default name field",
    "summarise_zone_changes": "Load data → Match sites to these FMUs: before / after table",
    "derive_pass_fail": "Step 3 — Derive One Plan Pass/Fail/Insufficient labels",
    "derive_trend_direction_3level": "Step 3 — Derive 3-level Improving/Indeterminate/Degrading",
    "pair_upstream_downstream": "Step 3 — Pair long-format u/s & d/s records",
    "order_categories": "Step 3 — Apply canonical category ordering",
    "apply_display_labels": "Step 3 — Apply display labels from config",
    "standardize_columns": "Step 3 — Standardize column names to canonical schema",
    "summarise_by_group": "Step 3 — Group summary aggregation",
    "validate_columns": "Step 3 — Column presence validation check",
    "build_fmu_vs_region_table": "Step 5 — FMU vs Whole Region summary table",
    "build_network_summary_table": "Step 5 — Monitoring network summary table",
    "build_data_sufficiency_table": "Step 5 — Data sufficiency & sample count table",
    "build_indicator_coverage_table": "Step 5 — Indicator coverage matrix",
    "build_exceedance_watchlist_table": "Step 5 — Exceedance / D-band & Fail watchlist",
    "build_site_master_table": "Step 5 — Site master appendix table",
    "build_grade_change_table": "Step 5 — Period-to-period grade shift table",
    "build_top_movers_table": "Step 5 — Top improving & degrading sites table",
    "select_top_bottom_sites": "Step 5 — Best N & Worst N sites selector",
    "build_attribute_band_table": "Step 5 — NPS-FM attribute band table (FMU x attribute)",
    "build_trend_likelihood_table": "Step 5 — Trend likelihood summary table",
    "build_grade_transition_matrix": "Step 4 & 5 — From→to band transition matrix",
    "normalize_trend_likelihood": "Step 4 — 9-level likelihood labels for trend plots",
    "summarise_pass_rate": "Step 4 — % meeting target per FMU (choropleth)",
    "classify_data_status": "Step 3 — Final / Interim / Insufficient counts",
    "add_data_status": "Step 3 — Add DataStatus column",
    "split_by_data_status": "Step 3 — Final / Interim / Insufficient counts",
    "mask_insufficient_results": "Step 3 — Blank results on Insufficient rows (One Plan demo)",
    "audit_status_vocabulary": "Step 3 — Compare status labels across sheets",
    "find_data_issues": "Step 3 — Row-level data checks",
    "find_discharge_issues": "Step 3 — Discharge sheet checks (statistic vs consent limit)",
    "summarise_data_issues": "Step 3 — Data-issue counts",
    "infer_indicator_directions": "Step 3 — Directions inferred from BelowPasses",
    "disambiguate_labels": "Step 3 — Make shared criterion labels unique",
    "build_site_period_presence": "Step 3 / Step 5 — Site × period presence table",
    "filter_consistent_sites": "Step 3 — Consistent-site filter; grade_shift_strip option",
    "discharge_lookup_template": "Step 2 — Blank discharge lookup download",
    "link_discharges": "Step 2 — Attach FMU / coordinates to discharges",
    "pivot_summary_stats": "Step 5 — Summary-statistics table",
    "build_monitoring_coverage": "Step 4 — Coverage grid behind the coverage heatmap",
    "summarise_compliance_change": "Step 5 — % met change between periods (same sites)",
    "summarise_criteria_failures": "Step 5 — Criteria most often not met table",
    "summarise_site_compliance": "Step 5 — Criteria met per site table",
    "ordered_levels": "Step 3 — Display Order tab (groups, indicators, sites, periods)",
    "site_order_template": "Step 3 — Display Order tab: download site order template",
    "apply_site_order": "Step 3 — Display Order tab: upload site order (upstream→downstream)",
    "select_site_types": "Sidebar — Site types (River / Lake / Estuary / Beach) for charts",
    "select_area": "Explore / Tables / Batch export — Area: whole region or one FMU",
    "select_results": "Check data — Results to include in % met (statuses, flow-limited results)",
    "assign_water_body": "Report — River SoE / River impact / Lake / Estuary / Coastal groups",
    "find_discharge_site_pairs": "Report & Discharges — Sites above / below each discharge",
    "pair_discharge_sites": "Report — Above / below discharge table and appendix D",
}

REPORTING_REGISTRY: dict[str, str] = {
    "build_one_plan_report": "Report — One-click One Plan report (Word, HTML pack, figures ZIP)",
    "create_npsfm_report_template": "Step 6 — Generate/download NPS-FM Word template",
    "create_one_plan_report_template": "Step 6 — Generate/download One Plan Word template",
    "create_starter_docx_template": "Step 6 — Generate/download minimal starter Word template",
    "render_docx_report": "Step 6 — Render populated Word (.docx) report for download",
    "add_styled_table": "Step 6 — Append color-coded summary tables to Word report",
    "build_html_companion": "Step 6 — Build & download interactive HTML Companion Pack",
    "CaptionTracker": "Step 6 — Sequential Figure/Table caption numbering",
    "generate_figure_caption": "Step 4 & 6 — Auto-generate data-driven figure captions",
    "export_excel_report_pack": "Step 5 — Download every basket table as a multi-sheet Excel pack",
    "add_report_table": "Report — Tables inside the One Plan report sections and appendices",
}

PLOT_HELPERS_REGISTRY: dict[str, str] = {
    "save_figure": "Step 4 & 7 — Export Matplotlib/Plotly/Folium figures",
    "batch_export_by_group": "Step 7 — Batch-generate figures per FMU/group into ZIP",
    "small_multiples": "Step 4 — Multi-Panel expander: one panel per indicator / FMU",
    "add_source_note": "Step 4 — Text & annotations: source / footnote line",
    "add_callout": "Step 4 — Text & annotations: callout with arrow",
    "add_reference_line": "Step 4 — Text & annotations: labelled reference line",
    "add_reference_band": "Step 4 — Text & annotations: shaded band",
    "relabel": "Step 4 — Text & annotations: axis and legend labels",
    "export_one_plan_fmu_figures": "Step 6 & 7 — One Plan FMU chapters and FMU pack (ZIP)",
}

# Explicit, justified exclusions from interactive UI controls
NOT_APPLICABLE: dict[str, dict[str, str]] = {
    "io": {
        "ONE_PLAN_SHEETS": "Constant: default sheet names read by read_one_plan_workbook.",
    },
    "transform": {
        "AuditReport": "Return dataclass of audit_results_data (displayed in Step 3 QA panel).",
        "TREND_LIKELIHOOD_LEVELS": "Constant: canonical 9-level order used by the trend plots.",
        "DATA_STATUS_LEVELS": "Constant: Final / Interim / Insufficient order.",
        "DISCHARGE_LOOKUP_COLUMNS": "Constant: default columns of discharge_lookup_template.",
        "period_span_years": "Helper used by find_data_issues (years in a period label).",
        "as_band_labels": "Helper: band templates show boolean pass columns as Pass / Fail.",
        "read_discharge_pairs": "Used by build_one_plan_report(discharge_pairs=...): pairs from a table.",
        "ORDER_KINDS": "Constant: groups / indicators / sites / periods order kinds.",
        "apply_category_orders": "Helper for scripts; plots apply category_orders directly.",
        "infer_order_kind": "Helper used by ordered_levels and the Display Order tab.",
        "reorder_index": "Helper used by summarise_by_group (Step 3 group summary).",
        "is_pass_fail_like": "Helper: plots detect boolean pass columns automatically.",
        "pass_fail_labels": "Helper: plots map boolean pass columns to Pass / Fail.",
        "FLOW_LIMITED_OPTIONS": "Constant: count / interim / exclude choices for FlowOK False.",
        "counts_results": "Decorator adding count_statuses / flow_limited to plots and tables.",
        "describe_flow_rule": "Helper: the flow-rule sentence in report captions.",
        "summarise_compliance_by_period": "Helper: the data behind compliance_period_dots.",
        "summarise_met_by_status": "Helper: the data behind criteria_met_bars.",
        "order_sites_by_compliance": "Helper for scripts: a best-to-worst site_order= list.",
        "describe_result_selection": "Helper: the 'Results counted' note under outputs.",
        "flow_limited_mask": "Helper used by select_results and the flow-limited markers.",
        "resolve_result_selection": "Helper: resolves the Step 4 selection against config.",
        "result_status": "Helper used by select_results (status after the flow rule).",
        "site_type_filter": "Decorator adding site_types= to the One Plan plots and tables.",
        "WATER_BODIES": "Constant: water-body names written by assign_water_body.",
        "PAIR_EFFECTS": "Constant: above / below outcome names of pair_discharge_sites.",
    },
    "plots": {
        "FMU_FIGURES": "Constant: figure names drawn by export_one_plan_fmu_figures.",
        "slugify": "Internal filename sanitization helper used automatically on downloads.",
        "add_map_background": "Drawn automatically by the static maps (Settings: map background).",
        "nz_regions": "Helper: names of the regions in the bundled NZ map background.",
    },
    "reporting": {
        "apply_document_styles": "Applied automatically to the Word report templates.",
        "fit_figures_to_page": "Applied by the report builders (config.document).",
        "compress_docx_images": "Applied by the report builders (config.document).",
        "one_plan_data_rules": "Written by build_one_plan_report (Appendix F, summary in 1.7).",
        "one_plan_glossary": "Written by build_one_plan_report (Glossary).",
        "ONE_PLAN_GLOSSARY": "The terms one_plan_glossary chooses from (a constant).",
    },
}


RECOMMENDED_CATEGORY = "Recommended"
# Charts offered first for each assessment (preset), most useful first.
RECOMMENDED: dict[str, list[str]] = {
    "horizons_one_plan": [
        "one_plan_fmu_card",
        "criteria_failure_ranking",
        "site_compliance_map",
        "compliance_dot_matrix",
        "longitudinal_profile_plot",
        "criteria_ratio_plot",
        "pass_fail_bar",
        "compliance_period_dots",
        "criteria_met_bars",
        "criteria_met_donuts",
        "result_limit_lollipop",
        "site_compliance_map_plotly",
        "discharge_effect_chart",
        "discharge_pair_matrix",
        "discharge_pair_dots",
        "summary_stats_range_plot",
    ],
    "npsfm_lawa": [
        "state_band_bar",
        "fmu_state_map",
        "trend_diverging_bar",
        "state_trend_quadrant",
        "state_trend_heatmap",
        "grade_matrix",
        "grade_summary_over_time",
        "state_lollipop",
        "ecosystem_flower_plot",
        "catchment_report_card",
    ],
}


def recommended_specs(preset: str) -> list[PlotSpec]:
    """PlotSpecs recommended for ``preset`` (empty for unknown presets)."""
    return [PLOT_SPECS[n] for n in RECOMMENDED.get(preset, []) if n in PLOT_SPECS]


def categories() -> list[str]:
    """Return ordered unique plot categories."""
    seen: list[str] = []
    for spec in PLOT_SPECS.values():
        if spec.category not in seen:
            seen.append(spec.category)
    return seen


def specs_by_category(category: str) -> list[PlotSpec]:
    """Return PlotSpecs belonging to ``category``."""
    return [s for s in PLOT_SPECS.values() if s.category == category]


# ---------------------------------------------------------------------------
# Column default suggestions
# ---------------------------------------------------------------------------
# Common column names for parameters that have no config key. Used so the column
# pickers in Step 4 default to a sensible column instead of the DataFrame's first one.
COLUMN_CANDIDATES: dict[str, tuple[str, ...]] = {
    "start_col": ("Baseline", "UpstreamValue", "Upstream_Value", "Start", "Before"),
    "end_col": ("Current", "DownstreamValue", "Downstream_Value", "End", "After"),
    "upstream_val_col": ("UpstreamValue", "Upstream_Value", "Upstream"),
    "downstream_val_col": ("DownstreamValue", "Downstream_Value", "Downstream"),
    "upstream_value_col": ("UpstreamValue", "Upstream_Value", "Upstream"),
    "downstream_value_col": ("DownstreamValue", "Downstream_Value", "Downstream"),
    "from_col": ("BaselineGrade", "UpstreamGrade", "Upstream_Grade", "FromGrade", "From"),
    "to_col": ("CurrentGrade", "DownstreamGrade", "Downstream_Grade", "ToGrade", "To"),
    "upstream_grade_col": ("UpstreamGrade", "Upstream_Grade"),
    "downstream_grade_col": ("DownstreamGrade", "Downstream_Grade"),
    "site_col": ("DischargeSite", "Site", "SiteID", "sID"),
    "label_col": ("DischargeSite", "Site", "SiteID", "sID"),
    "date_col": ("Date", "SampleDate", "DateTime", "Datetime"),
    "censored_col": ("Censored", "Censor", "LeftCensored", "IsCensored"),
    "season_col": ("Season",),
    "month_col": ("Month",),
    "order_col": ("DistanceKm", "Distance", "Order", "SiteOrder"),
    "target_col": ("Target", "TargetValue"),
    "interim_col": ("Interim", "IsInterim"),
}


def _norm(name: str) -> str:
    return "".join(ch for ch in str(name).lower() if ch.isalnum())


def suggest_column(
    cp: ColumnParam,
    available: list[str],
    config_columns: dict[str, Any],
    fn_default: Any = None,
) -> str | None:
    """Return the best default column for ``cp`` among ``available`` (or None).

    Order: config-mapped column > the function's own default > known candidate names
    (case/punctuation-insensitive). Required params fall back to the first column;
    optional params fall back to None.
    """
    preferred: list[str] = []
    if cp.config_key and isinstance(config_columns.get(cp.config_key), str):
        preferred.append(config_columns[cp.config_key])
    if isinstance(fn_default, str):
        preferred.append(fn_default)
    preferred.extend(COLUMN_CANDIDATES.get(cp.param, ()))

    for name in preferred:
        if name in available:
            return name
    by_norm = {_norm(c): c for c in available}
    for name in preferred:
        if _norm(name) in by_norm:
            return by_norm[_norm(name)]
    if cp.optional or not available:
        return None
    return available[0]


def groups_by_indicator(spec: PlotSpec) -> bool:
    """True if a plot draws one mark/group per indicator (so slicing to one would be wrong)."""
    return any(
        cp.config_key in ("indicator", "attribute") and not cp.optional for cp in spec.col_params
    )


def default_plot_title(
    spec: PlotSpec,
    *,
    indicator: str | None = None,
    period: str | None = None,
    labels: dict[str, str] | None = None,
    group: str | None = None,
) -> str:
    """Build a data-driven default title, e.g. ``"Dissolved Reactive Phosphorus — State Band
    Distribution, 2020-2025"``, from the current indicator / period slice.

    ``indicator`` / ``period`` of ``None`` or ``"(All)"`` are left out; ``labels`` maps raw
    indicator codes to display names (``Config.labels``); ``group`` adds "by <group>"
    (e.g. "subzone") before the period.
    """
    labels = labels or {}
    parts = [spec.label]
    if indicator and indicator != "(All)":
        parts.insert(0, labels.get(indicator, indicator))
    title = " — ".join(parts)
    if group:
        title += f" by {group}"
    if period and period != "(All)":
        title += f", {period}"
    return title
