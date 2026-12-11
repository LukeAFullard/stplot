"""Pass / fail summaries of One Plan style criteria results (data prep for the
criteria-ranking chart, the site compliance map and the FMU summary card).

Which results count towards "met" / "failed" follows ``config.result_filter`` (or the
``count_statuses=`` / ``flow_limited=`` arguments); when nothing is set only Final results
count. Results not counted are reported separately (Interim, Insufficient, excluded).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from stplot.config import Config, ensure_config, resolve_column, resolve_label
from stplot.transform.columns import validate_columns
from stplot.transform.filters import _to_pass_bool
from stplot.transform.status import (
    STATUS_EXCLUDED,
    STATUS_FINAL,
    STATUS_INSUFFICIENT,
    STATUS_INTERIM,
    flow_limited_mask,
    resolve_result_selection,
    result_status,
    site_type_filter,
)


def counted_statuses(
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    config: str | Path | Config | None = None,
) -> tuple[tuple[str, ...], str]:
    """Statuses counted as met / not met by the compliance views, and the flow rule.

    Like :func:`~stplot.transform.status.resolve_result_selection`, but falls back to
    Final results only when nothing is configured.
    """
    cs, fl = resolve_result_selection(count_statuses, flow_limited, config)
    return (cs or (STATUS_FINAL,)), fl


def counted_label(
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    config: str | Path | Config | None = None,
) -> str:
    """Short legend label for the counted statuses, e.g. ``"Final"`` or ``"Final + Interim"``."""
    counted, _ = counted_statuses(count_statuses, None, config)
    return " + ".join(counted)


def _with_status(
    df: pd.DataFrame,
    result_col: str,
    filter_col: str | None,
    cfg: Config,
    *,
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
) -> pd.DataFrame:
    """Copy of ``df`` with ``_status``, ``_pass``, ``_counted`` and ``_flow_limited``.

    ``_status`` is Final / Interim / Insufficient (from ``filter_col``) after the flow rule
    (which may make it Interim or Excluded). ``_counted`` marks results with a pass flag
    whose status is counted.
    """
    counted, fl = counted_statuses(count_statuses, flow_limited, cfg)
    work = df.copy()
    work["_status"] = result_status(
        work, filter_col=filter_col, flow_limited=fl, config=cfg
    ).to_numpy()
    work["_flow_limited"] = flow_limited_mask(work, config=cfg).to_numpy()
    work["_pass"] = (
        work[result_col]
        .map(_to_pass_bool)
        .astype(object)
        .where(work["_status"] != STATUS_EXCLUDED, pd.NA)
    )
    work["_counted"] = work["_status"].isin(counted) & work["_pass"].notna()
    return work


def _counts(work: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    has = work["_pass"].notna()
    passed = work["_pass"].map(lambda v: v is True)
    counted = work["_counted"].astype(bool)
    status = work["_status"]
    interim = (status == STATUS_INTERIM) & has & ~counted
    flags = pd.DataFrame(
        {
            "n_counted": counted,
            "n_met": counted & passed,
            "n_failed": counted & ~passed,
            "n_final": (status == STATUS_FINAL) & has,
            "n_interim": interim,
            "n_interim_failed": interim & ~passed,
            "n_interim_counted": counted & (status == STATUS_INTERIM),
            "n_interim_met": counted & passed & (status == STATUS_INTERIM),
            "n_insufficient": (status == STATUS_INSUFFICIENT) & ~counted,
            "n_excluded": status == STATUS_EXCLUDED,
            "n_flow_limited": counted & work["_flow_limited"].astype(bool),
        },
        index=work.index,
    ).astype(int)
    out = flags.groupby([work[k] for k in keys], sort=False, dropna=False).sum()
    out["pct_met"] = (100.0 * out["n_met"] / out["n_counted"].where(out["n_counted"] > 0)).round(1)
    out["pct_failed"] = (100.0 - out["pct_met"]).round(1)
    return out.reset_index()


def _limit_ratio(work: pd.DataFrame, r_val: str, r_crit: str, r_below: str | None) -> pd.Series:
    """Result as a multiple of its limit; >1 fails whichever direction the limit runs.

    ``r_below`` (config key ``"below_passes"``) is True where results below the limit
    pass (the default) and False where they must be above it (e.g. clarity, MCI).
    Non-positive values or limits give NaN.
    """
    v = pd.to_numeric(work[r_val], errors="coerce")
    c = pd.to_numeric(work[r_crit], errors="coerce")
    lower_better = (
        work[r_below].map(_to_pass_bool).fillna(True).astype(bool)
        if r_below and r_below in work.columns
        else pd.Series(True, index=work.index)
    )
    with np.errstate(divide="ignore", invalid="ignore"):
        r = pd.Series(np.where(lower_better, v / c, c / v), index=work.index)
    return r.where(np.isfinite(r) & (r > 0))


@site_type_filter
def order_sites_by_compliance(
    df: pd.DataFrame,
    *,
    site_col: str | None = None,
    result_col: str | None = None,
    value_col: str | None = None,
    criteria_col: str | None = None,
    below_passes_col: str | None = None,
    filter_col: str | None = None,
    worst_first: bool = False,
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    config: str | Path | Config | None = None,
) -> list[str]:
    """Sites from best to worst: share of counted criteria met, then how far the results
    sit from their limits.

    The tie-break is the average of log10(limit / result) over the site's results (signs
    flipped where results must be above the limit), so a site well inside its limits
    ranks above one just inside them. It is used only where ``value_col`` and
    ``criteria_col`` are present. Sites with no counted result come last, by name. Use
    the list as ``site_order=`` for charts that take one, or with
    :func:`stplot.transform.apply_site_order`.

    Required columns (config keys): ``site_col`` (``"site_id"``) and ``result_col``
    (``"state_band"``: boolean / Pass / Fail). Optional: ``value_col``
    (``"state_value"``), ``criteria_col`` (``"criteria_value"``), ``below_passes_col``
    (``"below_passes"``) and ``filter_col`` (``"filter_ok"``).

    Args:
        worst_first: Reverse the order (worst site first).

    Returns:
        List of site names.
    """
    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "site_id")
    r_res = resolve_column(result_col, cfg, "state_band")
    validate_columns(df, [r_site, r_res], context="order_sites_by_compliance")
    work = _with_status(
        df, r_res, filter_col, cfg, count_statuses=count_statuses, flow_limited=flow_limited
    )
    work = work[work[r_site].notna()].copy()
    r_val = value_col or cfg.columns.get("state_value")
    r_crit = criteria_col or cfg.columns.get("criteria_value")
    if r_val in work.columns and r_crit in work.columns:
        r_below = below_passes_col or cfg.columns.get("below_passes")
        ratio = _limit_ratio(work, r_val, r_crit, r_below)
        work["_margin"] = -np.log10(ratio)  # + = on the passing side of the limit
    else:
        work["_margin"] = np.nan
    counted = work[work["_counted"]]
    met = counted.groupby(r_site, sort=False)["_pass"].agg(
        lambda s: float(np.mean([v is True for v in s]))
    )
    margin = counted.groupby(r_site, sort=False)["_margin"].mean()
    sites = pd.unique(work[r_site].astype(str))
    met.index = met.index.astype(str)
    margin.index = margin.index.astype(str)

    def key(site: str) -> tuple:
        if site not in met.index:
            return (1, 0.0, 0.0, site.casefold())
        m = margin.get(site, np.nan)
        return (0, -met[site], -(m if pd.notna(m) else -np.inf), site.casefold())

    ranked = sorted((s for s in sites if s in met.index), key=key)
    if worst_first:
        ranked.reverse()
    rest = sorted((s for s in sites if s not in met.index), key=str.casefold)
    return ranked + rest


@site_type_filter
def summarise_criteria_failures(
    df: pd.DataFrame,
    *,
    attribute_col: str | None = None,
    label_col: str | None = None,
    result_col: str | None = None,
    filter_col: str | None = None,
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Per criterion: results counted, met and failed, plus the results not counted.

    Required columns (config keys): ``attribute_col`` (``"attribute"``) and ``result_col``
    (``"state_band"``: boolean / Pass / Fail). ``label_col`` (``"attribute_label"``) and
    ``filter_col`` (``"filter_ok"``) are used when present. A label shared by several
    criteria gets the criterion code appended so rows stay distinct.

    Returns:
        DataFrame with ``attribute_col``, ``Label``, ``n_counted``, ``n_met``,
        ``n_failed``, ``n_final``, ``n_interim``,
        ``n_interim_failed`` (Interim not counted), ``n_interim_counted`` and
        ``n_interim_met`` (Interim results that are counted, when ``count_statuses``
        includes Interim), ``n_insufficient``, ``n_excluded``
        (flow rule), ``n_flow_limited`` (counted results with an insufficient flow
        record), ``pct_met`` and ``pct_failed`` (of counted results), sorted by
        ``n_failed`` (most first).
    """
    cfg = ensure_config(config)
    r_attr = resolve_column(attribute_col, cfg, "attribute")
    r_res = resolve_column(result_col, cfg, "state_band")
    validate_columns(df, [r_attr, r_res], context="summarise_criteria_failures")
    r_label = label_col or cfg.columns.get("attribute_label")
    work = _with_status(
        df, r_res, filter_col, cfg, count_statuses=count_statuses, flow_limited=flow_limited
    )
    work = work[work[r_attr].notna()]
    out = _counts(work, [r_attr])
    if r_label and r_label in work.columns:
        first = (
            work.dropna(subset=[r_label])
            .groupby(r_attr, sort=False)[r_label]
            .first()
            .map(lambda v: " ".join(str(v).split()))
        )
        labels = out[r_attr].map(first).fillna(out[r_attr].astype(str))
    else:
        labels = out[r_attr].astype(str)
    dup = labels.duplicated(keep=False)
    out.insert(1, "Label", labels.where(~dup, labels + " (" + out[r_attr].astype(str) + ")"))
    return out.sort_values(
        ["n_failed", "pct_failed", "n_interim_failed"], ascending=False, kind="stable"
    ).reset_index(drop=True)


@site_type_filter
def summarise_site_compliance(
    df: pd.DataFrame,
    *,
    site_col: str | None = None,
    result_col: str | None = None,
    filter_col: str | None = None,
    extra_cols: list[str] | None = None,
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Per site: criteria met / failed among counted results, plus results not counted.

    Required columns (config keys): ``site_col`` (``"site_id"``) and ``result_col``
    (``"state_band"``). The first value per site of each column in ``extra_cols``
    (default: the mapped ``x``, ``y``, ``zone`` and ``catchment`` columns when present)
    is carried through, e.g. for mapping.

    ``count_statuses`` (default ``config.result_filter["count_statuses"]``, else
    ``["Final"]``) sets which statuses count as met / not met; ``flow_limited``
    (``"count"`` / ``"interim"`` / ``"exclude"``, default ``config.result_filter``) handles
    results whose flow record was insufficient (config key ``"flow_ok"``, One Plan
    ``FlowOK``).

    Returns:
        DataFrame with ``site_col``, the extra columns, ``n_counted``, ``n_met``,
        ``n_failed``, ``n_final``, ``n_interim``,
        ``n_interim_failed`` (Interim not counted), ``n_interim_counted`` and
        ``n_interim_met`` (Interim results that are counted), ``n_insufficient``,
        ``n_excluded``
        (flow rule), ``n_flow_limited`` (counted results with an insufficient flow
        record), ``pct_met`` and ``pct_failed`` (of counted results).
    """
    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "site_id")
    r_res = resolve_column(result_col, cfg, "state_band")
    validate_columns(df, [r_site, r_res], context="summarise_site_compliance")
    if extra_cols is None:
        extra_cols = [cfg.columns.get(k) for k in ("x", "y", "zone", "catchment")]
    extras = [c for c in dict.fromkeys(extra_cols) if c and c in df.columns and c != r_site]
    work = _with_status(
        df, r_res, filter_col, cfg, count_statuses=count_statuses, flow_limited=flow_limited
    )
    work = work[work[r_site].notna()]
    out = _counts(work, [r_site])
    if extras:
        first = work.groupby(r_site, sort=False)[extras].first()
        out = out.merge(first, left_on=r_site, right_index=True, how="left")
        out = out[[r_site, *extras, *[c for c in out.columns if c not in (r_site, *extras)]]]
    return out


@site_type_filter
def _merge_label_variants(values: pd.Series, config: Config) -> pd.Series:
    """Map names that differ only by spacing or spelling (two names with the same display
    label, e.g. "Phosphorous" / "Phosphorus") onto one of them, so they count as one group.
    The first name (in sorted order) is kept, so raw codes stay raw codes."""
    clean = values.map(lambda v: " ".join(str(v).split()))
    shown = clean.map(lambda v: resolve_label(v, config))
    first = pd.DataFrame({"raw": clean, "shown": shown}).sort_values("raw", kind="stable")
    keep = first.drop_duplicates("shown").set_index("shown")["raw"]
    return shown.map(keep)


def summarise_compliance_by_period(
    df: pd.DataFrame,
    *,
    group_col: str | None = None,
    attribute_col: str | None = None,
    period_col: str | None = None,
    result_col: str | None = None,
    filter_col: str | None = None,
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Results counted and met in each group (by default each criterion) and period.

    Each period uses all its counted results (compare the same sites with
    :func:`summarise_compliance_change`).

    Required columns (config keys): ``period_col`` (``"period"``), ``result_col``
    (``"state_band"``); ``group_col`` defaults to the criterion label column
    (``"attribute_label"``) when present, else the criterion (``attribute_col``,
    ``"attribute"``). ``filter_col`` (``"filter_ok"``) is used when present.

    Args:
        group_col: Column to group by, e.g. ``config.columns["zone"]`` for FMUs.
        attribute_col: Criterion column, used when ``group_col`` is not given and the
            data have no criterion label column.
        count_statuses: Statuses counted (default ``config.result_filter``, else Final).
        flow_limited: ``"count"`` / ``"interim"`` / ``"exclude"`` for flow-limited results.

    Returns:
        DataFrame with the group and period columns (period as text), ``n_counted``,
        ``n_met``, ``n_failed``, ``n_interim_counted``, ``n_interim_met`` and the other
        counts of :func:`summarise_criteria_failures`, and ``pct_met``; rows without a
        counted result are dropped.
    """
    cfg = ensure_config(config)
    r_per = resolve_column(period_col, cfg, "period")
    r_res = resolve_column(result_col, cfg, "state_band")
    if group_col is None:
        lab = cfg.columns.get("attribute_label")
        r_attr = resolve_column(attribute_col, cfg, "attribute")
        validate_columns(df, [r_attr], context="summarise_compliance_by_period")
        group_col = lab if lab and lab in df.columns else r_attr
    validate_columns(df, [group_col, r_per, r_res], context="summarise_compliance_by_period")
    work = _with_status(
        df, r_res, filter_col, cfg, count_statuses=count_statuses, flow_limited=flow_limited
    )
    work = work[work[group_col].notna() & work[r_per].notna()].copy()
    work[group_col] = _merge_label_variants(work[group_col], cfg)
    work[r_per] = work[r_per].astype(str)
    out = _counts(work, [group_col, r_per])
    out = out[out["n_counted"] > 0]
    return out.sort_values([group_col, r_per], kind="stable").reset_index(drop=True)


def _column_or_key(name: str, df: pd.DataFrame, cfg: Config) -> str:
    """A column name, or a config column key (``"site_status"``) mapped to its column."""
    if name in df.columns:
        return name
    return cfg.columns.get(name, name)


@site_type_filter
def summarise_met_by_status(
    df: pd.DataFrame,
    *,
    group_col: str | None = None,
    by: str | list[str] | None = None,
    attribute_col: str | None = None,
    result_col: str | None = None,
    filter_col: str | None = None,
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Counted results met / not met per group, split into Final and Interim.

    The table behind the four-shade charts (Final met, Interim met, Interim not met, Final
    not met): :func:`stplot.plots.criteria_met_bars` and ``pass_fail_donuts(...,
    split_interim=True)``. Count Interim results with ``count_statuses=["Final",
    "Interim"]`` (or ``config.result_filter``); otherwise the Interim columns stay 0.

    Required columns (config keys): ``result_col`` (``"state_band"``: boolean / Pass /
    Fail) and the group column. ``group_col`` (a column name or config key) defaults to
    ``"attribute_label"`` when present, else ``"attribute"``. ``by`` adds further grouping
    columns (names or config keys, e.g. ``"period"`` or ``"site_status"``). The status
    comes from ``filter_col`` (``"filter_ok"``) after the flow rule.

    Returns:
        DataFrame with the group column(s), ``n_counted``, ``n_met``, ``n_failed``,
        ``n_final_counted``, ``n_final_met``, ``n_interim_counted``, ``n_interim_met``,
        ``n_insufficient``, ``n_excluded`` and ``pct_met`` (of all counted results).
        Groups without a counted result are dropped.
    """
    cfg = ensure_config(config)
    r_res = resolve_column(result_col, cfg, "state_band")
    if group_col is None:
        lab = cfg.columns.get("attribute_label")
        r_attr = resolve_column(attribute_col, cfg, "attribute")
        group_col = lab if lab and lab in df.columns else r_attr
    else:
        group_col = _column_or_key(group_col, df, cfg)
    extra = [by] if isinstance(by, str) else list(by or [])
    keys = list(dict.fromkeys([group_col] + [_column_or_key(k, df, cfg) for k in extra]))
    validate_columns(df, [*keys, r_res], context="summarise_met_by_status")
    work = _with_status(
        df, r_res, filter_col, cfg, count_statuses=count_statuses, flow_limited=flow_limited
    )
    work = work[work[keys].notna().all(axis=1)].copy()
    for k in keys:
        work[k] = work[k].map(lambda v: " ".join(str(v).split()))
    out = _counts(work, keys)
    out = out[out["n_counted"] > 0].copy()
    out["n_final_counted"] = out["n_counted"] - out["n_interim_counted"]
    out["n_final_met"] = out["n_met"] - out["n_interim_met"]
    cols = [
        *keys,
        "n_counted",
        "n_met",
        "n_failed",
        "n_final_counted",
        "n_final_met",
        "n_interim_counted",
        "n_interim_met",
        "n_insufficient",
        "n_excluded",
        "pct_met",
    ]
    return out[cols].sort_values(keys, kind="stable").reset_index(drop=True)


@site_type_filter
def summarise_compliance_change(
    df: pd.DataFrame,
    *,
    period: str,
    previous_period: str,
    group_col: str | None = None,
    site_col: str | None = None,
    attribute_col: str | None = None,
    period_col: str | None = None,
    result_col: str | None = None,
    filter_col: str | None = None,
    consistent: bool = True,
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Change in % of criteria met (counted results) between two periods, per group.

    With ``consistent=True`` (default) both periods are scored on the same results only:
    site × criterion pairs with a counted pass/fail in *both* periods. A change then reflects
    water quality rather than sites or criteria joining or leaving the network. With
    ``consistent=False`` each period uses all its counted results.

    ``count_statuses`` (default ``config.result_filter["count_statuses"]``, else
    ``["Final"]``) sets which statuses count as met / not met; ``flow_limited``
    (``"count"`` / ``"interim"`` / ``"exclude"``, default ``config.result_filter``) handles
    results whose flow record was insufficient (config key ``"flow_ok"``, One Plan
    ``FlowOK``).

    Required columns (config keys): ``site_col`` (``"site_id"``), ``attribute_col``
    (``"attribute"``), ``period_col`` (``"period"``), ``result_col`` (``"state_band"``);
    ``group_col`` (default ``"zone"``; pass ``group_col=""`` for one region-wide row) and
    ``filter_col`` (``"filter_ok"``) are used when present.

    Returns:
        DataFrame with the group column (or ``"All"``), ``pct_met_previous``,
        ``pct_met``, ``change_pts``, ``n_sites`` and ``n_results`` (results compared in
        each period), and ``basis`` (``"same sites"`` / ``"all results"``).
    """
    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "site_id")
    r_attr = resolve_column(attribute_col, cfg, "attribute")
    r_per = resolve_column(period_col, cfg, "period")
    r_res = resolve_column(result_col, cfg, "state_band")
    validate_columns(df, [r_site, r_attr, r_per, r_res], context="summarise_compliance_change")
    r_grp = cfg.columns.get("zone") if group_col is None else (group_col or None)
    if r_grp and r_grp not in df.columns:
        validate_columns(df, [r_grp], context="summarise_compliance_change")
    per = df[r_per].astype(str)
    missing = sorted({str(period), str(previous_period)} - set(per.unique()))
    if missing:
        raise ValueError(
            f"summarise_compliance_change: period(s) {missing} not in {r_per!r} "
            f"(have {sorted(per.unique())[:10]})."
        )
    work = _with_status(
        df[per.isin([str(period), str(previous_period)])],
        r_res,
        filter_col,
        cfg,
        count_statuses=count_statuses,
        flow_limited=flow_limited,
    )
    work = work[work["_counted"]].copy()
    work["_per"] = work[r_per].astype(str)
    work["_met"] = work["_pass"].map(lambda v: v is True)
    if r_grp:
        blank = work[r_grp].isna() | (work[r_grp].astype(str).str.strip() == "")
        fill = cfg.unassigned_label or "Unassigned"
        if blank.any():
            import warnings

            warnings.warn(
                f"summarise_compliance_change: {int(work.loc[blank, r_site].nunique())} "
                f"site(s) have no {r_grp!r}; grouped as {fill!r}.",
                stacklevel=2,
            )
        work["_grp"] = work[r_grp].astype(object).where(~blank, fill).astype(str)
    else:
        work["_grp"] = "All"
    work["_key"] = work[r_site].astype(str) + "\x1f" + work[r_attr].astype(str)
    if consistent:
        both = work.groupby("_key")["_per"].nunique()
        work = work[work["_key"].isin(both[both == 2].index)]

    rows = []
    for grp, sub in work.groupby("_grp", sort=False):
        cur = sub[sub["_per"] == str(period)]
        prev = sub[sub["_per"] == str(previous_period)]
        pct = 100.0 * cur["_met"].mean() if len(cur) else float("nan")
        pct_prev = 100.0 * prev["_met"].mean() if len(prev) else float("nan")
        rows.append(
            {
                r_grp or "Group": grp,
                "pct_met_previous": round(pct_prev, 1),
                "pct_met": round(pct, 1),
                "change_pts": round(pct - pct_prev, 1),
                "n_sites": int(cur[r_site].nunique()),
                "n_results": int(len(cur)),
                "n_results_previous": int(len(prev)),
                "basis": "same sites" if consistent else "all results",
            }
        )
    cols = [
        r_grp or "Group",
        "pct_met_previous",
        "pct_met",
        "change_pts",
        "n_sites",
        "n_results",
        "n_results_previous",
        "basis",
    ]
    out = pd.DataFrame(rows, columns=cols)
    if r_grp:
        from stplot.transform.ordering import reorder_index

        out = reorder_index(
            out.set_index(r_grp), col=r_grp, kind="groups", config=cfg
        ).reset_index()
    return out
