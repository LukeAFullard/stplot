"""Example 32: 10x10 rounded-tile waffle infographic."""

from pathlib import Path

import matplotlib.pyplot as plt

import stplot as stp

fig, _ = stp.plots.waffle_infographic(
    {"A": 14, "B": 8, "C": 3, "D": 2, "E": 73},
    headline_value="75%",
    headline_label="of monitored river sites are in E. coli Band D or E",
    title="Regional E. coli State (100-Tile Waffle)",
    subtitle="Each tile represents 1% of monitored river sites (2021–2025)",
)

out_path = Path(__file__).parent / "waffle_infographic.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
