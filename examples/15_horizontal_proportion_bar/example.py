"""Example 15: Horizontal 100% stacked recreational swim suitability bar chart."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp

# Synthetic swimming spot sample counts (Green / Amber / Red)
spots = [
    ("Rangitikei at Toe Toe Bridge", 100, 5, 18),
    ("Whakapapa at Owhango", 98, 9, 14),
    ("Rangitikei at Vinegar Hill", 99, 12, 12),
    ("Rangitikei at Kakariki", 92, 13, 18),
    ("Pohangina at Raumai", 78, 29, 17),
    ("Manawatu at Fitzherbert", 75, 21, 25),
    ("Ohau at Gladstone Reserve", 73, 28, 22),
    ("Oroua at Almadale", 73, 23, 27),
    ("Whanganui at Cobham Pontoons", 65, 24, 34),
    ("Mangahao at Marima Domain", 59, 19, 44),
]

records = []
for site, n_g, n_a, n_r in spots:
    records.extend({"sID": site, "Category": "Green"} for _ in range(n_g))
    records.extend({"sID": site, "Category": "Amber"} for _ in range(n_a))
    records.extend({"sID": site, "Category": "Red"} for _ in range(n_r))

df = pd.DataFrame(records)
cfg = stp.load_config("horizons_one_plan")

fig, _ = stp.plots.horizontal_proportion_bar(
    df,
    group_col="sID",
    category_col="Category",
    category_order=["Green", "Amber", "Red"],
    palette_key="recreational_swim",
    title="Recreational Swim Suitability by Monitoring Spot",
    config=cfg,
)

out_path = Path(__file__).parent / "horizontal_proportion_bar.png"
stp.save_figure(fig, out_path, config=cfg)
plt.close(fig)
print(f"Saved {out_path}")
