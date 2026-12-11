# 66 — Results as a multiple of their limit (`stplot.plots.criteria_ratio_plot`)

One Plan limits differ by site, so raw values can't share an axis; the ratio can.
Columns: the statistic (`columns.state_value`, One Plan `TestStat`), the limit
(`columns.criteria_value`, `CriteriaValue`) and whether lower values are better
(`BelowPasses`). `mode=` chooses one row per criterion or per site;
`show_interim=False` leaves Interim results out.

Uses the synthetic One Plan demo data (`webapp/sample_data.py`).

## Run

```bash
python examples/66_criteria_ratio_plot/example.py
```

## Script

See [example.py](example.py).

## Output

### Result ÷ limit by criterion

![Result ÷ limit by criterion](criteria_ratio_plot.png)
