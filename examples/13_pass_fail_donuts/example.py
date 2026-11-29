"""Example 13: Small-multiple Pass/Fail donut grid (Horizons One Plan theme)."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp

# Synthetic One Plan target pass/fail counts across 5 indicators
specs = [
    ("Dissolved Reactive Phosphorus", 10, 34),
    ("Soluble Inorganic Nitrogen", 14, 30),
    ("Ammoniacal Nitrogen (maximum value)", 52, 3),
    ("Ammoniacal Nitrogen (average value)", 42, 2),
    ("Visual Clarity", 0, 44),
]

records = []
for name, n_pass, n_fail in specs:
    records.extend(
        {"Nice_CriteriaName": name, "SitePasses": True, "nOK": "OK"} for _ in range(n_pass)
    )
    records.extend(
        {"Nice_CriteriaName": name, "SitePasses": False, "nOK": "OK"} for _ in range(n_fail)
    )

df = pd.DataFrame(records)
cfg = stp.load_config("horizons_one_plan")

fig, _ = stp.plots.pass_fail_donuts(
    df,
    ncols=3,
    caption=(
        "Proportion of river monitoring sites (%) that pass or fail One Plan targets "
        "for physical and chemical indicators."
    ),
    config=cfg,
)

out_path = Path(__file__).parent / "pass_fail_donuts.png"
stp.save_figure(fig, out_path, config=cfg)
plt.close(fig)
print(f"Saved {out_path}")
