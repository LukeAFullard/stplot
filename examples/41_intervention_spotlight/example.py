"""Example 41: Before-and-after catchment intervention / upgrade spotlight card."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp

ts = pd.DataFrame(
    {
        "yearz": ["2015", "2016", "2017", "2018", "2019", "2020", "2021", "2022", "2023", "2024"],
        "Median": [0.036, 0.038, 0.034, 0.035, 0.029, 0.019, 0.015, 0.013, 0.012, 0.011],
    }
)

fig, _ = stp.plots.intervention_spotlight_card(
    site_name="Manawatū at Opiki",
    intervention_title="Wastewater Treatment Plant Upgrade",
    indicator_label="Dissolved Reactive Phosphorus (DRP)",
    before_grade="D",
    after_grade="B",
    before_value=0.035,
    after_value=0.012,
    unit="mg/L",
    before_period="2015–2018",
    after_period="2021–2024",
    timeseries_df=ts,
    intervention_index=4.0,
    intervention_label="2019 Upgrade",
    summary_note="Post-upgrade median DRP fell by 66%, lifting the site from Band D to Band B.",
)

out_path = Path(__file__).parent / "intervention_spotlight.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
