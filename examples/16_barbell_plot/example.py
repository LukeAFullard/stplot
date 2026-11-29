"""Example 16: 2-node horizontal barbell comparing two reporting periods."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp

# Synthetic % sites achieving Band A or B by FMU: 2015-2019 vs 2021-2025
df = pd.DataFrame(
    {
        "Freshwater.Management.Unit.FMU": [
            "Horowhenua",
            "Manawatu",
            "Whangaehu",
            "Rangitikei/Turakina",
            "Whanganui",
            "Waiopehu",
        ],
        "2015 - 2019": [22.0, 38.0, 41.0, 62.0, 68.0, 54.0],
        "2021 - 2025": [31.0, 49.0, 37.0, 71.0, 76.0, 65.0],
    }
)

fig, _ = stp.plots.barbell_plot(
    df,
    label_col="Freshwater.Management.Unit.FMU",
    start_col="2015 - 2019",
    end_col="2021 - 2025",
    delta_fmt="{:+.0f}%",
    title="Sites Achieving NOF Band A or B: 2015–2019 vs 2021–2025",
    xlabel="Percentage of sites (%)",
)

out_path = Path(__file__).parent / "barbell_plot.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
