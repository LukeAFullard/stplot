# One Plan State workbooks: data review (Nov 2026 audit outputs)

This review covers the four `HorizonsState_Full_Nov26_audit*.xlsx` workbooks (2005–2010 to 2020–2025). They have 6,867 rows on the "One Plan" sheet across 188 sites.

The issues below come from `stplot.transform.find_data_issues`, `audit_results_data` and `audit_status_vocabulary`. Rerun them on new outputs with:

```python
import stplot as stp

cfg = stp.load_config("horizons_one_plan")
df = stp.io.merge_period_files(files, sheet_name="One Plan", config=cfg)
print(stp.transform.audit_results_data(df, config=cfg).summary_text())
issues = stp.transform.find_data_issues(df, config=cfg)
```

## Reporting rules applied by the package

- **Final:** `nOK = "Final"`. These results are counted in compliance summaries. Results with `FlowOK = False` still count as Final.
- **Interim:** `nOK = "Interim"`. These results are shown as preliminary (hollow markers) and reported in `n_interim`.
- **Insufficient:** `nOK = "Insufficient"`. These results are never counted as a pass or fail. The workbooks still give a `SitePasses` value for all 700 such rows (393 of them `True`); `mask_insufficient_results` blanks those values.

## Issues to raise with the data producer

| Issue | Rows | Where |
|---|---|---|
| Filamentous periphyton cover above 100 % | 13 | Interim and Insufficient rows only. The highest is 196.7 % (Makotuku at d/s Raetihi STP, 2005–2010). **Cause found:** the periphyton pre-processing averaged coarse and slimy cover over different sets of spots (older KiECO files omit absent categories), plus one raw entry error (`Fils_slimy = 2080`, Manawatu at Teachers College, 16 Jun 2021). Fixed in the R pre-processing, which now stops on any cover over 100 %. |
| `n_years = 7` in a period that spans 6 calendar years | 36 | 2015–2020 and 2020–2025, all Final. The data window may be off by a year. |
| Discharge sheet: pass flag contradicts its own statistic and limit | 7 | For example, Sanson STP (2015–2020): 100 % clarity reduction against a 30 % limit, reported as a pass. Pongaroa STP (2020–2025): temperature change of 11.06 against a limit of 3, reported as a pass. |
| Discharge sheet: pass/fail reported with a blank `Stat` | 16 | For example, Dannevirke STP CLAR, 2005–2010 |
| Discharge and Summary Stats sheets use the old `OK` / `Insufficient data` labels | — | The main sheet uses Final / Interim / Insufficient. The package maps both, but the sheets should agree. |
| Summary Stats: blank `analyte` | 32 | Dropped by `pivot_summary_stats`, with a warning |
| Shared display labels: one `Nice_CriteriaName` covers river and estuary criteria | 4 labels | DRP, SIN, E. coli (Bathing) and Ammoniacal-N (Mean). Use `disambiguate_labels`. |
| Label spelling and spacing | — | "Chlorophyl", "Phosphorous", and a trailing space in "Ammoniacal-N (Mean) ". The preset relabels these. |
| Sites with no FMU | 4 beach sites | Akitio, Himatangi, Kai Iwi and Waitarere beaches |
| Sites with no coordinates | 3 | Tamaki at Hartridges, Hokowhitu Lagoon and Lake Papaitonga. Lake Papaitonga is the only Waiopehu FMU site. |
| Site present in only some periods | 32 sites in 1–2 periods | Use `filter_consistent_sites` for then-vs-now comparisons. |
| NOF sheet | — | Empty in all four workbooks |

Reviewed and accepted as real results (the preset no longer flags them):

- DO saturation of exactly 0 % (Kaikokopu Stream at us Himatangi Town, 2020–2025).
- Clarity minimum of exactly 0 m (Piakatutu at d/s Sanson STP, 2015–2020).
- E. coli at the MPN reporting limits (241,960 and 9,678; 41 rows). To flag such values in another dataset, set `sentinel_values`, e.g. `{Ecoli: [241960]}`; to flag zeros, set `allow_zero: false` in `valid_ranges`.

Checks that passed:

- The main sheet's `SitePasses` agrees with `TestStat` compared to `CriteriaValue` (strict `<` for `BelowPasses`, `>=` otherwise) on every row.
- There are no duplicate site × criterion × period rows.
- Every site keeps the same FMU, subzone and coordinates across periods.
