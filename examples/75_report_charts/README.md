# 75 — The charts and data rules of the default One Plan report

`build_one_plan_report` draws these itself; this example calls them one by one.

- `stplot.plots.criteria_met_donuts`: the share of counted results meeting their
  criteria, one donut per water body plus an All results donut (section 3). With
  `column_col="Period"` it becomes a water body × period matrix (change by period).
  Interim results are in a lighter shade when they are counted.
- `stplot.plots.result_limit_lollipop`: each site's result against its own limit, one
  panel per criterion, best sites first (Appendix C). Filled markers are Final, hollow
  Interim, grey not counted; squares mark insufficient flow data.
- `stplot.reporting.one_plan_data_rules`: the assumptions and data rules of section 1.7,
  written from the configured columns, the result selection and the data.

Uses the synthetic One Plan demo data (`webapp/sample_data.py`).

## Run

```bash
python examples/75_report_charts/example.py
```

## Script

See [example.py](example.py).

## Output

### Criteria met by water body

![Donuts](criteria_met_donuts.png)

### Criteria met by water body and period

![Donut matrix](criteria_met_donuts_by_period.png)

### Each site's result against its limit

![Lollipop](result_limit_lollipop.png)
