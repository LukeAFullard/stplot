# One Plan State workbooks: data review (Nov 2026 audit outputs)

This review covers the four `HorizonsState_Full_Nov26_audit*.xlsx` workbooks (2005–2010 to 2020–2025). The rerun outputs (7 Dec 2026) have 6,896 rows on the "One Plan" sheet across 188 sites; the first outputs had 6,867. "Rerun results" below lists what changed.

The issues below come from `stplot.transform.find_data_issues`, `audit_results_data` and `audit_status_vocabulary`. Rerun them on new outputs with:

```python
import stplot as stp

cfg = stp.load_config("horizons_one_plan")
wb = stp.io.read_one_plan_workbook(files, config=cfg)  # all four sheets, period from file name
df = wb["state"]
print(stp.transform.audit_results_data(df, config=cfg).summary_text())
issues = stp.transform.find_data_issues(df, config=cfg)
```

## Reporting rules applied by the package

- **Final:** `nOK = "Final"`. These results are counted in compliance summaries. Results with `FlowOK = False` still count as Final.
- **Interim:** `nOK = "Interim"`. These results are shown as preliminary (hollow markers) and reported in `n_interim`.
- **Insufficient:** `nOK = "Insufficient"`. These results are never counted as a pass or fail. The workbooks still give a `SitePasses` value for all 632 such rows (371 of them `True`); `mask_insufficient_results` blanks those values.

## Issues found and how they were resolved

### Fixed in the R processing scripts

| Issue | Rows | Cause and fix |
|---|---|---|
| Filamentous periphyton cover above 100 % | 14 | Highest 196.7 % (Makotuku at d/s Raetihi STP, 2005–2010). The periphyton step averaged coarse and slimy cover over different sets of spots (older KiECO files omit absent categories); the spot key also lacked `area`. One raw entry error too (`Fils_slimy = 2080`, Manawatu at Teachers College, 16 Jun 2021). The rewritten step works per spot, and stops on any raw, spot or survey cover over 100 %. |
| `n_years = 7` in a 6-year window, and `n_months` > `n_samples` | 39 (four beach sites, 2015–2025); flagged by `find_data_issues` as `months_exceed_samples` | `GetSitePasses()` subset rows with logical indexing, so rows with a blank `analyte` became all-NA rows that added one blank month and year. Fixed with `which()`, and samples, months and years are now counted from the same rows. Results (`TestStat`, `SitePasses`) were not affected. **Still present in the 7 Dec rerun** (same 39 rows): the fix has not reached these outputs. |
| Discharge: pass/fail reported with a blank `Stat` | 16 | No paired upstream/downstream samples gave `max() = -Inf`, which counted as a pass. Now `Stat` and `SitePasses` are blank. |
| Discharge: `n_samples` counted unpaired upstream samples | — | Now counts paired samples only, so `nOK` reflects pairs. |
| Discharge: QMCI not linked when the MCI site differs from the water-quality site | — | QMCI now links through the `Relevant.*.Site.MCI` columns. |
| Discharge: pass flag contradicts its own statistic and limit | 7 (8 in the 7 Dec rerun) | **Cause found:** `Criteria` is text in R, so `SitePasses = Stat < Criteria` compares strings (`"8.695652" < "30"` is FALSE because `"8"` sorts after `"3"`). All 302 discharge flags match a text comparison, and 295 match a numeric one. The workbooks store every `Criteria` value as text. The `*.change` columns read from the river-criteria workbook are never converted to numbers (the main sheet's `CriteriaValue` is, with `as.numeric`). **Fix:** convert `Criteria` with `as.numeric()` in `CriteriaTable`, and audit any value that does not convert. Two counted results change: Woodville STP clarity 2005–2010 (8.7 % reduction against 30 %) becomes met, and Pongaroa STP temperature 2020–2025 (11.06 against 3) becomes not met. The other mismatches are Insufficient rows. |

### Rerun results (7 Dec 2026)

Compared with the first outputs, by `find_data_issues` and a row-by-row comparison:

- **Fixed:** no filamentous periphyton cover above 100 % (was 14 rows); no discharge pass/fail with a blank `Stat` (was 16); no discharge Insufficient rows with a pass flag (was 72).
- **Periphyton recalculated** in 2005–2010 and 2010–2015: 29 new filamentous cover rows, and 199 existing rows changed, almost all periphyton. 25 pass/fail results flipped (in both directions). 60 rows moved from Insufficient to Interim, and 39 rows in 2010–2015 became Final (20 from Interim, 19 from Insufficient). 2010–2015 now has 1,204 Final results (was 1,165), with 44.2 % met (was 44.4 %).
- **2015–2020 and 2020–2025:** 69 statistics changed (65 of them E. coli / enterococci), and periphyton sample counts changed for 34 rows. No pass/fail or status changed, so the two latest periods report the same as before (48.4 % and 48.0 % of Final results met).
- **FMU change on the same sites** (2010–2015 → 2015–2020) moved by under 1 point (largest: Whangaehu/Turakina +9.1 → +8.2 pts). 2015–2020 → 2020–2025 is unchanged.
- **Still present:** the 39 beach `n_months` / `n_years` rows and two discharge rows (both in the table above), and the blank site-order column (below).
- The discharge sheet's `SitePasses` is now blank for the 16 rows with no paired upstream/downstream samples (`n_samples = 0`, blank `Stat`). The other cells are still True/False, but pandas reads a True/False column with blanks as 1.0 / 0.0. `read_one_plan_workbook` returns True / False and leaves the 16 blanks missing, so they count as neither met nor not met. Package versions up to 0.1.4 read every discharge result as missing.

### Still to fill in

- `Site.Order.in.catchment..Report.` is blank on every row of all four workbooks. The preset maps it as `site_order`, so once filled, plots list sites upstream to downstream (including `longitudinal_profile_plot`). Until then, set the order in the web app (Step 3 → Display Order) or in `category_orders["sites"]`.

### Reviewed and accepted

- DO saturation of exactly 0 % and a clarity minimum of exactly 0 m are valid readings.
- E. coli at the MPN reporting limits (241,960 and 9,678; 40 rows) are real results.
- `n_years` counting calendar years in a July–June window (up to 6 for a 5-year period) is expected.
- An unmapped variable at the four beach sites (blank `analyte`, 32 Summary Stats rows) is not needed for the assessment; it stays in the summary statistics.
- Status labels differ between sheets (Final / Interim / Insufficient on the main sheet; `OK` / `Insufficient data` on the discharge and summary-statistics sheets). The package maps both.
- Shared display labels (DRP, SIN, E. coli (Bathing), Ammoniacal-N (Mean)) cover river and coastal criteria; another column identifies the site type.
- Label spelling and spacing ("Chlorophyl", "Phosphorous", "Ammoniacal-N (Mean) ") are relabelled by the preset.
- The four beach sites have no FMU, and Tamaki at Hartridges, Hokowhitu Lagoon and Lake Papaitonga have no coordinates.
- 32 sites appear in only 1–2 periods; use `filter_consistent_sites` for then-vs-now comparisons.
- The NOF sheet is for NPS-FM assessments and is not used for One Plan; `read_one_plan_workbook` no longer reads it.
- The four beach sites now get the label "No FMU" (with a warning) when a workbook is read, so FMU summaries no longer drop them silently.
- `nOK` reflects sample numbers only. Results with `FlowOK = False` (806 Final results across the four workbooks) can be counted, treated as Interim or excluded with `result_filter.flow_limited`; the FMU card states how many counted results had insufficient flow data.

To flag zero or placeholder values in another dataset, set `allow_zero: false` in `valid_ranges` or list values in `sentinel_values`.

Checks that passed:

- The main sheet's `SitePasses` agrees with `TestStat` compared to `CriteriaValue` (strict `<` for `BelowPasses`, `>=` otherwise) on every row.
- There are no duplicate site × criterion × period rows.
- Every site keeps the same FMU, subzone and coordinates across periods.
