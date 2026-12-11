# 65 — Criteria most often not met (`stplot.plots.criteria_failure_ranking`)

Counted (by default Final) results that do not meet their criterion, most first;
Interim failures that are not counted are shown as a lighter bar. `measure="percent"`
ranks by the share not met instead of the count. The interactive version is
`criteria_failure_ranking_plotly`; the numbers come from
`stplot.transform.summarise_criteria_failures`.

Uses the synthetic One Plan demo data (`webapp/sample_data.py`).

## Run

```bash
python examples/65_criteria_failure_ranking/example.py
```

## Script

See [example.py](example.py).

## Output

### Counted (Final) failures, Interim shown separately

![Counted (Final) failures, Interim shown separately](criteria_failure_ranking.png)

### Split by SoE / impact sites

![Split by SoE / impact sites](criteria_failure_ranking_split.png)
