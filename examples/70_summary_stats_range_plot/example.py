"""Example 70: Range of results at each site.

One row per site: a bar from a low to a high percentile with the median, from a
table of summary statistics (one row per site, analyte and statistic).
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


stats = demo["stats_df"]
print(sorted(stats["analyte"].unique()), sorted(stats["stat"].unique()))
analyte = sorted(stats["analyte"].unique())[0]
fig, _ = stp.plots.summary_stats_range_plot(
    stats[stats["Period"] == stats["Period"].max()], analyte=analyte, config=cfg
)
save(fig, "summary_stats_range_plot.png")
