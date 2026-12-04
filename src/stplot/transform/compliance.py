"""Pass / fail summaries of One Plan style criteria results (data prep for the
criteria-ranking chart, the site compliance map and the FMU summary card).

Only Final results count towards "met" / "failed"; Interim results are counted
separately and Insufficient results are never counted.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from stplot.config import Config, ensure_config, resolve_column
from stplot.transform.columns import validate_columns
from stplot.transform.filters import _to_pass_bool
from stplot.transform.status import (
    STATUS_FINAL,
    STATUS_INSUFFICIENT,
    STATUS_INTERIM,
    classify_data_status,
)


def _with_status(
    df: pd.DataFrame, result_col: str, filter_col: str | None, cfg: Config
) -> pd.DataFrame:
    """Copy of ``df`` with ``_status`` (Final / Interim / Insufficient) and ``_pass``."""
    work = df.copy()
    r_filter = filter_col or cfg.columns.get("filter_ok")
    if r_filter and r_filter in work.columns:
        work["_status"] = classify_data_status(work[r_filter], config=cfg).to_numpy()
    else:
        work["_status"] = STATUS_FINAL
    # Insufficient rows never count, whatever their pass flag says.
    work["_pass"] = (
        work[result_col]
        .map(_to_pass_bool)
        .astype(object)
        .where(work["_status"] != STATUS_INSUFFICIENT, pd.NA)
    )
    return work


def _counts(work: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    has = work["_pass"].notna()
    passed = work["_pass"].map(lambda v: v is True)
    final = work["_status"] == STATUS_FINAL
    interim = work["_status"] == STATUS_INTERIM
    flags = pd.DataFrame(
        {
            "n_final": final & has,
            "n_met": final & has & passed,
            "n_failed": final & has & ~passed,
            "n_interim": interim & has,
            "n_interim_failed": interim & has & ~passed,
            "n_insufficient": work["_status"] == STATUS_INSUFFICIENT,
        },
        index=work.index,
    ).astype(int)
    out = flags.groupby([work[k] for k in keys], sort=False, dropna=False).sum()
    out["pct_met"] = (100.0 * out["n_met"] / out["n_final"].where(out["n_final"] > 0)).round(1)
    out["pct_failed"] = (100.0 - out["pct_met"]).round(1)
    return out.reset_index()


def summarise_criteria_failures(
    df: pd.DataFrame,
    *,
    attribute_col: str | None = None,
    label_col: str | None = None,
    result_col: str | None = None,
    filter_col: str | None = None,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Per criterion: Final results assessed, met and failed, plus Interim counts.

    Required columns (config keys): ``attribute_col`` (``"attribute"``) and ``result_col``
    (``"state_band"``: boolean / Pass / Fail). ``label_col`` (``"attribute_label"``) and
    ``filter_col`` (``"filter_ok"``) are used when present. A label shared by several
    criteria gets the criterion code appended so rows stay distinct.

    Returns:
        DataFrame with ``attribute_col``, ``Label``, ``n_final``, ``n_met``, ``n_failed``,
        ``n_interim``, ``n_interim_failed``, ``n_insufficient``, ``pct_met`` and
        ``pct_failed`` (of Final results), sorted by ``n_failed`` (most first).
    """
    cfg = ensure_config(config)
    r_attr = resolve_column(attribute_col, cfg, "attribute")
    r_res = resolve_column(result_col, cfg, "state_band")
    validate_columns(df, [r_attr, r_res], context="summarise_criteria_failures")
    r_label = label_col or cfg.columns.get("attribute_label")
    work = _with_status(df, r_res, filter_col, cfg)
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


def summarise_site_compliance(
    df: pd.DataFrame,
    *,
    site_col: str | None = None,
    result_col: str | None = None,
    filter_col: str | None = None,
    extra_cols: list[str] | None = None,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Per site: Final criteria met / failed, Interim and Insufficient counts.

    Required columns (config keys): ``site_col`` (``"site_id"``) and ``result_col``
    (``"state_band"``). The first value per site of each column in ``extra_cols``
    (default: the mapped ``x``, ``y``, ``zone`` and ``catchment`` columns when present)
    is carried through, e.g. for mapping.

    Returns:
        DataFrame with ``site_col``, the extra columns, ``n_final``, ``n_met``,
        ``n_failed``, ``n_interim``, ``n_interim_failed``, ``n_insufficient``,
        ``pct_met`` and ``pct_failed``.
    """
    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "site_id")
    r_res = resolve_column(result_col, cfg, "state_band")
    validate_columns(df, [r_site, r_res], context="summarise_site_compliance")
    if extra_cols is None:
        extra_cols = [cfg.columns.get(k) for k in ("x", "y", "zone", "catchment")]
    extras = [c for c in dict.fromkeys(extra_cols) if c and c in df.columns and c != r_site]
    work = _with_status(df, r_res, filter_col, cfg)
    work = work[work[r_site].notna()]
    out = _counts(work, [r_site])
    if extras:
        first = work.groupby(r_site, sort=False)[extras].first()
        out = out.merge(first, left_on=r_site, right_index=True, how="left")
        out = out[[r_site, *extras, *[c for c in out.columns if c not in (r_site, *extras)]]]
    return out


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
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Change in % of criteria met (Final results) between two periods, per group.

    With ``consistent=True`` (default) both periods are scored on the same results only:
    site × criterion pairs with a Final pass/fail in *both* periods. A change then reflects
    water quality rather than sites or criteria joining or leaving the network. With
    ``consistent=False`` each period uses all its Final results.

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
    work = _with_status(df[per.isin([str(period), str(previous_period)])], r_res, filter_col, cfg)
    work = work[(work["_status"] == STATUS_FINAL) & work["_pass"].notna()].copy()
    work["_per"] = work[r_per].astype(str)
    work["_met"] = work["_pass"].map(lambda v: v is True)
    work["_grp"] = work[r_grp].astype(str) if r_grp else "All"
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
