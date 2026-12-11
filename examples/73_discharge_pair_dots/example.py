"""Example 73: Results above and below discharges, against their limit.

The first chart puts the result upstream (circle) and downstream (diamond) of each
discharge on the same line as the limit, one panel per criterion. The second is the
detail figure for one consent criterion: each discharge's statistic as a bar against
its consent limit, with the value, limit and number of samples written beside it.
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


both = ["Final", "Interim"]

fig, _ = stp.plots.discharge_pair_dots(
    now, count_statuses=both, title="Above and below discharges (2020-2025)", config=cfg
)
save(fig, "discharge_pair_dots.png")

# The pairs table behind it, now with each side's status and pass flag.
pairs = stp.transform.pair_discharge_sites(now, count_statuses=both, config=cfg)
print(pairs[["Discharge", "Label", "UpstreamValue", "DownstreamValue", "Limit",
             "UpstreamStatus", "DownstreamStatus", "Effect"]].head(8))  # fmt: skip

# Consent compliance for one criterion, with the numbers written out.
dis = demo["discharge_df"]
dis = dis[dis["Period"] == dis["Period"].max()]
fig, _ = stp.plots.discharge_effect_chart(
    dis,
    criteria=["AbsDiff:Temp"],
    annotate=True,
    ncols=1,
    title="Water temperature change below each discharge",
    config=cfg,
)
save(fig, "discharge_effect_detail.png")
