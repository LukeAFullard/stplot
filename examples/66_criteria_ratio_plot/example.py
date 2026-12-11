"""Example 66: Results as a multiple of their limit.

Each result divided by its own site-specific One Plan limit (log scale): above 1
does not meet the limit, whichever way the limit runs.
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
fig, _ = stp.plots.criteria_ratio_plot(
    now, site_types="River", title="River sites: result ÷ One Plan limit", config=cfg
)
save(fig, "criteria_ratio_plot.png")
