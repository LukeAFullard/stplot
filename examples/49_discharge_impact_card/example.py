"""Example 49: Point-source Discharge Impact Card (Upstream vs Downstream)."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp

df = pd.DataFrame(
    {
        "npID": ["DRP", "SIN", "NH4N_adj", "ECOLI"],
        "Upstream_Grade": ["B", "A", "A", "C"],
        "Downstream_Grade": ["C", "B", "A", "D"],
        "Upstream_Value": [0.009, 0.35, 0.008, 220],
        "Downstream_Value": [0.015, 0.58, 0.011, 410],
        "Unit": ["mg/L", "mg/L", "mg/L", "cfu/100mL"],
    }
)

fig, _ = stp.plots.discharge_impact_card(
    df,
    discharge_name="Feilding Wastewater Treatment Plant",
    receiving_water="Ōroua River (Manawatū FMU)",
    compliance_status="Partial Compliance",
    summary_note=(
        "Ammoniacal-N meets Band A downstream; DRP and E. coli remain elevated under low flow."
    ),
)

out_path = Path(__file__).parent / "discharge_impact_card.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
