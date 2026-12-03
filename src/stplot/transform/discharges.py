"""Point-source discharge results and per-site summary statistics (One Plan sheets).

The One Plan workbook has a "One Plan - Discharge" sheet (pre-computed upstream →
downstream change per consented discharge, against its consent limit) and a "Summary
Stats - All Sites" sheet (pre-computed median / mean / p05 / p95 per site and analyte).
Neither is linked to the main results: discharge names do not appear on the main sheet,
so FMU, coordinates and the receiving-water sites come from a user lookup table.
"""

from __future__ import annotations

import warnings
from pathlib import Path
from typing import Literal

import pandas as pd

from stplot.config import Config, ensure_config, resolve_column
from stplot.transform.columns import validate_columns

DISCHARGE_LOOKUP_COLUMNS = [
    "UpstreamSite",
    "DownstreamSite",
    "Freshwater.Management.Unit.FMU",
    "NZTM.X",
    "NZTM.Y",
]


def discharge_lookup_template(
    df: pd.DataFrame,
    *,
    discharge_col: str | None = None,
    columns: list[str] | None = None,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """One row per discharge with empty lookup columns, ready to fill in and save.

    Columns default to :data:`DISCHARGE_LOOKUP_COLUMNS` (receiving-water upstream /
    downstream site, FMU and coordinates). Fill it in once, then use
    :func:`link_discharges`.

    Required columns (config keys): ``discharge_col`` (``"discharge_site"``).
    """
    cfg = ensure_config(config)
    r_dis = resolve_column(discharge_col, cfg, "discharge_site")
    validate_columns(df, [r_dis], context="discharge_lookup_template")
    names = sorted(df[r_dis].dropna().astype(str).str.strip().unique())
    out = pd.DataFrame({r_dis: names})
    for c in columns or DISCHARGE_LOOKUP_COLUMNS:
        out[c] = pd.NA
    return out


def link_discharges(
    df: pd.DataFrame,
    lookup: pd.DataFrame,
    *,
    discharge_col: str | None = None,
    lookup_col: str | None = None,
    on_missing: Literal["warn", "raise", "keep"] = "warn",
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Attach FMU, coordinates and receiving-water sites to discharge results.

    Matches ``df[discharge_col]`` to ``lookup[lookup_col]`` (whitespace-trimmed). Every
    discharge row is kept; unmatched discharges get missing lookup values and are
    reported according to ``on_missing`` (``"warn"``, ``"raise"`` or silently
    ``"keep"``).

    Required columns (config keys): ``discharge_col`` (``"discharge_site"``) in ``df``;
    ``lookup_col`` (defaults to the same name) in ``lookup``.

    Returns:
        Copy of ``df`` with the lookup's other columns added.

    Raises:
        ValueError: If ``on_missing="raise"`` and a discharge has no lookup row, or the
            lookup repeats a discharge.
    """
    cfg = ensure_config(config)
    r_dis = resolve_column(discharge_col, cfg, "discharge_site")
    r_lk = lookup_col or r_dis
    validate_columns(df, [r_dis], context="link_discharges")
    validate_columns(lookup, [r_lk], context="link_discharges(lookup)")
    lk = lookup.copy()
    lk["_key"] = lk[r_lk].astype(str).str.strip()
    dup = lk["_key"][lk["_key"].duplicated()].unique().tolist()
    if dup:
        raise ValueError(f"link_discharges: lookup lists these discharges twice: {dup[:5]}")
    extra = [c for c in lk.columns if c not in (r_lk, "_key") and c not in df.columns]
    out = df.copy()
    out["_key"] = out[r_dis].astype(str).str.strip()
    out = out.merge(lk[["_key", *extra]], on="_key", how="left")
    unmatched = sorted(set(out["_key"]) - set(lk["_key"]))
    out = out.drop(columns="_key")
    if unmatched:
        msg = f"link_discharges: {len(unmatched)} discharge(s) not in the lookup: {unmatched[:6]}"
        if on_missing == "raise":
            raise ValueError(msg)
        if on_missing == "warn":
            warnings.warn(msg, stacklevel=2)
    return out


def pivot_summary_stats(
    df: pd.DataFrame,
    *,
    site_col: str | None = None,
    analyte_col: str | None = None,
    stat_col: str | None = None,
    value_col: str | None = None,
    keep_cols: list[str] | None = None,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Reshape long summary statistics (one row per statistic) to one row per site × analyte.

    The "Summary Stats - All Sites" sheet stores ``median``, ``mean``, ``p05`` and ``p95``
    as separate rows; this returns them as columns, keeping ``keep_cols`` (default: any
    of ``n_samples``, ``n_months``, ``n_years``, ``min_samples``, the ``stats_flag``
    column and the period column that are present). Rows with a blank analyte are dropped
    with a warning.

    Required columns (config keys): ``site_col`` (``"stats_site"``), ``analyte_col``
    (``"stats_analyte"``), ``stat_col`` (``"stats_type"``), ``value_col``
    (``"stats_value"``).

    Returns:
        Wide DataFrame with one column per statistic.
    """
    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "stats_site")
    r_an = resolve_column(analyte_col, cfg, "stats_analyte")
    r_stat = resolve_column(stat_col, cfg, "stats_type")
    r_val = resolve_column(value_col, cfg, "stats_value")
    validate_columns(df, [r_site, r_an, r_stat, r_val], context="pivot_summary_stats")
    blank = df[r_an].isna() | (df[r_an].astype(str).str.strip() == "")
    if blank.any():
        warnings.warn(
            f"pivot_summary_stats: dropped {int(blank.sum())} row(s) with a blank {r_an!r}.",
            stacklevel=2,
        )
    work = df.loc[~blank]
    if keep_cols is None:
        cands = ["n_samples", "n_months", "n_years", "min_samples", cfg.columns.get("stats_flag")]
        cands.append(cfg.columns.get("period"))
        keep_cols = [c for c in cands if c and c in work.columns]
    index = [r_site, r_an, *[c for c in keep_cols if c not in (r_site, r_an)]]
    dups = work.duplicated(subset=[*index, r_stat]).sum()
    if dups:
        raise ValueError(
            f"pivot_summary_stats: {dups} repeated site × analyte × statistic rows; "
            "filter to one period first or include the period in keep_cols."
        )
    flat = work[[*index, r_stat, r_val]].copy()
    for c in index:
        if isinstance(flat[c].dtype, pd.CategoricalDtype):
            flat[c] = flat[c].astype(object)
    wide = flat.set_index([*index, r_stat])[r_val].unstack(r_stat).reset_index()
    wide.columns.name = None
    return wide.dropna(subset=[c for c in wide.columns if c not in index], how="all")
