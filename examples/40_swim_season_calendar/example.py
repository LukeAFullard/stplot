"""Example 40: LAWA-style monthly swim-season suitability calendar strip."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp

seasons = ["2019–20", "2020–21", "2021–22", "2022–23", "2023–24", "2024–25"]
months = ["Nov", "Dec", "Jan", "Feb", "Mar"]
grid = [
    ["Green", "Green", "Amber", "Red", "Green"],
    ["Green", "Amber", "Amber", "Green", "Green"],
    ["Amber", "Red", "Red", "Amber", "Green"],
    ["Green", "Green", "Amber", "Amber", "Green"],
    ["Green", "Green", "Green", "Amber", "Green"],
    ["Green", "Green", "Green", "Green", "Green"],
]

rows = []
for season, row in zip(seasons, grid, strict=True):
    for month, status in zip(months, row, strict=True):
        rows.append({"Season": season, "Month": month, "Status": status})

df = pd.DataFrame(rows)

fig, _ = stp.plots.swim_season_calendar(
    df,
    month_order=months,
    title="Manawatū at Fitzherbert — Swim Season Calendar",
    subtitle="Monthly recreational suitability (Nov–Mar) • LAWA Green / Amber / Red scale",
)

out_path = Path(__file__).parent / "swim_season_calendar.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
