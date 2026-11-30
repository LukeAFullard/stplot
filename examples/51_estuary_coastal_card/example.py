"""Example 51: Estuary & Coastal Health Dashboard Card with summer swim strip."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp

df = pd.DataFrame(
    {
        "Metric": [
            "Mud / Sedimentation",
            "Macroalgae Cover",
            "Nutrient Enrichment",
            "Dissolved Oxygen",
            "Benthic Invertebrates",
        ],
        "Score": [62, 74, 58, 86, 71],
        "Grade": ["C", "B", "C", "A", "B"],
    }
)

fig, _ = stp.plots.estuary_coastal_card(
    df,
    site_name="Manawatū Estuary (Foxton Beach)",
    domain_type="Estuary & Coastal",
    overall_grade="B",
    period="2021–2025",
    swim_months={
        "Nov": "Suitable",
        "Dec": "Suitable",
        "Jan": "Caution",
        "Feb": "Suitable",
        "Mar": "Suitable",
    },
    summary_note=(
        "Ramsar wetland estuary with high dissolved oxygen and 80% summer swim suitability."
    ),
)

out_path = Path(__file__).parent / "estuary_coastal_card.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
