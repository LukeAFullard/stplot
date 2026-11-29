"""Example 18: 2-period slopegraph comparing FMU One Plan pass rates."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp

df = pd.DataFrame(
    {
        "Freshwater.Management.Unit.FMU": [
            "Whanganui",
            "Rangitikei/Turakina",
            "Waiopehu",
            "Manawatu",
            "Whangaehu",
            "Horowhenua",
        ],
        "2015 - 2019": [68.0, 62.0, 56.0, 44.0, 47.0, 26.0],
        "2021 - 2025": [74.0, 71.0, 61.0, 53.0, 42.0, 34.0],
    }
)

cfg = stp.load_config("horizons_one_plan")
fig, _ = stp.plots.slopegraph(
    df,
    label_col="Freshwater.Management.Unit.FMU",
    start_col="2015 - 2019",
    end_col="2021 - 2025",
    value_fmt="{:.0f}%",
    higher_is_better=True,
    title="FMU One Plan Pass Rate Shift (2015–2019 to 2021–2025)",
    config=cfg,
)

out_path = Path(__file__).parent / "slopegraph.png"
stp.save_figure(fig, out_path, config=cfg)
plt.close(fig)
print(f"Saved {out_path}")
