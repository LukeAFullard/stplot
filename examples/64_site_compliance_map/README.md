# 64 — Site compliance map (region and one FMU) (`stplot.plots.site_compliance_map`)

Needs `stplot[geo]` for the FMU outlines. The FMU polygons here are made up from
the demo site locations; use your FMU layer (`stp.io.read_spatial(...)`) with real
data. `zoom_to_area=` names the polygon to frame (`boundary_name_col=` picks the name
column; default `columns.boundary_name`, else guessed). `ring_size=` sets the ring
radius as a share of the map width; `label_sites=True` writes site names.

Uses the synthetic One Plan demo data (`webapp/sample_data.py`).

## Run

```bash
python examples/64_site_compliance_map/example.py
```

## Script

See [example.py](example.py).

## Output

### Region

![Region](site_compliance_map.png)

### One FMU (`zoom_to_area`)

![One FMU (`zoom_to_area`)](site_compliance_map_fmu.png)
