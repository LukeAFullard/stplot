"""Example 05: Paired Upstream vs Downstream comparison grouped by district."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp

# Synthetic paired STP Ammoniacal-N (95th percentile) results
df = pd.DataFrame(
    {
        "DischargeSite": [
            "Feilding STP", "Halcombe STP", "Kimbolton STP",
            "PNCC STP", "Fonterra Longburn",
            "Ratana STP", "Marton STP", "Bulls STP", "Taihape STP",
            "Dannevirke STP", "Woodville STP", "Eketahuna STP", "Pahiatua STP",
        ],
        "District": (
            ["MDC"] * 3
            + ["PNCC"] * 2
            + ["RDC"] * 4
            + ["TDC"] * 4
        ),
        "UpstreamValue": [
            0.040, 0.036, 0.022,
            0.030, 0.210,
            0.045, 1.250, 0.018, 0.021,
            0.048, 0.037, 0.014, 0.019,
        ],
        "DownstreamValue": [
            2.10, 0.92, 0.038,
            0.75, 0.22,
            34.0, 7.80, 0.34, 0.080,
            1.15, 0.15, 0.036, 0.018,
        ],
        "UpstreamGrade": [
            "A", "A", "A",
            "A", "B",
            "A", "C", "A", "A",
            "A", "A", "A", "A",
        ],
        "DownstreamGrade": [
            "C", "C", "A",
            "C", "B",
            "D", "D", "B", "B",
            "C", "B", "A", "A",
        ],
    }
)

fig, _ = stp.plots.upstream_downstream_comparison(
    df,
    group_col="District",
    log_scale=True,
    title="Ammoniacal-N (95th Percentile) Comparison by STP Site [Log Scale]",
    note="Note: Higher levels of Ammoniacal-N (95th Percentile) are worse, lower are better",
    ylabel="Ammoniacal-N (95th Percentile) (mg NH4-N/L)",
)

out_path = Path(__file__).parent / "upstream_downstream_comparison.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
