# 58 — Automated Report Captions & Monitoring Network Tables

Demonstrates [`CaptionTracker`](../../src/stplot/reporting/captions.py) / [`generate_figure_caption`](../../src/stplot/reporting/captions.py) for automatic sequential numbering with data-derived `n` site & preliminary counts, alongside three monitoring network summary tables:

- [`build_network_summary_table`](../../src/stplot/transform/tables.py) — Sites, indicators, full vs preliminary counts, total & median samples per FMU + Whole Region.
- [`build_data_sufficiency_table`](../../src/stplot/transform/tables.py) — Cross-tab of `OK`, `Insufficient data`, and `Insufficient FLOW data` per FMU.
- [`build_indicator_coverage_table`](../../src/stplot/transform/tables.py) — Unique monitored site counts per FMU × Indicator.

## Run

```bash
python examples/58_captions_and_network_tables/example.py
```

## Outputs
- [network_summary.csv](network_summary.csv)
- [data_sufficiency.csv](data_sufficiency.csv)
- [indicator_coverage.csv](indicator_coverage.csv)
