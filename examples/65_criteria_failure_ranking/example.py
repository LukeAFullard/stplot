"""Example 65: Criteria most often not met.

One Plan criteria ranked by how many sites do not meet them; the second chart
splits each criterion into SoE and impact sites.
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

fig, _ = stp.plots.criteria_failure_ranking(
    now,
    site_types="River",
    top_n=10,
    title="River sites: criteria most often not met",
    config=cfg,
)
save(fig, "criteria_failure_ranking.png")

fig, _ = stp.plots.criteria_failure_ranking(
    now,
    site_types="River",
    split_by="site_status",  # SoE (RepSite) and impact sites side by side
    top_n=10,
    title="River sites: criteria most often not met, SoE and impact",
    config=cfg,
)
save(fig, "criteria_failure_ranking_split.png")
