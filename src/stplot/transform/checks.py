"""Row-level data QA checks, criterion metadata helpers and site-presence tools.

These checks never recompute state: they test that the pre-computed results are
internally consistent and plausible (e.g. the reported pass flag agrees with the reported
statistic and criterion, percentages stay within 0–100, sample years fit the window).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pandas as pd

from stplot.config import Config, ensure_config, resolve_column, resolve_label
from stplot.transform.columns import validate_columns
from stplot.transform.filters import _to_pass_bool
from stplot.transform.status import STATUS_INSUFFICIENT, classify_data_status

ISSUE_COLUMNS = [
    "Issue",
    "Severity",
    "Site",
    "Indicator",
    "Attribute",
    "Period",
    "Value",
    "Detail",
    "Row",
]

_PERIOD_RE = re.compile(r"(\d{4})\s*[-–_/]\s*(\d{4})")


def _opt(df: pd.DataFrame, override: str | None, cfg: Config, key: str) -> str | None:
    col = override if override is not None else cfg.columns.get(key)
    return col if col and col in df.columns else None


def period_span_years(period: Any) -> int | None:
    """Calendar years touched by a period label such as ``"2015-2020"`` (here 6)."""
    m = _PERIOD_RE.search(str(period))
    if not m:
        return None
    start, end = int(m.group(1)), int(m.group(2))
    return end - start + 1 if end >= start else None


def infer_indicator_directions(
    df: pd.DataFrame,
    *,
    indicator_col: str | None = None,
    below_passes_col: str | None = None,
    config: str | Path | Config | None = None,
) -> dict[str, str]:
    """Derive ``{indicator: "lower_is_better" | "higher_is_better"}`` from criteria.

    One Plan criteria carry ``BelowPasses``: True when values below the limit pass (so
    lower is better). Indicators whose criteria disagree are returned as ``"mixed"``.

    Required columns (config keys): ``indicator_col`` (``"indicator"``) and
    ``below_passes_col`` (``"below_passes"``).
    """
    cfg = ensure_config(config)
    r_ind = resolve_column(indicator_col, cfg, "indicator")
    r_below = resolve_column(below_passes_col, cfg, "below_passes")
    validate_columns(df, [r_ind, r_below], context="infer_indicator_directions")
    out: dict[str, str] = {}
    for ind, vals in df.groupby(r_ind)[r_below]:
        flags = {_to_pass_bool(v) for v in vals.dropna()} - {pd.NA}
        if flags == {True}:
            out[str(ind)] = "lower_is_better"
        elif flags == {False}:
            out[str(ind)] = "higher_is_better"
        elif flags:
            out[str(ind)] = "mixed"
    return out


def disambiguate_labels(
    df: pd.DataFrame,
    *,
    label_col: str | None = None,
    key_col: str | None = None,
    context_col: str | None = None,
    out_col: str | None = None,
    position: str = "prefix",
    context_names: dict[str, str] | None = None,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Make display labels one-to-one with their codes.

    Source files sometimes give several criteria the same display name (One Plan uses
    "Dissolved Reactive Phosphorous" for both river ``DRP`` and estuary ``Est.DRP``), so
    charts grouped by the label silently merge them. Labels are whitespace-trimmed, and
    where one label covers several ``key_col`` codes, the codes from less common contexts
    (default context: site type) get the context in front, following the One Plan naming
    of "Lake Clarity" / "Estuary Temperature": river ``DRP`` stays "Dissolved Reactive
    Phosphorous" and estuary ``Est.DRP`` becomes "Estuary Dissolved Reactive Phosphorous".
    ``position="suffix"`` writes "Dissolved Reactive Phosphorous (Estuary)" instead.
    Codes that still share a label get the code appended: "… [Est.DRP]".

    The context is written with its display name: ``context_names`` first, then
    ``config.labels`` (the One Plan preset maps site type "Beach" to "Coastal", so a
    beach ``NH4`` shared with rivers becomes "Coastal Ammoniacal-N (Mean)").

    Required columns (config keys): ``label_col`` (``"attribute_label"``), ``key_col``
    (``"attribute"``); ``context_col`` (``"site_type"``) is used when present.

    Returns:
        Copy of ``df`` with ``out_col`` (default: overwrite ``label_col``).
    """
    cfg = ensure_config(config)
    r_label = resolve_column(label_col, cfg, "attribute_label")
    r_key = resolve_column(key_col, cfg, "attribute")
    validate_columns(df, [r_label, r_key], context="disambiguate_labels")
    r_ctx = _opt(df, context_col, cfg, "site_type")
    out = df.copy()
    clean = out[r_label].map(lambda v: " ".join(str(v).split()) if pd.notna(v) else v)
    keys_per_label = out.assign(_l=clean).groupby("_l")[r_key].nunique()
    shared = set(keys_per_label[keys_per_label > 1].index)
    if shared:
        ctx = out[r_ctx].astype(str) if r_ctx else out[r_key].astype(str)
        # Keep the most common context unsuffixed; suffix the others.
        main_ctx = (
            out.assign(_l=clean, _c=ctx)[clean.isin(shared)]
            .groupby("_l")["_c"]
            .agg(lambda s: s.value_counts().index[0])
        )
        needs = clean.isin(shared) & (ctx != clean.map(main_ctx))
        if position not in {"prefix", "suffix"}:
            raise ValueError("disambiguate_labels: position must be 'prefix' or 'suffix'.")
        names = dict(context_names or {})
        shown = ctx.map(lambda c: names.get(c) or resolve_label(c, cfg))
        tagged = shown + " " + clean if position == "prefix" else clean + " (" + shown + ")"
        clean = clean.where(~needs, tagged)
        # Codes that still collide within the same context get the code appended.
        still = out.assign(_l=clean).groupby("_l")[r_key].nunique()
        dup = clean.isin(set(still[still > 1].index))
        clean = clean.where(~dup, clean + " [" + out[r_key].astype(str) + "]")
    out[out_col or r_label] = clean
    return out


def build_site_period_presence(
    df: pd.DataFrame,
    *,
    site_col: str | None = None,
    period_col: str | None = None,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Site × period table of result counts, with ``Periods (n)`` and ``All periods``.

    Shows which sites were monitored in which reporting periods, so then-vs-now
    comparisons can be restricted to a consistent site set.

    Required columns (config keys): ``site_col`` (``"site_id"``), ``period_col``
    (``"period"``).
    """
    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "site_id")
    r_per = resolve_column(period_col, cfg, "period")
    validate_columns(df, [r_site, r_per], context="build_site_period_presence")
    ct = pd.crosstab(df[r_site], df[r_per].astype(str))
    periods = list(ct.columns)
    ct.columns.name = None
    ct["Periods (n)"] = (ct[periods] > 0).sum(axis=1)
    ct["All periods"] = ct["Periods (n)"] == len(periods)
    return ct.sort_values("Periods (n)", kind="stable").reset_index()


def filter_consistent_sites(
    df: pd.DataFrame,
    *,
    periods: list[str] | tuple[str, ...] | None = None,
    site_col: str | None = None,
    period_col: str | None = None,
    by: str | list[str] | None = None,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Keep only sites present in every listed period (default: all periods in ``df``).

    Use before then-vs-now comparisons so a change in the monitoring network is not
    mistaken for a change in state. With ``by`` (e.g. the attribute column) the check is
    made per site × ``by`` combination. Rows from other periods are dropped.

    Required columns (config keys): ``site_col`` (``"site_id"``), ``period_col``
    (``"period"``).
    """
    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "site_id")
    r_per = resolve_column(period_col, cfg, "period")
    by_cols = [by] if isinstance(by, str) else list(by or [])
    validate_columns(df, [r_site, r_per, *by_cols], context="filter_consistent_sites")
    per_str = df[r_per].astype(str)
    wanted = [str(p) for p in periods] if periods else sorted(per_str.dropna().unique())
    missing = sorted(set(wanted) - set(per_str.unique()))
    if missing:
        raise ValueError(
            f"filter_consistent_sites: period(s) {missing} not found in {r_per!r} "
            f"(available: {sorted(per_str.unique())[:10]})."
        )
    sub = df[per_str.isin(wanted)]
    keys = [r_site, *by_cols]
    counts = sub.assign(_p=per_str).groupby(keys)["_p"].nunique()
    keep = counts[counts == len(wanted)].index
    idx = pd.MultiIndex.from_frame(sub[keys]) if len(keys) > 1 else pd.Index(sub[r_site])
    return sub[idx.isin(keep)].copy()


def _pass_by_rule(value: float, crit: float, rule: str) -> bool | None:
    ops = {
        "<": value < crit,
        "<=": value <= crit,
        ">": value > crit,
        ">=": value >= crit,
    }
    return ops.get(rule.strip()) if isinstance(rule, str) else None


def find_data_issues(
    df: pd.DataFrame,
    *,
    site_col: str | None = None,
    indicator_col: str | None = None,
    attribute_col: str | None = None,
    period_col: str | None = None,
    result_col: str | None = None,
    value_col: str | None = None,
    criteria_col: str | None = None,
    inequality_col: str | None = None,
    below_passes_col: str | None = None,
    inequality: str | None = None,
    filter_col: str | None = None,
    n_years_col: str | None = None,
    n_months_col: str | None = None,
    n_samples_col: str | None = None,
    label_col: str | None = None,
    repeated_extreme_min_sites: int = 5,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Row-level QA of pre-computed results; one row per issue found.

    Checks (each skipped when its columns are absent):

    - ``pass_flag_mismatch``: the pass flag (``result_col``) disagrees with
      ``value_col`` compared to ``criteria_col`` using ``inequality_col`` (or
      ``below_passes_col``: True -> ``<``, False -> ``>=``, or a fixed ``inequality``).
    - ``insufficient_with_result``: an Insufficient row still carries a pass/fail result.
    - ``result_without_statistic``: a pass/fail result with no statistic.
    - ``out_of_range`` / ``zero_value``: outside ``config.valid_ranges[indicator]``.
    - ``sentinel_value``: equals a ``config.sentinel_values[indicator]`` entry.
    - ``repeated_extreme``: an indicator's maximum repeated exactly at
      ``repeated_extreme_min_sites`` or more sites (suggests a cap or placeholder).
    - ``years_exceed_window``: ``n_years`` larger than the calendar years in the period.
    - ``months_exceed_samples``: ``n_months`` larger than ``n_samples`` (each sampled
      month needs at least one sample).
    - ``years_exceed_months``: ``n_years`` larger than ``n_months``.
    - ``missing_indicator``: blank indicator code.
    - ``untrimmed_text``: leading/trailing spaces in a site, indicator or label value.
    - ``shared_label``: one display label used for several attribute codes.

    Columns resolve from config keys ``site_id``, ``indicator``, ``attribute``,
    ``period``, ``state_band``, ``state_value``, ``criteria_value``, ``inequality``,
    ``below_passes``, ``filter_ok``, ``n_years``, ``n_months``, ``n_samples`` and
    ``attribute_label``.

    Returns:
        DataFrame with columns ``Issue``, ``Severity`` (``error`` / ``warning`` /
        ``info``), ``Site``, ``Indicator``, ``Attribute``, ``Period``, ``Value``,
        ``Detail`` and ``Row`` (index label in ``df``).
    """
    cfg = ensure_config(config)
    c_site = _opt(df, site_col, cfg, "site_id")
    c_ind = _opt(df, indicator_col, cfg, "indicator")
    c_attr = _opt(df, attribute_col, cfg, "attribute")
    c_per = _opt(df, period_col, cfg, "period")
    c_res = _opt(df, result_col, cfg, "state_band")
    c_val = _opt(df, value_col, cfg, "state_value")
    c_crit = _opt(df, criteria_col, cfg, "criteria_value")
    c_ineq = _opt(df, inequality_col, cfg, "inequality")
    c_below = _opt(df, below_passes_col, cfg, "below_passes")
    c_filter = _opt(df, filter_col, cfg, "filter_ok")
    c_years = _opt(df, n_years_col, cfg, "n_years")
    c_months = _opt(df, n_months_col, cfg, "n_months")
    c_samples = _opt(df, n_samples_col, cfg, "n_samples")
    c_label = _opt(df, label_col, cfg, "attribute_label")

    issues: list[dict[str, Any]] = []

    def add(idx: Any, issue: str, severity: str, detail: str, value: Any = None) -> None:
        row = df.loc[idx]
        issues.append(
            {
                "Issue": issue,
                "Severity": severity,
                "Site": row[c_site] if c_site else None,
                "Indicator": row[c_ind] if c_ind else None,
                "Attribute": row[c_attr] if c_attr else None,
                "Period": row[c_per] if c_per else None,
                "Value": value,
                "Detail": detail,
                "Row": idx,
            }
        )

    values = pd.to_numeric(df[c_val], errors="coerce") if c_val else None
    passes = df[c_res].map(_to_pass_bool) if c_res else None
    status = classify_data_status(df[c_filter], config=cfg) if c_filter else None

    # Pass flag vs statistic and criterion
    if values is not None and passes is not None and c_crit:
        crit = pd.to_numeric(df[c_crit], errors="coerce")
        for idx in df.index:
            v, c, p = values[idx], crit[idx], passes[idx]
            if pd.isna(v) or pd.isna(c) or p is pd.NA:
                continue
            if c_ineq and pd.notna(df.at[idx, c_ineq]):
                rule = str(df.at[idx, c_ineq])
            elif c_below and _to_pass_bool(df.at[idx, c_below]) is not pd.NA:
                rule = "<" if _to_pass_bool(df.at[idx, c_below]) else ">="
            elif inequality:
                rule = inequality
            else:
                continue
            expected = _pass_by_rule(float(v), float(c), rule)
            if expected is not None and bool(expected) != bool(p):
                add(
                    idx,
                    "pass_flag_mismatch",
                    "error",
                    f"reported {'pass' if p else 'fail'} but {v:g} {rule} {c:g} is "
                    f"{bool(expected)}",
                    v,
                )

    # Insufficient rows carrying a result; results with no statistic
    if passes is not None:
        has_result = passes.notna()
        if status is not None:
            for idx in df.index[(status == STATUS_INSUFFICIENT) & has_result]:
                add(
                    idx,
                    "insufficient_with_result",
                    "warning",
                    "Insufficient data but a pass/fail is reported; it is excluded from "
                    "pass rates (see mask_insufficient_results).",
                    df.at[idx, c_res],
                )
        if values is not None:
            for idx in df.index[has_result & values.isna()]:
                add(
                    idx,
                    "result_without_statistic",
                    "error",
                    "pass/fail reported but the statistic is blank",
                    df.at[idx, c_res],
                )

    # Plausible ranges and sentinel values
    if values is not None and c_ind:
        ind = df[c_ind].astype(str)
        for code, rng in cfg.valid_ranges.items():
            sel = (ind == code) & values.notna()
            lo, hi = rng.get("min"), rng.get("max")
            for idx in df.index[sel]:
                v = values[idx]
                if (lo is not None and v < lo) or (hi is not None and v > hi):
                    add(idx, "out_of_range", "error", f"outside [{lo}, {hi}]", v)
                elif rng.get("allow_zero", True) is False and v == 0:
                    add(idx, "zero_value", "warning", "zero is not a plausible value", v)
        for code, sentinels in cfg.sentinel_values.items():
            sel = (ind == code) & values.isin(sentinels)
            for idx in df.index[sel]:
                add(
                    idx,
                    "sentinel_value",
                    "warning",
                    "known over-range / placeholder value; check the raw data",
                    values[idx],
                )
        if c_site and repeated_extreme_min_sites:
            for code, grp in df.assign(_v=values).dropna(subset=["_v"]).groupby(c_ind):
                top = grp["_v"].max()
                at_top = grp[grp["_v"] == top]
                if at_top[c_site].nunique() >= repeated_extreme_min_sites and str(code) not in {
                    str(k) for k in cfg.sentinel_values
                }:
                    for idx in at_top.index:
                        add(
                            idx,
                            "repeated_extreme",
                            "info",
                            f"maximum {top:g} repeated at {at_top[c_site].nunique()} sites "
                            "(possible cap or placeholder)",
                            top,
                        )

    # Sample years longer than the reporting window
    if c_years and c_per:
        span = pd.to_numeric(df[c_per].astype(object).map(period_span_years), errors="coerce")
        yrs = pd.to_numeric(df[c_years], errors="coerce")
        for idx in df.index[span.notna() & yrs.notna() & (yrs > span)]:
            add(
                idx,
                "years_exceed_window",
                "warning",
                f"n_years = {int(yrs[idx])} but period {df.at[idx, c_per]} spans "
                f"{int(span[idx])} calendar years",
                int(yrs[idx]),
            )

    # Count columns that contradict each other
    def _counts(col: str | None) -> pd.Series | None:
        return pd.to_numeric(df[col], errors="coerce") if col else None

    n_yrs, n_mon, n_smp = _counts(c_years), _counts(c_months), _counts(c_samples)
    for bigger, smaller, issue, what in (
        (n_mon, n_smp, "months_exceed_samples", ("n_months", "n_samples")),
        (n_yrs, n_mon, "years_exceed_months", ("n_years", "n_months")),
    ):
        if bigger is None or smaller is None:
            continue
        for idx in df.index[bigger.notna() & smaller.notna() & (bigger > smaller)]:
            add(
                idx,
                issue,
                "error",
                f"{what[0]} = {bigger[idx]:g} but {what[1]} = {smaller[idx]:g}; the counts "
                "may include rows with no value",
                bigger[idx],
            )

    # Blank indicator codes
    if c_ind:
        blank = df[c_ind].isna() | (df[c_ind].astype(str).str.strip() == "")
        for idx in df.index[blank]:
            add(idx, "missing_indicator", "error", "indicator / analyte is blank")

    # Untrimmed text and shared labels (reported once per distinct value)
    for col in [c for c in (c_site, c_ind, c_attr, c_label) if c]:
        text = df[col].dropna().astype(str)
        bad = text[text != text.str.strip()]
        for val, idxs in bad.groupby(bad).groups.items():
            add(
                idxs[0],
                "untrimmed_text",
                "info",
                f"{col!r} value {val!r} has leading/trailing spaces ({len(idxs)} rows)",
                val,
            )
    if c_label and c_attr:
        clean = df[c_label].map(lambda v: " ".join(str(v).split()) if pd.notna(v) else v)
        per_label = df.assign(_l=clean).groupby("_l")[c_attr].unique()
        for lab, codes in per_label.items():
            if len(codes) > 1:
                first = df.index[clean == lab][0]
                add(
                    first,
                    "shared_label",
                    "info",
                    f"label {lab!r} is used for {sorted(map(str, codes))}; use "
                    "disambiguate_labels() before grouping by label",
                    lab,
                )

    out = pd.DataFrame(issues, columns=ISSUE_COLUMNS)
    order = {"error": 0, "warning": 1, "info": 2}
    if not out.empty:
        out = out.sort_values(
            ["Severity", "Issue"], key=lambda s: s.map(order) if s.name == "Severity" else s
        ).reset_index(drop=True)
    return out


def summarise_data_issues(issues: pd.DataFrame) -> pd.DataFrame:
    """Count :func:`find_data_issues` rows by issue and severity (largest first)."""
    if issues.empty:
        return pd.DataFrame(columns=["Issue", "Severity", "Rows"])
    return (
        issues.groupby(["Issue", "Severity"], sort=False)
        .size()
        .rename("Rows")
        .reset_index()
        .sort_values("Rows", ascending=False, kind="stable")
        .reset_index(drop=True)
    )


__all__ = [
    "ISSUE_COLUMNS",
    "build_site_period_presence",
    "disambiguate_labels",
    "filter_consistent_sites",
    "find_data_issues",
    "infer_indicator_directions",
    "period_span_years",
    "summarise_data_issues",
]


def find_discharge_issues(
    df: pd.DataFrame,
    *,
    site_col: str | None = None,
    analyte_col: str | None = None,
    criteria_col: str | None = None,
    stat_col: str | None = None,
    limit_col: str | None = None,
    inequality: str = "<",
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Row-level QA of a point-source discharge sheet (One Plan ``"One Plan - Discharge"``).

    Runs :func:`find_data_issues` with the discharge columns: each discharge's reported
    statistic (``stat_col``) is compared with its consent limit (``limit_col``) using
    ``inequality`` (default ``"<"``: the change must be strictly below the limit) and
    checked against its pass flag, plus the Insufficient-with-result and no-statistic
    checks.

    Columns resolve from config keys ``discharge_site``, ``discharge_analyte``,
    ``discharge_criteria``, ``discharge_stat`` and ``discharge_limit``; the pass flag and
    data status use ``state_band`` and ``filter_ok``.

    Returns:
        Same layout as :func:`find_data_issues` (``Attribute`` holds the criterion name).
    """
    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "discharge_site")
    r_crit = resolve_column(criteria_col, cfg, "discharge_criteria")
    r_stat = resolve_column(stat_col, cfg, "discharge_stat")
    r_lim = resolve_column(limit_col, cfg, "discharge_limit")
    validate_columns(df, [r_site, r_crit, r_stat, r_lim], context="find_discharge_issues")
    return find_data_issues(
        df,
        site_col=r_site,
        indicator_col=analyte_col or cfg.columns.get("discharge_analyte"),
        attribute_col=r_crit,
        value_col=r_stat,
        criteria_col=r_lim,
        inequality=inequality,
        config=cfg,
    )
