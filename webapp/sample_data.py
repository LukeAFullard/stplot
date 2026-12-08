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


# (VarName, CriteriaName, Nice_CriteriaName, BelowPasses, Inequality, Type, limit, typical)
_ONE_PLAN_CRITERIA = [
    ("DRP", "DRP", "Dissolved Reactive Phosphorous", True, "<", "mean", 0.010, 0.011),
    ("SIN", "SIN", "Soluble Inorganic Nitrogen", True, "<", "mean", 0.444, 0.40),
    ("NH4-N_raw", "NH4_Average", "Ammoniacal-N (Mean) ", True, "<", "mean", 0.400, 0.05),
    ("Ecoli", "Ecoli.Bathing", "E. coli (Bathing)", True, "<", "max", 260.0, 300.0),
    ("Ecoli", "Ecoli.Yr.Round", "E. coli (year round)", True, "<", "median", 550.0, 220.0),
    ("CLAR", "Clarity.Min", "Clarity", False, ">=", "min", 1.6, 1.8),
    ("MCI", "MCI.Mean", "Macroinvertebrate Community Index", False, ">=", "mean", 100.0, 102.0),
    (
        "Fils",
        "Periphyton...Filamentous.Cover",
        "Periphyton (filaments)",
        True,
        "<",
        "max",
        30.0,
        22.0,
    ),
]


def make_one_plan_example() -> dict[str, object]:
    """Synthetic Horizons One Plan results in the layout of the real State workbooks.

    Mirrors the "One Plan" sheet (boolean ``SitePasses``, ``nOK`` = Final / Interim /
    Insufficient, ``FlowOK``, ``BelowPasses``, ``CriteriaValue`` / ``TestStat``, several
    criteria per variable), plus the "One Plan - Discharge" and "Summary Stats" sheets. A
    few deliberate QA problems are included (an over-range E. coli value, a filamentous
    cover above 100 %, a site missing from the first period). Two rivers have sites above
    and below a wastewater treatment plant (``... at u/s ... STP`` / ``... at d/s ... STP``).
    """
    rng = np.random.default_rng(101)
    fmus = [
        ("Manawatu", "Upper Manawatu (Mana_1a)", 1840000, 5530000),
        ("Rangitikei", "Coastal Rangitikei (Rang_4a)", 1800000, 5565000),
        ("Whanganui", "Lower Whanganui (Whai_7b)", 1775000, 5580000),
        ("Horowhenua", "Lake Horowhenua (Hoki_1a)", 1790000, 5495000),
    ]
    periods = ["2015-2020", "2020-2025"]
    rows = []
    for f_idx, (fmu, subzone, cx, cy) in enumerate(fmus):
        for s_idx in range(4):
            site = f"{fmu} at Site {s_idx + 1}"
            if s_idx >= 2 and fmu in {"Manawatu", "Rangitikei"}:
                # Sites above (SoE) and below (impact) a wastewater treatment plant.
                site = f"{fmu} at {'u/s' if s_idx == 2 else 'd/s'} {fmu} STP"
            status = "Impact" if s_idx == 3 else "RepSite"
            x = cx + rng.uniform(-9000, 9000)
            y = cy + rng.uniform(-9000, 9000)
            site_quality = rng.normal(0, 0.35) + 0.15 * f_idx
            for p_idx, period in enumerate(periods):
                if fmu == "Whanganui" and s_idx == 2 and p_idx == 0:
                    continue  # new site: monitored in the latest period only
                for var, crit, nice, below, ineq, typ, limit, typical in _ONE_PLAN_CRITERIA:
                    n_req = 5 if var == "MCI" else 30
                    n_years = 6 if rng.random() > 0.2 else int(rng.integers(1, 5))
                    if n_years >= 5:
                        n_ok = "Final"
                        n_samples = int(rng.integers(55, 61)) if n_req == 30 else 6
                    elif n_years >= 2:
                        n_ok = "Interim"
                        n_samples = int(rng.integers(12, 29)) if n_req == 30 else 3
                    else:
                        n_ok = "Insufficient"
                        n_samples = int(rng.integers(1, 10)) if n_req == 30 else 1
                    n_months = min(n_samples, n_years * 10)
                    n_years = min(n_years, n_months)
                    shift = site_quality - 0.12 * p_idx + rng.normal(0, 0.25)
                    value = typical * float(np.exp(shift if below else -shift))
                    value = round(value, 4 if typical < 1 else 1)
                    if var == "Fils":
                        value = min(value, 95.0)
                    passes = value < limit if ineq == "<" else value >= limit
                    rows.append(
                        {
                            "Site.Name": site,
                            "VarName": var,
                            "SiteType": "River",
                            "CriteriaName": crit,
                            "Nice_CriteriaName": nice,
                            "Type": typ,
                            "BelowPasses": below,
                            "Inequality": ineq,
                            "Season": "Summer" if crit == "Ecoli.Bathing" else "All",
                            "nRequired": n_req,
                            "NZTM.X": round(x, 1),
                            "NZTM.Y": round(y, 1),
                            "Status": status,
                            "Site.Order.in.catchment..Report.": s_idx + 1,
                            "CatName": fmu,
                            "Freshwater.Management.Unit.FMU": fmu,
                            "Water.management.subzone.One.Plan": subzone,
                            "CriteriaValue": limit,
                            "nOK": n_ok,
                            "n_samples": n_samples,
                            "n_months": n_months,
                            "n_years": n_years,
                            "SitePasses": bool(passes),
                            "TestStat": value,
                            "FlowOK": bool(rng.random() > 0.2),
                            "Period": period,
                        }
                    )
    # A few lake, estuary and beach sites with their own criteria. Estuary DRP shares the
    # river DRP display name, as in the real workbooks (made unique on load).
    other_sites = [
        ("Lake Horowhenua at Hokio", "Lake", "Horowhenua", 1788000, 5496000),
        ("Lake Papaitonga at Outlet", "Lake", "Horowhenua", 1786000, 5490500),
        ("Manawatu Estuary at Foxton", "Estuary", "Manawatu", 1792500, 5520500),
        ("Himatangi Beach at Surf Beach", "Beach", "Manawatu", 1796000, 5527000),
    ]
    other_criteria = {
        "Lake": [
            ("TP", "Lk.TP.Average", "Lake Total Phosphorous", True, "<", 0.02, 0.025),
            ("TN", "Lk.TN.Average", "Lake Total Nitrogen", True, "<", 0.34, 0.6),
            ("CLAR", "Lk.Clar", "Lake Clarity", False, ">=", 2.8, 1.5),
        ],
        "Estuary": [
            ("DRP", "Est.DRP", "Dissolved Reactive Phosphorous", True, "<", 0.015, 0.02),
            ("Ecoli", "Est.Ecoli.Bathing", "E. coli (Bathing)", True, "<", 260.0, 180.0),
        ],
        "Beach": [
            (
                "Entci",
                "Cst.Enterococci.Bathing",
                "Coastal Enterococci (Bathing)",
                True,
                "<",
                140.0,
                60.0,
            ),
            # Shares its name with the river criterion, as in the real workbooks; the
            # reader shows it as "Coastal Ammoniacal-N (Mean)".
            ("NH4", "Cst.NH4", "Ammoniacal-N (Mean)", True, "<", 0.03, 0.02),
        ],
    }
    for site, stype, fmu, x, y in other_sites:
        for p_idx, period in enumerate(periods):
            for var, crit, nice, below, ineq, limit, typical in other_criteria[stype]:
                shift = rng.normal(0, 0.35) - 0.1 * p_idx
                value = round(typical * float(np.exp(shift if below else -shift)), 4)
                passes = value < limit if ineq == "<" else value >= limit
                rows.append(
                    {
                        "Site.Name": site,
                        "VarName": var,
                        "SiteType": stype,
                        "CriteriaName": crit,
                        "Nice_CriteriaName": nice,
                        "Type": "Median",
                        "BelowPasses": below,
                        "Inequality": ineq,
                        "Season": "Summer" if "Bath" in crit else "All",
                        "nRequired": 30,
                        "NZTM.X": float(x),
                        "NZTM.Y": float(y),
                        "Status": stype,
                        "Site.Order.in.catchment..Report.": 9,
                        "CatName": fmu,
                        "Freshwater.Management.Unit.FMU": fmu,
                        "Water.management.subzone.One.Plan": f"{fmu} coastal",
                        "CriteriaValue": limit,
                        "nOK": "Final",
                        "n_samples": 58,
                        "n_months": 58,
                        "n_years": 5,
                        "SitePasses": bool(passes),
                        "TestStat": value,
                        "FlowOK": True,
                        "Period": period,
                    }
                )
    df = pd.DataFrame(rows)
    # Deliberate QA cases found in real result files (E. coli at the MPN upper limit is
    # accepted for One Plan; Fils above 100 % is an error).
    ecoli = df.index[(df["CriteriaName"] == "Ecoli.Bathing") & (df["nOK"] == "Final")][0]
    df.loc[ecoli, ["TestStat", "SitePasses"]] = [241960.0, False]
    fils = df.index[(df["VarName"] == "Fils") & (df["nOK"] != "Final")][0]
    df.loc[fils, ["TestStat", "SitePasses"]] = [126.4, False]

    dis_rows = []
    discharges = [
        "Feilding STP at Secondary oxpond waste",
        "Bulls STP at oxpond waste",
        "Taihape STP at oxpond waste",
        "Raetihi STP at Secondary oxpond waste",
        "Pahiatua STP at Tertiary oxpond waste",
    ]
    dis_criteria = [
        ("CLAR", "Percent.Red:CLAR", 30.0, 25.0),
        ("pH", "AbsDiff:pH", 0.5, 0.4),
        ("Temp", "AbsDiff:Temp", 3.0, 2.0),
    ]
    for period in periods:
        for d_idx, name in enumerate(discharges):
            for analyte, crit, limit, typical in dis_criteria:
                stat = round(typical * float(np.exp(rng.normal(0, 0.5))), 2)
                n = int(rng.integers(14, 60))
                dis_rows.append(
                    {
                        "analyte": analyte,
                        "Site.Name": name,
                        "CriteriaName": crit,
                        "Stat": None if (d_idx == 4 and analyte == "pH") else stat,
                        "Criteria": limit,
                        "n_samples": n,
                        "nreq": 30,
                        "SitePasses": bool(stat < limit),
                        "nOK": "OK" if n >= 30 else "Insufficient data",
                        "Period": period,
                    }
                )
    stats_rows = []
    for (site, var, period), grp in df.groupby(["Site.Name", "VarName", "Period"]):
        base = float(grp["TestStat"].iloc[0])
        flag = "OK" if (grp["nOK"] == "Final").any() else "Insufficient Data"
        for stat, mult in (("median", 1.0), ("mean", 1.1), ("p05", 0.4), ("p95", 2.2)):
            stats_rows.append(
                {
                    "sID": site,
                    "analyte": var,
                    "n_samples": int(grp["n_samples"].max()),
                    "value": round(base * mult, 4),
                    "stat": stat,
                    "min_samples": 30,
                    "sample_flag": flag,
                    "Period": period,
                }
            )
    return {
        "preset": "horizons_one_plan",
        "state_df": df,
        "paired_df": None,
        "timeseries_df": None,
        "boundary_geojson": None,
        "discharge_df": pd.DataFrame(dis_rows),
        "stats_df": pd.DataFrame(stats_rows),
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
# Everything else (SitePasses, nOK = Final / Interim / Insufficient, FMU grouping, labels,
# directions and QA ranges) comes from the built-in horizons_one_plan preset.
columns:
  period: "Period"
"""
