# 67 — Longitudinal profile (upstream to downstream) (`stplot.plots.longitudinal_profile_plot`)

Site order comes from `columns.site_order` (One Plan `Site.Order.in.catchment..Report.`)
or `site_order=[...]`; impact sites are those whose `columns.site_status` is in
`impact_values` (default `"Impact"`). Pick criteria with `attributes=[...]`; line
colours come from the `criteria_lines` palette or `palette={criterion: colour}`.

Uses the synthetic One Plan demo data (`webapp/sample_data.py`).

## Run

```bash
python examples/67_longitudinal_profile_plot/example.py
```

## Script

See [example.py](example.py).

## Output

### One catchment, four criteria

![One catchment, four criteria](longitudinal_profile_plot.png)
