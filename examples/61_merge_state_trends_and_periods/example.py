"""Example 61: Merging separate State + Trends files and multi-period One Plan files."""

from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

import stplot as stp

# --- Workflow A: Merge separate NPS-FM State & Trends DataFrames ---
state_df = pd.DataFrame(
    {
        "sID": ["Manawatū at Opiki", "Rangitīkei at Mangaweka", "Ōroua at Awahuri"],
        "npID": ["DRP", "DRP", "DRP"],
        "yearz": ["2021–2025"] * 3,
        "NOF_Grade": ["B", "A", "D"],
        "Median": [0.011, 0.004, 0.029],
        "Freshwater.Management.Unit.FMU": ["Manawatu", "Rangitikei", "Manawatu"],
    }
)
trend_df = pd.DataFrame(
    {
        "sID": [
            "Manawatū at Opiki",
            "Rangitīkei at Mangaweka",
            "Ōroua at Awahuri",
            "Manawatū at Opiki",
        ],
        "npID": ["DRP", "DRP", "DRP", "DRP"],
        "Trend_Period": ["10 year", "10 year", "10 year", "20 year"],
        "DirectionConf": ["Virtually certain", "Very likely", "Very unlikely", "Likely"],
        "Percent.annual.change": [-6.4, -2.1, 4.8, -3.1],
    }
)

merged_st = stp.transform.merge_state_and_trends(
    state_df,
    trend_df,
    state_period="2021–2025",
    trend_period="10 year",
)
print("=== Merged State + 10-Yr Trends ===")
print(merged_st.to_string(index=False))

# --- Workflow B: Merge multiple historical One Plan Excel/CSV period files ---
with TemporaryDirectory() as tmp:
    tmp_dir = Path(tmp)
    f_15_20 = tmp_dir / "OnePlan_2015-2020.xlsx"
    f_20_25 = tmp_dir / "OnePlan_2020-2025.xlsx"

    pd.DataFrame(
        {
            "Site.Name": ["Manawatū at Opiki", "Rangitīkei at Mangaweka"],
            "VarName": ["DRP", "DRP"],
            "SitePasses": [False, True],
            "nOK": ["OK", "OK"],
        }
    ).to_excel(f_15_20, sheet_name="One Plan", index=False)

    pd.DataFrame(
        {
            "Site.Name": ["Manawatū at Opiki", "Rangitīkei at Mangaweka"],
            "VarName": ["DRP", "DRP"],
            "SitePasses": [True, True],
            "nOK": ["OK", "OK"],
        }
    ).to_excel(f_20_25, sheet_name="One Plan", index=False)

    multi_period_op = stp.io.merge_period_files(
        [f_15_20, f_20_25],
        sheet_name="One Plan",
        source_file_col="SourceFile",
        config="horizons_one_plan",
    )
    print("\n=== Stacked Multi-Period One Plan State ===")
    print(multi_period_op.to_string(index=False))
