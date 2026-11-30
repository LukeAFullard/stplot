"""Example 48: Multi-domain regional strip (Rivers, Lakes, Estuaries, Coastal, Discharges)."""

from pathlib import Path

import matplotlib.pyplot as plt

import stplot as stp

domains = [
    {
        "name": "Rivers (SoE)",
        "headline": "74%",
        "headline_label": "Band A / B",
        "n_sites": 68,
        "proportions": {"A": 34, "B": 40, "C": 14, "D": 8, "E": 4},
        "trend": "Improving",
        "accent": "#0077a3",
    },
    {
        "name": "Rivers (Impact)",
        "headline": "46%",
        "headline_label": "Band A / B",
        "n_sites": 24,
        "proportions": {"A": 12, "B": 34, "C": 22, "D": 20, "E": 12},
        "trend": "Indeterminate",
        "accent": "#2b6cb0",
    },
    {
        "name": "Lakes",
        "headline": "38%",
        "headline_label": "Band A / B",
        "n_sites": 13,
        "proportions": {"A": 15, "B": 23, "C": 24, "D": 23, "E": 15},
        "trend": "Degrading",
        "accent": "#005f83",
    },
    {
        "name": "Estuaries",
        "headline": "62%",
        "headline_label": "Band A / B",
        "n_sites": 8,
        "proportions": {"A": 25, "B": 37, "C": 25, "D": 13},
        "trend": "Indeterminate",
        "accent": "#0d5c63",
    },
    {
        "name": "Coastal / Swim",
        "headline": "84%",
        "headline_label": "Suitable",
        "n_sites": 19,
        "proportions": {"A": 52, "B": 32, "C": 11, "D": 5},
        "trend": "Improving",
        "accent": "#2e7d32",
    },
    {
        "name": "Discharges",
        "headline": "67%",
        "headline_label": "Compliant",
        "n_sites": 18,
        "proportions": {"A": 22, "B": 45, "C": 17, "D": 11, "E": 5},
        "trend": "Improving",
        "accent": "#475569",
    },
]

fig, _ = stp.plots.domain_summary_strip(
    domains,
    title="Horizons Region — Multi-Domain Water Quality Snapshot (2021–2025)",
    subtitle="Rivers (SoE & Impact), Lakes, Estuaries, Coastal Bathing, and Consented Discharges",
)

out_path = Path(__file__).parent / "domain_summary_strip.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
