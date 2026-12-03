# stplot audit — December 2026

Scope: the `stplot` library (`src/`), the stlite browser app (`webapp/`), tests and CI.

How it was audited:
- The real Streamlit app was driven headlessly with `streamlit.testing.AppTest`: every workflow step and every one of the 54 plot templates, for both built-in demos.
- The built `index.html` was booted in headless Chromium, which ran a plot and a full Word report generation.
- Every static template was rendered and inspected visually.
- The code was reviewed.

Baseline before the audit: 109 tests passing, ruff clean. After the audit: 136 tests passing, ruff clean.

---

## 1. Bugs found and fixed

### Library (`src/stplot`)

| # | Bug | Impact | Fix |
|---|-----|--------|-----|
| L1 | `_normalize_trend_3level` called `derive_trend_direction_3level(output_col=...)`, but the parameter is `out_col`. | **Every combined State+Trend plot and `state_trend_map` crashed (TypeError) when the trend column held raw IPCC/LWP labels**, which is the normal input. Tests only used pre-derived labels. This bug is in the PyPI 0.1.0 release and was confirmed in the live browser app. | Renamed the kwarg; added tests with raw IPCC labels. |
| L2 | `trend_diverging_bar` / `trend_lollipop` ignored `auto_derive_direction` when `direction_col` was given explicitly. | Silently **empty diverging bar**; lollipop traces named after raw labels. | Added a shared `resolve_trend_direction_column` helper; the diverging bar now raises a clear error instead of drawing nothing. |
| L3 | `pass_fail_bar` / `pass_fail_donuts` only recognised the `bool` dtype. | A `SitePasses` column with one blank cell (object dtype) gave a **silently empty chart**. The existing smoke test "passed" this way. | Boolean-like detection added; a clear error is raised when no Pass/Fail values exist (donuts previously crashed inside GridSpec). |
| L4 | `horizontal_proportion_bar` used `palette_key="recreational_swim"` even when its keys don't match the data. | **All bars grey**; the legend also overlapped the title. | Picks the configured palette that covers the categories; legend moved below the axes. |
| L5 | `fmu_indicator_heatmap` scored grade letters as 0% when `pass_values` was not given. | **0% in every cell** with no warning. | Clear error asking for `pass_values` (the app now provides a picker). |
| L6 | `barbell_plot` used an absolute 0.5 label pad, and both it and `slopegraph` used 1-decimal formats. | Small concentrations (DRP ≈ 0.01 mg/L) were squashed against 0 and labelled "+0.0" / "0.0". | Scale-aware padding; 3-significant-figure default formats. |
| L7 | `multi_node_barbell`, `state_over_time` and `site_report_card` received several rows per (site, period) or indicator. | Cryptic pandas `float()` / reindex errors, or a degenerate card. | New `validate_unique_keys` helper gives an actionable message. |

### Web app (`webapp/`)

| # | Bug | Fix |
|---|-----|-----|
| W1 | **"One Plan Demo" crashed the whole app**: `derive_pass_fail` looked for the output column `PassFail` as its input. Step 3's "Derive Pass/Fail" button had the same bug. | Derive from `SitePasses`/`nOK` into the configured `state_band` column; Step 3 gets a source-column picker. |
| W2 | 18/54 templates failed on the NPS-FM demo. Column pickers without a config key defaulted to the **first column of the DataFrame**. | `registry.suggest_column`: tries config mapping, then the function's own default, then known names (`UpstreamValue`, `Date`, …). |
| W3 | Plots were attempted with data the user hadn't loaded (trend / paired / time series / boundary). | `_missing_data_reason` disables **Generate** and explains what to load. |
| W4 | **"Add to Word Report Basket" and "Add Multi-Panel" never worked**: both were nested inside `if st.button("Generate")`, which is always False on the rerun the inner click triggers. Outputs also vanished on any interaction. | Outputs persist in session state and are rendered with working action buttons. |
| W5 | Basket widgets were keyed by list index, and ids were `len+1`. | Removing figure 1 copied its caption/slot onto figure 2, and ids collided. Fixed with stable ids; tables can now be reviewed and removed. |
| W6 | Every basket figure was placed in the template **and** appended again. Appendix captions were unnumbered. | Only figures the template doesn't reference go to the appendix; captions and tables are numbered. |
| W7 | **Step 3 "Run QA Audit" always crashed**: it called `AuditReport.summary()`, which doesn't exist. | Uses `report.to_dataframe()`. |
| W8 | **Step 7 batch export could never succeed**: it iterated the returned `dict` as paths. Formats also ignored the backend (PNG for Plotly needs kaleido, which isn't available in the browser). | Fixed iteration; formats per backend; plots needing per-call inputs are hidden; defaults to the indicator column. |
| W9 | `style_summary_table`, plus the Step 5 FMU-vs-region and grade-change tables, never passed their required `fmu` / `from_period` / `to_period` arguments. | Pickers added; trend-only tables are gated. |
| W10 | The `domain_summary_strip` editor sent `domain`/`pass_pct`; the function reads `name`/`headline`/`proportions`. | Editor schema fixed. |
| W11 | An uploaded config file was re-applied on every rerun, silently undoing "Apply Config Changes". | Applied once per file. |
| W12 | Plotly charts were appended to the HTML pack on **every** Generate click, causing duplicates. | Added only by an explicit button. |
| W13 | Multi-panel default panel 2 was `pass_fail_bar`, which fails on NOF data. Sparkline history was not filtered to the chosen indicator. | Data-aware defaults; history filtered. |
| W14 | **The deployed app runs whatever is on PyPI (0.1.0)**, so library fixes never reach it. The registry also exposes `fmu_state_map_plotly` / `state_trend_map_plotly`, which don't exist in 0.1.0. | `index.html` now installs a wheel built from the same commit when one is served beside it, falling back to PyPI. `pages.yml` builds that wheel, redeploys on `src/` changes and fails if `index.html` is stale. Verified in Chromium for both paths. |

Regression tests:
- `tests/test_audit_regressions.py`: library bugs.
- `tests/test_webapp_e2e.py`: every plot × both demos, basket round-trip, figure removal, summary tables, QA buttons, batch ZIP, multi-panel.
- `streamlit` was added to the `dev` extra.

## 2. Open issues (not fixed)

**Release / packaging**
- **PyPI 0.1.0 still contains L1–L7.** Bump to 0.1.1 and publish; `pip install stplot` users are affected.
- `dist/` holds tracked 0.1.0 build artifacts, despite `.gitignore`. Remove them with `git rm -r --cached dist`.
- CI runs `ruff check` but not `ruff format --check`; `config/loader.py` and `config/models.py` are unformatted.
- The e2e suite adds about 3.5 minutes to CI. Consider a `slow` marker if that matters.

**Library design**
- There are overlapping config keys: `value` vs `state_value`, and `zone` vs `fmu`. Some functions read one and some the other. For example, `select_top_bottom_sites` failed on the One Plan demo because only `value` was set; `build_fmu_vs_region_table` reads `fmu`, not `zone`. Make one key alias the other.
- `Config.from_dict({...partial...})` does not merge package defaults, so any missing key raises `KeyError`.
- `batch_export_by_group` aborts the whole batch on one bad group. Add `on_error="skip" | "raise"`.
- `discharge_impact_card` requires value columns, although the card could render grades alone.
- There are **365 hard-coded hex colours** in plot modules (heaviest in `scorecards`, `domains` and `state_trends`), plus 27 literal font sizes. AGENTS.md §5 asks for these to be theme tokens. Card chrome, text and neutral colours should move to `ThemeConfig`.
- Deprecations:
  - Streamlit `use_container_width` (past its announced removal date).
  - `st.components.v1.html` (also past its announced date).
  - Seaborn's `vert=` under Matplotlib 3.11 (`state_distribution_plot`).
- The Plotly capture iframe loads plotly.js 2.35, but plotly.py 6/7 targets plotly.js 3.x. Pin them consistently.

**Web app**
- `swim_season_calendar` needs `Season`/`Month` columns. When none are present the picker still falls back to an unrelated column. Required pickers without a confident match should show a "select a column" placeholder and block Generate.
- `lake_health_card` and `estuary_coastal_card` expect lake/estuary-specific rows. Given river data they render overlapping garbage. Gate them on their expected columns, or validate row counts in the library.
- "Copy as Python" is inaccurate for the special-cased templates (cards, poster, sparktable).
- The Plotly PNG capture bridge finds the uploader by DOM text, which is fragile across Streamlit versions.

## 3. Enhancements to existing plots and infographics

All twelve were implemented after the audit. Tests are in `tests/test_enhancements.py`, plus the new small-multiples cases in `tests/test_webapp_e2e.py`.

| # | Issue found | Implemented |
|---|---|---|
| 1 | Axis and legend titles used raw column names (`Freshwater.Management.Unit.FMU`, `NOF_Grade`). | New `stplot.config.column_display_label`: `config.labels` first, then the role label of the mapped column ("FMU", "State Band"), then the name with dots/underscores replaced. Applied in `style_axes` and the explicit fallbacks. |
| 2 | Default app titles were template names, and these flowed into Word captions. | `registry.default_plot_title` builds "Dissolved Reactive Phosphorus — State Band Stacked Bar, 2020-2025" from the current slice. The title updates when the slice changes. |
| 3 | `bullet_scorecard` was unreadable above about 25 rows. | `max_rows=25` keeps the rows furthest below target, with a "Showing N of M" note. Exposed in the app. |
| 4 | `ecosystem_flower_plot` labels collided. | Duplicate indicators are aggregated to one petal. Above 12 petals, labels switch to radial single-line text. Above 36 petals it raises a clear error. |
| 5 | `compliance_dot_matrix` drew NOF grades as all "Fail". | New `pass_values=`. Non-Pass/Fail input without it now raises a clear error. The app's "categories counted as achieving the target" picker covers it. |
| 6 | `site_report_card` trend pills were grey, raw labels. | Raw IPCC/LWP labels are collapsed to Improving / Indeterminate / Degrading and coloured with the trend palette. |
| 7 | Paired u/s–d/s plots showed one log tick label, and the time series repeated the period label. | Log axes spanning under 1.3 decades label their minor ticks. A latent bug also left the top decade with no minor ticks; it is fixed. Tick labels are wrapped and horizontal. Repeated periods or sites now raise a clear error. The app adds a discharge-site picker, and the demo has rolling periods. |
| 8 | The `state_trend_butterfly` Indeterminate segment had no label. | `min_label_pct=8` labels every segment, including the centred one. |
| 9 | `water_quality_stripes` text was tiny, with large empty margins. | Fonts scale with figure height, capped by stripe height, and margins are set in inches. Several sites per period without `entity_col` now raises, instead of silently showing the first site's band. |
| 10 | `regional_infographic_poster` wasted space and clipped the waffle label. | The map column is sized to the region's aspect ratio and the panels are top-anchored. The waffle uses the new `layout="below"`, and the takeaways box is sized to its wrapped text. |
| 11 | Accessibility: low-contrast text on fills. | New `stplot.theme.colors` (`contrast_text_color`, `contrast_ratio`, `relative_luminance`, `category_hatches`). It picks text colour by WCAG contrast and replaces five copies of a brightness cut-off that put white text on the band A blue. Pass/Fail labels, paired grade markers and badges follow their fill. `state_band_bar(hatch=True)` adds a redundant hatch encoding. |
| 12 | No facet helper. | `stplot.plots.small_multiples(df, plot_fn, facet_col=...)` draws one panel per indicator / FMU, with a merged shared legend in canonical order. It is available in the app's Multi-Panel expander. |

## 4. Suggested new plots, infographics and tables

All twelve were implemented after the audit and stay within the "post-processing of pre-computed results" scope. Tests are in `tests/test_new_templates.py`; every item is also wired into the web app.

| # | Suggestion | Implemented as |
|---|---|---|
| 1 | Trend forest plot | `plots.trend_forest_plot`: Sen slope with pre-computed CI (`trend_lci` / `trend_uci` column keys), coloured by likelihood, sorted, capped at `max_rows`. |
| 2 | Full-likelihood diverging bar | `plots.trend_likelihood_bar`: 9 IPCC levels in graded blues/reds (new `trend_likelihood` palette and order), via `transform.normalize_trend_likelihood`. |
| 3 | Distance-to-threshold dot plot | `plots.distance_to_threshold_plot`: values against band edges from the new `band_thresholds` config, the `bottom_lines` dashed line, and "N% from next band" flags within `margin_pct`. |
| 4 | FMU choropleth | `plots.fmu_choropleth_map`: % of sites in `pass_values` per polygon via `transform.summarise_pass_rate`; hatched "no data" polygons and a colourbar. |
| 5 | Grade transition matrix | `plots.grade_transition_heatmap` and `transform.build_grade_transition_matrix`: improvements below the diagonal (blue), declines above it (red). |
| 6 | Small-multiple map grid | `plots.small_multiple_maps`: one `static_fmu_map` per indicator with a shared legend and extent; north arrow and scale bar on the first panel only. |
| 7 | Monitoring coverage heatmap | `plots.monitoring_coverage_heatmap` and `transform.build_monitoring_coverage` (Full / Preliminary / Missing). |
| 8 | FMU icon-array card | `plots.fmu_icon_array_card`: one drop or circle per site, hollow when below target. |
| 9 | Then-vs-now grade-shift strip | `plots.grade_shift_strip`: paired stacked-band bars per FMU with "▲ +N pts" net-change arrows. |
| 10 | NPS-FM attribute band table | `transform.build_attribute_band_table`: FMU × attribute A–E counts, n, % A/B, plus a "Whole Region" total. |
| 11 | Trend likelihood summary table | `transform.build_trend_likelihood_table`: indicator × likelihood counts with % improving / degrading. |
| 12 | Multi-sheet Excel report pack | `reporting.export_excel_report_pack`: README sheet, then one formatted sheet per table. The app's Step 5 bundles every basket table. |

## 5. Web app end-to-end status

- **Headless (AppTest)**: every step works on both demos.
  - NPS-FM: 52/54 templates render. The two One Plan Pass/Fail charts correctly refuse NOF grades.
  - One Plan: 35 render; 19 are disabled with an explanation (no trend, paired, time-series or boundary data in that demo).
  - The Word report, HTML companion, all 9 summary tables, the batch ZIP and the multi-panel composer all build.
- **Browser (Chromium + stlite 1.13)**: the new build boots in about 25 seconds, installs the commit-matched wheel, renders a combined State+Trend plot (this crashes on the current live site) and generates a .docx client-side. The PyPI fallback also boots.
- **To go live**: merge to `main`. The updated Pages workflow then builds the wheel and redeploys.
