"""Example 12: Regional NOF grade summary over rolling 5-year periods."""

from pathlib import Path

import pandas as pd

import stplot as stp

# Synthetic regional Chlorophyll a (92nd percentile) NOF grades over 13 rolling periods
period_counts = [
    ("2009 - 2013", 24, 10, 2, 1),
    ("2010 - 2014", 25, 6, 5, 1),
    ("2011 - 2015", 27, 7, 7, 2),
    ("2012 - 2016", 27, 8, 6, 2),
    ("2013 - 2017", 28, 8, 4, 3),
    ("2014 - 2018", 28, 11, 6, 3),
    ("2015 - 2019", 29, 10, 6, 3),
    ("2016 - 2020", 32, 13, 6, 2),
    ("2017 - 2021", 24, 17, 6, 3),
    ("2018 - 2022", 25, 17, 5, 2),
    ("2019 - 2023", 26, 11, 9, 1),
    ("2020 - 2024", 26, 12, 5, 1),
    ("2021 - 2025", 25, 11, 2, 1),
]

records = []
for period, n_a, n_b, n_c, n_d in period_counts:
    for grade, n in (("A", n_a), ("B", n_b), ("C", n_c), ("D", n_d)):
        records.extend({"yearz": period, "NOF_Grade": grade} for _ in range(n))

df = pd.DataFrame(records)

fig = stp.plots.grade_summary_over_time(
    df,
    period_order=[p for p, *_ in period_counts],
    title=(
        "NOF Grade summary over time:\n"
        "Entire Region - Rivers (SoE sites)\n"
        "Chlorophyll A (92nd Percentile)"
    ),
)

out_path = Path(__file__).parent / "grade_summary_over_time.html"
stp.save_figure(fig, out_path)
print(f"Saved {out_path}")
