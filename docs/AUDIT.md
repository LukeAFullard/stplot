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

1. **Axis titles use raw column names** (`Freshwater.Management.Unit.FMU`, `Median`, `npID`). Route axis and legend titles through `resolve_label` / display labels.
2. **Default titles in the app are template names** ("10x10 Waffle Infographic", "2-Period Barbell Plot"), and these flow into Word captions. Build titles from the data instead, e.g. "DRP — State by FMU, 2020–2025".
3. **`bullet_scorecard`** becomes unreadable above about 25 rows. Add `max_rows`/paging, or facet by FMU.
4. **`ecosystem_flower_plot`** labels collide with more than about 12 petals, e.g. sites × indicators. Aggregate per indicator, or raise above a limit.
5. **`compliance_dot_matrix`** shows every NOF row as "Fail". Accept `pass_values` like the heatmap, or refuse non-Pass/Fail input.
6. **`site_report_card`** shows trend pills in grey with raw "Likely improving" text. Normalise to three levels and colour them with the trend palette.
7. **`upstream_downstream_timeseries` / `upstream_downstream_comparison`**: the log axis shows a single tick label. Add minor labels, or use linear when the range is under one decade. The x-axis repeats the period label when there is one period per site.
8. **`state_trend_butterfly`**: the Indeterminate segment has no % label. Label every segment above about 8%.
9. **`water_quality_stripes`**: tick and legend text are very small. Scale fonts with figure height.
10. **`regional_infographic_poster`**: content uses about 45% of the width. Use a responsive grid, or a fixed A4/A3 aspect.
11. **Accessibility**: NOF band C (`#e6e600`) has low contrast with white text and backgrounds. Check palettes for colour-vision deficiency and add redundant encodings (shape or hatch) for State bands on maps and dot plots.
12. Small multiples everywhere: an `facet_col=` / `indicator=` loop helper would remove the need to pre-slice before most templates.

## 4. Suggested new plots, infographics and tables

All of these stay within the "post-processing of pre-computed results" scope.

**Plots**
1. **Trend forest plot**: per-site Sen slope (% per year) with its pre-computed confidence interval, coloured by likelihood and sorted. This is the standard way to show trend magnitude together with uncertainty.
2. **Full-likelihood diverging bar**: the 9 (or 5) IPCC categories in graded blues and reds, as LAWA publishes, instead of collapsing to 3 levels.
3. **Distance-to-threshold dot plot**: each site's value against the NOF band edges and the National Bottom Line, emphasising sites within X% of dropping a band. This fits the existing `state_distribution_plot` band thresholds.
4. **FMU choropleth of aggregated state**: polygons filled by % of sites in A/B, or % passing, per FMU. Current maps show points only.
5. **Grade transition matrix**: a from→to heatmap with counts. It is the static, Word-friendly counterpart of the Sankey.
6. **Small-multiple map grid**: one mini map per attribute with a shared legend.
7. **Monitoring coverage heatmap**: site × indicator (× period), showing full / preliminary / missing. It visualises `build_data_sufficiency_table`.

**Infographics**
8. **FMU icon-array (pictogram) card**: "12 of 16 sites meet the target", with one icon per site.
9. **"Then vs now" grade-shift strip**: per FMU, the stacked-band bar for the first period above the latest one, with arrows for the net change.

**Tables**
10. **NPS-FM attribute band table**: FMU × attribute, with A–E counts, n and % A/B. This is the standard appendix table.
11. **Trend likelihood summary table**: indicator × likelihood category counts, with % improving.
12. **Multi-sheet Excel "report pack" export**: every Step 5 table on its own sheet, with a README sheet listing filters and config.

## 5. Web app end-to-end status

- **Headless (AppTest)**: every step works on both demos.
  - NPS-FM: 52/54 templates render. The two One Plan Pass/Fail charts correctly refuse NOF grades.
  - One Plan: 35 render; 19 are disabled with an explanation (no trend, paired, time-series or boundary data in that demo).
  - The Word report, HTML companion, all 9 summary tables, the batch ZIP and the multi-panel composer all build.
- **Browser (Chromium + stlite 1.13)**: the new build boots in about 25 seconds, installs the commit-matched wheel, renders a combined State+Trend plot (this crashes on the current live site) and generates a .docx client-side. The PyPI fallback also boots.
- **To go live**: merge to `main`. The updated Pages workflow then builds the wheel and redeploys.
