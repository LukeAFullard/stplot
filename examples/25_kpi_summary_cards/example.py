"""Example 25: Executive KPI Summary Cards for report chapter headers."""

from pathlib import Path

import matplotlib.pyplot as plt

import stplot as stp

cfg = stp.load_config("horizons_one_plan")
metrics = [
    {"value": "53", "label": "Sites Monitored", "subtitle": "Manawatu FMU", "color": "#009ec2"},
    {"value": "73%", "label": "Band D or E", "subtitle": "E. coli (2021–2025)", "color": "#ff6666"},
    {"value": "49%", "label": "Degrading Trends", "subtitle": "15-year period", "color": "#ffa726"},
    {
        "value": "64%",
        "label": "Passing One Plan",
        "subtitle": "Representative rivers",
        "color": "#2e8b57",
    },
]

fig, _ = stp.plots.kpi_summary_cards(
    metrics,
    title="Manawatu FMU — Headline Water Quality Indicators",
    config=cfg,
)

out_path = Path(__file__).parent / "kpi_summary_cards.png"
stp.save_figure(fig, out_path, config=cfg)
plt.close(fig)
print(f"Saved {out_path}")
