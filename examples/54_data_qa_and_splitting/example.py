"""Example 54: Pre-flight data QA audit & Full vs Preliminary results splitting."""

from pathlib import Path

import pandas as pd

import stplot as stp

df = pd.DataFrame(
    {
        "Site.Name": [
            "Manawatū at Hopelands",
            "Manawatū at Opiki",
            "Rangitīkei at Mangaweka",
            "Ōroua at Awahuri",
            "Ōroua at Awahuri",
            "Hokio at Lake Horowhenua",
        ],
        "VarName": ["DRP", "DRP", "CLAR", "Ecoli", "Ecoli", "CUSTOM_BIO_INDEX"],
        "yearz": ["2021–2025"] * 6,
        "Freshwater.Management.Unit.FMU": [
            "Manawatū",
            "Manawatū",
            "Rangitīkei",
            "Manawatū",
            "Manawatū",
            None,
        ],
        "SitePasses": [True, True, True, False, False, False],
        "nOK": [
            "OK",
            "OK",
            "OK",
            "Insufficient data",
            "Insufficient data",
            "Insufficient FLOW data",
        ],
        "NZTM.X": [1846000, 1811000, 1838000, 1817000, 1817000, None],
        "NZTM.Y": [5532000, 5518000, 5592000, 5535000, 5535000, 5502000],
    }
)

cfg = stp.load_config("horizons_one_plan")

# 1. Run pre-flight QA audit
report = stp.transform.audit_results_data(df, config=cfg)
print(report.summary_text())

# 2. Split cleanly into Full (nOK == "OK") vs Preliminary results
full_df, prelim_df = stp.transform.split_full_and_preliminary(df, config=cfg)
print(f"\nFull results: {len(full_df)} rows | Preliminary results: {len(prelim_df)} rows")

# Save QA table as CSV for audit trail
out_csv = Path(__file__).parent / "qa_summary.csv"
report.to_dataframe().to_csv(out_csv, index=False)
print(f"Saved QA summary table: {out_csv}")
