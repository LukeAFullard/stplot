# 22 — Static Publication FMU Map (GeoPandas + Matplotlib)

Generates a 300-DPI static publication map suitable for Word (`.docx`) and PDF reports, with boundary polygon overlay, north arrow, metric km scale bar, and theme-consistent legend. Also demonstrates `assign_zones_spatial` with `nearest_max_distance` snapping and `manual_overrides` for boundary-edge sites.

## Run

```bash
python examples/22_static_fmu_map/example.py
```

## Script

See [example.py](example.py).

## Output

![Static FMU Publication Map](static_fmu_map.png)
