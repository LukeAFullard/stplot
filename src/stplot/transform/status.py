"""Data-sufficiency status: one vocabulary for Final / Interim / Insufficient results.

Result files label data sufficiency differently: LAWA uses a boolean ``FilterOK``, older
Horizons One Plan outputs use ``nOK = "OK" / "Insufficient data" / "Insufficient FLOW
data"`` and newer ones ``nOK = "Final" / "Interim" / "Insufficient"``. Every module maps
these raw values to three canonical classes through :func:`classify_data_status`, driven
by ``config.status_values``:

- ``"Final"``: full results, counted in compliance / grade summaries.
- ``"Interim"``: preliminary results, shown but flagged (e.g. hollow markers).
- ``"Insufficient"``: not enough data; never counted as a pass or fail.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from stplot.config import Config, ensure_config, resolve_column
from stplot.transform.columns import validate_columns

STATUS_FINAL = "Final"
STATUS_INTERIM = "Interim"
STATUS_INSUFFICIENT = "Insufficient"
DATA_STATUS_LEVELS = [STATUS_FINAL, STATUS_INTERIM, STATUS_INSUFFICIENT]

_BUILTIN_STATUS_VALUES: dict[str, list[str]] = {
    "final": ["Final", "OK", "TRUE", "T", "1", "YES", "VALID", "PASS"],
    "interim": ["Interim", "Preliminary", "Provisional"],
    "insufficient": [
        "Insufficient",
        "Insufficient data",
        "Insufficient FLOW data",
        "FALSE",
        "F",
        "0",
        "NO",
    ],
}
_CLASS_LABEL = {
    "final": STATUS_FINAL,
    "interim": STATUS_INTERIM,
    "insufficient": STATUS_INSUFFICIENT,
}


def _norm(value: Any) -> str:
    return " ".join(str(value).split()).upper()


def status_lookup(config: str | Path | Config | None = None) -> dict[str, str]:
    """Return ``{normalised raw value: canonical class}`` from ``config.status_values``.

    Built-in values are used for any class the config does not define.
    """
    cfg = ensure_config(config)
    lookup: dict[str, str] = {}
    for key, label in _CLASS_LABEL.items():
        for raw in cfg.status_values.get(key) or _BUILTIN_STATUS_VALUES[key]:
            lookup.setdefault(_norm(raw), label)
    return lookup


def classify_data_status(
    series: pd.Series,
    *,
    ok_values: list[Any] | tuple[Any, ...] | None = None,
    unknown: str = STATUS_INSUFFICIENT,
    config: str | Path | Config | None = None,
) -> pd.Series:
    """Map raw data-sufficiency values to ``"Final"`` / ``"Interim"`` / ``"Insufficient"``.

    Matching is case- and whitespace-insensitive. Booleans map ``True`` -> Final and
    ``False`` -> Insufficient. Missing values and unrecognised labels map to ``unknown``
    (``"Insufficient"`` by default, so they are never counted); use
    :func:`audit_status_vocabulary` to find unrecognised labels.

    Args:
        series: Raw status column (e.g. ``nOK``, ``FilterOK``, ``sample_flag``).
        ok_values: Legacy override: values treated as Final; everything else is
            Insufficient.
        unknown: Class for missing / unrecognised values.
        config: Supplies ``status_values``.

    Returns:
        Series of canonical class labels aligned with ``series``.
    """
    if ok_values is not None:
        ok = {_norm(v) for v in ok_values}
        is_ok = series.notna() & series.map(_norm).isin(ok)
        return pd.Series(
            [STATUS_FINAL if v else STATUS_INSUFFICIENT for v in is_ok], index=series.index
        )
    lookup = status_lookup(config)
    return series.map(lambda v: unknown if pd.isna(v) else lookup.get(_norm(v), unknown)).astype(
        object
    )


def add_data_status(
    df: pd.DataFrame,
    *,
    filter_col: str | None = None,
    out_col: str = "DataStatus",
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Return a copy of ``df`` with a canonical ``out_col`` (Final / Interim / Insufficient).

    Required columns (config keys): ``filter_col`` (``"filter_ok"``).
    """
    cfg = ensure_config(config)
    r_filter = resolve_column(filter_col, cfg, "filter_ok")
    validate_columns(df, [r_filter], context="add_data_status")
    out = df.copy()
    out[out_col] = classify_data_status(out[r_filter], config=cfg)
    return out


def split_by_data_status(
    df: pd.DataFrame,
    *,
    filter_col: str | None = None,
    config: str | Path | Config | None = None,
) -> dict[str, pd.DataFrame]:
    """Split ``df`` into ``{"Final": ..., "Interim": ..., "Insufficient": ...}`` copies.

    Required columns (config keys): ``filter_col`` (``"filter_ok"``).
    """
    cfg = ensure_config(config)
    r_filter = resolve_column(filter_col, cfg, "filter_ok")
    validate_columns(df, [r_filter], context="split_by_data_status")
    status = classify_data_status(df[r_filter], config=cfg)
    return {lvl: df.loc[status == lvl].copy().reset_index(drop=True) for lvl in DATA_STATUS_LEVELS}


def mask_insufficient_results(
    df: pd.DataFrame,
    *,
    result_cols: list[str] | None = None,
    filter_col: str | None = None,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Blank out results on Insufficient rows so they can never count as a pass or fail.

    Some result files still compute ``SitePasses`` (or a grade) for rows without enough
    samples. This sets ``result_cols`` (default: the ``state_band`` column) to missing on
    rows classed as Insufficient, keeping the rows themselves for sufficiency tables.

    Required columns (config keys): ``filter_col`` (``"filter_ok"``), ``state_band``.
    """
    cfg = ensure_config(config)
    r_filter = resolve_column(filter_col, cfg, "filter_ok")
    cols = result_cols or [resolve_column(None, cfg, "state_band")]
    validate_columns(df, [r_filter, *cols], context="mask_insufficient_results")
    out = df.copy()
    insufficient = classify_data_status(out[r_filter], config=cfg) == STATUS_INSUFFICIENT
    for c in cols:
        out[c] = out[c].astype(object).where(~insufficient, pd.NA)
    return out


def audit_status_vocabulary(
    frames: dict[str, pd.DataFrame],
    *,
    filter_cols: dict[str, str] | None = None,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Tabulate the data-status labels used by each sheet / table and how they classify.

    Flags labels the config does not recognise and sheets that mix vocabularies (e.g.
    ``"OK"`` on the discharge sheet but ``"Final"`` on the main sheet).

    Args:
        frames: ``{name: DataFrame}``, e.g. one entry per Excel sheet.
        filter_cols: Per-frame status column; frames not listed use the config
            ``filter_ok`` column, then ``"sample_flag"`` if present.

    Returns:
        DataFrame with ``Table``, ``Column``, ``Value``, ``Rows``, ``Class``,
        ``Recognised`` and ``Vocabulary`` (``"Final/Interim"`` or ``"OK"`` style).
    """
    cfg = ensure_config(config)
    lookup = status_lookup(cfg)
    rows: list[dict[str, Any]] = []
    for name, frame in frames.items():
        col = (filter_cols or {}).get(name)
        if col is None:
            for cand in (cfg.columns.get("filter_ok"), "sample_flag", "nOK", "FilterOK"):
                if cand and cand in frame.columns:
                    col = cand
                    break
        if col is None or col not in frame.columns:
            continue
        for value, n in frame[col].astype(object).fillna("<missing>").value_counts().items():
            known = _norm(value) in lookup
            rows.append(
                {
                    "Table": name,
                    "Column": col,
                    "Value": value,
                    "Rows": int(n),
                    "Class": lookup.get(_norm(value), "Unrecognised"),
                    "Recognised": known,
                }
            )
    out = pd.DataFrame(rows, columns=["Table", "Column", "Value", "Rows", "Class", "Recognised"])
    if out.empty:
        out["Vocabulary"] = []
        return out
    norm = out["Value"].map(_norm)
    style = pd.Series("other", index=out.index)
    style[norm.isin({"FINAL", "INTERIM", "INSUFFICIENT"})] = "Final/Interim"
    style[norm.isin({"OK", "INSUFFICIENT DATA", "INSUFFICIENT FLOW DATA"})] = "OK/Insufficient data"
    style[norm.isin({"TRUE", "FALSE"})] = "boolean"
    out["Vocabulary"] = style
    return out
