"""Example 10: Side-by-side faceted multi-site NOF grade matrix."""

from pathlib import Path

import pandas as pd

import stplot as stp

periods = [
    "2012 - 2016", "2013 - 2017", "2014 - 2018", "2015 - 2019",
    "2016 - 2020", "2017 - 2021", "2018 - 2022", "2019 - 2023",
    "2020 - 2024", "2021 - 2025",
]

attributes = [
    "Ammoniacal-N (Median)",
    "DRP (Median)",
    "E coli (95th Percentile)",
    "E coli (Median)",
    "MCI",
    "Nitrate-N (Median)",
    "Visual Clarity (Sediment class 1)",
]

site_a = {
    "Ammoniacal-N (Median)": ["A"] * 10,
    "DRP (Median)": ["C", "C", "C", "C", "C", "C", "C", "C", "B", "C"],
    "E coli (95th Percentile)": ["C", "B", "C", "E", "E", "E", "C", "C", "B", "B"],
    "E coli (Median)": ["A", "A", "D", "A", "A", "A", "A", "A", "A", "A"],
    "MCI": [None] * 10,
    "Nitrate-N (Median)": ["A"] * 10,
    "Visual Clarity (Sediment class 1)": ["B", "C", "D", "D", "D", "D", None, None, None, None],
}

site_b = {
    "Ammoniacal-N (Median)": ["A", "A", "A", "A", "A", "A", "A", None, None, None],
    "DRP (Median)": ["C", "C", "C", "C", "C", "C", "C", None, None, None],
    "E coli (95th Percentile)": ["E", "C", "B", "C", "C", "B", "A", None, None, None],
    "E coli (Median)": ["A", "A", "A", "A", "A", "A", "A", None, None, None],
    "MCI": ["D"] * 10,
    "Nitrate-N (Median)": ["A", "A", "A", "A", "A", "A", "A", None, None, None],
    "Visual Clarity (Sediment class 1)": ["C", "C", "D", "D", "D", "D", "D", None, None, None],
}

records = []
for site_name, table in [
    ("Hautapu at Papakai Road Bridge", site_a),
    ("Hautapu at US Rangitikei River Conf", site_b),
]:
    for attr, grades in table.items():
        for p, g in zip(periods, grades, strict=True):
            if g is not None:
                records.append({"sID": site_name, "yearz": p, "Attr": attr, "NOF_Grade": g})

df = pd.DataFrame(records)

fig = stp.plots.grade_matrix(
    df,
    facet_col="sID",
    period_order=periods,
    attribute_order=attributes,
    xlabel="year range",
    marker_size=20,
)

out_path = Path(__file__).parent / "grade_matrix_faceted.html"
stp.save_figure(fig, out_path)
print(f"Saved {out_path}")
