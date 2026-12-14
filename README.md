# stplot

[![PyPI version](https://img.shields.io/pypi/v/stplot.svg)](https://pypi.org/project/stplot/)
[![Python versions](https://img.shields.io/pypi/pyversions/stplot.svg)](https://pypi.org/project/stplot/)
[![CI](https://github.com/LukeAFullard/stplot/actions/workflows/ci.yml/badge.svg)](https://github.com/LukeAFullard/stplot/actions/workflows/ci.yml)

**State and Trends processing, templated plotting, and automated reporting in Python.**

`stplot` provides reusable Python functions for post-processing pre-computed environmental state and trends results (e.g., NZ NPS-FM / LAWA and Horizons Regional Council One Plan) and generating publication-ready, visually consistent charts, maps, Word reports, and interactive HTML companions.

---

## Installation

Install the core package from PyPI:

```bash
pip install stplot
```

Or with all optional extras (Excel, Parquet, Plotly, GeoPandas/Folium, Word reporting):

```bash
pip install "stplot[all]"
```

With [`uv`](https://docs.astral.sh/uv/):

```bash
uv add stplot
# or with extras:
uv add "stplot[all]"
```

### Optional Extras

| Extra | Packages | Enables |
| --- | --- | --- |
| `excel` | `openpyxl` | Reading `.xlsx` / `.xls` workbooks and multi-period Excel merging |
| `parquet` | `pyarrow` | Reading `.parquet` files |
| `interactive` | `plotly` | Interactive Plotly charts (`state_over_time`, `grade_matrix`, lollipops, etc.) |
| `geo` | `geopandas`, `shapely`, `folium` | Spatial zone joins, static publication maps, and interactive Folium maps |
| `report` | `python-docx`, `docxtpl` | Automated Word (`.docx`) report template generation and rendering |
| `all` | All of the above | Full feature set |
| `dev` | `pytest`, `ruff` | Local testing and linting |

---

## Scope

### What `stplot` IS for
1. **Processing results files** — Loading state and trends outputs (CSV, Excel, Parquet, plus optional shapefiles/GeoPackages/GeoJSON or API lookups), merging separate State/Trend or multi-period files, running pre-flight QA checks, assigning sites to management zones, filtering, aggregating, and reshaping data for visualization.
2. **Templated plotting & mapping** — Generating standardized static and interactive charts, infographics, and maps with a consistent visual identity (palettes, category ordering, typography, human-readable log axes, annotations, and export settings).
3. **Templated reporting** — Populating domain-split Word (`.docx`) report templates with figures, automated captions, and styled summary tables, alongside self-contained interactive HTML companion packs.

### What `stplot` is NOT for
- **Calculating state or trends** — Statistical calculations (e.g., percentiles, attribute grading/band assignment from raw time series, Mann-Kendall tests, Sen slopes) are performed upstream by dedicated tools. `stplot` consumes those pre-computed results files.

---

## Key Design Principles

- **Hybrid configuration**: Project defaults (column name mappings, semantic color palettes, category orderings, indicator polarities, typography, and figure dimensions) live in YAML/TOML configs, while any function parameter can override those defaults at call time.
- **No hardcoded schemas**: Functions accept column mappings via config or explicit keyword arguments so different upstream result formats work without rewriting plotting code.
- **Consistent look across backends**: Shared theme tokens (colors, fonts, labels, log-axis tick formatting, legend layouts) are translated into backend-specific templates for:
  - **Static charts**: `matplotlib`, `seaborn`
  - **Interactive charts**: `plotly`
  - **Static & interactive maps**: `geopandas`, `folium`
- **Composable transforms**: Preprocessing steps (merging, QA splitting, zone assignment, grouping, category ordering, summary tables) are pure, non-mutating functions that return tidy `pandas.DataFrame` / `geopandas.GeoDataFrame` objects ready for any plot or report template.

---

## Quick Start

This runs as it is: it makes a small results table, then draws and saves a chart.

```python
import pandas as pd

import stplot as stp

# Load a built-in preset ("npsfm_lawa" or "horizons_one_plan") or a custom YAML/TOML file
cfg = stp.load_config("npsfm_lawa")

# 1. Your pre-computed state results: one row per site and indicator. With your own
#    file, use df = stp.io.read_results("results.csv") (CSV, Excel or Parquet).
df = pd.DataFrame({
    "sID": [f"Site {i}" for i in range(1, 9)],
    "Freshwater.Management.Unit.FMU": ["Upper"] * 4 + ["Lower"] * 4,
    "npID": ["NO3"] * 8,
    "Period": ["2020-2025"] * 8,
    "NOF_Grade": ["A", "A", "B", "C", "B", "C", "C", "D"],
})
df = stp.transform.order_categories(df, config=cfg)

# 2. A templated chart (columns come from the preset; any can be overridden per call)
fig, ax = stp.plots.state_band_bar(
    df,
    group_col="Freshwater.Management.Unit.FMU",  # overrides config.columns["zone"] if needed
    title="Nitrate state by FMU",
    config=cfg,
)
stp.plots.save_figure(fig, "outputs/state_by_fmu.png", config=cfg)
```

See **every chart, map and infographic** stplot can draw, with its function name, in the [Gallery](docs/gallery.md). Browse **75 runnable scripts and rendered previews** in the [Examples](examples/README.md).

---

## Browser App (stlite — No Python Install Required)

`stplot` includes a single-file, serverless browser application in [webapp/index.html](webapp/index.html) powered by [`stlite`](https://stlite.net/) (Streamlit on Pyodide/WebAssembly) running `stplot[all]` entirely client-side:

- Four steps — **Load → Check → Explore → Report** — for either a **One Plan compliance** or an **NPS-FM state & trends** assessment (chosen in the sidebar; sets columns, recommended charts, wording and report template).
- Loads One Plan workbooks, CSV / Excel / Parquet results, separate State + Trend files, several period files, custom YAML/TOML configs and spatial boundaries.
- Checks run automatically on load; pick charts from a **gallery with previews** (recommended ones first), capture interactive Plotly charts as PNGs for Word, and download populated **`.docx` reports**, **HTML Companion Packs**, or **batch ZIPs**.
- **One-click One Plan report**: the Word report, the HTML pack and a ZIP of every figure in one go (`stplot.reporting.build_one_plan_report`).
- **Area**: every chart, table and batch export can be drawn for the **whole region** or for **one FMU**; the choice carries across pages, titles and captions name the FMU, and maps zoom to its boundary. Charts grouped by FMU can **Group by** subzone, catchment, water body, site type or SoE / impact instead, and the pass / fail bar can draw **one bar per FMU** (or subzone, water body ...) for the region.
- **Site types** (River / Lake / Estuary / Beach) in the sidebar limit every chart, table and report; each chart can narrow them further (river profiles use rivers only). **River sites** chooses SoE and impact, SoE only or impact only; the pass / fail bar and the criteria ranking can show SoE and impact sites side by side.
- FMU outlines can be fetched from the web layer named in the settings (`spatial_sources`) or uploaded.
- Synthetic demo data for both assessments; "Show Python function names" reveals the `stplot` call behind each control.

Run locally with:
```bash
python -m http.server 8000 --directory webapp
```
Or deploy automatically to GitHub Pages via [.github/workflows/pages.yml](.github/workflows/pages.yml) (see [webapp/README.md](webapp/README.md)).

---

## Configuration Model (Hybrid & Multi-Preset)

`stplot` ships with built-in YAML presets in [configs/](configs/) (and packaged in `stplot.config.presets`):

- **`default` / `npsfm_lawa`** ([configs/default.yaml](configs/default.yaml)) — NZ NPS-FM / LAWA state bands (`NOF_Grade`: `A`–`E`) and IPCC/LWP trend likelihoods (`DirectionConf`, `Improving_Confidence`, `AnnualSenSlope`), NZTM coordinates (`NZTM.X`, `NZTM.Y`, `EPSG:2193`), indicator polarities (`higher_is_better` / `lower_is_better`), and FMU/subzone groupings.
- **`horizons_one_plan`** ([configs/horizons_one_plan.yaml](configs/horizons_one_plan.yaml)) — Horizons One Plan compliance reporting, matched to the State workbooks (`Site.Name`, `VarName`, `CriteriaName`, boolean `SitePasses`, `nOK` = Final / Interim / Insufficient, `FlowOK`, `BelowPasses`, `TestStat` / `CriteriaValue`). Groups by FMU by default (pass `group_col="Water.management.subzone.One.Plan"` for subzone tables) and adds labels, directions, QA `valid_ranges` / `sentinel_values`, and column keys for the discharge and summary-statistics sheets.

```yaml
name: "npsfm_lawa"
columns:
  site_id: "sID"
  indicator: "npID"
  state_band: "NOF_Grade"
  trend_confidence: "DirectionConf"
  zone: "Freshwater.Management.Unit.FMU"
  x: "NZTM.X"
  y: "NZTM.Y"
indicator_directions:
  CLAR: "higher_is_better"
  MCI: "higher_is_better"
  DRP: "lower_is_better"
  ECOLI: "lower_is_better"
# Optional: band edges and National Bottom Lines for distance_to_threshold_plot
band_thresholds:
  NO3: {A: [null, 1.0], B: [1.0, 2.4], C: [2.4, 6.9], D: [6.9, null]}
bottom_lines:
  NO3: 6.9
```

Trend slope confidence limits (for `trend_forest_plot`) are mapped with the `trend_lci` / `trend_uci` column keys (default `Sen_Lci` / `Sen_Uci`).

Every processing and plotting function accepts an optional `config` (a preset name, YAML/TOML path, or `Config` object) plus explicit keyword overrides (e.g., `group_col="CatName"`, `band_col="NOF_Grade"`, `log_scale=True`), resolving values in the order:

1. Explicit function argument
2. User-provided YAML/TOML config or named preset
3. Built-in `stplot` default (`npsfm_lawa`)

### Which results count (`result_filter`)

Every chart and table that counts results (bars, maps, scorecards, FMU cards, report tables) applies the same selection, so a "% met" is the same everywhere:

```yaml
result_filter:
  count_statuses: ["Final"]   # any of Final / Interim / Insufficient; empty = count all
  flow_limited: "count"       # results with FlowOK False: count | interim | exclude
```

The status comes from `columns.filter_ok` (One Plan `nOK`, sample numbers only); `columns.flow_ok` (One Plan `FlowOK`) says whether the flow record was sufficient. `flow_limited: interim` treats a Final result with an insufficient flow record as Interim; `exclude` leaves it out. The One Plan preset counts Final results; the default (NPS-FM) preset counts everything. Override per call with `count_statuses=[...]` / `flow_limited="..."`, or filter once with `select_results(df, config=cfg)`. `describe_result_selection(...)` returns caption text such as "Final results; results with an insufficient flow record excluded"; pass `flow_note=False` to leave the flow rule out and get it as its own sentence from `describe_flow_rule(...)` ("Final results with insufficient flow data are counted as Interim."), which the One Plan report and FMU captions now do. The FMU card, ratio and longitudinal plots also show flow-limited results (a note on the card, square markers in the plots). With Interim counted (`count_statuses=["Final", "Interim"]`), percentages combine Final and Interim results and the One Plan report also gives them separately: `Final met` / `Interim met` columns in the headline table, a split in the first key finding, on each FMU card and in each FMU summary; the summary tables gain `n_interim_counted` / `n_interim_met`. In the web app, set this under Step 4 → "Results to include".

`unassigned_label` (One Plan preset: `"No FMU"`) labels sites with no FMU when a workbook is read, with a warning listing them, so FMU summaries keep them.

### Site types per chart (`chart_site_types`)
Some charts only make sense for some kinds of site. Every One Plan chart and table takes
`site_types="River"` / `["Lake", "Estuary"]` / `"all"` (matched against `columns.site_type`),
and `chart_site_types` sets defaults per function (or `"default"` for all):

```yaml
chart_site_types:
  longitudinal_profile_plot: [River]   # One Plan preset default
```
`stplot.transform.select_site_types(df, "River", config=cfg)` does the same for any data.

### Whole region or one FMU (`select_area`)

Any chart or table can be drawn for one FMU by filtering first; matching ignores case,
spaces and macrons, so the same call picks that FMU's boundary polygons:

```python
fmu_df = stp.transform.select_area(df, "Manawatū", config=cfg)        # "Whole region" / None: all
fmu_poly = stp.transform.select_area(fmus, "Manawatu", zone_col="Name", config=cfg)
stp.plots.site_compliance_map(fmu_df, boundary=fmu_poly, config=cfg)
# Or keep every FMU outline (and neighbouring sites in grey) but frame one FMU:
stp.plots.site_compliance_map(df, boundary=fmus, zoom_to_area="Manawatū",
                              highlight_sites=fmu_df[cfg.columns["site_id"]].unique().tolist(),
                              zoom_to_highlight=True, config=cfg)
stp.plots.pass_fail_bar(df, group_col=cfg.columns["zone"], config=cfg)  # one bar per FMU
stp.plots.state_band_bar(fmu_df, group_col=cfg.columns["subzone"], config=cfg)
```

### River SoE and impact sites (`split_by=`)
`columns.site_status` (One Plan `Status`) splits river sites into State of Environment sites
(`RepSite`, shown as "SoE") and `Impact` sites below discharges; lake, estuary and beach
sites carry their site type. To show both on one chart without combining them, pass
`split_by="site_status"` (or any column) to `pass_fail_bar` (bars side by side for each
criterion, told apart by hatching) or `criteria_failure_ranking` (one bar per group, colours
from the `site_status` palette). `build_one_plan_report(..., river_sites=...)` takes
`"separate"` (SoE and impact sites side by side on the river charts and in their own
sub-section within each FMU, the default), `"together"` (one site matrix per FMU), `"soe"`
or `"impact"`. Display names come from `labels` (One Plan preset: `RepSite: "SoE"`,
`Beach: "Coastal"`). `stplot.transform.assign_water_body(df)` adds a "Water body" column
(River SoE / River impact / Lake / Estuary / Coastal) used by the report's tables and the
`site_network_map`.

### One Plan report layout
`build_one_plan_report(df, out_dir, discharge_df=..., boundary=...)` fills the One Plan
Word template (`create_one_plan_report_template`) with these figures and tables for the
reporting period (previous period for change). The factual paragraphs (site and criteria
counts in Methods, the main results in each chapter and FMU, the discharge results, the
appendix notes) are drafted from the data and highlighted in yellow for the author to check;
"[Add: …]" marks what only the author can write (`draft_text=False` leaves bracketed notes
instead). The abstract, executive summary, limitations, conclusions, recommendations and
references stay as bracketed notes: pass `abstract=`, `executive_summary=` or
`text={"methods_network": ..., "conclusions": ...}` to fill them (`text=` also replaces a
draft). The cover lists the water bodies covered.

| Section | Figures and tables |
|---|---|
| Executive summary | Key findings; headline table by water body (sites, results counted, % met); change since the previous period by water body on the same sites and criteria (each site × criterion counted in both periods, `summarise_compliance_change(consistent=True)`), so the change is like-for-like |
| 1 Methods | Text (network, targets, data and periods, sufficiency, FMUs, limitations) and 1.7 Assumptions and data rules: a plain summary, with the full list written from the data and the result selection (`one_plan_data_rules`) in Appendix F (`data_rules_appendix=False` keeps the full list in 1.7; `data_rules=False` leaves it out, or pass your own list) |
| 2 Data summary | Sites / criteria / results with Final, Interim, Insufficient by water body; sites by FMU; sites by period; network map; data-status bars |
| 3 Regional results | Criteria met by water body (`criteria_met_donuts`, with an All results donut); the same by period (donut matrix; its caption says the sites differ between periods and points to the like-for-like table); criteria most often not met (Interim in a lighter shade); site compliance map |
| 4 Lakes, 5 Estuaries, 6 Coastal | Region-wide (not by FMU): criteria met; site × criterion matrix; change by period (`compliance_period_dots`) |
| 7 Rivers | SoE and impact side by side: criteria met; by FMU; criteria most often not met; SoE change by period. Then per FMU (each on a new page): card, criteria met, map (whole FMU in view), and site × criterion matrices for SoE and for impact sites (at most `max_sites_per_figure` sites each). `fmu_ranking=True` adds a 'criteria most often not met' chart per FMU (off by default: the FMU's criteria-met chart shows the same results) |
| 8 Above and below discharges | Sites above and below each discharge, from a pairing table (`discharge_pairs=` a DataFrame or file such as an STP pairing spreadsheet, read with `read_discharge_pairs`) or else from site names "… at u/s X STP" / "… at d/s X STP" (`find_discharge_site_pairs`), compared with `pair_discharge_sites`: a table of the sites upstream (u/s) and downstream (d/s) of each discharge (with its consent site when the pairing table gives one) and the number of criteria compared; effect matrix (`discharge_pair_matrix`, one cell per discharge and criterion) and summary table by discharge and river; discharge consent chart (`discharge_effect_chart`) from the discharge sheet |
| 9 Conclusions, References | Text only |
| Glossary | Terms and abbreviations used in the report (`one_plan_glossary`: terms about the report always, water quality variables only when they appear in the criteria, variable or site names). `glossary={term: meaning}` adds or changes terms; `glossary=False` leaves it out |
| Appendices A–G | A sites; B criteria and limits; C every result as plots, one per FMU × water quality variable × site type (`result_limit_lollipop`, at most `max_sites_per_appendix_figure` sites each); D paired above / below results, one plot per variable (`discharge_pair_dots`); E discharge consent results, one plot per condition (`discharge_effect_chart(annotate=True)`); F every assumption and data rule; G data checks (`appendix_qa=True`). `appendix_results=`, `appendix_pairs=`, `appendix_discharge=` take `"figures"` (default), `"table"` or `"none"` |

Tables go inside the template sections: any DataFrame under a context key ending in
`_table` is written where the template has `{{ key }}` alone in a paragraph
(`render_docx_report`, `add_report_table`).

### Document styles and brand (`document`, `theme`)
Word and HTML reports take their look from the `document:` section; charts from `theme:`.
The `horizons_one_plan` preset follows the Horizons document design guidelines; the other
presets stay neutral.

| Setting | What it sets | `horizons_one_plan` |
|---|---|---|
| `document.font_family`, `*_size` | Word styles Normal, Title, Subtitle, Heading 1–3, Caption (built-in styles, so the navigation pane, contents and accessibility checker work); left-aligned body, widow / orphan control, headings kept with their text | Calibri; title 42, H1 24, H2 18, H3 14, body 12, caption 9 pt |
| `document.text_color`, `heading_color`, `caption_color` | Text colours (all ≥ 4.5:1 on white) | Black, Slate `#243746` |
| `document.cover_style`, `logo_path`, `logo_width_mm`, `logo_background` | `"banner"` or `"plain"` cover; the logo (PNG / JPG / SVG file, or a web link downloaded when the report is built, so it is never stored with stplot) is placed unchanged at the top, on a `logo_background` band if set. SVG logos are embedded as SVG (shown by Word 2016 and later) | Plain; no logo (set `logo_path` to your council's logo file or link; a logo made for dark backgrounds goes on the Slate `logo_background` band) |
| `document.page_numbers` | Page number in the footer | On |
| `document.figure_width_mm`, `caption_align` | Width figures are placed at (report figures are resized to it, so their text prints at its set size); caption alignment. Pictures get their caption as alt text | 160 mm, left |
| `document.max_figure_height_mm`, `compress_images` | Pictures taller than this are shrunk (keeping their shape) to fit the page (0 = no limit); chart images stored with fewer colours for a file about half the size (photos and logos that would change are left alone). Also `max_figure_height_mm=` / `compress_images=` on `render_docx_report` and `build_one_plan_report` | Off |
| `document.table_*` | `add_report_table` and tables in report sections: optional title row (the caption), header row, banded body rows, border colour and width, row heights. Header rows repeat on each page; numbers are right-aligned | Title `#444444` / white 14 pt, header `#CCCCCC` / black 12 pt, body 10 pt banded `#EEEEEE`, 0.25 pt `#444444` borders, rows 1.0 / 0.7 cm |
| `theme.font_family` | Chart font list; Matplotlib uses the first one installed (`stplot.theme.font_stack`) | Calibri, Carlito, Arial, Liberation Sans |
| `theme.color_cycle` | Colours for series without a palette (Matplotlib and Plotly) | Slate, Teal, Moss, Blue, Purple, Green, Black |
| `theme.pattern_cues` | A second cue besides colour: crosses on not-met dots (`compliance_dot_matrix`) and triangles (`discharge_pair_matrix`), hatching on not-met ring segments (`site_compliance_map`); each also takes `pattern_cues=` | On |

The Horizons palettes use Teal `#007DA5` for criteria met and Red `#CE202F` for not met
(the guidelines keep red, amber and orange for warnings), and brand colours for water bodies
and site status.

### Current FMU names from a boundary layer
When the FMU names in a results file are out of date (e.g. "East Coast" for what is now
Puketoi ki Tai), take them from an FMU boundary layer (shapefile, GeoPackage, GeoJSON, web
service or a `spatial_sources` key) by where each site is:

```python
data = stp.io.read_one_plan_workbook(
    files,
    fmu_boundary="FMU_boundaries.shp",          # or "horizons_fmu"
    fmu_site_types=["River", "Lake", "Estuary"],  # leave beach sites with no FMU
    config="horizons_one_plan",
)
# Or on any table:
out = stp.transform.assign_zones_spatial(
    df, "FMU_boundaries.shp", keep_existing=True, original_col="FMU (file)", match_col="How"
)
stp.transform.summarise_zone_changes(out, before_col="FMU (file)", match_col="How")
```
The polygon name field is `columns.boundary_name` (One Plan preset: `"Name"`, as in the
Horizons FMU layer) or guessed (`guess_zone_name_column`). Sites without coordinates keep
their name, translated where every matched site with that name moved to one FMU (e.g.
"Manawatu" → "Manawatū"); `nearest_max_distance=` / `fmu_nearest_m=` also matches sites just
outside a polygon. The reader keeps the workbook names in `"<FMU column> (workbook)"`. In the
web app: Load data → Map outlines → load the layer → **Match sites to these FMUs** (preview,
before / after table and CSV, then use the names).

### Map background (`theme.map_background`)
Static maps (`site_compliance_map`, the FMU card locator, `static_fmu_map`,
`publication_map`, `state_trend_map`, `fmu_choropleth_map`) draw land, sea, the coastline and
regional council boundaries from a bundled, simplified New Zealand layer (Natural Earth,
public domain; `"nz"`, the default). Set `"none"` to turn it off, or a polygon file path to use
your own; colours are `map_land_color`, `map_sea_color`, `map_coast_color` and
`map_region_color`. Pass `boundary=` to add FMU / zone outlines on top.

### Display order (`category_orders`)

Bars, rows, facets and periods follow one ordering rule everywhere (`stplot.transform.ordered_levels`):

1. An explicit argument (e.g. `site_order=[...]`, `facet_order=[...]`).
2. `category_orders[<column name>]`: an order for one column.
3. `category_orders["groups" | "indicators" | "sites" | "periods"]`: an order for every column of that kind (groups = zone / subzone / FMU / catchment; indicators = indicator, criterion and label columns).
4. For sites, the numeric `columns.site_order` column (or a `SiteOrder` column) when the data has it (One Plan: `Site.Order.in.catchment..Report.`, upstream to downstream). Ranks may restart in each catchment: sites sort by catchment, then rank.
5. The plot's own default (first appearance or sorted).

Lists can be partial: values not listed follow in the default order. The web app's **Step 3 → Display Order** tab builds these lists from the data with up / down controls and saves them into the config. Each order can be downloaded and re-uploaded as CSV.

When the site-order column is blank, fill it once and reuse it:

```python
tpl = stp.transform.site_order_template(df, config=cfg)  # one row per site + catchment/FMU
tpl.to_csv("site_order.csv", index=False)  # edit SiteOrder in Excel
df = stp.transform.apply_site_order(df, "site_order.csv", config=cfg)
```

`apply_site_order` also takes a list of sites in order or `{site: rank}`, and warns (or raises, `on_missing="raise"`) about sites with no rank.

```yaml
category_orders:
  groups: ["Manawatu", "Rangitikei", "Whanganui"]
  periods: ["2005–2010", "2010–2015", "2015–2020", "2020–2025"]
  CriteriaName: ["DRP", "SIN", "Ecoli.Yr.Round"]
```

`apply_category_orders(df)` converts those columns to ordered categoricals for your own pandas grouping.

### Text and annotations

Helpers in `stplot.plots` work on Matplotlib and Plotly figures and use the theme's fonts and colours:

```python
fig, ax = stp.plots.state_band_bar(df, config=cfg)
stp.plots.relabel(ax, xlabel="FMU", ylabel="Sites (%)", legend_labels={"D": "Band D"})
stp.plots.add_reference_line(ax, 50, label="Regional target", config=cfg)
stp.plots.add_reference_band(ax, 20, 40, label="Band C", config=cfg)
stp.plots.add_callout(ax, "Largest decline", xy=(2, 61), offset=(30, 25), config=cfg)
stp.plots.add_source_note(fig, config=cfg)  # text from theme.source_note
```

`theme.source_note` sets a default footnote (filled in the One Plan preset). The web app's **Step 4 → Text & annotations** panel applies the same settings to any Matplotlib or Plotly template and adds the calls to the "Copy as Python" snippet.

---

## API Overview

### I/O & Multi-Period Loading (`stplot.io`)
- `read_results(...)` — Load CSV, Excel (`.xlsx`/`.xls`), or Parquet result files.
- `merge_period_files(...)` — Load and stack multiple historical period files (e.g., One Plan `2015–2020`, `2020–2025`), accepting either an explicit `{period: path}` mapping or auto-extracting periods from filenames.
- `read_one_plan_workbook(...)` — Read the One Plan sheets of one or more Horizons State workbooks ("One Plan", "One Plan - Discharge", "Summary Stats - All Sites") into a dict of DataFrames. The "NOF" sheet is for NPS-FM assessments and is not read (add `sheets={"nof": "NOF"}` to read it). Pass flags read as 1.0 / 0.0 become True / False (`restore_pass_flags(...)`) and sites with no FMU get `unassigned_label` with a warning (`label_unassigned_sites(...)`). Each file's period is taken from its name unless set or overridden with `periods=` (one label, a list in file order, or `{file name: period}`); `overwrite_period=False` keeps a period column already in the sheets and only fills blanks. Criteria that share a display name (`Nice_CriteriaName`, e.g. river `DRP` and estuary `Est.DRP`) are made distinct by putting the site type in front ("Estuary Dissolved Reactive Phosphorous"; beach sites read "Coastal …" through the preset `labels`, or set `context_names=`; `unique_labels=False` to skip, see `transform.disambiguate_labels`).
- `read_spatial(...)`, `fetch_json(...)` — Load Shapefiles/GeoPackages/GeoJSON and REST API reference lookups.

### Pre-Analysis, QA & Summary Tables (`stplot.transform`)
- `filter_sites(...)` & `split_by_site_group(...)` — Filter or split by `site_type` (`River`/`Lake`/`Beach`/`Estuary`), `status` (`RepSite`/`Impact`), `fmu`, `catchment`, `zone`, `indicator`, `attribute`, `period`, and `valid_only=True`.
- `split_full_and_preliminary(...)` & `audit_results_data(...)` — Separate full (Final) vs preliminary/insufficient records without silently dropping sites, and run pre-flight QA checks (duplicates on site × indicator × criterion × period, missing coords/FMUs, unmapped indicators, unrecognised status labels, plus the row-level checks below).
- **Data status** — `classify_data_status(...)` maps every sufficiency vocabulary to **Final / Interim / Insufficient** via the `status_values` config: LAWA `FilterOK` booleans, One Plan `nOK = "Final" / "Interim" / "Insufficient"` and the legacy `"OK" / "Insufficient data"`. Final results are counted; Interim results are shown as preliminary (hollow markers); Insufficient results are never counted as a pass or fail (`mask_insufficient_results(...)` blanks results some files still report for them). Also `add_data_status`, `split_by_data_status`, and `audit_status_vocabulary` to compare the labels used by different sheets.
- **Result selection** — `select_results(...)`, `result_status(...)`, `flow_limited_mask(...)`, `describe_result_selection(...)`, `describe_flow_rule(...)` (see "Which results count" above).
- **Row-level QA** — `find_discharge_issues(...)` runs the same checks on the discharge sheet (statistic strictly below its consent limit). `find_data_issues(...)` / `summarise_data_issues(...)`: reported pass flag vs statistic, limit and inequality; Insufficient rows carrying results; results without a statistic; values outside `valid_ranges` or equal to `sentinel_values` (config); repeated maxima across sites (caps/placeholders); `n_years` longer than the period; `n_months` above `n_samples` and `n_years` above `n_months`; blank indicators; untrimmed text; one display label shared by several criteria. `infer_indicator_directions(...)` reads directions from One Plan `BelowPasses`; `disambiguate_labels(...)` makes shared labels unique.
- **Network consistency** — `build_site_period_presence(...)` (site × period table) and `filter_consistent_sites(...)` keep sites present in every compared period (also `grade_shift_strip(consistent_sites=True)`).
- **One Plan discharge & summary sheets** — `discharge_lookup_template(...)` and `link_discharges(...)` attach FMU, coordinates and receiving-water sites to the "One Plan - Discharge" sheet; `pivot_summary_stats(...)` reshapes "Summary Stats - All Sites" to one row per site × analyte with median / mean / p05 / p95.
- **Sites above and below discharges** — `find_discharge_site_pairs(site_names)` pairs "River at u/s X STP" with "River at d/s X STP" (also `us` / `ds` / `upstream` / `downstream`); `read_discharge_pairs(table_or_file)` reads the pairs from a table instead (columns such as `upstream`, `downstream`, `STP name`, `STP sitename`), for sites named differently (e.g. "Hautapu at Papakai Road Bridge" above Taihape STP) or a site that is below one discharge and above the next; `pair_discharge_sites(df, pairs=...)` gives each criterion's result above and below with its effect (`PAIR_EFFECTS`: not met below only, not met above and below, not met above only, met above and below, not compared). One period at a time.
- **One Plan compliance summaries** — `summarise_criteria_failures(...)` (per criterion: counted results met / not met per `result_filter`, plus Interim, Insufficient, excluded and flow-limited counts) and `summarise_site_compliance(...)` (the same per site, with coordinates). Only Final results count.
- **Display order** — `ordered_levels(...)`, `apply_category_orders(...)`, `reorder_index(...)`, `site_order_template(...)`, `apply_site_order(...)` (see "Display order" above), `order_sites_by_compliance(...)` (sites best to worst: share of criteria met, then the distance from the limits).
- `merge_state_and_trends(...)` & `combine_period_dataframes(...)` — Join separate State & Trends tables (filtering to a target `trend_period`) and stack multi-period DataFrames.
- `assign_zones(...)`, `assign_zones_spatial(...)`, `override_site_zones(...)` — Assign sites to FMUs/zones via lookup table or `geopandas` spatial join (with optional nearest-boundary snapping, per-site manual overrides, `site_types=` to leave some site types alone, `keep_existing=`, `original_col=` and `match_col=`). `select_area(...)` keeps one FMU (or several) or the whole region; `guess_zone_name_column(...)` finds the polygon name field; `summarise_zone_changes(...)` lists each site's zone before and after.
- `derive_pass_fail(...)`, `derive_trend_direction_3level(...)`, `pair_upstream_downstream(...)`, `order_categories(...)`, `summarise_by_group(...)`, `standardize_columns(...)`.
- **Report Tables & Site Selection**: `build_fmu_vs_region_table(...)`, `build_network_summary_table(...)`, `build_data_sufficiency_table(...)`, `build_indicator_coverage_table(...)`, `build_exceedance_watchlist_table(...)`, `build_site_master_table(...)`, `build_grade_change_table(...)`, `build_top_movers_table(...)`, `select_top_bottom_sites(...)`, `build_attribute_band_table(...)` (FMU × attribute A–E counts and % A/B), `build_trend_likelihood_table(...)` (indicator × IPCC likelihood counts, % improving / degrading), `build_grade_transition_matrix(...)`, `build_monitoring_coverage(...)`, `summarise_pass_rate(...)`, `normalize_trend_likelihood(...)`.

### Plot, Map & Infographic Templates (`stplot.plots` & `stplot.theme`)
- **State & Compliance**: `state_band_bar`, `pass_fail_bar`, `pass_fail_donuts`, `compliance_dot_matrix`, `horizontal_proportion_bar`, `state_distribution_plot`, `state_lollipop`, `top_bottom_sites_plot`, `style_summary_table`, `distance_to_threshold_plot` (values against band edges and the bottom line), `monitoring_coverage_heatmap` (site × indicator Full / Preliminary / Missing), `criteria_ratio_plot` (each result as a multiple of its own site-specific limit; suits One Plan where limits vary by site), `criteria_failure_ranking` (criteria most often not met; Interim in a lighter shade and counted in the label; interactive version `criteria_failure_ranking_plotly`), `compliance_period_dots` (% of counted results meeting each criterion in every period: one shape per period on each row, the latest a larger dark circle, change since the previous period on the right; data from `summarise_compliance_by_period`), `criteria_met_bars` (100% bars of counted results met / not met per criterion, FMU or other group, worst first, with Interim results in a lighter shade when they are counted; data from `summarise_met_by_status`; `pass_fail_donuts` and `pass_fail_bar` take `split_interim=True` for the same shading), `criteria_met_donuts` (one donut per water body or other group plus an All results donut, or a group × period matrix with `column_col=`; Interim in a lighter shade), `result_limit_lollipop` (each site's result against its own limit, one panel per criterion, best sites first; hollow Interim, grey not counted, squares for insufficient flow data), `longitudinal_profile_plot` (sites upstream to downstream, each result ÷ its limit, sites below discharges marked; line colours from the `criteria_lines` palette, or `palette={criterion: colour}`). Boolean pass columns (One Plan `SitePasses`) are shown as Pass / Fail by every band-based template.
- **Trends & Time Series**: `trend_diverging_bar`, `trend_lollipop`, `trend_timeseries`, `barbell_plot`, `multi_node_barbell`, `slopegraph`, `grade_matrix`, `grade_summary_over_time`, `state_over_time`, `state_over_time_comparison`, `trend_forest_plot` (Sen slope with confidence interval per site), `trend_likelihood_bar` (full 9-level IPCC diverging bar), `grade_transition_heatmap` (static from→to matrix).
- **Combined State + Trend**: `state_trend_quadrant`, `state_trend_butterfly`, `state_trend_lollipop`, `state_trend_map`, `state_trend_risk_matrix`, `state_trend_heatmap`, `state_trend_sparktable`.
- **Discharges (Upstream / Downstream)**: `upstream_downstream_comparison`, `upstream_downstream_timeseries`, `discharge_impact_card`, `discharge_effect_chart` (One Plan discharge sheet: change per discharge against its own consent limit; `criteria=` for one criterion and `annotate=True` to write the value, limit and number of samples beside each bar), `discharge_pair_matrix` (one cell per discharge and criterion, coloured by the effect of the discharge: met above but not below, not met above or below, ...; worst criteria first), `discharge_pair_dots` (the result above and below each discharge against the limit, one panel per criterion; filled Final, hollow Interim, grey Insufficient), `summary_stats_range_plot` (Summary Stats sheet: p05 – p95 and median per site, with the limit).
- **Maps**: `fmu_state_map` (`folium`, automatic `EPSG:2193` → WGS84 reprojection), `static_fmu_map` (`geopandas`), `publication_map`, `fmu_choropleth_map` (FMU polygons filled by % of sites in A/B or passing), `small_multiple_maps` (one mini map per indicator, shared legend and extent), `site_compliance_map` (each site as a ring of criteria met / not met, NZTM coordinates), `site_network_map` (monitoring sites coloured by water body), `site_compliance_map_plotly` (interactive: sites coloured by % met and sized by results assessed, hover for counts; `basemap=False` for offline use).
- **Scorecards, Infographics & Multi-Domain Cards**: `ecosystem_flower_plot`, `water_quality_stripes`, `bullet_scorecard`, `beeswarm_nof_plot`, `rank_bump_chart`, `swim_season_calendar`, `intervention_spotlight_card`, `catchment_profile_infographic`, `site_report_card`, `catchment_report_card`, `waffle_infographic`, `target_gauge_strip`, `regional_infographic_poster`, `kpi_summary_cards`, `grade_transition_sankey`, `fmu_indicator_heatmap`, `fmu_factsheet_panel`, `domain_summary_strip`, `lake_health_card`, `estuary_coastal_card`, `fmu_icon_array_card` ("12 of 16 sites" pictogram), `grade_shift_strip` (then-vs-now band bars per FMU with net-change arrows), `one_plan_fmu_card` (one page per FMU: % of criteria met, Interim / Insufficient counts, change since the previous period, top failing criteria, locator map).
- **Small Multiples**: `small_multiples(df, "state_band_bar", facet_col="npID", ncols=3)` repeats any `ax=`-aware template once per indicator / FMU, with one shared legend.
- **Readable Labels & Accessibility**: axis and legend titles go through `stplot.config.column_display_label` (config `labels` → role label such as "FMU" / "State Band" → cleaned column name). `stplot.theme.contrast_text_color` / `contrast_ratio` pick WCAG-compliant text on coloured fills, and `state_band_bar(hatch=True)` adds a redundant hatch encoding per band.
- **Clean Log Axes & Export**: `log_scale=True` support with human-readable tick formatting (`format_log_axis`, `build_plotly_log_axis`), plus `save_figure(...)` and `batch_export_by_group(...)`.

### Word & HTML Report Assembly (`stplot.reporting`)
- `create_npsfm_report_template(...)` & `create_one_plan_report_template(...)` — Production A4 Word (`.docx`) templates. The One Plan template follows the report layout above (abstract, executive summary, methods, data summary, regional, lakes, estuaries, coastal, rivers by FMU with SoE / impact sub-sections, above / below discharges, conclusions, appendices A–F).
- `render_docx_report(...)`, `add_styled_table(...)` & `add_report_table(...)` — Populate `.docx` templates with Jinja text variables, top-level & nested per-FMU PNG figures (with their captions as alt text), tables inside template sections (`*_table` keys) and color-coded tables at the end.
- `apply_document_styles(doc, config)` — Set Word's built-in text styles from `config.document` (used by every template).
- `fit_figures_to_page(doc, max_height_mm)` & `compress_docx_images(doc)` — Tidy a finished `.docx` (or a python-docx `Document`): shrink tall pictures to fit the page; store chart images with fewer colours for a smaller file.
- `one_plan_data_rules(df, period=...)` — The assumptions and data rules behind a One Plan report as `(heading, bullets)`, written from the configured columns, the result selection and the data (periods, sample numbers behind each data status, results with insufficient flow data). `build_one_plan_report` puts them in Appendix F, with a plain summary in section 1.7.
- `one_plan_glossary(names, flow_limited=..., extra=...)` — Glossary (Term, Meaning) for a One Plan report: terms about the report always, water quality variables only when found in `names` (criterion, variable and site names). `ONE_PLAN_GLOSSARY` holds the terms.
- `CaptionTracker` & `generate_figure_caption(...)` — Automated sequential Figure/Table captions with macron-aware label resolution and data-derived site & preliminary counts.
- `export_excel_report_pack(...)` — Multi-sheet Excel workbook: a README sheet (title, notes, config summary) then one formatted sheet per table (requires `stplot[excel]`).
- `build_one_plan_report(df, out_dir, ...)` — One call for a One Plan report (see "One Plan report layout"): draws every figure and table, drafts key findings, and writes the Word report, the HTML companion and a ZIP of the figures; returns the tables too.
- `build_html_companion(...)` — Build a self-contained, tabbed interactive HTML Companion Pack bundling `folium` maps, `plotly` charts, base64-inlined PNGs, QA tables, and separated Preliminary results.

---

## Project Structure

```text
stplot/
├── AGENTS.md                 # Guidelines for AI coding agents
├── LICENSE                   # MIT
├── README.md
├── pyproject.toml            # Package metadata, optional extras, and tool config
├── configs/
│   ├── default.yaml          # Default NPS-FM / LAWA preset
│   └── horizons_one_plan.yaml # Horizons One Plan preset
├── templates/                # Generated production Word (.docx) report templates
├── src/
│   └── stplot/
│       ├── __init__.py
│       ├── config/           # Config schema, YAML/TOML loader, presets, override resolution
│       ├── io/               # Readers for CSV/Excel/Parquet, spatial files, and APIs
│       ├── transform/        # Merging, QA, zone assignment, filtering, summary tables
│       ├── theme/            # Shared palettes, typography, log-axis helpers, backend adapters
│       ├── plots/            # Templated chart, infographic, and map functions
│       └── reporting/        # Word (.docx) templates/rendering, captions, HTML companion
├── tests/                    # Pytest unit and smoke tests using synthetic fixtures
└── examples/                 # 61 runnable scripts and rendered preview gallery
```

---

## Development & Publishing

### Local Setup

```bash
# Using uv (recommended)
uv venv
uv pip install -e ".[all,dev]"

# Or using pip
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -e ".[all,dev]"
```

### Checks & Workflow
- **Run tests**: `pytest`
- **Lint & format**: `ruff check .` and `ruff format .`
- **Adding a new plot template**:
  1. Reuse theme tokens from `stplot.theme` rather than hardcoding colors or fonts.
  2. Resolve all column names through `stplot.config` with keyword-argument override support.
  3. Add unit/smoke tests in `tests/` using small synthetic DataFrames (no private data files).
  4. Document expected columns and return type in the function docstring.

### Publishing to PyPI
Releases are published to PyPI via GitHub Actions Trusted Publishing (`.github/workflows/publish.yml`) with a manual approval gate on the `pypi` environment:
1. Bump `version` in `pyproject.toml` and `src/stplot/__init__.py`.
2. Publish a matching GitHub Release (e.g., `v0.2.0`) — or trigger **Actions → Publish to PyPI → Run workflow**.
3. Approve the `pypi` deployment in GitHub Actions to upload to PyPI.

## Licence

stplot is released under the [MIT License](LICENSE).
