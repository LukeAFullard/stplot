# 07 — Interactive FMU State Map (Folium)

Creates an interactive Folium map using an Esri light grey basemap, automatic NZTM (`EPSG:2193`) → WGS84 reprojection, circular markers colored by NPS-FM `NOF_Grade`, a floating top-left title badge, a bottom-right legend, and a scale bar.

You can also pass `boundary="horizons_fmu"` (or any GeoPackage/Shapefile/GeoJSON URL) to overlay the FMU boundary polygon.

## Run

```bash
python examples/07_fmu_state_map/example.py
```

## Script & Interactive Output

- Script: [example.py](example.py)
- Interactive HTML: [fmu_state_map.html](fmu_state_map.html)

## Preview

![FMU State Map Preview](fmu_state_map.png)
