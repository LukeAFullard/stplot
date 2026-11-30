"""Example 59: Report summary tables (Watchlist, Site Master, Grade Shift, Top Movers)."""

from pathlib import Path

import pandas as pd

import stplot as stp

here = Path(__file__).parent

df = pd.DataFrame(
    {
        "sID": [
            "Rangitīkei at Mangaweka",
            "Rangitīkei at Mangaweka",
            "Whanganui at Te Maire",
            "Whanganui at Te Maire",
            "Manawatū at Opiki",
            "Manawatū at Opiki",
            "Ōroua at Awahuri",
            "Ōroua at Awahuri",
            "Hokio at Lake Horowhenua",
            "Hokio at Lake Horowhenua",
        ],
        "Freshwater.Management.Unit.FMU": [
            "Rangitikei",
            "Rangitikei",
            "Whanganui",
            "Whanganui",
            "Manawatu",
            "Manawatu",
            "Manawatu",
            "Manawatu",
            "Horowhenua",
            "Horowhenua",
        ],
        "Status": [
            "RepSite",
            "RepSite",
            "RepSite",
            "RepSite",
            "RepSite",
            "RepSite",
            "Impact",
            "Impact",
            "Impact",
            "Impact",
        ],
        "npID": ["DRP", "CLAR"] * 5,
        "NOF_Grade": ["A", "A", "B", "B", "D", "C", "D", "D", "E", "D"],
        "Median": [0.004, 3.8, 0.008, 2.4, 0.019, 1.5, 0.029, 0.9, 0.044, 0.6],
        "TrendDirection": [
            "Improving",
            "Improving",
            "Indeterminate",
            "Improving",
            "Improving",
            "Improving",
            "Degrading",
            "Degrading",
            "Degrading",
            "Degrading",
        ],
        "Percent.annual.change": [-2.8, 3.1, 0.3, 2.2, -6.5, 4.4, 4.2, -3.5, 5.8, -4.9],
        "DirectionConf": [
            "Very likely",
            "Very likely",
            "As likely as not",
            "Likely",
            "Virtually certain",
            "Very likely",
            "Very unlikely",
            "Unlikely",
            "Exceptionally unlikely",
            "Very unlikely",
        ],
    }
)

watchlist = stp.transform.build_exceedance_watchlist_table(df)
master = stp.transform.build_site_master_table(df)
movers = stp.transform.build_top_movers_table(df[df["npID"] == "DRP"], n=3)

df_periods = pd.DataFrame(
    {
        "sID": ["S1", "S2", "S3", "S4", "S1", "S2", "S3", "S4"],
        "Freshwater.Management.Unit.FMU": ["Manawatu", "Manawatu", "Rangitikei", "Horowhenua"] * 2,
        "yearz": ["2016–2020"] * 4 + ["2021–2025"] * 4,
        "NOF_Grade": ["D", "C", "B", "E", "B", "C", "A", "D"],
    }
)
grade_shift = stp.transform.build_grade_change_table(
    df_periods, from_period="2016–2020", to_period="2021–2025"
)

watchlist.to_csv(here / "exceedance_watchlist.csv", index=False)
master.to_csv(here / "site_master.csv", index=False)
movers.to_csv(here / "top_movers.csv", index=False)
grade_shift.to_csv(here / "grade_shift.csv", index=False)

print("=== Exceedance Watchlist ===")
print(watchlist.to_string(index=False))
print("\n=== Site Master Table ===")
print(master.to_string(index=False))
print("\n=== Top Movers (DRP) ===")
print(movers.to_string(index=False))
print("\n=== Grade Shift (2016–2020 -> 2021–2025) ===")
print(grade_shift.to_string(index=False))
