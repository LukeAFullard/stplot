# 68 — Above and below discharges (`stplot.plots.discharge_pair_matrix / discharge_effect_chart`)

`find_discharge_site_pairs` / `pair_discharge_sites` match upstream and downstream
sites by name; pass `pairs=` to set them yourself. In the matrix, a shaded cell means
the criterion is met above the discharge but not below it. The effect chart reads the
discharge sheet (`columns.discharge_*`).

Uses the synthetic One Plan demo data (`webapp/sample_data.py`).

## Run

```bash
python examples/68_discharge_charts/example.py
```

## Script

See [example.py](example.py).

## Output

### Upstream vs downstream, One Plan criteria

![Upstream vs downstream, One Plan criteria](discharge_pair_matrix.png)

### Consent results against limits

![Consent results against limits](discharge_effect_chart.png)
