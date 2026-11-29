"""Example 01: NPS-FM stacked state band bar chart by FMU."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp

# Synthetic NPS-FM state results (NOF_Grade by FMU)
df = pd.DataFrame(
    {
        "sID": [f"Site_{i:02d}" for i in range(1, 25)],
        "npID": ["DRP"] * 24,
        "NOF_Grade": [
            "A", "A", "B", "B", "C", "C", "D", "D",   # Manawatu (8)
            "A", "A", "A", "B", "B", "C",              # Rangitikei/Turakina (6)
            "A", "B", "C", "D", "D",                   # Whangaehu (5)
            "A", "A", "B", "B", "C",                   # Whanganui (5)
        ],
        "Freshwater.Management.Unit.FMU": (
            ["Manawatu"] * 8
            + ["Rangitikei/Turakina"] * 6
            + ["Whangaehu"] * 5
            + ["Whanganui"] * 5
        ),
        "FilterOK": [True] * 24,
    }
)

# Filter valid records and plot 100% stacked state bands by FMU
valid_df = stp.transform.filter_sites(df, indicator="DRP", valid_only=True)
fig, _ = stp.plots.state_band_bar(
    valid_df,
    normalize=True,
    title="NPS-FM DRP State Bands by FMU",
    legend_title="NOF Grade",
)

out_path = Path(__file__).parent / "state_band_bar.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
