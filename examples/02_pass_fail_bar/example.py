"""Example 02: Horizons One Plan 100% stacked Pass/Fail bar chart."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp

# Synthetic Horizons One Plan river compliance results
rows = [
    ("Ammoniacal-N (Mean)", 18, 0),
    ("Ammoniacal-N (Max)", 17, 1),
    ("DRP (Mean)", 8, 10),
    ("SIN (Mean)", 10, 8),
    ("MCI (Mean)", 7, 9),
    ("Chlorophyll a (Max)", 5, 7),
    ("Spot DO Saturation (Min)", 15, 3),
    ("E. coli (Year Round)", 2, 16),
]

records = []
site_idx = 1
for criteria, n_pass, n_fail in rows:
    for _ in range(n_pass):
        records.append(
            {
                "Site.Name": f"River_Site_{site_idx}",
                "Nice_CriteriaName": criteria,
                "SiteType": "River",
                "Status": "RepSite",
                "Freshwater.Management.Unit.FMU": "Manawatu",
                "SitePasses": True,
                "nOK": "OK",
            }
        )
        site_idx += 1
    for _ in range(n_fail):
        records.append(
            {
                "Site.Name": f"River_Site_{site_idx}",
                "Nice_CriteriaName": criteria,
                "SiteType": "River",
                "Status": "RepSite",
                "Freshwater.Management.Unit.FMU": "Manawatu",
                "SitePasses": False,
                "nOK": "OK",
            }
        )
        site_idx += 1

df = pd.DataFrame(records)

# Filter to River + Representative sites with acceptable sample size
cfg = stp.load_config("horizons_one_plan")
filtered = stp.transform.filter_sites(
    df,
    site_type="River",
    status="RepSite",
    fmu="Manawatu",
    valid_only=True,
    config=cfg,
)

fig, _ = stp.plots.pass_fail_bar(
    filtered,
    title="Proportion of Representative Sites Passing and Failing",
    subtitle="River sites | Manawatu FMU | Sites with acceptable sample size",
    config=cfg,
)

out_path = Path(__file__).parent / "pass_fail_bar.png"
stp.save_figure(fig, out_path, config=cfg)
plt.close(fig)
print(f"Saved {out_path}")
