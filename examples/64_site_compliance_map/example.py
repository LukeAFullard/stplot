"""Example 64: Site compliance map (region and one FMU).

Each site drawn as a ring split into criteria met and not met. The first map shows
the region; the second frames one FMU (zoom_to_area) with its outline, other
sites in grey.
"""

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402

import stplot as stp  # noqa: E402

here = Path(__file__).parent
# Synthetic One Plan results: the same demo data as the web app's One Plan demo.
sys.path.insert(0, str(here.parent.parent / "webapp"))
import sample_data  # noqa: E402

cfg = stp.load_config("horizons_one_plan")
demo = sample_data.make_one_plan_example()
df = demo["state_df"]


def save(fig, name: str) -> None:
    out = here / name
    stp.save_figure(fig, out, dpi=110, config=cfg)
    plt.close(fig)
    print(f"Saved {out}")


def made_up_fmu_outlines(results):
    """Made-up FMU polygons around the demo sites (one cell per site, merged by FMU).

    With real data, read the FMU layer instead, e.g. ``stp.io.read_spatial("fmus.shp")``.
    """
    import geopandas as gpd
    from shapely import MultiPoint, box, voronoi_polygons

    fmu = cfg.columns["zone"]
    sites = results.drop_duplicates(cfg.columns["site_id"])
    points = gpd.GeoDataFrame(
        {"FMU": sites[fmu].to_numpy()},
        geometry=gpd.points_from_xy(sites[cfg.columns["x"]], sites[cfg.columns["y"]]),
        crs="EPSG:2193",
    )
    frame = box(*points.total_bounds).buffer(15_000, join_style="mitre")
    cells = voronoi_polygons(MultiPoint(list(points.geometry)), extend_to=frame)
    cells = gpd.GeoDataFrame(geometry=list(cells.geoms), crs="EPSG:2193")
    cells = cells.sjoin(points, predicate="contains")[["FMU", "geometry"]]
    return cells.dissolve("FMU").reset_index().clip(frame)


now = df[df["Period"] == "2020-2025"]
fmus = made_up_fmu_outlines(df)

fig, _ = stp.plots.site_compliance_map(
    now, boundary=fmus, title="Criteria met at each site, 2020-2025", config=cfg
)
save(fig, "site_compliance_map.png")

# One FMU: the whole FMU polygon in view, its sites in colour, the rest grey.
in_fmu = now[now[cfg.columns["zone"]] == "Manawatu"]
fig, _ = stp.plots.site_compliance_map(
    now,
    boundary=fmus,
    zoom_to_area="Manawatu",  # matched ignoring case, spaces and macrons
    highlight_sites=in_fmu[cfg.columns["site_id"]].unique().tolist(),
    zoom_to_highlight=True,
    ring_size=0.03,
    title="Manawatu FMU: criteria met at each site",
    config=cfg,
)
save(fig, "site_compliance_map_fmu.png")
