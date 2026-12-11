# 70 — Range of results at each site (`stplot.plots.summary_stats_range_plot`)

Reads a long table of statistics (One Plan summary-statistics sheet): site,
analyte, statistic name and value. `lower=` / `middle=` / `upper=` pick the
statistics drawn, `limit=` adds a reference line, `log_scale=` and `sort=` set the
axis and row order; rows flagged as having too few samples are shown faded.

Uses the synthetic One Plan demo data (`webapp/sample_data.py`).

## Run

```bash
python examples/70_summary_stats_range_plot/example.py
```

## Script

See [example.py](example.py).

## Output

### Percentile range and median by site

![Percentile range and median by site](summary_stats_range_plot.png)
