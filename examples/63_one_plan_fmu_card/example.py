"""Example 63: One Plan FMU summary card.

A one-page summary for one FMU: the headline % of criteria met, the change since
the previous period on the same sites, criteria met by water body, the criteria
most often not met and a locator map of the FMU's sites.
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


fig, _ = stp.plots.one_plan_fmu_card(df, "Manawatu", config=cfg)
save(fig, "one_plan_fmu_card.png")

# Counting Interim results too adds a "Final ... met · Interim ... met" line.
fig, _ = stp.plots.one_plan_fmu_card(
    df, "Rangitikei", count_statuses=["Final", "Interim"], config=cfg
)
save(fig, "one_plan_fmu_card_final_interim.png")
