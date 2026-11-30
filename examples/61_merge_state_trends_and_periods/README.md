# 61 — Merging State + Trends & Multi-Period Historical Files

Demonstrates two essential real-world preparation helpers:
1. [`merge_state_and_trends`](../../src/stplot/transform/merge.py) — Joins separate State and Trends files on `(site_id, indicator)` while filtering to a specific `state_period` / `trend_period` (e.g., `"10 year"`) and avoiding duplicate FMU/coordinate columns.
2. [`merge_period_files`](../../src/stplot/io/tabular.py) — Loads and stacks multiple historical One Plan Excel/CSV period files (`OnePlan_2015-2020.xlsx`, `OnePlan_2020-2025.xlsx`), either via an explicit `{period: path}` dict or by automatically extracting `YYYY–YYYY` labels from filenames.

## Run

```bash
python examples/61_merge_state_trends_and_periods/example.py
```
