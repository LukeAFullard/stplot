"""Display order for groups, indicators, sites and periods.

Plots take the order of their bars, rows, facets and periods from one place:

1. An explicit ``order`` argument passed to the plot.
2. ``config.category_orders[<column name>]``: an order for one specific column.
3. ``config.category_orders[<kind>]`` where kind is ``"groups"`` (zone / subzone / FMU),
   ``"indicators"`` (indicator, attribute and label columns), ``"sites"`` or ``"periods"``.
4. For sites, the numeric ``config.columns["site_order"]`` column if the data has it
   (e.g. One Plan ``Site.Order.in.catchment..Report.``: upstream to downstream).
5. The plot's own default (first appearance, or sorted).

Values listed in the order come first, in that order; values not listed follow in the
default order, so a partial list (e.g. just the FMUs you want first) is enough.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any, Literal

import pandas as pd

from stplot.config import Config, ensure_config

ORDER_KINDS = ("groups", "indicators", "sites", "periods")

# config.columns keys that belong to each kind
_KIND_COLUMN_KEYS: dict[str, tuple[str, ...]] = {
    "groups": ("zone", "subzone", "group", "fmu", "region", "catchment"),
    "indicators": (
        "indicator",
        "attribute",
        "attribute_label",
        "indicator_label",
        "discharge_analyte",
        "discharge_criteria",
        "stats_analyte",
    ),
    "sites": ("site_id", "site_name", "discharge_site", "stats_site"),
    "periods": ("period", "trend_period"),
}


def _norm(v: Any) -> str:
    return " ".join(str(v).split())


def infer_order_kind(col: str | None, config: str | Path | Config | None = None) -> str | None:
    """Return ``"groups"``, ``"indicators"``, ``"sites"`` or ``"periods"`` for a column.

    The kind comes from the ``config.columns`` key that maps to ``col``; returns None if the
    column is not one of those.
    """
    if col is None:
        return None
    cfg = ensure_config(config)
    for kind, keys in _KIND_COLUMN_KEYS.items():
        if any(cfg.columns.get(k) == col for k in keys):
            return kind
    return None


def ordered_levels(
    values: Iterable[Any] | pd.Series,
    *,
    col: str | None = None,
    kind: str | None = None,
    order: list[Any] | None = None,
    default: Literal["appearance", "sorted"] = "appearance",
    data: pd.DataFrame | None = None,
    config: str | Path | Config | None = None,
) -> list[Any]:
    """Return the distinct non-missing ``values`` in display order.

    Args:
        values: Values to order (a column or any iterable); duplicates and NaN are dropped.
        col: Column the values come from; used to find a column-specific order and to
            infer ``kind``.
        kind: ``"groups"``, ``"indicators"``, ``"sites"`` or ``"periods"``. Inferred
            from ``col`` when omitted.
        order: Explicit order (highest precedence). May list only some values.
        default: Order for values not listed: first appearance or sorted.
        data: DataFrame the values come from; needed to sort sites by the
            ``config.columns["site_order"]`` column.
        config: Supplies ``category_orders`` and the column mapping.

    Returns:
        List of the distinct values (original objects, not converted to str).
    """
    cfg = ensure_config(config)
    series = values if isinstance(values, pd.Series) else pd.Series(list(values), dtype=object)
    distinct = list(dict.fromkeys(v for v in series.tolist() if not _is_missing(v)))
    if default == "sorted":
        distinct = sorted(distinct, key=_sort_key)

    if kind is None:
        kind = infer_order_kind(col, cfg)

    wanted = order
    if wanted is None and col is not None and col in cfg.category_orders:
        wanted = cfg.category_orders[col]
    if wanted is None and kind is not None and kind in cfg.category_orders:
        wanted = cfg.category_orders[kind]

    if wanted is None and kind == "sites" and data is not None and col in data.columns:
        rank_col = cfg.columns.get("site_order")
        if rank_col and rank_col in data.columns:
            ranks = pd.to_numeric(data[rank_col], errors="coerce")
            first_rank = ranks.groupby(data[col].map(_norm)).min()
            return sorted(
                distinct,
                key=lambda v: (
                    pd.isna(first_rank.get(_norm(v))),
                    first_rank.get(_norm(v), 0) if pd.notna(first_rank.get(_norm(v))) else 0,
                    distinct.index(v),
                ),
            )

    if not wanted:
        return distinct
    by_name = {_norm(v): v for v in distinct}
    head = [by_name[_norm(w)] for w in wanted if _norm(w) in by_name]
    head_keys = {_norm(v) for v in head}
    return head + [v for v in distinct if _norm(v) not in head_keys]


def _is_missing(v: Any) -> bool:
    try:
        return bool(pd.isna(v))
    except (TypeError, ValueError):
        return False


def _sort_key(v: Any) -> tuple[int, Any]:
    return (0, v) if isinstance(v, (int, float)) and not isinstance(v, bool) else (1, str(v))


def apply_category_orders(
    df: pd.DataFrame,
    columns: list[str] | None = None,
    *,
    default: Literal["appearance", "sorted"] = "sorted",
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Return a copy of ``df`` with group / indicator / site / period columns as ordered
    ``pandas.Categorical`` columns, using :func:`ordered_levels`.

    Useful before your own pandas grouping or plotting so tables follow the configured
    order (``groupby(..., observed=True)`` and ``sort_values`` respect it).

    Args:
        df: Input DataFrame (not mutated).
        columns: Columns to convert. Defaults to every mapped zone, subzone, indicator,
            attribute, site and period column present in ``df``.
        default: Order for values not listed in the config.
        config: Supplies ``category_orders`` and the column mapping.
    """
    cfg = ensure_config(config)
    if columns is None:
        keys = [k for ks in _KIND_COLUMN_KEYS.values() for k in ks]
        columns = list(dict.fromkeys(cfg.columns[k] for k in keys if cfg.columns.get(k)))
    out = df.copy()
    for c in columns:
        if c not in out.columns:
            continue
        levels = ordered_levels(out[c], col=c, default=default, data=out, config=cfg)
        out[c] = pd.Categorical(out[c], categories=levels, ordered=True)
    return out


def reorder_index(
    table: pd.DataFrame | pd.Series,
    *,
    col: str | None = None,
    kind: str | None = None,
    order: list[Any] | None = None,
    default: Literal["appearance", "sorted"] = "sorted",
    data: pd.DataFrame | None = None,
    config: str | Path | Config | None = None,
) -> pd.DataFrame | pd.Series:
    """Reorder the index of a summary table (e.g. a crosstab by group) for display."""
    levels = ordered_levels(
        list(table.index),
        col=col,
        kind=kind,
        order=order,
        default=default,
        data=data,
        config=config,
    )
    return table.reindex(levels)
