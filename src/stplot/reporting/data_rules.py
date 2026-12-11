"""Plain-language statement of the data rules behind a One Plan report (Methods section).

The text is generated from the configured column names, the result selection
(``count_statuses`` / ``flow_limited``) and the data itself (periods, numbers of
flow-limited results, sample numbers behind each data status), so it always matches what
the report did.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from stplot.config import Config, ensure_config
from stplot.transform.compliance import counted_statuses
from stplot.transform.filters import _to_pass_bool

DataRules = list[tuple[str, list[str]]]


def _col(cfg: Config, key: str, fallback: str) -> str:
    return cfg.columns.get(key) or fallback


def one_plan_data_rules(
    df: pd.DataFrame,
    *,
    period: str,
    previous_period: str | None = None,
    discharges: bool = True,
    fmu_site_types: list[str] | None = None,
    max_sites_per_figure: int = 38,
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    config: str | Path | Config | None = None,
) -> DataRules:
    """The assumptions and data rules of a One Plan assessment, as ``(heading, bullets)``.

    Covers: the source data, which results are counted (and where Final and Interim are
    shown apart), results with insufficient flow data, criteria and limits, sites / water
    bodies / FMUs, comparisons over time, sites above and below discharges, and the
    Appendix C plots. Counts (results with insufficient flow data by status, the sample
    numbers behind Interim and Insufficient) come from ``df``.

    Columns used when present (config keys): ``period``, ``filter_ok``, ``flow_ok``,
    ``n_samples``, ``n_required``, ``state_band``, ``state_value``, ``criteria_value``,
    ``inequality``, ``below_passes``, ``stat_type``, ``attribute_label``, ``site_type``,
    ``site_status``.

    Args:
        df: The One Plan results for every period.
        period: The reporting period.
        previous_period: The period compared with (default: the one before ``period``).
        discharges: Include the discharge-consent bullets.
        fmu_site_types: Site types whose FMU was taken from the FMU polygons
            (:func:`stplot.transform.assign_sites_to_zones`); ``None`` = the FMU as given.
        max_sites_per_figure: Sites per Appendix C plot before it is split.

    Returns:
        List of ``(heading, [bullet, ...])``, ready for
        :func:`stplot.reporting.build_one_plan_report` (``data_rules=``) or a Word list.
    """
    cfg = ensure_config(config)
    counted, fl = counted_statuses(count_statuses, flow_limited, cfg)
    per_c = _col(cfg, "period", "Period")
    status_c = _col(cfg, "filter_ok", "nOK")
    flow_c = _col(cfg, "flow_ok", "FlowOK")
    ns_c = _col(cfg, "n_samples", "n_samples")
    need_c = _col(cfg, "n_required", "n_required")
    res_c = _col(cfg, "state_band", "SitePasses")
    val_c = _col(cfg, "state_value", "TestStat")
    lim_c = _col(cfg, "criteria_value", "CriteriaValue")
    ineq_c = _col(cfg, "inequality", "Inequality")
    below_c = _col(cfg, "below_passes", "BelowPasses")
    type_c = _col(cfg, "stat_type", "Type")
    label_c = _col(cfg, "attribute_label", "Nice_CriteriaName")
    stype_c = _col(cfg, "site_type", "SiteType")
    sstat_c = _col(cfg, "site_status", "Status")

    periods = sorted(df[per_c].dropna().astype(str).unique()) if per_c in df.columns else []
    if previous_period is None and period in periods and periods.index(period) > 0:
        previous_period = periods[periods.index(period) - 1]
    status = (
        df[status_c].astype(str) if status_c in df.columns else pd.Series("Final", index=df.index)
    )
    interim = "Interim" in counted
    both = " and ".join(counted)

    # ---- source data ----------------------------------------------------------------
    source = [
        "Results are taken as already calculated in the State workbooks (sheet 'One "
        "Plan'). No statistics, grades or pass / fail results are recalculated.",
        f"Pass / fail is the workbook's '{res_c}' flag. The result value is '{val_c}' and the "
        f"limit is '{lim_c}'.",
    ]
    if periods:
        source.append(
            f"{len(periods)} assessment period{'s are' if len(periods) != 1 else ' is'} used: "
            f"{', '.join(periods)}."
        )
    source.append(
        f"The reporting period is {period}."
        + (
            f" Changes over time are compared with {previous_period}, and every period is "
            "shown in the 'by period' charts."
            if previous_period
            else ""
        )
    )
    if discharges:
        source.append("Discharge consent results come from the 'One Plan - Discharge' sheet.")
    source.append(
        "Each site × criterion × period is one result. Percentages are 'results met ÷ "
        "results counted'. They are not shares of sites or of samples."
    )

    # ---- counted results ------------------------------------------------------------
    sample_rules: list[str] = []
    if ns_c in df.columns and need_c in df.columns:
        ns = pd.to_numeric(df[ns_c], errors="coerce")
        need = pd.to_numeric(df[need_c], errors="coerce")
        for req in sorted(need.dropna().unique()):
            parts = []
            for st in ("Interim", "Insufficient"):
                got = ns[(need == req) & (status == st)].dropna()
                if len(got):
                    parts.append(f"{st} {int(got.min())}–{int(got.max())}")
            if parts:
                sample_rules.append(f"where {int(req)} are required: {', '.join(parts)}")
    counting = [
        f"Each result has a data status in the workbook's '{status_c}' column: Final, Interim "
        "or Insufficient.",
        f"The whole report counts {both} results as met or not met."
        + (
            " Every '% met', 'results counted' and 'criteria met' figure combines them "
            "(Final + Interim) unless it is labelled Final or Interim."
            if interim
            else ""
        ),
    ]
    if interim:
        counting += [
            "Final and Interim are also shown separately in: the headline table ('Final met' "
            "and 'Interim met' columns), each FMU summary card, the 'criteria met' bars and "
            "donuts (Interim in a lighter shade: light blue = Interim met, light red = "
            "Interim not met), the 'most often not met' rankings (light red = Interim), the "
            "site matrices and the Appendix C plots (hollow symbols = Interim).",
            "Combined only (no separate Final / Interim split): the 'by period' dot charts, "
            "the change since the previous period, the FMU and site compliance maps and the "
            "above / below discharge comparison.",
        ]
    if sample_rules:
        counting.append(
            f"Final means the site had at least the required number of samples ('{ns_c}' ≥ "
            f"'{need_c}'). Interim and Insufficient results both have fewer samples than "
            "required; the split between them is taken from the workbook as given ("
            + "; ".join(sample_rules)
            + " samples)."
        )
    if flow_c in df.columns:
        counting.append(
            "In the workbook, Interim is about sample numbers only; whether the flow record "
            f"was sufficient is a separate flag ('{flow_c}', below)."
            + (
                " In this report, Final results with insufficient flow data are also reported "
                "as Interim, so here Interim means too few samples, or enough samples but "
                "insufficient flow data."
                if fl == "interim"
                else ""
            )
        )
    counting += [
        "Insufficient results are never counted. They are listed in the data summary and "
        "shown as a dash (matrices) or a grey symbol (Appendix C).",
        "Unrecognised or blank data-status values are treated as Insufficient, so they are "
        "never counted.",
    ]
    rules: DataRules = [("Source data", source), ("Which results are counted", counting)]

    # ---- flow -------------------------------------------------------------------------
    if flow_c in df.columns:
        poor = df[flow_c].map(_to_pass_bool) == False  # noqa: E712
        by_status = status[poor].value_counts().reindex(["Final", "Interim", "Insufficient"])
        by_status = by_status.fillna(0).astype(int)
        rule = {
            "count": "they keep the status given in the workbook, so Final and Interim ones "
            "are counted as met / not met like any other result (Insufficient ones are not)",
            "interim": "a Final result with insufficient flow data is reported as Interim"
            + (
                ": it is still counted as met / not met, but appears with the Interim "
                "results (lighter shade, hollow symbol). Interim and Insufficient results "
                "keep their status"
                if interim
                else " and is not counted"
            ),
            "exclude": "they are left out of the assessment altogether",
        }.get(fl, fl)
        rules.append(
            (
                "Results with insufficient flow data",
                [
                    f"'{flow_c}' = False marks a result whose flow record was not good enough "
                    "for a flow-restricted statistic.",
                    f"There are {int(poor.sum()):,} such results across all periods: "
                    f"{by_status['Final']:,} Final, {by_status['Interim']:,} Interim and "
                    f"{by_status['Insufficient']:,} Insufficient.",
                    f"Rule used: {rule}.",
                    "Results with insufficient flow data are drawn as squares in the site "
                    "matrices and the Appendix C plots. Each FMU summary card states how "
                    "many of its counted results had insufficient flow data.",
                ],
            )
        )

    # ---- criteria ---------------------------------------------------------------------
    rules.append(
        (
            "Criteria, limits and statistics",
            [
                f"Direction comes from '{ineq_c}' / '{below_c}': '<' means the result meets "
                "the criterion when it is below the limit (most criteria). '>=' means it "
                "meets the criterion when at or above the limit (e.g. visual clarity, "
                "dissolved oxygen saturation, MCI).",
                "Limits can differ from site to site (One Plan Schedule E water management "
                "subzone targets), so each site is compared with its own limit.",
                f"Statistic types (mean, median, max, min) are as named in the workbook's "
                f"'{type_c}' column. Seasonal criteria are separate criteria.",
                f"Criteria are shown by their display name ('{label_c}'). Where two site "
                "types share a display name, the site type is put in front (e.g. 'Estuary "
                "Dissolved Reactive Phosphorus'). Spelling and macrons are standardised "
                "(e.g. Phosphorous → Phosphorus).",
            ],
        )
    )

    # ---- sites --------------------------------------------------------------------------
    fmu_text = (
        "Each site's FMU comes from its coordinates, placed within the FMU polygons. This "
        f"applies to {', '.join(fmu_site_types)} sites; a site outside every polygon keeps "
        "its workbook FMU."
        if fmu_site_types
        else "Each site's FMU is as given in the workbook."
    )
    rules.append(
        (
            "Sites, water bodies and FMUs",
            [
                f"Water body comes from site type ('{stype_c}') and status ('{sstat_c}'). "
                "River sites with status 'Impact' are 'River impact'; other river sites are "
                "'River SoE'. Lake and Estuary sites keep their type, and Beach sites are "
                "reported as 'Coastal'.",
                fmu_text,
                "Sites without an FMU are labelled 'No FMU' in FMU tables and reported "
                "region-wide.",
                "Lakes, estuaries and coastal sites are reported region-wide, not by FMU. In "
                "Appendix C they are plotted within their FMU.",
                "Rivers are reported by FMU, with SoE and impact sites shown side by side in "
                "the charts. Each FMU starts on a new page.",
                "Sites are listed alphabetically in the site × criterion matrices and tables. "
                "On the monitoring map each water body has its own shape and colour.",
            ],
        )
    )

    # ---- time -----------------------------------------------------------------------------
    time = [
        "The regional, water-body and criterion 'by period' charts use every site with a "
        "counted result in each period. The set of sites changes between periods, so these "
        "are not like-for-like comparisons.",
    ]
    if previous_period:
        time.append(
            f"The FMU summary cards compare {period} with {previous_period} on the same "
            "sites only (sites with counted results in both periods), so that change is "
            "like-for-like."
        )
    time.append(
        "In the 'by period' dot charts each period has its own shape and shade (the latest "
        "is the largest, darkest circle), on one line per row. The change since the previous "
        "period is written on the right. A faded symbol means fewer than 5 results were "
        "counted, so that percentage is unreliable."
    )
    rules.append(("Comparisons over time", time))

    # ---- discharges -------------------------------------------------------------------------
    pairs = [
        "Upstream / downstream pairs are found from site names: '<river> at u/s <discharge>' "
        "and '<river> at d/s <discharge>' (also us / ds / upstream / downstream). Discharge "
        "names are compared ignoring case, punctuation and the word 'STP'. Sites without a "
        "partner are left out.",
        "A criterion is compared only when it was measured at both sites in the reporting "
        f"period. {both} results are compared. A pair is 'not compared' when either result "
        "is not counted.",
        "Appendix D shows every paired criterion (one figure per water quality variable): "
        "the upstream and downstream results against the limit.",
    ]
    if discharges:
        pairs.append(
            "Discharge consent results (Appendix E and the discharge chart) are reported as "
            "given in the workbook (its pass / fail flag), against each discharge's own "
            "consent limit, for the reporting period only. Appendix E has one figure per "
            "consent condition, giving each result, limit and number of samples."
        )
    rules.append(("Above and below discharges", pairs))

    # ---- Appendix C ----------------------------------------------------------------------
    rules.append(
        (
            "Appendix C plots",
            [
                f"Reporting period ({period}) only. One plot for each FMU × water quality "
                "variable × site type (river, lake, estuary, coastal), because each site type "
                "has its own criteria. Each criterion is a panel. Lists longer than "
                f"{max_sites_per_figure} sites are split over several plots.",
                "Sites are ordered best to worst: by the share of criteria met, then by the "
                "average distance from the limit. All results are shown, including "
                "Insufficient ones.",
                "Each stem runs from the site's limit (black tick) to its result: blue = met, "
                "red = not met. Filled = Final"
                + ("; hollow = Interim (both counted)" if interim else "")
                + "; grey = not counted; a square instead of a circle = insufficient flow "
                "data.",
                "A log scale is used when values in a panel span more than 30-fold (e.g. E. coli).",
            ],
        )
    )
    return rules
