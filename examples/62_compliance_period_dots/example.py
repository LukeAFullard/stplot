"""Example 62: Criteria met by period (dot chart).

The share of counted results meeting each One Plan criterion in every assessment
period: one shape per period on each criterion's row, the latest a larger dark
circle, and the change since the previous period on the right. The second chart
gives one row per FMU instead.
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


both = ["Final", "Interim"]  # count Interim results too (the preset counts Final only)

# One row per criterion, river sites only.
fig, _ = stp.plots.compliance_period_dots(
    df,
    site_types="River",
    count_statuses=both,
    title="River sites: criteria met by period",
    config=cfg,
)
save(fig, "compliance_period_dots.png")

# One row per FMU: the share of all its criteria met.
fig, _ = stp.plots.compliance_period_dots(
    df,
    group_col=cfg.columns["zone"],
    site_types="River",
    count_statuses=both,
    title="River sites: criteria met by FMU and period",
    xlabel="Share of counted results meeting their criteria (Final + Interim)",
    config=cfg,
)
save(fig, "compliance_period_dots_by_fmu.png")

# The numbers behind the chart:
table = stp.transform.summarise_compliance_by_period(
    df, site_types="River", count_statuses=both, config=cfg
)
print(table[["Nice_CriteriaName", "Period", "n_counted", "n_met", "pct_met"]].head(8))
