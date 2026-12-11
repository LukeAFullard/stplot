# 72 — Final and Interim results in two shades (`stplot.plots.criteria_met_bars`)

When Interim results are counted alongside Final ones (`count_statuses=["Final",
"Interim"]`), these charts draw them in a lighter shade of the met / not-met colour,
so readers can see how much of each result rests on Interim data. Left to right (or
bottom to top): Final met, Interim met, Interim not met, Final not met.

- `criteria_met_bars`: horizontal 100% bars, worst first, with the % met, the number
  of results and how many were Interim at the right. `group_col=` (e.g. `"zone"`) gives
  one row per FMU; `split_by=` (e.g. `"site_status"`) a thin bar per group in each row.
- `pass_fail_donuts(..., split_interim=True)` and `pass_fail_bar(..., split_interim=True)`
  add the same shading to the donut grid and the vertical bars.

The data come from `stplot.transform.summarise_met_by_status`. Uses the synthetic One
Plan demo data (`webapp/sample_data.py`).

## Run

```bash
python examples/72_final_interim_shades/example.py
```

## Script

See [example.py](example.py).

## Output

### Criteria met

![Criteria met](criteria_met_bars.png)

### By FMU, SoE and impact sites

![By FMU](criteria_met_bars_by_fmu.png)

### Donuts

![Donuts](pass_fail_donuts_split_interim.png)

### Vertical bars

![Vertical bars](pass_fail_bar_split_interim.png)
