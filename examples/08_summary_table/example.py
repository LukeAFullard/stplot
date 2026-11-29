"""Example 08: Styled FMU vs Whole Region summary table."""

from pathlib import Path

import pandas as pd

import stplot as stp

# Synthetic regional E. coli state results across FMUs
df = pd.DataFrame(
    {
        "sID": [f"Site_{i:02d}" for i in range(1, 31)],
        "Freshwater.Management.Unit.FMU": (
            ["Manawatu"] * 15
            + ["Rangitikei/Turakina"] * 8
            + ["Whanganui"] * 7
        ),
        "NOF_Grade": (
            ["A", "A", "B", "D", "E", "E", "E", "E", "E", "E", "E", "E", "E", "E", "E"]
            + ["A", "A", "B", "B", "C", "E", "E", "E"]
            + ["A", "B", "C", "D", "E", "E", "E"]
        ),
    }
)

# Build formatted "% (n)" table comparing Manawatu FMU vs Whole Region
table = stp.transform.build_fmu_vs_region_table(
    df,
    fmu="Manawatu",
    order=["A", "B", "C", "D", "E"],
    include_empty_categories=True,
)

styler = stp.plots.style_summary_table(
    table,
    palette_key="state_bands",
    index_name="E. coli",
    caption="E. coli results in the Manawatu FMU",
)

out_path = Path(__file__).parent / "summary_table.html"
out_path.write_text(styler.to_html(), encoding="utf-8")
print(f"Saved {out_path}")
