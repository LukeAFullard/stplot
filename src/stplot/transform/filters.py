"""Pre-analysis site filtering, splitting, derived reporting labels, and summary tables."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pandas as pd

from stplot.config import (
    Config,
    ensure_config,
    resolve_category_order,
    resolve_column,
    resolve_indicator_direction,
)
from stplot.transform.columns import validate_columns
from stplot.transform.status import STATUS_FINAL, classify_data_status, counts_results

_PASS_TOKENS = {"TRUE", "T", "1", "PASS", "PASSED", "YES", "Y", "MEETS", "COMPLIANT"}
_FAIL_TOKENS = {"FALSE", "F", "0", "FAIL", "FAILED", "NO", "N", "EXCEEDS", "NON-COMPLIANT"}


def _to_pass_bool(value: object) -> object:
    """Map True/False, "PASS"/"FAIL", "TRUE"/"FALSE", 1/0 to a bool (else ``pd.NA``)."""
    if value is None or (not isinstance(value, str) and pd.isna(value)):
        return pd.NA
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (int, float, np.integer, np.floating)):
        # pandas reads a True/False column with blank cells as 1.0 / 0.0.
        return True if value == 1 else False if value == 0 else pd.NA
    token = str(value).strip().upper()
    if token in _PASS_TOKENS:
        return True
    if token in _FAIL_TOKENS:
        return False
    return pd.NA


def is_pass_fail_like(series: pd.Series) -> bool:
    """True if every non-missing value is a pass/fail token (bool, PASS/FAIL, TRUE/FALSE).

    Numeric columns are never treated as pass/fail (0/1 counts stay numbers).
    """
    if pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
        return False
    non_null = series.dropna()
    if non_null.empty:
        return False
    return bool(non_null.map(_to_pass_bool).notna().all())


def as_band_labels(
    df: pd.DataFrame, col: str | None, *, missing_label: str | None = None
) -> pd.DataFrame:
    """Return ``df`` with a boolean-like band column shown as "Pass" / "Fail".

    Used by band-coloured templates so One Plan ``SitePasses`` (True / False, possibly
    blank on Insufficient rows) works like a grade column. ``missing_label`` fills blank
    bands (otherwise they stay missing). Non-pass/fail columns are returned unchanged.
    """
    if not col or col not in df.columns:
        return df
    if is_pass_fail_like(df[col]):
        df = df.copy()
        df[col] = pass_fail_labels(df[col])
    if missing_label is not None and df[col].isna().any():
        df = df.copy()
        df[col] = df[col].astype(object).where(df[col].notna(), missing_label)
    return df


def pass_fail_labels(
    series: pd.Series, *, pass_label: str = "Pass", fail_label: str = "Fail"
) -> pd.Series:
    """Map a boolean-like pass column (``SitePasses`` True/False, ``Grade`` PASS/FAIL)
    to ``pass_label`` / ``fail_label``; other values become missing."""
    mapped = series.map(_to_pass_bool).map({True: pass_label, False: fail_label})
    return mapped.astype(object)


_IMPROVING_CONF = {
    "virtually certain",
    "extremely likely",
    "very likely",
    "likely",
}
_DEGRADING_CONF = {
    "unlikely",
    "very unlikely",
    "extremely unlikely",
    "exceptionally unlikely",
}


def _as_list(value: str | int | Sequence[str | int]) -> list[str | int]:
    if isinstance(value, (str, int)):
        return [value]
    return list(value)


def filter_sites(
    df: pd.DataFrame,
    *,
    site_type: str | Sequence[str] | None = None,
    status: str | Sequence[str] | None = None,
    fmu: str | Sequence[str] | None = None,
    catchment: str | Sequence[str] | None = None,
    zone: str | Sequence[str] | None = None,
    indicator: str | Sequence[str] | None = None,
    attribute: str | Sequence[str] | None = None,
    period: str | int | Sequence[str | int] | None = None,
    valid_only: bool = False,
    site_type_col: str | None = None,
    status_col: str | None = None,
    fmu_col: str | None = None,
    catchment_col: str | None = None,
    zone_col: str | None = None,
    indicator_col: str | None = None,
    attribute_col: str | None = None,
    period_col: str | None = None,
    filter_ok_col: str | None = None,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Filter state or trends results by site type, status, spatial group, indicator, and validity.

    All filter criteria accept either a single value or a sequence of values. Unspecified
    filters are ignored.

    Args:
        df: Input DataFrame (not mutated).
        site_type: Filter by site type (e.g., ``"River"``, ``"Lake"``, ``"Beach"``).
        status: Filter by site status (e.g., ``"RepSite"``, ``"Impact"``).
        fmu: Filter by Freshwater Management Unit (e.g., ``"Manawatu"``).
        catchment: Filter by catchment name.
        zone: Filter by management zone / subzone.
        indicator: Filter by indicator / analyte (e.g., ``"ECOLI"``, ``"DRP"``).
        attribute: Filter by attribute / criteria name (e.g., ``"NOF.DRP.Med"``).
        period: Filter by reporting period (e.g., ``"1990 - 1994"`` or ``5``).
        valid_only: If True, keep only rows passing data-sufficiency checks
            (rows classed ``"Final"`` by :func:`stplot.transform.classify_data_status`:
            ``FilterOK=True``, ``nOK="Final"`` or legacy ``nOK="OK"``).
        site_type_col: Override for ``config.columns["site_type"]``.
        status_col: Override for ``config.columns["site_status"]``.
        fmu_col: Override for ``config.columns["fmu"]``.
        catchment_col: Override for ``config.columns["catchment"]``.
        zone_col: Override for ``config.columns["zone"]``.
        indicator_col: Override for ``config.columns["indicator"]``.
        attribute_col: Override for ``config.columns["attribute"]``.
        period_col: Override for ``config.columns["period"]``.
        filter_ok_col: Override for ``config.columns["filter_ok"]``.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Filtered copy of ``df``.
    """
    cfg = ensure_config(config)
    mask = pd.Series(True, index=df.index)

    criteria: list[tuple[str | int | Sequence[str | int] | None, str | None, str]] = [
        (site_type, site_type_col, "site_type"),
        (status, status_col, "site_status"),
        (fmu, fmu_col, "fmu"),
        (catchment, catchment_col, "catchment"),
        (zone, zone_col, "zone"),
        (indicator, indicator_col, "indicator"),
        (attribute, attribute_col, "attribute"),
        (period, period_col, "period"),
    ]

    for value, col_override, key in criteria:
        if value is not None:
            col = resolve_column(col_override, cfg, key)
            validate_columns(df, [col], context="filter_sites")
            mask &= df[col].isin(_as_list(value))

    if valid_only:
        ok_col = resolve_column(filter_ok_col, cfg, "filter_ok")
        validate_columns(df, [ok_col], context="filter_sites(valid_only)")
        mask &= classify_data_status(df[ok_col], config=cfg) == STATUS_FINAL

    return df.loc[mask].copy()


def split_by_site_group(
    df: pd.DataFrame,
    *,
    col: str | None = None,
    col_key: str = "site_status",
    dropna: bool = True,
    config: str | Path | Config | None = None,
) -> dict[str, pd.DataFrame]:
    """Split a results DataFrame into a dict of DataFrames keyed by site group.

    Useful for separating ``RepSite`` vs ``Impact`` or ``River`` vs ``Lake`` vs ``Beach``.

    Args:
        df: Input DataFrame (not mutated).
        col: Explicit grouping column override. Defaults to ``config.columns[col_key]``.
        col_key: Config column key (e.g., ``"site_status"`` or ``"site_type"``).
        dropna: If True, exclude rows with missing group values.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Dictionary mapping group labels (as strings) to copied DataFrames.
    """
    cfg = ensure_config(config)
    group_col = resolve_column(col, cfg, col_key)
    validate_columns(df, [group_col], context="split_by_site_group")

    result: dict[str, pd.DataFrame] = {}
    for key, sub_df in df.groupby(group_col, dropna=dropna, observed=False):
        result[str(key)] = sub_df.copy()
    return result


def derive_pass_fail(
    df: pd.DataFrame,
    *,
    passes_col: str | None = None,
    ok_col: str | None = None,
    out_col: str = "ComplianceResult",
    pass_label: str = "Pass",
    fail_label: str = "Fail",
    include_insufficient: bool = True,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Derive human-readable Pass/Fail compliance labels from One Plan results.

    Combines boolean ``SitePasses`` with data-sufficiency flags (``nOK``) so rows with
    insufficient data are explicitly labelled rather than misclassified as Pass/Fail.

    Args:
        df: Input One Plan DataFrame (not mutated).
        passes_col: Boolean pass/fail column. Defaults to ``config.columns["state_band"]``.
        ok_col: Data sufficiency column. Defaults to ``config.columns["filter_ok"]``.
        out_col: Name of the output label column.
        pass_label: Label for passing sites (default ``"Pass"``).
        fail_label: Label for failing sites (default ``"Fail"``).
        include_insufficient: If True, non-Final rows keep their raw ``ok_col`` value
            (e.g. ``"Interim"``, ``"Insufficient data"``); if False, they become ``pd.NA``
            so only Final results are counted.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Copy of ``df`` with ``out_col`` added.
    """
    cfg = ensure_config(config)
    p_col = resolve_column(passes_col, cfg, "state_band")
    validate_columns(df, [p_col], context="derive_pass_fail")

    out = df.copy()
    labels = out[p_col].map(_to_pass_bool).map({True: pass_label, False: fail_label})
    labels = labels.astype("object")

    resolved_ok = resolve_column(ok_col, cfg, "filter_ok")
    if resolved_ok in out.columns:
        ok_series = out[resolved_ok]
        not_ok_mask = classify_data_status(ok_series, config=cfg) != STATUS_FINAL
        if include_insufficient:
            labels = labels.where(~not_ok_mask, ok_series.astype(str))
        else:
            labels = labels.where(~not_ok_mask, pd.NA)

    out[out_col] = labels
    return out


def derive_trend_direction_3level(
    df: pd.DataFrame,
    *,
    confidence_col: str | None = None,
    category_col: str | None = None,
    indicator_col: str | None = None,
    indicator: str | None = None,
    indicator_directions: dict[str, str] | None = None,
    out_col: str = "TrendSummary",
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Collapse IPCC/LWP 9-band trend likelihoods into 3-level Improving/Indeterminate/Degrading.

    - For pre-oriented LWP labels (e.g., ``"Very likely improving"``, ``"Likely"``):
      ``Virtually certain``–``Likely`` -> ``"Improving"``; ``As likely as not`` ->
      ``"Indeterminate"``; ``Unlikely``–``Exceptionally unlikely`` -> ``"Degrading"``.
    - For raw directional labels (``"... increasing"`` / ``"... decreasing"``):
      uses ``indicator_directions`` (explicit dict > ``config.indicator_directions`` >
      ``"lower_is_better"``) so increasing Clarity/MCI maps to ``"Improving"`` while
      increasing DRP/E. coli maps to ``"Degrading"``.

    Args:
        df: Input trends DataFrame (not mutated).
        confidence_col: Column containing IPCC likelihood labels (defaults to
            ``config.columns["trend_confidence"]``).
        category_col: Optional fallback column (e.g., ``Improving_Confidence``) used if
            ``confidence_col`` is absent.
        indicator_col: Optional indicator column (defaults to ``config.columns["indicator"]``
            when present in ``df``) used to resolve per-row polarity.
        indicator: Optional single indicator name override when ``df`` has no indicator column.
        indicator_directions: Optional per-call mapping overriding ``config.indicator_directions``
            (e.g., ``{"MY_METRIC": "higher_is_better"}``).
        out_col: Output column name (default ``"TrendSummary"``).
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Copy of ``df`` with ``out_col`` added.
    """
    cfg = ensure_config(config)
    conf = resolve_column(confidence_col, cfg, "trend_confidence")
    cat = resolve_column(category_col, cfg, "trend_category")
    r_ind = indicator_col if indicator_col is not None else cfg.columns.get("indicator")

    source_col = conf if conf in df.columns else cat
    validate_columns(df, [source_col], context="derive_trend_direction_3level")

    def _classify(val: object, ind_name: str | None) -> str:
        if pd.isna(val):
            return "Not Analysed"
        text = str(val).strip().lower()
        if text in {"improving", "degrading", "indeterminate"}:
            return text.capitalize()

        # Detect raw increasing/decreasing polarity suffixes
        raw_dir: str | None = None
        if text == "increasing" or text.endswith(" increasing"):
            raw_dir = "increasing"
            text = text[: -len("increasing")].strip()
        elif text == "decreasing" or text.endswith(" decreasing"):
            raw_dir = "decreasing"
            text = text[: -len("decreasing")].strip()
        elif text.endswith(" improving"):
            text = text[: -len(" improving")].strip()
        elif text.endswith(" degrading"):
            text = text[: -len(" degrading")].strip()
            # "Likely degrading" -> Degrading; "Unlikely degrading" -> Improving
            if text in _IMPROVING_CONF:
                return "Degrading"
            if text in _DEGRADING_CONF:
                return "Improving"
            if text == "as likely as not":
                return "Indeterminate"
            return "Not Analysed"

        if text in {"as likely as not", "indeterminate"}:
            return "Indeterminate"

        if raw_dir is not None:
            direction = resolve_indicator_direction(
                ind_name,
                cfg,
                overrides=indicator_directions,
            )
            higher_good = direction == "higher_is_better"
            is_inc = raw_dir == "increasing"
            positive_means_improving = is_inc == higher_good
            if text == "" or text in _IMPROVING_CONF:
                return "Improving" if positive_means_improving else "Degrading"
            if text in _DEGRADING_CONF:
                return "Degrading" if positive_means_improving else "Improving"
            return "Not Analysed"

        if text in _IMPROVING_CONF:
            return "Improving"
        if text in _DEGRADING_CONF:
            return "Degrading"
        return "Not Analysed"

    out = df.copy()
    has_ind_col = r_ind is not None and r_ind in out.columns
    if has_ind_col:
        out[out_col] = [
            _classify(v, str(i) if pd.notna(i) else indicator)
            for v, i in zip(out[source_col], out[r_ind], strict=True)
        ]
    else:
        out[out_col] = [_classify(v, indicator) for v in out[source_col]]
    return out


@counts_results
def build_fmu_vs_region_table(
    df: pd.DataFrame,
    *,
    fmu: str,
    fmu_col: str | None = None,
    category_col: str | None = None,
    category_key: str = "state_band",
    order: list[str] | None = None,
    order_key: str = "state_bands",
    fmu_label: str | None = None,
    region_label: str = "Whole Region",
    decimals: int = 1,
    include_empty_categories: bool = False,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Build a 2-row summary table comparing an FMU against the Whole Region as ``"% (n)"``.

    Args:
        df: Input results DataFrame (pre-filtered for the desired indicator/period).
        fmu: Name of the target FMU in ``fmu_col``.
        fmu_col: FMU column override. Defaults to ``config.columns["fmu"]``.
        category_col: Category column override. Defaults to ``config.columns[category_key]``.
        category_key: Config column key when ``category_col`` is None (e.g., ``"state_band"``
            or ``"trend_direction"``).
        order: Explicit display order for columns. Defaults to
            ``config.category_orders[order_key]``.
        order_key: Config category order key when ``order`` is None.
        fmu_label: Display label for the FMU row. Defaults to ``f"{fmu} FMU"``.
        region_label: Display label for the whole-region row.
        decimals: Number of decimal places for percentages (e.g., ``1`` -> ``"7.5% (4)"``).
        include_empty_categories: If True, keep all categories in ``order`` even if count is 0.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        DataFrame with two rows (``fmu_label`` and ``region_label``) and columns for each
        category, formatted as ``"XX.X% (n)"``.
    """
    cfg = ensure_config(config)
    resolved_fmu = resolve_column(fmu_col, cfg, "fmu")
    resolved_cat = resolve_column(category_col, cfg, category_key)
    validate_columns(df, [resolved_fmu, resolved_cat], context="build_fmu_vs_region_table")

    categories = resolve_category_order(order, cfg, order_key)
    if not include_empty_categories:
        present = set(df[resolved_cat].dropna().astype(str).unique())
        active = [c for c in categories if c in present]
        if active:
            categories = active

    fmu_df = df[df[resolved_fmu] == fmu]

    def _format_row(sub: pd.DataFrame) -> dict[str, str]:
        counts = sub[resolved_cat].astype(str).value_counts()
        total = int(sum(counts.get(c, 0) for c in categories))
        row: dict[str, str] = {}
        for c in categories:
            n = int(counts.get(c, 0))
            pct = (100.0 * n / total) if total > 0 else 0.0
            row[c] = f"{pct:.{decimals}f}% ({n})"
        return row

    row_label = fmu_label if fmu_label is not None else f"{fmu} FMU"
    return pd.DataFrame.from_dict(
        {
            row_label: _format_row(fmu_df),
            region_label: _format_row(df),
        },
        orient="index",
    )


_TREND_3LEVEL = ("Improving", "Indeterminate", "Degrading")


def resolve_trend_direction_column(
    df: pd.DataFrame,
    *,
    direction_col: str | None,
    auto_derive_direction: bool,
    config: Config,
    context: str,
    out_col: str = "_stplot_trend_dir",
) -> tuple[pd.DataFrame, str]:
    """Return ``(df, column)`` holding 3-level Improving/Indeterminate/Degrading labels.

    Shared by trend plots. An explicit ``direction_col`` is used as-is when it already holds
    3-level labels; when it holds raw IPCC/LWP likelihood labels (e.g. ``"Very likely
    improving"``) and ``auto_derive_direction`` is True, it is collapsed via
    :func:`derive_trend_direction_3level`. Without ``direction_col`` the configured
    ``trend_confidence`` / ``trend_category`` columns are derived, falling back to
    ``config.columns["trend_direction"]``.
    """
    if direction_col is not None:
        validate_columns(df, [direction_col], context=context)
        labels = df[direction_col].dropna().astype(str).str.strip()
        already_3level = labels.isin(_TREND_3LEVEL).mean() >= 0.5 if len(labels) else True
        if already_3level or not auto_derive_direction:
            return df, direction_col
        derived = derive_trend_direction_3level(
            df, confidence_col=direction_col, out_col=out_col, config=config
        )
        return derived, out_col
    if auto_derive_direction and (
        config.columns.get("trend_confidence") in df.columns
        or config.columns.get("trend_category") in df.columns
    ):
        return derive_trend_direction_3level(df, out_col=out_col, config=config), out_col
    resolved = resolve_column(None, config, "trend_direction")
    validate_columns(df, [resolved], context=context)
    return df, resolved
