"""Example 39: Smooth bump chart tracking FMU compliance rank across rolling periods."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp

df = pd.DataFrame(
    {
        "FMU": [
            "Rangitīkei", "Whanganui", "Tararua", "Manawatū", "Horowhenua", "Waiopehu",
            "Rangitīkei", "Whanganui", "Tararua", "Manawatū", "Horowhenua", "Waiopehu",
            "Rangitīkei", "Whanganui", "Tararua", "Manawatū", "Horowhenua", "Waiopehu",
            "Rangitīkei", "Whanganui", "Tararua", "Manawatū", "Horowhenua", "Waiopehu",
        ],
        "yearz": (
            ["2006–2010"] * 6
            + ["2011–2015"] * 6
            + ["2016–2020"] * 6
            + ["2021–2025"] * 6
        ),
        "PctPass": [
            84, 72, 68, 52, 48, 61,
            83, 76, 65, 59, 51, 63,
            85, 80, 62, 71, 54, 60,
            87, 82, 64, 78, 57, 59,
        ],
    }
)

fig, _ = stp.plots.rank_bump_chart(
    df,
    entity_col="FMU",
    value_col="PctPass",
    period_order=["2006–2010", "2011–2015", "2016–2020", "2021–2025"],
    highlight_entities=["Manawatū", "Rangitīkei", "Tararua"],
    title="FMU One Plan Compliance Rank Over Time",
    subtitle="Ranked by % of monitored sites passing • Manawatū rose 2 places since 2006–2010",
)

out_path = Path(__file__).parent / "rank_bump_chart.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
