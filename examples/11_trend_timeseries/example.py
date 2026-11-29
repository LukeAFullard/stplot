"""Example 11: Monitoring time series overlaid with pre-computed Sen slope and CIs."""

from pathlib import Path

import numpy as np
import pandas as pd

import stplot as stp

# Deterministic synthetic monthly E. coli observations (2009-2026)
rng = np.random.default_rng(42)
dates = pd.date_range("2009-03-01", "2026-02-01", freq="MS")
years_elapsed = np.asarray((dates - dates[0]).days, dtype=float) / 365.25
log_vals = np.log10(260.0) - 0.028 * years_elapsed + rng.normal(0, 0.45, size=len(dates))
values = np.clip(10 ** log_vals, 4.0, 9000.0)

censored = [""] * len(dates)
for idx in (72, 118):
    values[idx] = 4.0
    censored[idx] = "<"
for idx in (98, 114):
    values[idx] = 8500.0
    censored[idx] = ">"

obs_df = pd.DataFrame({"Date": dates, "Value": values, "Censored": censored})

# Overlay pre-computed 10-year Sen slope and 95% CI from upstream trends results
fig = stp.plots.trend_timeseries(
    obs_df,
    censored_col="Censored",
    slope=-6.0,
    slope_lci=-10.5,
    slope_uci=-1.2,
    median=115.0,
    trend_start="2015-07-01",
    trend_end="2025-07-01",
    log_scale=True,
    title="Hautapu at Papakai Road Bridge : with 10 year trend (Extremely likely improving)",
    ylabel="E. coli [MPN/100mL]",
)

out_path = Path(__file__).parent / "trend_timeseries.html"
stp.save_figure(fig, out_path)
print(f"Saved {out_path}")
