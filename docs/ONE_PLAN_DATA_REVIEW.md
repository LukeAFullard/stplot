# One Plan State workbooks: data review (Nov 2026 audit outputs)

This review covers the four `HorizonsState_Full_Nov26_audit*.xlsx` workbooks (2005–2010 to 2020–2025). They have 6,867 rows on the "One Plan" sheet across 188 sites.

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
- **Insufficient:** `nOK = "Insufficient"`. These results are never counted as a pass or fail. The workbooks still give a `SitePasses` value for all 700 such rows (393 of them `True`); `mask_insufficient_results` blanks those values.

## Issues found and how they were resolved

### Fixed in the R processing scripts

| Issue | Rows | Cause and fix |
|---|---|---|
| Filamentous periphyton cover above 100 % | 13 | Highest 196.7 % (Makotuku at d/s Raetihi STP, 2005–2010). The periphyton step averaged coarse and slimy cover over different sets of spots (older KiECO files omit absent categories); the spot key also lacked `area`. One raw entry error too (`Fils_slimy = 2080`, Manawatu at Teachers College, 16 Jun 2021). The rewritten step works per spot, and stops on any raw, spot or survey cover over 100 %. |
| `n_years = 7` in a 6-year window, and `n_months` > `n_samples` | 36 (beach sites, 2015–2025); flagged by `find_data_issues` as `months_exceed_samples` | `GetSitePasses()` subset rows with logical indexing, so rows with a blank `analyte` became all-NA rows that added one blank month and year. Fixed with `which()`, and samples, months and years are now counted from the same rows. Results (`TestStat`, `SitePasses`) were not affected. |
| Discharge: pass/fail reported with a blank `Stat` | 16 | No paired upstream/downstream samples gave `max() = -Inf`, which counted as a pass. Now `Stat` and `SitePasses` are blank. |
| Discharge: `n_samples` counted unpaired upstream samples | — | Now counts paired samples only, so `nOK` reflects pairs. |
| Discharge: QMCI not linked when the MCI site differs from the water-quality site | — | QMCI now links through the `Relevant.*.Site.MCI` columns. |
| Discharge: pass flag contradicts its own statistic and limit | 7 | 4 are Insufficient rows (never counted). The other 3 (Woodville 2005–2010, Sanson 2015–2020, Pongaroa 2020–2025) cannot be produced by the current script; check whether they remain after rerunning. Sanson's 100 % reduction comes from a downstream clarity reading of 0 m, which is valid. |

### Still to fill in

- `Site.Order.in.catchment..Report.` is blank on every row of all four workbooks. The preset maps it as `site_order`, so once filled, plots list sites upstream to downstream (including `longitudinal_profile_plot`). Until then, set the order in the web app (Step 3 → Display Order) or in `category_orders["sites"]`.

### Reviewed and accepted

- DO saturation of exactly 0 % and a clarity minimum of exactly 0 m are valid readings.
- E. coli at the MPN reporting limits (241,960 and 9,678; 41 rows) are real results.
- `n_years` counting calendar years in a July–June window (up to 6 for a 5-year period) is expected.
- An unmapped variable at the four beach sites (blank `analyte`, 32 Summary Stats rows) is not needed for the assessment; it stays in the summary statistics.
- Status labels differ between sheets (Final / Interim / Insufficient on the main sheet; `OK` / `Insufficient data` on the discharge and summary-statistics sheets). The package maps both.
- Shared display labels (DRP, SIN, E. coli (Bathing), Ammoniacal-N (Mean)) cover river and coastal criteria; another column identifies the site type.
- Label spelling and spacing ("Chlorophyl", "Phosphorous", "Ammoniacal-N (Mean) ") are relabelled by the preset.
- The four beach sites have no FMU, and Tamaki at Hartridges, Hokowhitu Lagoon and Lake Papaitonga have no coordinates.
- 32 sites appear in only 1–2 periods; use `filter_consistent_sites` for then-vs-now comparisons.
- The NOF sheet is empty in all four workbooks.

To flag zero or placeholder values in another dataset, set `allow_zero: false` in `valid_ranges` or list values in `sentinel_values`.

Checks that passed:

- The main sheet's `SitePasses` agrees with `TestStat` compared to `CriteriaValue` (strict `<` for `BelowPasses`, `>=` otherwise) on every row.
- There are no duplicate site × criterion × period rows.
- Every site keeps the same FMU, subzone and coordinates across periods.
