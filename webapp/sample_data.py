"""Deterministic synthetic example datasets and configs for the stplot web app.

Provides zero-upload starter datasets for both built-in presets
(``npsfm_lawa`` and ``horizons_one_plan``) plus paired discharge,
time-series, and synthetic FMU polygon fixtures.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def make_npsfm_example() -> dict[str, object]:
    """Return synthetic NPS-FM / LAWA state, trend, paired, timeseries, and boundary data."""
    rng = np.random.default_rng(42)

    fmus = [
        ("Manawatū", 1815000, 5525000),
        ("Rangitīkei", 1805000, 5565000),
        ("Whanganui", 1775000, 5580000),
        ("Horowhenua", 1790000, 5495000),
    ]
    indicators = [
        ("DRP", "lower_is_better", [0.004, 0.012, 0.025, 0.048]),
        ("ECOLI", "lower_is_better", [80, 220, 480, 920]),
        ("NO3", "lower_is_better", [0.4, 1.5, 3.2, 7.8]),
        ("CLAR", "higher_is_better", [3.2, 1.9, 1.2, 0.6]),
        ("MCI", "higher_is_better", [132, 114, 96, 78]),
    ]
    periods = ["2015-2020", "2018-2023", "2020-2025"]
    trend_confs = [
        "Virtually certain improving",
        "Very likely improving",
        "Likely improving",
        "As likely as not",
        "Likely degrading",
        "Very likely degrading",
    ]
    grades = ["A", "B", "C", "D"]

    rows = []
    site_counter = 1
    for fmu, cx, cy in fmus:
        for s_idx in range(4):
            site_name = f"{fmu} Site {s_idx + 1}"
            x = cx + rng.uniform(-12000, 12000)
            y = cy + rng.uniform(-12000, 12000)
            site_type = "Lake" if (fmu == "Horowhenua" and s_idx == 3) else "River"
            status = "Impact" if s_idx == 3 else "RepSite"
            base_g = min(3, s_idx)

            for ind, direction, ref_vals in indicators:
                for p_idx, period in enumerate(periods):
                    shift = (
                        -1 if (p_idx == 2 and s_idx in (1, 2) and ind in ("DRP", "ECOLI")) else 0
                    )
                    g_idx = int(np.clip(base_g + shift, 0, 3))
                    grade = grades[g_idx]
                    val = float(ref_vals[g_idx] * rng.uniform(0.85, 1.15))
                    conf = trend_confs[(s_idx + p_idx) % len(trend_confs)]
                    pct_change = float(rng.uniform(-6.5, 6.5))
                    if "improving" in conf.lower():
                        pct_change = (
                            -abs(pct_change) if direction == "lower_is_better" else abs(pct_change)
                        )
                    elif "degrading" in conf.lower():
                        pct_change = (
                            abs(pct_change) if direction == "lower_is_better" else -abs(pct_change)
                        )
                    sen_slope = pct_change / 100.0 * val
                    # Stronger likelihood -> narrower interval that excludes zero.
                    strength = {"virtually certain": 0.95, "very likely": 0.75, "likely": 0.6}
                    term = conf.lower().rsplit(" ", 1)[0]
                    ci_half = abs(sen_slope) * (1.6 - 1.4 * strength.get(term, 0.0)) + 1e-4 * val
                    filter_ok = not (fmu == "Whanganui" and s_idx == 3 and ind == "MCI")
                    rows.append(
                        {
                            "sID": site_name,
                            "SiteID": f"S{site_counter:03d}",
                            "Freshwater.Management.Unit.FMU": fmu,
                            "Catchment": f"{fmu} Mainstem",
                            "SiteType": site_type,
                            "Status": status,
                            "npID": ind,
                            "Period": period,
                            "NOF_Grade": grade,
                            "Median": round(val, 4),
                            "nObs": 60 if filter_ok else 24,
                            "FilterOK": filter_ok,
                            "DirectionConf": conf,
                            "AnnualSenSlope": round(sen_slope, 5),
                            # 90% CI of the slope; wider when the trend is less certain.
                            "Sen_Lci": round(sen_slope - ci_half, 5),
                            "Sen_Uci": round(sen_slope + ci_half, 5),
                            "Percent.annual.change": round(pct_change, 2),
                            "NZTM.X": round(x, 1),
                            "NZTM.Y": round(y, 1),
                            "DistanceKm": round(10.0 + s_idx * 22.5, 1),
                        }
                    )
            site_counter += 1

    state_df = pd.DataFrame(rows)

    # Paired upstream / downstream discharge DataFrame: rolling 5-year periods per
    # discharge, oldest to newest.
    def _drp_grade(v: float) -> str:
        return "A" if v <= 0.006 else "B" if v <= 0.010 else "C" if v <= 0.018 else "D"

    discharges = [
        ("Palmerston North WWTP", "Manawatū", 0.011, 0.024),
        ("Feilding WWTP", "Manawatū", 0.014, 0.019),
        ("Marton WWTP", "Rangitīkei", 0.008, 0.013),
        ("Levin WWTP", "Horowhenua", 0.015, 0.022),
    ]
    rolling = ["2008-2012", "2011-2015", "2014-2018", "2017-2021", "2020-2025"]
    paired_rows = []
    for d_idx, (name, fmu, up_now, down_now) in enumerate(discharges):
        for p_idx, period in enumerate(rolling):
            # Older periods were worse downstream (upgrades since) and similar upstream.
            age = len(rolling) - 1 - p_idx
            up = round(up_now * (1.0 + 0.04 * age + 0.03 * ((d_idx + p_idx) % 2)), 4)
            down = round(down_now * (1.0 + 0.22 * age), 4)
            paired_rows.append(
                {
                    "DischargeSite": name,
                    "Freshwater.Management.Unit.FMU": fmu,
                    "Period": period,
                    "npID": "DRP",
                    "UpstreamValue": up,
                    "DownstreamValue": down,
                    "UpstreamGrade": _drp_grade(up),
                    "DownstreamGrade": _drp_grade(down),
                }
            )
    paired_df = pd.DataFrame(paired_rows)

    # Observation time series for trend_timeseries
    dates = pd.date_range("2016-01-15", periods=60, freq="ME")
    ts_vals = np.exp(
        np.linspace(np.log(0.028), np.log(0.014), len(dates)) + rng.normal(0, 0.18, len(dates))
    )
    ts_df = pd.DataFrame(
        {
            "Date": dates,
            "Value": np.round(ts_vals, 4),
            "Censored": ts_vals < 0.010,
        }
    )

    # Synthetic FMU polygons (GeoJSON dict; works with or without geopandas)
    features = []
    for fmu, cx, cy in fmus:
        d = 16000
        coords = [
            [
                [cx - d, cy - d],
                [cx + d, cy - d],
                [cx + d, cy + d],
                [cx - d, cy + d],
                [cx - d, cy - d],
            ]
        ]
        features.append(
            {
                "type": "Feature",
                "properties": {"Freshwater.Management.Unit.FMU": fmu, "FMU": fmu},
                "geometry": {"type": "Polygon", "coordinates": coords},
            }
        )
    boundary_geojson = {
        "type": "FeatureCollection",
        "crs": {"type": "name", "properties": {"name": "EPSG:2193"}},
        "features": features,
    }

    return {
        "preset": "npsfm_lawa",
        "state_df": state_df,
        "paired_df": paired_df,
        "timeseries_df": ts_df,
        "boundary_geojson": boundary_geojson,
        "config_yaml": NPSFM_EXAMPLE_YAML,
    }


def make_one_plan_example() -> dict[str, object]:
    """Return synthetic Horizons One Plan multi-period compliance dataset."""
    rng = np.random.default_rng(101)
    zones = [
        ("Mana_10a", 1815000, 5525000),
        ("Rang_3a", 1805000, 5565000),
        ("Whan_5b", 1775000, 5580000),
        ("Horo_1a", 1790000, 5495000),
    ]
    variables = ["DRP", "SIN", "E. coli", "Clarity", "MCI", "Periphyton"]
    periods = ["2015-2020", "2020-2025"]

    rows = []
    for zone, cx, cy in zones:
        for s_idx in range(4):
            site_name = f"{zone} Site {s_idx + 1}"
            x = cx + rng.uniform(-10000, 10000)
            y = cy + rng.uniform(-10000, 10000)
            for var in variables:
                for p_idx, period in enumerate(periods):
                    n_ok = "OK" if not (s_idx == 3 and var == "Periphyton") else "Insufficient"
                    passes = bool(rng.random() > (0.38 - 0.08 * p_idx))
                    val = float(rng.uniform(0.005, 0.05) if var == "DRP" else rng.uniform(10, 400))
                    rows.append(
                        {
                            "Site.Name": site_name,
                            "Water.management.subzone.One.Plan": zone,
                            "VarName": var,
                            "CriteriaName": f"One Plan {var} Target",
                            "Period": period,
                            "SitePasses": passes if n_ok == "OK" else None,
                            "nOK": n_ok,
                            "Median": round(val, 4),
                            "nObs": 60 if n_ok == "OK" else 18,
                            "NZTM.X": round(x, 1),
                            "NZTM.Y": round(y, 1),
                        }
                    )

    df = pd.DataFrame(rows)
    return {
        "preset": "horizons_one_plan",
        "state_df": df,
        "paired_df": None,
        "timeseries_df": None,
        "boundary_geojson": None,
        "config_yaml": ONE_PLAN_EXAMPLE_YAML,
    }


NPSFM_EXAMPLE_YAML = """name: "npsfm_lawa"
columns:
  site_id: "sID"
  indicator: "npID"
  state_band: "NOF_Grade"
  value: "Median"
  trend_confidence: "DirectionConf"
  trend_slope: "Percent.annual.change"
  zone: "Freshwater.Management.Unit.FMU"
  period: "Period"
  x: "NZTM.X"
  y: "NZTM.Y"
indicator_directions:
  CLAR: "higher_is_better"
  MCI: "higher_is_better"
  QMCI: "higher_is_better"
  DRP: "lower_is_better"
  ECOLI: "lower_is_better"
  NO3: "lower_is_better"
# Band edges [lower, upper) for distance-to-threshold plots. Illustrative values matched to
# the synthetic demo data (nitrate follows the NOF toxicity median bands).
band_thresholds:
  DRP: {A: [null, 0.008], B: [0.008, 0.018], C: [0.018, 0.035], D: [0.035, null]}
  NO3: {A: [null, 1.0], B: [1.0, 2.4], C: [2.4, 6.9], D: [6.9, null]}
  CLAR: {A: [3.0, null], B: [1.5, 3.0], C: [0.9, 1.5], D: [null, 0.9]}
bottom_lines:
  NO3: 6.9
"""

ONE_PLAN_EXAMPLE_YAML = """name: "horizons_one_plan"
columns:
  site_id: "Site.Name"
  indicator: "VarName"
  state_band: "PassFail"
  value: "Median"
  state_value: "Median"
  zone: "Water.management.subzone.One.Plan"
  period: "Period"
  x: "NZTM.X"
  y: "NZTM.Y"
"""
