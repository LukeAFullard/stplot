"""Display order for groups, indicators, sites and periods.

Plots take the order of their bars, rows, facets and periods from one place:

1. An explicit ``order`` argument passed to the plot.
2. ``config.category_orders[<column name>]``: an order for one specific column.
3. ``config.category_orders[<kind>]`` where kind is ``"groups"`` (zone / subzone / FMU),
   ``"indicators"`` (indicator, attribute and label columns), ``"sites"`` or ``"periods"``.
4. For sites, the numeric ``config.columns["site_order"]`` column if the data has it
   (e.g. One Plan ``Site.Order.in.catchment..Report.``: upstream to downstream). Ranks
   restart in each catchment, so sites are sorted by catchment (``category_orders`` for
   the catchment column or groups, else alphabetical), then by rank.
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
        rank_col = cfg.columns.get("site_order") or "SiteOrder"
        if rank_col and rank_col in data.columns:
            ranks = pd.to_numeric(data[rank_col], errors="coerce")
            if ranks.notna().any():
                site_key = data[col].map(_norm)
                first_rank = ranks.groupby(site_key).min()
                # Ranks restart in each catchment ("order in catchment"), so sort by
                # catchment first (configured group order, else sorted), then rank.
                cat_col = cfg.columns.get("catchment")
                cat_pos: dict[str, int] = {}
                if cat_col and cat_col in data.columns and cat_col != col:
                    site_cat = data[cat_col].groupby(site_key).first()
                    cats = ordered_levels(
                        site_cat.dropna().astype(str),
                        col=cat_col,
                        kind="groups",
                        default="sorted",
                        config=cfg,
                    )
                    pos = {c: i for i, c in enumerate(cats)}
                    cat_pos = {k: pos.get(str(v), len(pos)) for k, v in site_cat.items()}

                def _key(v: Any) -> tuple[bool, int, float, int]:
                    k = _norm(v)
                    r = first_rank.get(k)
                    missing = r is None or pd.isna(r)
                    return (
                        missing,
                        cat_pos.get(k, 0),
                        0.0 if missing else float(r),
                        distinct.index(v),
                    )

                return sorted(distinct, key=_key)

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


def site_order_template(
    df: pd.DataFrame,
    *,
    site_col: str | None = None,
    group_cols: list[str] | None = None,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """One row per site, in the current display order, for filling in an upstream-to-
    downstream order (e.g. in Excel) and loading back with :func:`apply_site_order`.

    Columns: ``site_col``, the ``group_cols`` (default: the mapped catchment and FMU
    columns when present) and ``SiteOrder`` (current position, 1 = first).
    """
    from stplot.config import resolve_column

    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "site_id")
    if r_site not in df.columns:
        raise KeyError(f"site_order_template: site column {r_site!r} not in the data.")
    if group_cols is None:
        group_cols = [cfg.columns.get("catchment"), cfg.columns.get("zone")]
    groups = [c for c in dict.fromkeys(group_cols) if c and c in df.columns and c != r_site]
    sites = ordered_levels(
        df[r_site].dropna().astype(str), col=r_site, kind="sites", data=df, config=cfg
    )
    first = df.assign(_s=df[r_site].astype(str)).groupby("_s")[groups].first() if groups else None
    out = pd.DataFrame({r_site: sites})
    for g in groups:
        out[g] = out[r_site].map(first[g])
    out["SiteOrder"] = range(1, len(out) + 1)
    return out


def apply_site_order(
    df: pd.DataFrame,
    lookup: pd.DataFrame | str | Path | list[str] | dict[str, float],
    *,
    site_col: str | None = None,
    lookup_site_col: str | None = None,
    lookup_order_col: str = "SiteOrder",
    target_col: str | None = None,
    on_missing: Literal["keep", "warn", "raise"] = "warn",
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Attach an upstream-to-downstream site order to ``df`` (returns a copy).

    The order is written to ``target_col`` (default ``config.columns["site_order"]``, the
    column every plot reads; One Plan ``Site.Order.in.catchment..Report.``), filling it
    where the lookup has a value and keeping existing values elsewhere. Site names match
    ignoring repeated or surrounding spaces.

    Args:
        df: Results (not mutated).
        lookup: Site order as a DataFrame or CSV / Excel path (site column plus
            ``lookup_order_col``, e.g. from :func:`site_order_template`), a list of sites in
            order, or ``{site: rank}``.
        site_col: Site column in ``df`` (config key ``"site_id"``).
        lookup_site_col: Site column in a lookup table (default: same name as ``site_col``,
            else its first column).
        lookup_order_col: Rank column in a lookup table.
        target_col: Column to write (default ``config.columns["site_order"]`` or
            ``"SiteOrder"``).
        on_missing: What to do about sites in ``df`` with no order: ``"keep"`` silently,
            ``"warn"`` (default) or ``"raise"``.

    Returns:
        Copy of ``df`` with ``target_col`` set.
    """
    import warnings

    from stplot.config import resolve_column

    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "site_id")
    if r_site not in df.columns:
        raise KeyError(f"apply_site_order: site column {r_site!r} not in the data.")
    if on_missing not in ("keep", "warn", "raise"):
        raise ValueError("apply_site_order: on_missing must be 'keep', 'warn' or 'raise'.")
    target = target_col or cfg.columns.get("site_order") or "SiteOrder"

    if isinstance(lookup, (str, Path)):
        p = Path(lookup)
        if not p.exists():
            raise FileNotFoundError(f"Site order file not found: {p}")
        from stplot.io.tabular import read_results

        lookup = read_results(p)
    if isinstance(lookup, pd.DataFrame):
        s_col = lookup_site_col or (r_site if r_site in lookup.columns else lookup.columns[0])
        if s_col not in lookup.columns or lookup_order_col not in lookup.columns:
            raise KeyError(
                f"apply_site_order: lookup needs columns {s_col!r} and {lookup_order_col!r} "
                f"(has {list(lookup.columns)})."
            )
        ranks = dict(
            zip(
                lookup[s_col].map(_norm),
                pd.to_numeric(lookup[lookup_order_col], errors="coerce"),
                strict=True,
            )
        )
    elif isinstance(lookup, dict):
        ranks = {_norm(k): float(v) for k, v in lookup.items()}
    else:
        ranks = {_norm(s): float(i) for i, s in enumerate(lookup, start=1)}
    ranks = {k: v for k, v in ranks.items() if pd.notna(v)}

    out = df.copy()
    new = out[r_site].map(lambda s: ranks.get(_norm(s)) if pd.notna(s) else None)
    new = pd.to_numeric(new, errors="coerce")
    old = pd.to_numeric(out[target], errors="coerce") if target in out.columns else None
    out[target] = new if old is None else new.where(new.notna(), old)
    unmatched = sorted(out.loc[out[target].isna(), r_site].dropna().astype(str).unique())
    if unmatched and on_missing != "keep":
        msg = (
            f"apply_site_order: {len(unmatched)} site(s) have no order, e.g. "
            f"{unmatched[:5]}; they are listed after the ordered sites."
        )
        if on_missing == "raise":
            raise ValueError(msg)
        warnings.warn(msg, stacklevel=2)
    return out
