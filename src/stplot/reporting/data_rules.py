"""Plain-language statement of the data rules behind a One Plan report (Methods section).

The text is generated from the configured column names, the result selection
(``count_statuses`` / ``flow_limited``) and the data itself (periods, numbers of
flow-limited results, sample numbers behind each data status), so it always matches what
the report did.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from stplot.config import Config, ensure_config, resolve_label
from stplot.transform.compliance import counted_statuses
from stplot.transform.filters import _to_pass_bool
from stplot.transform.status import classify_data_status

DataRules = list[tuple[str, list[str]]]


_NUMBER_WORDS = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")


def _col(cfg: Config, key: str, fallback: str) -> str:
    return cfg.columns.get(key) or fallback


def _number(n: int) -> str:
    """Small counts as words ("four"), larger ones as digits."""
    return _NUMBER_WORDS[n] if 0 <= n < len(_NUMBER_WORDS) else f"{n:,}"


def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def not_counted_text(count_statuses=None, flow_limited=None, config=None) -> str:
    """How not-counted results are named in captions and legends.

    ``"insufficient data (not counted)"`` when Insufficient is the only status left out;
    otherwise ``"not counted (Interim / Insufficient)"`` naming every status left out.
    """
    counted, _ = counted_statuses(count_statuses, flow_limited, ensure_config(config))
    left = [s for s in ("Final", "Interim", "Insufficient") if s not in counted]
    if left == ["Insufficient"]:
        return "insufficient data (not counted)"
    return f"not counted ({' / '.join(left)})" if left else "not counted"


def _pairs_from_table(
    df: pd.DataFrame, table: pd.DataFrame, period: str, per_c: str, site_c: str
) -> str:
    """Data rule: pairs from a pairing table, those left out, and name pairs not in it."""
    from stplot.transform.pairing import find_discharge_site_pairs

    cur = df[df[per_c].astype(str) == str(period)] if per_c in df.columns else df
    have = set(cur[site_c].astype(str)) if site_c in cur.columns else set()
    n = len(table)
    text = (
        f"Upstream / downstream pairs are taken from the pairing table supplied ({n} "
        f"pair{'' if n == 1 else 's'}), not from site names. So a site named differently "
        "(for example a bridge above a treatment plant) is still paired, and one site can be "
        "below one discharge and above the next."
    )
    gone = []
    for _, r in table.iterrows():
        lost = [s_ for s_ in (r["UpstreamSite"], r["DownstreamSite"]) if s_ not in have]
        if lost:
            gone.append(f"{r['Discharge']} ({' and '.join(lost)})")
    if gone:
        text += (
            f" Pairs left out because a site has no results in {period}: " + "; ".join(gone) + "."
        )
    listed = set(zip(table["UpstreamSite"], table["DownstreamSite"], strict=True))
    named = find_discharge_site_pairs(sorted(have))
    extra = [
        f"{r['Discharge']} ({r['UpstreamSite']} / {r['DownstreamSite']})"
        for _, r in named.iterrows()
        if (r["UpstreamSite"], r["DownstreamSite"]) not in listed
    ]
    if extra:
        text += (
            " The site names also suggest pairs that are not in the pairing table, so they "
            "are not used: " + "; ".join(extra) + "."
        )
    return text


def one_plan_data_rules(
    df: pd.DataFrame,
    *,
    period: str,
    previous_period: str | None = None,
    discharges: bool = True,
    discharge_df: pd.DataFrame | None = None,
    fmu_site_types: list[str] | None = None,
    river_sites: str = "separate",
    max_sites_per_figure: int = 38,
    notes: dict[str, list[str]] | None = None,
    discharge_pairs: pd.DataFrame | None = None,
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
        discharge_df: The discharge sheet; when given, the data statuses found in it are
            described.
        fmu_site_types: Site types whose FMU was taken from the FMU polygons
            (:func:`stplot.transform.assign_sites_to_zones`); ``None`` = the FMU as given.
        river_sites: As in :func:`stplot.reporting.build_one_plan_report` (``"separate"``
            adds that SoE and impact sites have their own sub-sections in each FMU).
        max_sites_per_figure: Sites per Appendix C plot before it is split.
        notes: Extra bullets of your own, by heading (``{"Source data": ["..."]}``):
            added at the end of that heading's list, or as a new heading at the end.
        discharge_pairs: The upstream / downstream pairs used, when they came from a
            pairing table (:func:`stplot.transform.read_discharge_pairs`) rather than
            from site names. The pairs without results at both sites in ``period`` and
            the pairs the site names suggest that the table doesn't have are listed.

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
        classify_data_status(df[status_c], config=cfg).astype(str).set_axis(df.index)
        if status_c in df.columns
        else pd.Series("Final", index=df.index)
    )
    interim = "Interim" in counted
    both = " and ".join(counted)
    grey = not_counted_text(count_statuses, flow_limited, cfg)
    left = [s for s in ("Final", "Interim", "Insufficient") if s not in counted]
    zone_c = _col(cfg, "zone", "FMU")

    # ---- source data ----------------------------------------------------------------
    source = [
        "Results are taken as already calculated in the State workbooks (sheet 'One "
        "Plan'). No statistics, grades or pass / fail results are recalculated.",
        f"Pass / fail is the workbook's '{res_c}' flag. The result value is '{val_c}' and the "
        f"limit is '{lim_c}'.",
    ]
    if periods:
        n_word = _number(len(periods))
        source.append(
            f"{n_word[0].upper()}{n_word[1:]} assessment "
            f"period{'s are' if len(periods) != 1 else ' is'} used: {', '.join(periods)}."
        )
    source.append(
        f"The reporting period is {period}."
        + (
            f" Changes over time are compared with {previous_period}, and all "
            f"{_number(len(periods))} periods are shown in the 'by period' charts."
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
    final_ok = by_samples = False
    if ns_c in df.columns and need_c in df.columns:
        ns = pd.to_numeric(df[ns_c], errors="coerce")
        need = pd.to_numeric(df[need_c], errors="coerce")
        is_final = status == "Final"
        final_ok = bool(is_final.any()) and bool((ns[is_final] >= need[is_final]).all())
        by_samples = True
        for req in sorted(need.dropna().unique()):
            parts, spans = [], []
            for st in ("Interim", "Insufficient"):
                got = ns[(need == req) & (status == st)].dropna()
                if len(got):
                    parts.append(f"{st} {int(got.min())}–{int(got.max())}")
                    spans.append((got.min(), got.max()))
            if len(spans) == 2 and not (spans[1][1] < spans[0][0] or spans[0][1] < spans[1][0]):
                by_samples = False  # the two statuses overlap in sample numbers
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
            "and 'Interim met' columns), the first key finding, each FMU summary card and FMU "
            "summary text, the 'criteria met' bars and donuts (Interim in a lighter shade: "
            "light blue = Interim met, light red = Interim not met), the region and river "
            "'most often not met' rankings (light red = Interim), the site matrices and the "
            "Appendix C plots (hollow symbols = Interim).",
            "Combined only (no separate Final / Interim split): the 'by period' dot charts, "
            "the change since the previous period, the FMU and site compliance maps and the "
            "above / below discharge comparison.",
        ]
    if sample_rules:
        counting.append(
            f"Final means the site had at least the required number of samples ('{ns_c}' ≥ "
            f"'{need_c}')"
            + ("; this holds for every Final result in the workbook" if final_ok else "")
            + ". Interim and Insufficient results both have fewer samples than required. The "
            "split between them is taken from the workbook as given"
            + ("; in these data it follows the number of samples only" if by_samples else "")
            + " ("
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
        "shown as a dash (matrices) or a grey symbol (Appendix C)."
        if "Insufficient" not in counted
        else "Insufficient results are counted like any other result.",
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
                "results (lighter shade, hollow symbol, 'Interim met' column). Interim and "
                "Insufficient results keep their status"
                if interim
                else " and is not counted"
            ),
            "exclude": "they are left out of the assessment altogether",
        }.get(fl, fl)
        what = (
            f"'{flow_c}' = False marks a result whose flow record was not good enough for a "
            "flow-restricted statistic."
        )
        var_c = _col(cfg, "indicator", "Indicator")
        if var_c in df.columns and poor.any():
            names = [resolve_label(v, cfg) for v in df.loc[poor, var_c].value_counts().index]
            if len(names) <= 10:
                what += f" In the workbook these are {_join(names)} results."
        pct_c = _col(cfg, "flow_percentile", "PercentileOfFlow")
        if pct_c in df.columns:
            cuts = sorted(pd.to_numeric(df[pct_c], errors="coerce").dropna().unique())
            below = [f"{c:g}" for c in cuts if c < 100]
            if below:
                what += (
                    f" The workbook's '{pct_c}' gives the flow cut-off: {' or '.join(below)} = "
                    "at or below that flow percentile"
                    + (", and 100 = all flows." if 100 in cuts else ".")
                )
        rules.append(
            (
                "Results with insufficient flow data",
                [
                    what,
                    f"There are {int(poor.sum()):,} such results across all periods: "
                    f"{by_status['Final']:,} Final, {by_status['Interim']:,} Interim and "
                    f"{by_status['Insufficient']:,} Insufficient.",
                    f"Rule used (flow_limited = '{fl}'): {rule}.",
                    "Results with insufficient flow data are drawn as squares in the site "
                    "matrices and the Appendix C plots. Each FMU summary card states how "
                    "many of its counted results had insufficient flow data.",
                ],
            )
        )

    # ---- criteria ---------------------------------------------------------------------
    season_c = _col(cfg, "season", "Season")
    seasons = ""
    if season_c in df.columns:
        named = [
            str(v)
            for v in df[season_c].dropna().astype(str).value_counts().index
            if v.strip().lower() not in ("all", "", "nan", "none", "year round")
        ]
        if named:
            seasons = f" ({season_c} = {', '.join(named)})"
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
                f"'{type_c}' column. Seasonal criteria{seasons} are separate criteria.",
                f"Criteria are shown by their display name ('{label_c}'). Where two site "
                "types share a display name, the site type is put in front (e.g. 'Estuary "
                "Dissolved Reactive Phosphorus'). Spelling and macrons are standardised "
                "(e.g. Phosphorous → Phosphorus).",
            ],
        )
    )

    # ---- sites --------------------------------------------------------------------------
    if fmu_site_types:
        fmu_text = (
            "Each site's FMU comes from its coordinates, placed within the FMU polygons. This "
            f"applies to {', '.join(fmu_site_types)} sites."
        )
        if f"{zone_c} (workbook)" in df.columns:
            fmu_text += (
                " The FMU names in the workbook are replaced; the originals are kept in "
                f"'{zone_c} (workbook)'."
            )
        fmu_text += " A site outside every polygon keeps its workbook FMU."
    else:
        fmu_text = "Each site's FMU is as given in the workbook."
    river_status = ""
    if stype_c in df.columns and sstat_c in df.columns:
        other = [
            str(v)
            for v in df.loc[df[stype_c].astype(str).eq("River"), sstat_c].dropna().unique()
            if str(v) != "Impact"
        ]
        if other:
            river_status = f" ({', '.join(sorted(other))})"
    no_fmu = [t for t in ("Beach",) if not fmu_site_types or t not in fmu_site_types]
    if fmu_site_types and no_fmu:
        no_fmu_text = (
            "Beach / coastal sites are not given an FMU. They are labelled 'No FMU' in FMU "
            "tables and are reported region-wide."
        )
    else:
        no_fmu_text = (
            "Sites without an FMU are labelled 'No FMU' in FMU tables and reported region-wide."
        )
    river_text = {
        "separate": "Rivers are reported by FMU, with SoE and impact sites shown side by "
        "side in the charts and in separate sub-sections within each FMU.",
        "together": "Rivers are reported by FMU, with SoE and impact sites shown side by "
        "side in the charts and together in each FMU's site matrix.",
        "soe": "Rivers are reported by FMU, using SoE sites only.",
        "impact": "Rivers are reported by FMU, using impact sites only.",
    }.get(river_sites, "Rivers are reported by FMU.") + " Each FMU starts on a new page."
    rules.append(
        (
            "Sites, water bodies and FMUs",
            [
                f"Water body comes from site type ('{stype_c}') and status ('{sstat_c}'). "
                "River sites with status 'Impact' are 'River impact'; other river sites"
                f"{river_status} are 'River SoE'. Lake and Estuary sites keep their type, and "
                "Beach sites are reported as 'Coastal'.",
                fmu_text,
                no_fmu_text,
                "Lakes, estuaries and coastal sites are reported region-wide (sections 4-6), "
                "not by FMU. In Appendix C they are plotted within their FMU.",
                river_text,
                "Sites are listed alphabetically in the site × criterion matrices and tables. "
                "On the monitoring map each water body has its own shape and colour.",
                "Each FMU's site map shows the whole FMU (outlined in black) with the coast, "
                "regional and FMU boundaries; sites in other FMUs are grey dots.",
            ],
        )
    )

    # ---- time -----------------------------------------------------------------------------
    time = [
        "The regional, water-body and criterion 'by period' charts use every site with a "
        "counted result in each period. The set of sites changes between periods, so these "
        "are not like-for-like comparisons.",
    ]
    if river_sites in ("separate", "together"):
        time.append("The river 'change by period' chart uses river SoE sites only.")
    if previous_period:
        time.append(
            f"The change since {previous_period} in the Executive Summary (the key finding and "
            f"the change table) and on the FMU summary cards compares {period} with "
            f"{previous_period} on the same results only: each site × criterion with a "
            "counted result in both periods. Results at sites or for criteria assessed in "
            "only one of the two periods are left out, so that change is like-for-like."
        )
    time.append(
        "In the 'by period' dot charts each period has its own shape and shade (the latest "
        "is the largest, darkest circle), on one line per row. The change since the previous "
        "period is written on the right. A faded symbol means fewer than 5 results were "
        "counted, so that percentage is unreliable."
    )
    rules.append(("Comparisons over time", time))

    # ---- discharges -------------------------------------------------------------------------
    pairs = (
        [_pairs_from_table(df, discharge_pairs, period, per_c, _col(cfg, "site_id", "Site"))]
        if discharge_pairs is not None
        else [
            "Upstream / downstream pairs are found from site names: '<river> at u/s "
            "<discharge>' and '<river> at d/s <discharge>' (also us / ds / upstream / "
            "downstream). Discharge names are compared ignoring case, punctuation and the "
            "word 'STP'. Sites without a partner are left out."
        ]
    )
    pairs += [
        "A criterion is compared only when it was measured at both sites in the reporting "
        f"period. {both} results are {'both ' if len(counted) == 2 else ''}compared. A pair "
        "is 'not compared' when either result is "
        + (" or ".join(left) if left else "missing")
        + ".",
        "Appendix D shows every paired criterion as a figure (one per water quality variable): "
        "the upstream and downstream results against the limit.",
    ]
    if discharges:
        text = (
            "Discharge consent results (Appendix E and the discharge chart) are reported as "
            "given in the workbook (its pass / fail flag), against each discharge's own "
            "consent limit, for the reporting period only. Appendix E has one figure per "
            "consent condition, giving each result, limit and number of samples."
        )
        if discharge_df is not None and status_c in discharge_df.columns:
            raw = discharge_df[status_c].dropna().astype(str).str.strip()
            raw = raw[raw != ""]
            if not raw.empty:
                as_status = classify_data_status(raw, config=cfg).astype(str).set_axis(raw.index)
                found: dict[str, str] = {}
                for st in ("Final", "Interim", "Insufficient"):
                    names = sorted(set(raw[as_status == st].str.split().str[0]))
                    if names:
                        shown = " / ".join(names)
                        if st not in counted:
                            shown += " (not counted)"
                        elif names != [st]:
                            shown += f" (counted as {st})"
                        found[st] = shown
                if found:
                    text += " Discharge results are " + " or ".join(found.values())
                    no_interim = "Interim" in counted and "Interim" not in found
                    text += "; there are no Interim discharge results." if no_interim else "."
        pairs.append(text)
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
                "average distance from the limit (log scale where values are positive). All "
                "results are shown, including Insufficient ones.",
                "Each stem runs from the site's limit (black tick) to its result: blue = met, "
                "red = not met. Filled = Final"
                + ("; hollow = Interim (both counted)" if interim else "")
                + f"; grey = {grey}; a square instead of a circle = insufficient flow "
                "data.",
                "A log scale is used when values in a panel span more than 30-fold (e.g. E. coli).",
            ],
        )
    )
    for heading, extra in (notes or {}).items():
        for i, (h, bullets) in enumerate(rules):
            if h == heading:
                rules[i] = (h, [*bullets, *extra])
                break
        else:
            rules.append((heading, list(extra)))
    return rules
