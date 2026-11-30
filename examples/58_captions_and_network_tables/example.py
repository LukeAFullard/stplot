"""Example 58: Automated report captions & monitoring network / sample-count tables."""

from pathlib import Path

import pandas as pd

import stplot as stp

here = Path(__file__).parent
cfg = stp.load_config("horizons_one_plan")

df = pd.DataFrame(
    {
        "Site.Name": ["S1", "S1", "S2", "S2", "S3", "S4", "S5", "S5"],
        "Freshwater.Management.Unit.FMU": [
            "Manawatu",
            "Manawatu",
            "Manawatu",
            "Manawatu",
            "Rangitikei",
            "Rangitikei",
            "Whanganui",
            "Whanganui",
        ],
        "VarName": ["DRP", "CLAR", "DRP", "Ecoli", "DRP", "CLAR", "DRP", "Ecoli"],
        "nOK": [
            "OK",
            "OK",
            "OK",
            "Insufficient data",
            "OK",
            "Insufficient FLOW data",
            "OK",
            "OK",
        ],
        "nObs": [60, 58, 55, 22, 60, 18, 59, 57],
    }
)

# 1. Automated sequential figure & table captions
captions = stp.reporting.CaptionTracker(chapter=1, config=cfg)
print(
    captions.next_figure(
        "One Plan Schedule E compliance by FMU",
        df=df,
        indicator="DRP",
        period="2021–2025",
    )
)
print(
    captions.next_table(
        "Monitoring network summary (sites, indicators, samples & data sufficiency)",
        df=df,
        period="2021–2025",
    )
)

# 2. Monitoring network, data sufficiency & indicator coverage tables
net_tbl = stp.transform.build_network_summary_table(df, sample_col="nObs", config=cfg)
suff_tbl = stp.transform.build_data_sufficiency_table(df, config=cfg)
cov_tbl = stp.transform.build_indicator_coverage_table(df, full_only=True, config=cfg)

print("\n--- Network Summary Table ---")
print(net_tbl.to_string(index=False))
print("\n--- Data Sufficiency Table ---")
print(suff_tbl.to_string(index=False))
print("\n--- Indicator Coverage Table (Full Only) ---")
print(cov_tbl.to_string(index=False))

net_tbl.to_csv(here / "network_summary.csv", index=False)
suff_tbl.to_csv(here / "data_sufficiency.csv", index=False)
cov_tbl.to_csv(here / "indicator_coverage.csv", index=False)
