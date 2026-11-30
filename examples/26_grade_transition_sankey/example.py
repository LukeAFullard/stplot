"""Example 26: Interactive Plotly Sankey diagram of NPS-FM grade transitions."""

from pathlib import Path

import pandas as pd

import stplot as stp

# Synthetic site transitions between 2015-2019 and 2021-2025
transitions = [
    ("A", "A", 14),
    ("A", "B", 2),
    ("B", "A", 5),
    ("B", "B", 11),
    ("B", "C", 3),
    ("C", "B", 6),
    ("C", "C", 8),
    ("C", "D", 4),
    ("D", "C", 5),
    ("D", "D", 9),
    ("D", "E", 2),
    ("E", "D", 4),
    ("E", "E", 10),
]

records = [
    {"BaselineGrade": b_from, "CurrentGrade": b_to}
    for b_from, b_to, n in transitions
    for _ in range(n)
]
df = pd.DataFrame(records)

fig = stp.plots.grade_transition_sankey(
    df,
    from_label="2015–2019",
    to_label="2021–2025",
    title="Regional NPS-FM Grade Transitions (2015–2019 → 2021–2025)",
)

out_path = Path(__file__).parent / "grade_transition_sankey.html"
stp.save_figure(fig, out_path)
print(f"Saved {out_path}")
