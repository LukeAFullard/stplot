"""Example 31: Catchment / FMU Report Card summarizing state bands & trends per indicator."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp

state_specs = {
    "NH4N_adj": ["A"] * 12 + ["B"] * 3 + ["C"],
    "NO3": ["A"] * 9 + ["B"] * 4 + ["C"] * 2 + ["D"],
    "CLAR": ["A"] * 6 + ["B"] * 5 + ["C"] * 3 + ["D"] * 2,
    "DRP": ["A"] * 3 + ["B"] * 4 + ["C"] * 5 + ["D"] * 4,
    "MCI": ["A"] * 2 + ["B"] * 5 + ["C"] * 6 + ["D"] * 3,
    "ECOLI": ["A"] * 2 + ["B"] * 1 + ["C"] * 1 + ["D"] * 2 + ["E"] * 10,
}

state_records = [
    {"sID": f"Site_{i + 1:02d}", "npID": ind, "NOF_Grade": g}
    for ind, grades in state_specs.items()
    for i, g in enumerate(grades)
]
state_df = pd.DataFrame(state_records)

trend_specs = {
    "NH4N_adj": (10, 4, 2),
    "NO3": (6, 5, 5),
    "CLAR": (9, 4, 3),
    "DRP": (7, 5, 4),
    "MCI": (5, 7, 4),
    "ECOLI": (5, 3, 8),
}
trend_records = []
for ind, (n_imp, n_ind, n_deg) in trend_specs.items():
    trend_records.extend({"npID": ind, "DirectionConf": "Very likely"} for _ in range(n_imp))
    trend_records.extend({"npID": ind, "DirectionConf": "As likely as not"} for _ in range(n_ind))
    trend_records.extend({"npID": ind, "DirectionConf": "Very unlikely"} for _ in range(n_deg))
trend_df = pd.DataFrame(trend_records)

fig, _ = stp.plots.catchment_report_card(
    state_df,
    catchment_name="Manawatu",
    trend_df=trend_df,
    period="2021–2025",
    ncols=3,
)

out_path = Path(__file__).parent / "catchment_report_card.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
