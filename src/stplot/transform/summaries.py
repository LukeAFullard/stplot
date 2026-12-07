"""Aggregations behind the report tables and the newer summary plots.

All functions are pure: they copy their input and return new DataFrames. None of them
computes state or trend statistics; they only count and reshape pre-computed results.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from stplot.config import (
    Config,
    ensure_config,
    resolve_category_order,
    resolve_column,
    resolve_indicator_direction,
    resolve_label,
)
from stplot.transform.columns import validate_columns
from stplot.transform.status import counts_results, site_type_filter

#: IPCC likelihood terms from most to least likely (of the stated direction).
LIKELIHOOD_TERMS: tuple[str, ...] = (
    "Virtually certain",
    "Extremely likely",
    "Very likely",
    "Likely",
    "As likely as not",
    "Unlikely",
    "Very unlikely",
    "Extremely unlikely",
    "Exceptionally unlikely",
)

#: Canonical 9-level likelihood scale, from most confidently improving to most
#: confidently degrading (as published by LAWA).
TREND_LIKELIHOOD_LEVELS: tuple[str, ...] = (
    "Virtually certain improving",
    "Extremely likely improving",
    "Very likely improving",
    "Likely improving",
    "As likely as not",
    "Likely degrading",
    "Very likely degrading",
    "Extremely likely degrading",
    "Virtually certain degrading",
)

NOT_ANALYSED = "Not Analysed"
_TERM_INDEX = {t.lower(): i for i, t in enumerate(LIKELIHOOD_TERMS)}


def _likelihood_level(label: object, higher_is_better: bool) -> str:
    """Map one raw likelihood label to a :data:`TREND_LIKELIHOOD_LEVELS` entry."""
    if label is None or (isinstance(label, float) and pd.isna(label)):
        return NOT_ANALYSED
    text = str(label).strip().lower()
    if text in {"", "nan", "none", "not analysed", "not analyzed", "na"}:
        return NOT_ANALYSED
    if text in {"as likely as not", "indeterminate"}:
        return TREND_LIKELIHOOD_LEVELS[4]
    if text in {"improving", "degrading"}:
        return TREND_LIKELIHOOD_LEVELS[3 if text == "improving" else 5]

    # "<term> <direction>" or a bare "<term>" (confidence that the site is improving).
    direction = "improving"
    for suffix in ("improving", "degrading", "increasing", "decreasing"):
        if text == suffix or text.endswith(" " + suffix):
            direction = suffix
            text = text[: -len(suffix)].strip()
            break
    if direction in ("increasing", "decreasing"):
        improving = (direction == "increasing") == higher_is_better
        direction = "improving" if improving else "degrading"
    if text == "":
        text = "likely"
    if text not in _TERM_INDEX:
        return NOT_ANALYSED
    idx = _TERM_INDEX[text]
    # Index i of the term is also the canonical index for "<term> improving"
    # (e.g. "Unlikely improving" == "Likely degrading"); degrading mirrors it.
    return TREND_LIKELIHOOD_LEVELS[idx if direction == "improving" else 8 - idx]


def normalize_trend_likelihood(
    df: pd.DataFrame,
    *,
    likelihood_col: str | None = None,
    indicator_col: str | None = None,
    out_col: str = "TrendLikelihood",
    indicator_directions: dict[str, str] | None = None,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Add a canonical 9-level likelihood label (``Very likely improving`` …).

    Accepts the label styles produced by LWP-Trends / TimeTrends: ``"Likely degrading"``,
    ``"Unlikely improving"``, bare confidences of improvement (``"Very likely"``), and raw
    ``"... increasing"`` / ``"... decreasing"`` labels, which are oriented using the
    indicator's direction (``config.indicator_directions``). Unrecognised or missing
    labels become ``"Not Analysed"``.

    Args:
        df: Trend results (not mutated).
        likelihood_col: Raw likelihood column (default key: ``"trend_confidence"``).
        indicator_col: Indicator column used to orient increasing/decreasing labels
            (default key: ``"indicator"``, optional).
        out_col: Name of the added column.
        indicator_directions: Per-call overrides of ``config.indicator_directions``.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Copy of ``df`` with ``out_col`` holding values from
        :data:`TREND_LIKELIHOOD_LEVELS` or ``"Not Analysed"``.
    """
    cfg = ensure_config(config)
    r_like = resolve_column(likelihood_col, cfg, "trend_confidence")
    validate_columns(df, [r_like], context="normalize_trend_likelihood")
    r_ind = indicator_col if indicator_col is not None else cfg.columns.get("indicator")

    work = df.copy()
    if r_ind and r_ind in work.columns:
        higher = work[r_ind].map(
            lambda ind: (
                resolve_indicator_direction(
                    None if pd.isna(ind) else str(ind), cfg, overrides=indicator_directions
                )
                == "higher_is_better"
            )
        )
    else:
        higher = pd.Series(False, index=work.index)
    work[out_col] = [
        _likelihood_level(v, bool(h)) for v, h in zip(work[r_like], higher, strict=True)
    ]
    return work


def build_trend_likelihood_table(
    df: pd.DataFrame,
    *,
    indicator_col: str | None = None,
    likelihood_col: str | None = None,
    include_not_analysed: bool = True,
    total_label: str = "All indicators",
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Count sites per indicator in each of the 9 likelihood categories, with % improving.

    Required columns: ``indicator_col`` (key ``"indicator"``) and ``likelihood_col``
    (key ``"trend_confidence"``). Labels are normalised with
    :func:`normalize_trend_likelihood`. "Improving" counts every ``... improving``
    category (likely or better); "Degrading" likewise.

    Returns:
        One row per indicator plus a total row: ``Indicator``, one count column per
        likelihood category present, ``n``, ``% Improving``, ``% Degrading``.
    """
    cfg = ensure_config(config)
    r_ind = resolve_column(indicator_col, cfg, "indicator")
    validate_columns(df, [r_ind], context="build_trend_likelihood_table")
    work = normalize_trend_likelihood(
        df, likelihood_col=likelihood_col, indicator_col=r_ind, out_col="_lvl", config=cfg
    )
    if not include_not_analysed:
        work = work[work["_lvl"] != NOT_ANALYSED]
    levels = [lv for lv in (*TREND_LIKELIHOOD_LEVELS, NOT_ANALYSED) if lv in set(work["_lvl"])]
    if not levels:
        raise ValueError("build_trend_likelihood_table: no trend results to summarise.")

    def _row(label: str, sub: pd.DataFrame) -> dict[str, object]:
        counts = sub["_lvl"].value_counts()
        analysed = sub[sub["_lvl"] != NOT_ANALYSED]
        n_an = len(analysed)
        imp = analysed["_lvl"].str.endswith("improving").sum()
        deg = analysed["_lvl"].str.endswith("degrading").sum()
        return {
            "Indicator": label,
            **{lv: int(counts.get(lv, 0)) for lv in levels},
            "n": len(sub),
            "% Improving": round(100.0 * imp / n_an, 1) if n_an else float("nan"),
            "% Degrading": round(100.0 * deg / n_an, 1) if n_an else float("nan"),
        }

    rows = [
        _row(resolve_label(str(ind), cfg), sub)
        for ind, sub in work.groupby(r_ind, sort=False, dropna=False)
    ]
    rows.append(_row(total_label, work))
    return pd.DataFrame(rows)


def _band_order(series: pd.Series, band_order: list[str] | None, cfg: Config) -> list[str]:
    order = [str(b) for b in resolve_category_order(band_order, cfg, "state_bands")]
    present = [str(v) for v in series.dropna().astype(str).unique()]
    return [b for b in order if b in present] + sorted(p for p in present if p not in order)


@counts_results
def build_attribute_band_table(
    df: pd.DataFrame,
    *,
    group_col: str | None = None,
    indicator_col: str | None = None,
    band_col: str | None = None,
    good_bands: list[str] | tuple[str, ...] = ("A", "B"),
    band_order: list[str] | None = None,
    include_total: bool = True,
    total_label: str = "Whole Region",
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Build the NPS-FM appendix table: FMU × attribute with band counts, n and % A/B.

    Required columns: ``group_col`` (key ``"zone"``), ``indicator_col`` (key
    ``"indicator"``) and ``band_col`` (key ``"state_band"``). Filter to one period first.

    Args:
        good_bands: Bands counted in the ``% <good bands>`` column (default A and B).
        band_order: Column order for bands (defaults to ``category_orders.state_bands``).
        include_total: Append ``total_label`` rows (all groups) for each attribute.

    Returns:
        DataFrame with ``Group``, ``Attribute``, one count column per band, ``n`` and
        ``% A/B`` (named after ``good_bands``).
    """
    cfg = ensure_config(config)
    r_grp = resolve_column(group_col, cfg, "zone")
    r_ind = resolve_column(indicator_col, cfg, "indicator")
    r_band = resolve_column(band_col, cfg, "state_band")
    validate_columns(df, [r_grp, r_ind, r_band], context="build_attribute_band_table")

    work = df.dropna(subset=[r_band]).copy()
    work["_band"] = work[r_band].astype(str)
    bands = _band_order(work["_band"], band_order, cfg)
    good = {str(b) for b in good_bands}
    pct_col = f"% {'/'.join(str(b) for b in good_bands)}"

    def _row(group: str, ind: object, sub: pd.DataFrame) -> dict[str, object]:
        counts = sub["_band"].value_counts()
        n = len(sub)
        return {
            "Group": group,
            "Attribute": resolve_label(str(ind), cfg),
            **{b: int(counts.get(b, 0)) for b in bands},
            "n": n,
            pct_col: round(100.0 * sub["_band"].isin(good).sum() / n, 1) if n else float("nan"),
        }

    rows = []
    for grp, gsub in work.groupby(r_grp, sort=True):
        for ind, sub in gsub.groupby(r_ind, sort=False):
            rows.append(_row(resolve_label(str(grp), cfg), ind, sub))
    if include_total:
        for ind, sub in work.groupby(r_ind, sort=False):
            rows.append(_row(total_label, ind, sub))
    if not rows:
        raise ValueError("build_attribute_band_table: no graded rows to summarise.")
    return pd.DataFrame(rows)


@counts_results
def build_grade_transition_matrix(
    df: pd.DataFrame,
    *,
    from_period: str,
    to_period: str,
    site_col: str | None = None,
    period_col: str | None = None,
    band_col: str | None = None,
    indicator_col: str | None = None,
    band_order: list[str] | None = None,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Count site(-indicator)s moving from each band in ``from_period`` to each in ``to_period``.

    Required columns: ``site_col`` (key ``"site_id"``), ``period_col`` (key ``"period"``),
    ``band_col`` (key ``"state_band"``); ``indicator_col`` (key ``"indicator"``) is used to
    match rows when present. Only records present in both periods are counted.

    Returns:
        Square DataFrame: index = band in ``from_period``, columns = band in ``to_period``,
        values = counts (every band in the order appears on both axes).
    """
    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "site_id")
    r_per = resolve_column(period_col, cfg, "period")
    r_band = resolve_column(band_col, cfg, "state_band")
    validate_columns(df, [r_site, r_per, r_band], context="build_grade_transition_matrix")
    r_ind = indicator_col if indicator_col is not None else cfg.columns.get("indicator")
    keys = [r_site] + ([r_ind] if r_ind and r_ind in df.columns else [])

    work = df.dropna(subset=[r_band]).copy()
    work["_p"] = work[r_per].astype(str)
    a = work[work["_p"] == str(from_period)][[*keys, r_band]].rename(columns={r_band: "_from"})
    b = work[work["_p"] == str(to_period)][[*keys, r_band]].rename(columns={r_band: "_to"})
    for name, part in (("from_period", a), ("to_period", b)):
        if part.empty:
            found = sorted(work["_p"].unique().tolist())
            raise ValueError(
                f"build_grade_transition_matrix: no rows for {name}; periods found: {found}."
            )
    merged = a.merge(b, on=keys, how="inner")
    bands = _band_order(pd.concat([merged["_from"], merged["_to"]]).astype(str), band_order, cfg)
    matrix = pd.crosstab(merged["_from"].astype(str), merged["_to"].astype(str))
    matrix = matrix.reindex(index=bands, columns=bands, fill_value=0).astype(int)
    matrix.index.name = f"{from_period}"
    matrix.columns.name = f"{to_period}"
    return matrix


@site_type_filter
def summarise_pass_rate(
    df: pd.DataFrame,
    *,
    group_col: str | None = None,
    band_col: str | None = None,
    pass_values: list[str] | tuple[str, ...] = ("A", "B"),
    filter_col: str | None = None,
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Per group: number of graded sites, number in ``pass_values`` and the % achieving.

    Required columns: ``group_col`` (key ``"zone"``) and ``band_col`` (key
    ``"state_band"``). ``pass_values`` are compared case-insensitively as text. Boolean
    pass columns (One Plan ``SitePasses`` True/False) are read as ``"Pass"`` / ``"Fail"``,
    so ``pass_values=["Pass"]`` works for them.

    When the data-sufficiency column (``filter_col``, key ``"filter_ok"``) is present,
    only rows whose status is in ``count_statuses`` are counted (default
    ``config.result_filter["count_statuses"]``, else Final only). Uncounted Interim rows
    are reported in ``n_interim``. ``flow_limited`` (``"count"`` / ``"interim"`` /
    ``"exclude"``, default ``config.result_filter``) handles results whose flow record
    was insufficient (key ``"flow_ok"``, One Plan ``FlowOK``).

    Returns:
        DataFrame with ``group_col``, ``n``, ``n_pass``, ``pct_pass`` (0–100) and, when
        statuses are known, ``n_interim``.
    """
    from stplot.transform.compliance import counted_statuses
    from stplot.transform.filters import is_pass_fail_like, pass_fail_labels
    from stplot.transform.status import STATUS_EXCLUDED, STATUS_INTERIM, result_status

    cfg = ensure_config(config)
    r_grp = resolve_column(group_col, cfg, "zone")
    r_band = resolve_column(band_col, cfg, "state_band")
    validate_columns(df, [r_grp, r_band], context="summarise_pass_rate")
    r_filter = filter_col or cfg.columns.get("filter_ok")
    work = df.copy()
    if is_pass_fail_like(work[r_band]):
        work[r_band] = pass_fail_labels(work[r_band])
    counted, fl = counted_statuses(count_statuses, flow_limited, cfg)
    status = None
    if r_filter and r_filter in work.columns:
        status = result_status(work, filter_col=r_filter, flow_limited=fl, config=cfg)
        uncounted_interim = (status == STATUS_INTERIM) & ~status.isin(counted)
        interim_n = (
            work.assign(_interim=uncounted_interim & work[r_band].notna())
            .groupby(r_grp, sort=True)["_interim"]
            .sum()
        )
        work = work[status.isin(list(counted))]
    elif fl == "exclude":
        work = work[result_status(work, flow_limited=fl, config=cfg) != STATUS_EXCLUDED]
    good = {str(v).strip().lower() for v in pass_values}
    work = work.dropna(subset=[r_band])
    work["_pass"] = work[r_band].astype(str).str.strip().str.lower().isin(good)
    out = (
        work.groupby(r_grp, sort=True)["_pass"]
        .agg(n="size", n_pass="sum")
        .reset_index()
        .astype({"n_pass": int})
    )
    out["pct_pass"] = (100.0 * out["n_pass"] / out["n"]).round(1)
    if status is not None:
        out["n_interim"] = out[r_grp].map(interim_n).fillna(0).astype(int)
    return out


def build_monitoring_coverage(
    df: pd.DataFrame,
    *,
    site_col: str | None = None,
    indicator_col: str | None = None,
    filter_col: str | None = None,
    full_label: str = "Full",
    preliminary_label: str = "Preliminary",
    missing_label: str = "Missing",
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Classify every site × indicator combination as Full, Preliminary or Missing.

    A combination with a row whose ``filter_col`` (key ``"filter_ok"``) is OK/True is
    Full; one with rows but none OK is Preliminary; one with no row is Missing. Without a
    ``filter_col`` every present combination is Full. Filter to one period first.

    Returns:
        Long DataFrame with ``site_col``, ``indicator_col`` and ``Coverage``.
    """
    from stplot.transform.qa import _is_ok_mask

    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "site_id")
    r_ind = resolve_column(indicator_col, cfg, "indicator")
    validate_columns(df, [r_site, r_ind], context="build_monitoring_coverage")
    r_filter = filter_col if filter_col is not None else cfg.columns.get("filter_ok")

    work = df.dropna(subset=[r_site, r_ind]).copy()
    work["_ok"] = _is_ok_mask(work[r_filter]) if r_filter and r_filter in work.columns else True
    status = (
        work.groupby([r_site, r_ind], sort=False)["_ok"]
        .any()
        .map({True: full_label, False: preliminary_label})
    )
    grid = pd.MultiIndex.from_product(
        [list(dict.fromkeys(work[r_site])), list(dict.fromkeys(work[r_ind]))],
        names=[r_site, r_ind],
    )
    return status.reindex(grid, fill_value=missing_label).rename("Coverage").reset_index()
