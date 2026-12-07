"""Monitoring network, sample-count, and data-sufficiency summary table builders."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from stplot.config import Config, ensure_config, resolve_column, resolve_label
from stplot.transform.columns import validate_columns
from stplot.transform.qa import _is_ok_mask
from stplot.transform.status import counts_results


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
    flow_col: str | None = None,
    total_label: str = "Whole Region",
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Count Final / Interim / Insufficient results by group, with ``% Full``.

    Raw sufficiency labels (``nOK`` = Final / Interim / Insufficient, legacy ``OK`` /
    ``Insufficient data``, or boolean ``FilterOK``) are mapped to the three canonical
    classes with :func:`stplot.transform.classify_data_status`, so tables from old and new
    result files line up. If a flow-sufficiency column is present (``flow_col``, config key
    ``"flow_ok"``, e.g. One Plan ``FlowOK``), a ``Flow-limited`` column counts results
    whose flow record was insufficient (these still count as Final).

    Required columns (config keys): ``group_col`` (``"zone"``, falling back to ``"fmu"``)
    and ``filter_col`` (``"filter_ok"``).

    Returns:
        DataFrame with ``Group``, ``Final``, ``Interim``, ``Insufficient``, optional
        ``Flow-limited``, ``Total`` and ``% Full``, plus a ``total_label`` row.
    """
    from stplot.transform.filters import _to_pass_bool
    from stplot.transform.status import DATA_STATUS_LEVELS, STATUS_FINAL, classify_data_status

    cfg = ensure_config(config)
    r_group = resolve_column(group_col, cfg, "zone")
    if r_group not in df.columns and cfg.columns.get("fmu") in df.columns:
        r_group = cfg.columns["fmu"]
    r_filter = resolve_column(filter_col, cfg, "filter_ok")
    validate_columns(df, [r_group, r_filter], context="build_data_sufficiency_table")
    r_flow = flow_col or cfg.columns.get("flow_ok")

    work = df.copy()
    work["_grp"] = (
        work[r_group].fillna("Unassigned").astype(str).map(lambda g: resolve_label(g, cfg))
    )
    work["_status"] = classify_data_status(work[r_filter], config=cfg)
    work["_ok"] = work["_status"] == STATUS_FINAL

    ct = pd.crosstab(work["_grp"], work["_status"]).reindex(
        columns=DATA_STATUS_LEVELS, fill_value=0
    )
    count_cols = list(DATA_STATUS_LEVELS)
    if r_flow and r_flow in work.columns:
        flow_bad = work[r_flow].map(_to_pass_bool).eq(False)
        ct["Flow-limited"] = work.assign(_f=flow_bad).groupby("_grp")["_f"].sum().astype(int)
        count_cols.append("Flow-limited")
    ct.columns.name = None
    ct["Total"] = ct[list(DATA_STATUS_LEVELS)].sum(axis=1)
    ok_by_grp = work.groupby("_grp")["_ok"].mean().reindex(ct.index) * 100.0
    ct["% Full"] = ok_by_grp.map(lambda v: f"{v:.1f}%")

    tot_row: dict[str, object] = {c: int(ct[c].sum()) for c in count_cols}
    tot_row["Total"] = int(ct["Total"].sum())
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


@counts_results
def build_exceedance_watchlist_table(
    df: pd.DataFrame,
    *,
    site_col: str | None = None,
    group_col: str | None = None,
    indicator_col: str | None = None,
    band_col: str | None = None,
    value_col: str | None = None,
    trend_col: str | None = None,
    slope_col: str | None = None,
    exceedance_values: tuple[object, ...] = ("D", "E", "Fail", "FAIL", False, "False"),
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Build a prioritized National Bottom Line / One Plan exceedance watchlist table.

    Filters rows whose state band/result is in ``exceedance_values`` (default: Band ``D``/``E``
    or One Plan ``Fail``) and sorts so **Poor & Degrading** sites appear first.

    Returns:
        Sorted watchlist ``pd.DataFrame`` ready for council reports and appendices.
    """
    from stplot.transform.filters import derive_trend_direction_3level

    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "site_id")
    r_band = resolve_column(band_col, cfg, "state_band")
    validate_columns(df, [r_site, r_band], context="build_exceedance_watchlist_table")

    r_group = group_col if group_col is not None else cfg.columns.get("zone")
    if r_group not in df.columns and cfg.columns.get("fmu") in df.columns:
        r_group = cfg.columns["fmu"]
    r_ind = indicator_col if indicator_col is not None else cfg.columns.get("indicator")
    r_val = value_col if value_col is not None else cfg.columns.get("state_value")
    r_trend = trend_col if trend_col is not None else cfg.columns.get("trend_direction")
    r_slope = slope_col if slope_col is not None else cfg.columns.get("pct_annual_change")

    exc_set = {str(v).strip().upper() for v in exceedance_values}
    work = df.copy()
    mask = work[r_band].astype(str).str.strip().str.upper().isin(exc_set)
    work = work.loc[mask].copy()
    if work.empty:
        return pd.DataFrame(columns=["Site", "FMU", "Indicator", "State", "Trend", "Priority"])

    has_trend = bool(r_trend and r_trend in work.columns)
    if has_trend:
        raw_t = work[r_trend].astype(str).str.strip()
        if raw_t.isin({"Improving", "Indeterminate", "Degrading", "Not Analysed"}).mean() >= 0.5:
            work["_t3"] = raw_t
        else:
            work = derive_trend_direction_3level(
                work, confidence_col=r_trend, out_col="_t3", config=cfg
            )
    else:
        work["_t3"] = "Not Analysed"

    priority_rank = {"Degrading": 0, "Indeterminate": 1, "Not Analysed": 2, "Improving": 3}
    band_rank = {"E": 0, "FAIL": 0, "FALSE": 0, "D": 1}
    work["_p_ord"] = work["_t3"].map(lambda t: priority_rank.get(str(t), 2))
    work["_b_ord"] = (
        work[r_band].astype(str).str.strip().str.upper().map(lambda b: band_rank.get(b, 2))
    )
    work = work.sort_values(by=["_p_ord", "_b_ord", r_site], kind="stable").reset_index(drop=True)

    out = pd.DataFrame({"Site": work[r_site].astype(str)})
    if r_group and r_group in work.columns:
        out["FMU"] = (
            work[r_group].fillna("Unassigned").astype(str).map(lambda g: resolve_label(g, cfg))
        )
    if r_ind and r_ind in work.columns:
        out["Indicator"] = work[r_ind].astype(str).map(lambda i: resolve_label(i, cfg))
    out["State"] = work[r_band].astype(str)
    if r_val and r_val in work.columns:
        out["Value"] = work[r_val]
    if has_trend:
        out["Trend"] = work["_t3"]
    if r_slope and r_slope in work.columns:
        out["%/yr"] = pd.to_numeric(work[r_slope], errors="coerce").map(
            lambda v: f"{v:+.1f}%" if pd.notna(v) else "—"
        )
    out["Priority"] = work["_t3"].map(
        lambda t: (
            "Urgent Action"
            if t == "Degrading"
            else ("Monitor" if t == "Improving" else "Watchlist")
        )
    )
    return out


@counts_results
def build_site_master_table(
    df: pd.DataFrame,
    *,
    site_col: str | None = None,
    group_col: str | None = None,
    status_col: str | None = None,
    indicator_col: str | None = None,
    band_col: str | None = None,
    trend_col: str | None = None,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Build a compact Site × Indicator master appendix table combining State and Trend.

    Each indicator cell displays the State grade (e.g., ``B`` or ``Pass``), and when
    ``trend_col`` is present, appends a directional arrow (e.g., ``B (↗)``, ``D (↘)``).

    Returns:
        Wide appendix ``pd.DataFrame`` with one row per site.
    """
    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "site_id")
    r_ind = resolve_column(indicator_col, cfg, "indicator")
    r_band = resolve_column(band_col, cfg, "state_band")
    validate_columns(df, [r_site, r_ind, r_band], context="build_site_master_table")

    r_group = group_col if group_col is not None else cfg.columns.get("zone")
    if r_group not in df.columns and cfg.columns.get("fmu") in df.columns:
        r_group = cfg.columns["fmu"]
    r_status = status_col if status_col is not None else cfg.columns.get("site_status")
    r_trend = trend_col if trend_col is not None else cfg.columns.get("trend_direction")

    sym_map = {"Improving": "↗", "Indeterminate": "→", "Degrading": "↘"}
    work = df.copy()
    work["_ind"] = work[r_ind].astype(str).map(lambda i: resolve_label(i, cfg))
    if r_trend and r_trend in work.columns:
        work["_cell"] = [
            f"{b} ({sym_map[str(t)]})" if str(t) in sym_map else str(b)
            for b, t in zip(work[r_band], work[r_trend], strict=True)
        ]
    else:
        work["_cell"] = work[r_band].astype(str)

    piv = work.pivot_table(index=r_site, columns="_ind", values="_cell", aggfunc="first").fillna(
        "—"
    )
    meta_cols = [r_site]
    if r_group and r_group in work.columns:
        meta_cols.append(r_group)
    if r_status and r_status in work.columns:
        meta_cols.append(r_status)

    meta = work[meta_cols].drop_duplicates(subset=[r_site]).set_index(r_site)
    if r_group and r_group in meta.columns:
        meta[r_group] = (
            meta[r_group].fillna("Unassigned").astype(str).map(lambda g: resolve_label(g, cfg))
        )
        meta = meta.rename(columns={r_group: "FMU"})
    if r_status and r_status in meta.columns:
        meta = meta.rename(columns={r_status: "Site Group"})

    out = meta.join(piv, how="right").reset_index().rename(columns={r_site: "Site"})
    if "FMU" in out.columns:
        out = out.sort_values(by=["FMU", "Site"], kind="stable").reset_index(drop=True)
    return out


@counts_results
def build_grade_change_table(
    df: pd.DataFrame,
    *,
    from_period: str,
    to_period: str,
    group_col: str | None = None,
    site_col: str | None = None,
    period_col: str | None = None,
    band_col: str | None = None,
    indicator_col: str | None = None,
    band_order: list[str] | None = None,
    total_label: str = "Whole Region",
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Build a period-to-period grade shift summary table (Improved / Same / Degraded / Net).

    Compares ``from_period`` against ``to_period`` for matched sites (or site-indicators),
    counting how many improved by >= 1 band, stayed unchanged, or degraded by >= 1 band.

    Returns:
        Summary ``pd.DataFrame`` per group plus a ``Whole Region`` total row.
    """
    from stplot.config import resolve_category_order

    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "site_id")
    r_period = resolve_column(period_col, cfg, "period")
    r_band = resolve_column(band_col, cfg, "state_band")
    validate_columns(df, [r_site, r_period, r_band], context="build_grade_change_table")

    r_group = group_col if group_col is not None else cfg.columns.get("zone")
    if r_group not in df.columns and cfg.columns.get("fmu") in df.columns:
        r_group = cfg.columns["fmu"]
    r_ind = indicator_col if indicator_col is not None else cfg.columns.get("indicator")

    order = resolve_category_order(band_order, cfg, "state_bands")
    rank_map = {b: i for i, b in enumerate(order) if b != "Not assessed"}

    work = df.copy()
    work["_p"] = work[r_period].astype(str)
    key_cols = [r_site]
    if r_ind and r_ind in work.columns:
        key_cols.append(r_ind)
    if r_group and r_group in work.columns:
        key_cols.append(r_group)

    df_from = work[work["_p"] == str(from_period)][[*key_cols, r_band]].rename(
        columns={r_band: "_b0"}
    )
    df_to = work[work["_p"] == str(to_period)][[*key_cols, r_band]].rename(columns={r_band: "_b1"})
    merged = pd.merge(df_from, df_to, on=key_cols, how="inner")
    merged["_r0"] = merged["_b0"].astype(str).map(rank_map)
    merged["_r1"] = merged["_b1"].astype(str).map(rank_map)
    merged = merged.dropna(subset=["_r0", "_r1"]).copy()

    # Lower index = better band (A=0, B=1, C=2, D=3, E=4)
    merged["_shift"] = merged["_r0"] - merged["_r1"]  # >0 = improved, <0 = degraded

    def _row_summary(label: str, sub: pd.DataFrame) -> dict[str, object]:
        n = len(sub)
        n_imp = int((sub["_shift"] > 0).sum())
        n_same = int((sub["_shift"] == 0).sum())
        n_deg = int((sub["_shift"] < 0).sum())
        net = n_imp - n_deg
        return {
            "Group": resolve_label(label, cfg) if label != total_label else total_label,
            "Matched (n)": n,
            "Improved ≥1 Band": f"{n_imp} ({100.0 * n_imp / n:.0f}%)" if n else "0",
            "No Change": f"{n_same} ({100.0 * n_same / n:.0f}%)" if n else "0",
            "Degraded ≥1 Band": f"{n_deg} ({100.0 * n_deg / n:.0f}%)" if n else "0",
            "Net Shift": f"{net:+d}",
        }

    rows: list[dict[str, object]] = []
    if r_group and r_group in merged.columns:
        for grp, sub in merged.groupby(r_group, sort=False):
            rows.append(_row_summary(str(grp), sub))
    rows.append(_row_summary(total_label, merged))
    return pd.DataFrame(rows)


@counts_results
def build_top_movers_table(
    df: pd.DataFrame,
    *,
    n: int = 5,
    site_col: str | None = None,
    group_col: str | None = None,
    indicator_col: str | None = None,
    indicator: str | None = None,
    band_col: str | None = None,
    slope_col: str | None = None,
    confidence_col: str | None = None,
    lower_is_better: bool | None = None,
    indicator_directions: dict[str, str] | None = None,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Build a leaderboard table of the top ``n`` fastest-improving and top ``n`` degrading sites.

    Automatically respects ``config.indicator_directions`` polarity (so positive ``%/yr`` is
    improving for Clarity/MCI, while negative ``%/yr`` is improving for DRP/E. coli).

    Returns:
        DataFrame with ``Category`` (``"Top Improving"`` / ``"Top Degrading"``), site, FMU,
        grade, ``%/yr`` slope, and optional trend confidence.
    """
    from stplot.config import is_lower_better

    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "site_id")
    r_slope = resolve_column(slope_col, cfg, "pct_annual_change")
    validate_columns(df, [r_site, r_slope], context="build_top_movers_table")

    r_group = group_col if group_col is not None else cfg.columns.get("zone")
    if r_group not in df.columns and cfg.columns.get("fmu") in df.columns:
        r_group = cfg.columns["fmu"]
    r_ind = indicator_col if indicator_col is not None else cfg.columns.get("indicator")
    r_band = band_col if band_col is not None else cfg.columns.get("state_band")
    r_conf = confidence_col if confidence_col is not None else cfg.columns.get("trend_confidence")

    work = df.copy()
    work["_slope"] = pd.to_numeric(work[r_slope], errors="coerce")
    work = work.dropna(subset=["_slope"]).reset_index(drop=True)
    if work.empty:
        return pd.DataFrame(columns=["Category", "Site", "%/yr"])

    inferred_ind = indicator
    if inferred_ind is None and r_ind and r_ind in work.columns:
        uniq = work[r_ind].dropna().astype(str).unique()
        if len(uniq) == 1:
            inferred_ind = str(uniq[0])

    low_good = is_lower_better(
        inferred_ind,
        cfg,
        lower_is_better=lower_is_better,
        overrides=indicator_directions,
        default=True,
    )
    # Improvement score: positive = improving regardless of indicator polarity
    work["_imp_score"] = -work["_slope"] if low_good else work["_slope"]

    top_imp = work[work["_imp_score"] > 0].nlargest(n, "_imp_score").copy()
    top_imp["_cat"] = "Top Improving"
    top_deg = work[work["_imp_score"] < 0].nsmallest(n, "_imp_score").copy()
    top_deg["_cat"] = "Top Degrading"

    combined = pd.concat([top_imp, top_deg], ignore_index=True)
    out = pd.DataFrame({"Category": combined["_cat"], "Site": combined[r_site].astype(str)})
    if r_group and r_group in combined.columns:
        out["FMU"] = (
            combined[r_group].fillna("Unassigned").astype(str).map(lambda g: resolve_label(g, cfg))
        )
    if r_band and r_band in combined.columns:
        out["State"] = combined[r_band].astype(str)
    out["%/yr"] = combined["_slope"].map(lambda v: f"{v:+.1f}%")
    if r_conf and r_conf in combined.columns:
        out["Confidence"] = combined[r_conf].astype(str)
    return out


def select_top_bottom_sites(
    df: pd.DataFrame,
    *,
    n: int = 5,
    value_col: str | None = None,
    indicator_col: str | None = None,
    indicator: str | None = None,
    lower_is_better: bool | None = None,
    indicator_directions: dict[str, str] | None = None,
    group_label_col: str = "RankGroup",
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Select the Best ``n`` and Worst ``n`` sites from a regional or FMU DataFrame.

    Automatically resolves indicator polarity via ``config.indicator_directions`` (so lowest
    values are Best for DRP/E. coli, while highest values are Best for Clarity/MCI) and
    adds a ``RankGroup`` column (``"Top N (Best)"`` / ``"Bottom N (Worst)"``).

    Returns:
        Non-mutated DataFrame containing up to ``2 * n`` sites sorted from best to worst.
    """
    from stplot.config import is_lower_better

    cfg = ensure_config(config)
    r_val = resolve_column(value_col, cfg, "state_value")
    validate_columns(df, [r_val], context="select_top_bottom_sites")

    r_ind = indicator_col if indicator_col is not None else cfg.columns.get("indicator")
    work = df.copy()
    work["_v"] = pd.to_numeric(work[r_val], errors="coerce")
    work = work.dropna(subset=["_v"]).reset_index(drop=True)
    if work.empty:
        work[group_label_col] = pd.Series(dtype=str)
        return work.drop(columns=["_v"])

    inferred_ind = indicator
    if inferred_ind is None and r_ind and r_ind in work.columns:
        uniq = work[r_ind].dropna().astype(str).unique()
        if len(uniq) == 1:
            inferred_ind = str(uniq[0])

    low_good = is_lower_better(
        inferred_ind,
        cfg,
        lower_is_better=lower_is_better,
        overrides=indicator_directions,
        default=True,
    )
    ordered = work.sort_values(by="_v", ascending=low_good, kind="stable").reset_index(drop=True)
    if len(ordered) <= 2 * n:
        mid = len(ordered) // 2
        best = ordered.iloc[:mid].copy()
        worst = ordered.iloc[mid:].copy()
    else:
        best = ordered.head(n).copy()
        worst = ordered.tail(n).copy()

    best[group_label_col] = f"Top {len(best)} (Best)"
    worst[group_label_col] = f"Bottom {len(worst)} (Worst)"
    out = pd.concat([best, worst], ignore_index=True).drop(columns=["_v"])
    return out
