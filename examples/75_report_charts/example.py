"""Example 75: The charts and data rules of the default One Plan report.

``build_one_plan_report`` draws these itself; this example calls them one by one:

* ``criteria_met_donuts``: share of counted results meeting their criteria, one donut per
  water body plus an All results donut, then the same as a water body × period matrix;
* ``result_limit_lollipop``: each site's result against its own limit (Appendix C);
* ``one_plan_data_rules``: the assumptions and data rules of section 1.7.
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
df = stp.transform.assign_water_body(demo["state_df"], config=cfg)
now = df[df["Period"] == "2020-2025"]
both = ["Final", "Interim"]


def save(fig, name: str) -> None:
    out = here / name
    stp.save_figure(fig, out, dpi=110, config=cfg)
    plt.close(fig)
    print(f"Saved {out}")


# One donut per water body, plus All results; Interim in a lighter shade.
fig, _ = stp.plots.criteria_met_donuts(
    now, group_col="Water body", count_statuses=both, title="Criteria met, 2020-2025",
    config=cfg,
)  # fmt: skip
save(fig, "criteria_met_donuts.png")

# The same as a matrix: one row per water body, one column per period.
fig, _ = stp.plots.criteria_met_donuts(
    df, group_col="Water body", column_col="Period", count_statuses=both,
    title="Criteria met by period", config=cfg,
)  # fmt: skip
save(fig, "criteria_met_donuts_by_period.png")

# Appendix C: each river site's result against its limit, best sites first.
rivers = now[now["SiteType"] == "River"]
ecoli = rivers[rivers["Nice_CriteriaName"].str.contains("coli", case=False)]
fig, _ = stp.plots.result_limit_lollipop(
    ecoli, count_statuses=both, title="E. coli at river sites, 2020-2025", config=cfg
)
save(fig, "result_limit_lollipop.png")

# Section 1.7: the data rules, written from the data and the result selection.
for heading, bullets in stp.reporting.one_plan_data_rules(
    df, period="2020-2025", count_statuses=both, flow_limited="interim", config=cfg
):
    print(f"\n{heading}")
    for b in bullets:
        print(f"  - {b}")
