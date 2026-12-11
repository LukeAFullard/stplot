"""Example 72: Final and Interim results in two shades.

When Interim results are counted alongside Final ones, these charts draw them in a
lighter shade of the met / not-met colour, so readers can see how much of each result
rests on Interim data: the horizontal criteria-met bars, the donut grid and the
vertical pass / fail bars.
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
now = df[df["Period"] == "2020-2025"]


def save(fig, name: str) -> None:
    out = here / name
    stp.save_figure(fig, out, dpi=110, config=cfg)
    plt.close(fig)
    print(f"Saved {out}")


both = ["Final", "Interim"]  # count Interim results too (the preset counts Final only)
rivers = now[now["SiteType"] == "River"]

# Horizontal 100% bars, worst first, with the % met and the Interim count on the right.
fig, _ = stp.plots.criteria_met_bars(
    rivers, count_statuses=both, title="River sites: criteria met (2020-2025)", config=cfg
)
save(fig, "criteria_met_bars.png")

# One row per FMU, a thin bar each for SoE and impact sites.
fig, _ = stp.plots.criteria_met_bars(
    rivers,
    group_col="zone",
    split_by="site_status",
    count_statuses=both,
    title="River sites: criteria met by FMU",
    xlabel="Share of counted results meeting their criteria (Final + Interim)",
    config=cfg,
)
save(fig, "criteria_met_bars_by_fmu.png")

# The donut grid and the vertical bars take split_interim=True.
fig, _ = stp.plots.pass_fail_donuts(
    rivers, split_interim=True, count_statuses=both, title="River sites", config=cfg
)
save(fig, "pass_fail_donuts_split_interim.png")

fig, _ = stp.plots.pass_fail_bar(
    rivers, split_interim=True, count_statuses=both, title="River sites", config=cfg
)
save(fig, "pass_fail_bar_split_interim.png")

# The numbers behind the shades:
table = stp.transform.summarise_met_by_status(rivers, count_statuses=both, config=cfg)
print(table[["Nice_CriteriaName", "n_counted", "n_final_met", "n_interim_met", "pct_met"]])
