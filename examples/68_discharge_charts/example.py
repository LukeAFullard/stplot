"""Example 68: Above and below discharges.

Sites upstream and downstream of each discharge compared criterion by criterion,
and each discharge's consent results against their limits.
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

# Sites named "... at u/s X STP" / "... at d/s X STP" are paired automatically.
print(stp.transform.find_discharge_site_pairs(now[cfg.columns["site_id"]].unique()))
fig, _ = stp.plots.discharge_pair_matrix(
    now, title="One Plan criteria above and below each discharge", config=cfg
)
save(fig, "discharge_pair_matrix.png")

# Consent criteria from the discharge sheet: change from upstream to downstream.
dis = demo["discharge_df"]
fig = stp.plots.discharge_effect_chart(
    dis[dis["Period"] == "2020-2025"], title="Discharge consent results", config=cfg
)
fig = fig[0] if isinstance(fig, tuple) else fig
save(fig, "discharge_effect_chart.png")
