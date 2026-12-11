# 62 — Criteria met by period (dot chart) (`stplot.plots.compliance_period_dots`)

Shows how compliance with each One Plan criterion changed between assessment
periods. Each period has its own shape and shade (oldest light, latest dark); the
latest period is a larger circle drawn on top so it stands out. The latest % met and
the change since the previous period are written at the right of each row. Rows are
sorted worst first; dots resting on fewer than 5 results are faded.

Key options: `group_col=` (e.g. the FMU column), `periods=`, `group_order=`,
`latest_scale=`, `markers=`, `palette=` (or `palettes.periods` in the config),
`min_n=`, `show_change=`, `count_statuses=`, `flow_limited=`, `site_types=`.
The data come from `stplot.transform.summarise_compliance_by_period`.

Uses the synthetic One Plan demo data (`webapp/sample_data.py`).

## Run

```bash
python examples/62_compliance_period_dots/example.py
```

## Script

See [example.py](example.py).

## Output

### By criterion

![By criterion](compliance_period_dots.png)

### By FMU

![By FMU](compliance_period_dots_by_fmu.png)
