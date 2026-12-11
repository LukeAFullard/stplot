"""Example 67: Longitudinal profile (upstream to downstream).

Sites along one catchment in upstream-to-downstream order, each result as a
multiple of its limit, with sites below discharges (impact sites) marked.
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


now = df[df["Period"] == "2020-2025"]
fig, _ = stp.plots.longitudinal_profile_plot(
    now,
    catchment="Manawatu",
    max_attributes=4,
    title="Manawatu catchment: upstream to downstream",
    config=cfg,
)
save(fig, "longitudinal_profile_plot.png")
