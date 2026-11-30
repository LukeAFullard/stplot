# 59 — Report Summary Tables (Watchlist, Site Master, Grade Shift & Top Movers)

Generates 4 publication-ready report tables:
- [`build_exceedance_watchlist_table`](../../src/stplot/transform/tables.py) — Sites below National Bottom Line (`D`/`E`) or failing One Plan, prioritized with **Poor & Degrading** at the top.
- [`build_site_master_table`](../../src/stplot/transform/tables.py) — Compact Site × Indicator appendix table (`B (↗)`, `D (↘)`).
- [`build_top_movers_table`](../../src/stplot/transform/tables.py) — Polarity-aware leaderboard of fastest-improving and fastest-degrading sites.
- [`build_grade_change_table`](../../src/stplot/transform/tables.py) — Period-to-period grade shift counts & net change.

## Run

```bash
python examples/59_report_summary_tables/example.py
```

## Outputs
- [exceedance_watchlist.csv](exceedance_watchlist.csv)
- [site_master.csv](site_master.csv)
- [top_movers.csv](top_movers.csv)
- [grade_shift.csv](grade_shift.csv)
