"""Example 60: Best N & Worst N sites spotlight plot for regional / FMU reporting."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp

df = pd.DataFrame(
    {
        "sID": [
            "Rangitīkei at Mangaweka",
            "Pohangina at Mais Reach",
            "Whanganui at Te Maire",
            "Makuri at Tuscan Hills",
            "Manawatū at Weber Rd",
            "Mangahao at Ballance",
            "Manawatū at Hopelands",
            "Manawatū at Teachers College",
            "Mangatainoka at Pahiatua",
            "Manawatū at Opiki",
            "Ōroua at Awahuri",
            "Makino at Boness Rd",
            "Mangapapa at Troup Rd",
            "Hokio at Lake Horowhenua",
        ],
        "npID": ["DRP"] * 14,
        "Median": [
            0.003,
            0.004,
            0.005,
            0.006,
            0.007,
            0.011,
            0.014,
            0.016,
            0.021,
            0.024,
            0.029,
            0.034,
            0.039,
            0.045,
        ],
        "NOF_Grade": [
            "A",
            "A",
            "A",
            "A",
            "B",
            "C",
            "C",
            "C",
            "D",
            "D",
            "D",
            "D",
            "D",
            "D",
        ],
        "TrendDirection": [
            "Improving",
            "Improving",
            "Indeterminate",
            "Improving",
            "Improving",
            "Degrading",
            "Improving",
            "Indeterminate",
            "Improving",
            "Improving",
            "Degrading",
            "Degrading",
            "Indeterminate",
            "Degrading",
        ],
    }
)

fig, _ = stp.plots.top_bottom_sites_plot(
    df,
    n=5,
    unit="mg/L",
    title="Regional DRP — Best 5 & Worst 5 Monitored Sites",
    subtitle="Polarity auto-detected (lower DRP = better) • Dashed line = Regional Median",
    xlabel="5-Year Median DRP (mg/L)",
)

out_path = Path(__file__).parent / "top_bottom_sites.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
