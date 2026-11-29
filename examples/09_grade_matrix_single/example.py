"""Example 09: Single-site NOF grade matrix over rolling 5-year periods."""

from pathlib import Path

import pandas as pd

import stplot as stp

periods = [
    "2009 - 2013", "2010 - 2014", "2011 - 2015", "2012 - 2016",
    "2013 - 2017", "2014 - 2018", "2015 - 2019", "2016 - 2020",
    "2017 - 2021", "2018 - 2022", "2019 - 2023", "2020 - 2024",
    "2021 - 2025",
]

# Synthetic attribute grade history for a single site
grade_rows = {
    "Ammoniacal-N (95th Percentile)": [None] + ["A"] * 12,
    "Ammoniacal-N (Median)": [None] + ["A"] * 12,
    "DRP (95th Percentile)": ["B", "B", "B", "C", "C", "C", "B", "B", "A", "B", "B", "B", "B"],
    "DRP (Median)": ["B", "B", "C", "C", "C", "C", "C", "C", "C", "C", "C", "B", "C"],
    "E coli (95th Percentile)": ["E", "E", "E", "C", "B", "C", "E", "E", "E", "C", "C", "B", "B"],
    "E coli (>260)": ["D", "D", "C", "B", "B", "C", "C", "C", "B", "B", "A", "B", "A"],
    "E coli (>540)": ["E", "D", "C", "C", "B", "C", "C", "C", "C", "B", "B", "B", "B"],
    "E coli (Median)": ["D", "D", "A", "A", "A", "D", "A", "A", "A", "A", "A", "A", "A"],
    "Nitrate-N (95th Percentile)": ["A"] * 13,
    "Nitrate-N (Median)": ["A"] * 13,
    "Visual Clarity (Sediment class 1)": [
        None, None, None, "B", "C", "D", "D", "D", "D", None, None, None, None
    ],
}

records = [
    {"yearz": p, "Attr": attr, "NOF_Grade": g}
    for attr, grades in grade_rows.items()
    for p, g in zip(periods, grades, strict=True)
    if g is not None
]
df = pd.DataFrame(records)

fig = stp.plots.grade_matrix(
    df,
    period_order=periods,
    attribute_order=list(grade_rows.keys()),
    title="Hautapu at Papakai Road Bridge",
)

out_path = Path(__file__).parent / "grade_matrix_single.html"
stp.save_figure(fig, out_path)
print(f"Saved {out_path}")
