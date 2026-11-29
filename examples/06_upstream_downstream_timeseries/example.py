"""Example 06: Upstream vs Downstream rolling-period time series with NOF band shading."""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

import stplot as stp

# Synthetic Woodville STP rolling 5-year Ammoniacal-N (Median) results
df = pd.DataFrame(
    {
        "yearz": [
            "2008 - 2012", "2009 - 2013", "2010 - 2014", "2011 - 2015",
            "2012 - 2016", "2013 - 2017", "2014 - 2018", "2015 - 2019",
            "2016 - 2020", "2017 - 2021", "2018 - 2022", "2019 - 2023",
            "2020 - 2024", "2021 - 2025",
        ],
        "UpstreamValue": [
            0.0086, 0.0108, 0.0091, 0.0072,
            0.0023, 0.0023, 0.0028, 0.0040,
            0.0049, 0.0047, 0.0055, 0.0056,
            0.0050, 0.0042,
        ],
        "DownstreamValue": [
            0.0135, 0.0148, 0.0155, 0.0185,
            0.0220, 0.0218, 0.0245, 0.0235,
            0.0265, 0.0278, 0.0320, 0.0340,
            0.0390, 0.0370,
        ],
        "UpstreamGrade": ["A"] * 14,
        "DownstreamGrade": ["A"] * 10 + ["B"] * 4,
    }
)

fig, _ = stp.plots.upstream_downstream_timeseries(
    df,
    upstream_label="Mangaatua at u/s Woodville STP (Upstream)",
    downstream_label="Mangaatua at d/s Woodville STP (Downstream)",
    band_thresholds={"A": (0.002, 0.03), "B": (0.03, 0.05)},
    log_scale=True,
    title="Woodville STP — Ammoniacal-N (Median)",
    note="Note: Higher levels of Ammoniacal-N (Median) are worse, lower are better",
    ylabel="Ammoniacal-N (Median) (mg NH4-N/L)",
)

out_path = Path(__file__).parent / "upstream_downstream_timeseries.png"
stp.save_figure(fig, out_path)
plt.close(fig)
print(f"Saved {out_path}")
