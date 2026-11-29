"""Example 14: Site x Indicator Compliance Dot Matrix (Final vs Interim)."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp

indicators = [
    "Chlorophyll-a",
    "Dissolved Oxygen Saturation",
    "Dissolved Reactive Phosphorus",
    "Ammoniacal Nitrogen",
    "Soluble Inorganic Nitrogen",
    "Temperature",
    "Visual Clarity",
]

# (site, indicator, passes, nOK)
raw = [
    (
        "Akitio Estuary at Coast Rd Bridge",
        ["Pass", "Pass", "Pass", "Pass", "Pass", "Fail", None],
        ["OK"] * 7,
    ),
    ("Manawatu at Foxton", ["Fail", "Pass", "Fail", "Pass", "Fail", "Pass", None], ["OK"] * 7),
    (
        "Mowhanau Stream at Footbridge",
        [None, "Fail", "Fail", "Pass", "Fail", "Pass", "Fail"],
        ["OK"] * 7,
    ),
    ("Ohau at Estuary", ["Pass", "Fail", "Fail", "Pass", "Fail", "Fail", None], ["OK"] * 7),
    (
        "Rangitikei Estuary at River Mouth",
        ["Pass", "Fail", "Fail", "Pass", "Pass", "Fail", None],
        ["OK"] * 7,
    ),
    (
        "Waikawa Estuary at Footbridge",
        ["Fail", "Fail", "Fail", "Pass", "Fail", "Fail", None],
        ["OK"] * 7,
    ),
    (
        "Whanganui Estuary at Wharf St Boat Ramp",
        ["Pass", "Pass", "Pass", "Pass", "Pass", "Pass", None],
        ["OK", "OK", "OK", "OK", "Insufficient data", "OK", "OK"],
    ),
]

records = []
for site, results, flags in raw:
    for ind, res, flag in zip(indicators, results, flags, strict=True):
        if res is not None:
            records.append(
                {
                    "Site.Name": site,
                    "Nice_CriteriaName": ind,
                    "SitePasses": res == "Pass",
                    "nOK": flag,
                }
            )

df = pd.DataFrame(records)
cfg = stp.load_config("horizons_one_plan")

fig, _ = stp.plots.compliance_dot_matrix(
    df,
    site_order=[r[0] for r in raw],
    indicator_order=indicators,
    title="Estuary One Plan Target Compliance (Final vs Interim)",
    config=cfg,
)

out_path = Path(__file__).parent / "compliance_dot_matrix.png"
stp.save_figure(fig, out_path, config=cfg)
plt.close(fig)
print(f"Saved {out_path}")
