"""Monitoring network, sample-count, and data-sufficiency summary table builders."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from stplot.config import Config, ensure_config, resolve_column, resolve_label
from stplot.transform.columns import validate_columns
from stplot.transform.qa import _is_ok_mask


def build_network_summary_table(
    df: pd.DataFrame,
    *,
    group_col: str | None = None,
    site_col: str | None = None,
    indicator_col: str | None = None,
    filter_col: str | None = None,
    sample_col: str | None = None,
    total_label: str = "Whole Region",
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Build a monitoring network breakdown table (sites, indicators, full/preliminary, samples).

    Summarises each group (e.g., FMU, Domain, or Site Status) with:
      - ``Sites (n)``: unique monitoring sites
      - ``Indicators (n)``: unique attributes (when indicator column is present)
      - ``Records (n)``: total site-indicator rows
      - ``Full (OK)``, ``Preliminary``, ``% Full`` (when data-sufficiency column is present)
      - ``Total Samples`` & ``Median Samples`` (when ``sample_col`` is provided & present)
    Appends a ``Whole Region`` total row at the bottom.

    Returns:
        Clean summary ``pd.DataFrame`` ready for Word (``.docx``) or HTML Companion tables.
    """
    cfg = ensure_config(config)
    r_group = resolve_column(group_col, cfg, "zone")
    if r_group not in df.columns and cfg.columns.get("fmu") in df.columns:
        r_group = cfg.columns["fmu"]
    r_site = resolve_column(site_col, cfg, "site_id")
    validate_columns(df, [r_group, r_site], context="build_network_summary_table")

    r_ind = indicator_col if indicator_col is not None else cfg.columns.get("indicator")
    has_ind = bool(r_ind and r_ind in df.columns)
    r_filter = filter_col if filter_col is not None else cfg.columns.get("filter_ok")
    has_filter = bool(r_filter and r_filter in df.columns)
    has_samples = bool(sample_col and sample_col in df.columns)

    work = df.copy()
    work["_grp"] = work[r_group].fillna("Unassigned").astype(str)
    if has_filter:
        work["_ok"] = _is_ok_mask(work[r_filter])
    if has_samples:
        work["_n_samp"] = pd.to_numeric(work[sample_col], errors="coerce")

    def _summarise_slice(label: str, sub: pd.DataFrame) -> dict[str, object]:
        row: dict[str, object] = {
            "Group": resolve_label(label, cfg) if label != total_label else total_label,
            "Sites (n)": int(sub[r_site].nunique()),
        }
        if has_ind:
            row["Indicators (n)"] = int(sub[r_ind].nunique())
        row["Records (n)"] = int(len(sub))
        if has_filter:
            n_ok = int(sub["_ok"].sum())
            n_pre = int((~sub["_ok"]).sum())
            pct = (100.0 * n_ok / len(sub)) if len(sub) > 0 else 0.0
            row["Full (OK)"] = n_ok
            row["Preliminary"] = n_pre
            row["% Full"] = f"{pct:.1f}%"
        if has_samples:
            valid_s = sub["_n_samp"].dropna()
            row["Total Samples"] = int(valid_s.sum()) if not valid_s.empty else 0
            row["Median Samples"] = f"{float(valid_s.median()):.0f}" if not valid_s.empty else "—"
        return row

    rows = [_summarise_slice(str(grp), sub) for grp, sub in work.groupby("_grp", sort=False)]
    rows.append(_summarise_slice(total_label, work))
    return pd.DataFrame(rows)


def build_data_sufficiency_table(
    df: pd.DataFrame,
    *,
    group_col: str | None = None,
    filter_col: str | None = None,
    total_label: str = "Whole Region",
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Cross-tabulate data sufficiency (``nOK`` / ``FilterOK``) counts by group with ``% Full``.

    Ideal for report appendices showing exact counts of ``OK``, ``Insufficient data``,
    and ``Insufficient FLOW data`` per FMU or per indicator.

    Returns:
        Summary ``pd.DataFrame`` with one row per group plus a ``Whole Region`` total row.
    """
    cfg = ensure_config(config)
    r_group = resolve_column(group_col, cfg, "zone")
    if r_group not in df.columns and cfg.columns.get("fmu") in df.columns:
        r_group = cfg.columns["fmu"]
    r_filter = resolve_column(filter_col, cfg, "filter_ok")
    validate_columns(df, [r_group, r_filter], context="build_data_sufficiency_table")

    work = df.copy()
    work["_grp"] = (
        work[r_group].fillna("Unassigned").astype(str).map(lambda g: resolve_label(g, cfg))
    )
    work["_status"] = work[r_filter].fillna("Missing").astype(str)
    work["_ok"] = _is_ok_mask(work[r_filter])

    ct = pd.crosstab(work["_grp"], work["_status"])
    # Put OK/True first if present
    preferred = [c for c in ("OK", "True", "TRUE", "1") if c in ct.columns]
    others = [c for c in ct.columns if c not in preferred]
    ct = ct[preferred + sorted(others)]

    ct["Total"] = ct.sum(axis=1)
    ok_by_grp = work.groupby("_grp")["_ok"].mean().reindex(ct.index) * 100.0
    ct["% Full"] = ok_by_grp.map(lambda v: f"{v:.1f}%")

    # Append Whole Region total row
    tot_row: dict[str, object] = {c: int(ct[c].sum()) for c in preferred + sorted(others)}
    tot_n = int(ct["Total"].sum())
    tot_row["Total"] = tot_n
    tot_pct = (100.0 * float(work["_ok"].mean())) if len(work) > 0 else 0.0
    tot_row["% Full"] = f"{tot_pct:.1f}%"

    out = ct.reset_index().rename(columns={"_grp": "Group"})
    tot_df = pd.DataFrame([{"Group": total_label, **tot_row}])
    return pd.concat([out, tot_df], ignore_index=True)


def build_indicator_coverage_table(
    df: pd.DataFrame,
    *,
    group_col: str | None = None,
    indicator_col: str | None = None,
    site_col: str | None = None,
    full_only: bool = False,
    filter_col: str | None = None,
    total_label: str = "Total Sites",
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Build a Group (FMU) × Indicator matrix of unique monitored site counts.

    Args:
        df: Results DataFrame.
        group_col: Grouping column (defaults to ``config.columns["zone"]`` / ``fmu``).
        indicator_col: Indicator column (defaults to ``config.columns["indicator"]``).
        site_col: Site identifier column (defaults to ``config.columns["site_id"]``).
        full_only: If True, count only Full/OK rows (using ``filter_col``).
        filter_col: Optional data-sufficiency column override.
        total_label: Label for the bottom total row.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        DataFrame with Group rows, Indicator columns (unique site counts), and a total row.
    """
    cfg = ensure_config(config)
    r_group = resolve_column(group_col, cfg, "zone")
    if r_group not in df.columns and cfg.columns.get("fmu") in df.columns:
        r_group = cfg.columns["fmu"]
    r_ind = resolve_column(indicator_col, cfg, "indicator")
    r_site = resolve_column(site_col, cfg, "site_id")
    validate_columns(df, [r_group, r_ind, r_site], context="build_indicator_coverage_table")

    work = df.copy()
    if full_only:
        r_filter = resolve_column(filter_col, cfg, "filter_ok")
        if r_filter in work.columns:
            work = work.loc[_is_ok_mask(work[r_filter])].copy()

    work["_grp"] = (
        work[r_group].fillna("Unassigned").astype(str).map(lambda g: resolve_label(g, cfg))
    )
    work["_ind"] = work[r_ind].astype(str).map(lambda i: resolve_label(i, cfg))

    piv = work.groupby(["_grp", "_ind"])[r_site].nunique().unstack(fill_value=0)
    piv["Any Indicator (n)"] = (
        work.groupby("_grp")[r_site].nunique().reindex(piv.index).fillna(0).astype(int)
    )

    # Bottom total row (unique sites across whole region per indicator)
    tot_row: dict[str, object] = {"Group": total_label}
    for col in piv.columns:
        if col == "Any Indicator (n)":
            tot_row[col] = int(work[r_site].nunique())
        else:
            tot_row[col] = int(work.loc[work["_ind"] == col, r_site].nunique())

    out = piv.reset_index().rename(columns={"_grp": "Group"})
    return pd.concat([out, pd.DataFrame([tot_row])], ignore_index=True)
