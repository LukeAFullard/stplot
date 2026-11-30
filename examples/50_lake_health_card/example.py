"""Example 50: Lake Health & Trophic Level Index (TLI) infographic card."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp

df = pd.DataFrame(
    {
        "npID": ["ChlA", "TN", "TP", "CYANO", "ECOLI"],
        "NOF_Grade": ["D", "D", "D", "C", "B"],
        "Median": ["24 mg/m³", "1.4 mg/L", "0.068 mg/L", "1.2 mm³/L", "95 cfu"],
        "Trend": ["Improving", "Indeterminate", "Improving", "Degrading", "Improving"],
    }
)

fig, _ = stp.plots.lake_health_card(
    df,
    lake_name="Lake Horowhenua",
    fmu_name="Horowhenua",
    tli_score=5.6,
    period="2021–2025",
    value_col="Median",
    trend_col="Trend",
    summary_note=(
        "Supertrophic coastal dune lake showing early phosphorus recovery after catchment works."
    ),
)

out_path = Path(__file__).parent / "lake_health_card.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
