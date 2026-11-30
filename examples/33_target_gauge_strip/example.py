"""Example 33: Semi-circular 180-degree target progress gauge strip."""

from pathlib import Path

import matplotlib.pyplot as plt

import stplot as stp

cfg = stp.load_config("horizons_one_plan")
items = [
    {"label": "Ammoniacal-N", "value": 96},
    {"label": "Spot DO Saturation", "value": 84},
    {"label": "SIN", "value": 58},
    {"label": "DRP", "value": 46},
    {"label": "E. coli", "value": 18},
]

fig, _ = stp.plots.target_gauge_strip(
    items,
    target_pct=80.0,
    title="Horizons One Plan — Progress Toward 80% Site Compliance Target",
    subtitle="Representative river monitoring sites (2021–2025)",
    config=cfg,
)

out_path = Path(__file__).parent / "target_gauge_strip.png"
stp.save_figure(fig, out_path, config=cfg)
plt.close(fig)
print(f"Saved {out_path}")
