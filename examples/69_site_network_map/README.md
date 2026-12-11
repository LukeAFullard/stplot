# 69 — Monitoring network map (`stplot.plots.site_network_map`)

Water body (River SoE, River impact, Lake, Estuary, Coastal) is added with
`stplot.transform.assign_water_body` when the data have no such column; pass
`category_col=` to colour by something else and `palette=` for the colours. The FMU
outlines are made up from the demo sites (needs `stplot[geo]`).

Uses the synthetic One Plan demo data (`webapp/sample_data.py`).

## Run

```bash
python examples/69_site_network_map/example.py
```

## Script

See [example.py](example.py).

## Output

### Sites by water body

![Sites by water body](site_network_map.png)
