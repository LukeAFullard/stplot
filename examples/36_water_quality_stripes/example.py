"""Example 36: #ShowYourStripes-inspired chronological water quality stripes."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp

periods = [f"{y}–{y + 4}" for y in range(2009, 2022)]
sequences = {
    "Rangitīkei": ["B", "B", "B", "B", "A", "A", "A", "A", "B", "A", "A", "A", "A"],
    "Whanganui": ["C", "C", "B", "B", "B", "B", "B", "A", "A", "A", "A", "A", "A"],
    "Manawatū": ["D", "D", "D", "D", "C", "C", "C", "C", "C", "B", "B", "B", "B"],
    "Tararua": ["C", "C", "C", "C", "B", "B", "B", "B", "C", "B", "B", "B", "B"],
    "Horowhenua": ["E", "E", "D", "D", "D", "D", "D", "C", "C", "C", "C", "C", "B"],
}

rows = []
for fmu, grades in sequences.items():
    for period, grade in zip(periods, grades, strict=True):
        rows.append({"FMU": fmu, "yearz": period, "NOF_Grade": grade})

df = pd.DataFrame(rows)

fig, _ = stp.plots.water_quality_stripes(
    df,
    entity_col="FMU",
    period_order=periods,
    title="Regional River Quality Stripes (2009–2025)",
    subtitle="Rolling 5-year DRP NOF Grade per Freshwater Management Unit",
)

out_path = Path(__file__).parent / "water_quality_stripes.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
