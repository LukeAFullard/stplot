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

from contextvars import ContextVar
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


# ---------------------------------------------------------------------------
# Result selection: which results count as met / not met
# ---------------------------------------------------------------------------
STATUS_EXCLUDED = "Excluded"
FLOW_LIMITED_OPTIONS = ("count", "interim", "exclude")


def _canonical_statuses(values: Any) -> tuple[str, ...]:
    if isinstance(values, str):
        values = [values]
    lookup = {s.lower(): s for s in DATA_STATUS_LEVELS}
    out = []
    for v in values:
        key = str(v).strip().lower()
        if key not in lookup:
            raise ValueError(
                f"count_statuses: unknown status {v!r}; use any of {DATA_STATUS_LEVELS}."
            )
        out.append(lookup[key])
    return tuple(dict.fromkeys(out))


def resolve_result_selection(
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    config: str | Path | Config | None = None,
) -> tuple[tuple[str, ...] | None, str]:
    """Resolve which results count: explicit arguments > ``config.result_filter`` > all.

    Args:
        count_statuses: Statuses counted as met / not met, any of ``"Final"``,
            ``"Interim"``, ``"Insufficient"``. ``None`` falls back to
            ``config.result_filter["count_statuses"]``; if that is unset every result counts.
        flow_limited: What to do with results whose flow record was insufficient
            (``config.columns["flow_ok"]`` False, e.g. One Plan ``FlowOK``): ``"count"``
            (keep their status), ``"interim"`` (a Final result becomes Interim) or
            ``"exclude"`` (left out). Default ``config.result_filter["flow_limited"]`` or
            ``"count"``.

    Returns:
        ``(count_statuses or None, flow_limited)``.
    """
    cfg = ensure_config(config)
    rf = cfg.result_filter or {}
    cs = count_statuses if count_statuses is not None else rf.get("count_statuses")
    fl = flow_limited if flow_limited is not None else rf.get("flow_limited") or "count"
    fl = str(fl).strip().lower()
    if fl not in FLOW_LIMITED_OPTIONS:
        raise ValueError(f"flow_limited must be one of {FLOW_LIMITED_OPTIONS}, not {fl!r}.")
    return (_canonical_statuses(cs) if cs else None), fl


def flow_limited_mask(
    df: pd.DataFrame,
    *,
    flow_col: str | None = None,
    config: str | Path | Config | None = None,
) -> pd.Series:
    """True where a result's flow record was insufficient (``flow_col`` is False).

    ``flow_col`` defaults to ``config.columns["flow_ok"]`` (One Plan ``FlowOK``); without
    that column every row is False.
    """
    from stplot.transform.filters import _to_pass_bool

    cfg = ensure_config(config)
    col = flow_col or cfg.columns.get("flow_ok")
    if not col or col not in df.columns:
        return pd.Series(False, index=df.index)
    return df[col].map(lambda v: _to_pass_bool(v) is False).astype(bool)


def result_status(
    df: pd.DataFrame,
    *,
    filter_col: str | None = None,
    flow_col: str | None = None,
    flow_limited: str | None = None,
    config: str | Path | Config | None = None,
) -> pd.Series:
    """Each row's status after the flow rule: Final / Interim / Insufficient / Excluded.

    The status comes from ``filter_col`` (config key ``"filter_ok"``, e.g. One Plan
    ``nOK``) via :func:`classify_data_status`; rows are Final when the column is absent.
    ``flow_limited`` (see :func:`resolve_result_selection`) then downgrades or excludes
    results with an insufficient flow record.
    """
    cfg = ensure_config(config)
    _, fl = resolve_result_selection(None, flow_limited, cfg)
    col = filter_col or cfg.columns.get("filter_ok")
    if col and col in df.columns:
        status = classify_data_status(df[col], config=cfg).astype(object)
        status.index = df.index
    else:
        status = pd.Series(STATUS_FINAL, index=df.index, dtype=object)
    limited = flow_limited_mask(df, flow_col=flow_col, config=cfg)
    if fl == "interim":
        status = status.where(~(limited & (status == STATUS_FINAL)), STATUS_INTERIM)
    elif fl == "exclude":
        status = status.where(~limited, STATUS_EXCLUDED)
    return status


def select_results(
    df: pd.DataFrame,
    *,
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    filter_col: str | None = None,
    flow_col: str | None = None,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Keep only the results that count, so every chart and table uses the same set.

    Rows are kept when their status (after the flow rule, see :func:`result_status`) is in
    ``count_statuses``. Both settings default to ``config.result_filter``; the One Plan
    preset counts Final results only, and the default (NPS-FM) preset counts everything.
    The data is returned unchanged when there is nothing to filter on.

    Examples::

        select_results(df, config="horizons_one_plan")              # Final only
        select_results(df, count_statuses=["Final", "Interim"], config=cfg)
        select_results(df, flow_limited="exclude", config=cfg)        # drop FlowOK False

    Every general chart and table also takes ``count_statuses=`` / ``flow_limited=``.

    Returns:
        Filtered copy of ``df`` (or ``df`` itself when nothing is filtered).
    """
    cfg = ensure_config(config)
    cs, fl = resolve_result_selection(count_statuses, flow_limited, cfg)
    col = filter_col or cfg.columns.get("filter_ok")
    has_status = bool(col and col in df.columns)
    has_flow = bool(flow_limited_mask(df, flow_col=flow_col, config=cfg).any())
    if (cs is None or not has_status) and (fl == "count" or not has_flow):
        return df
    status = result_status(df, filter_col=col, flow_col=flow_col, flow_limited=fl, config=cfg)
    keep = status != STATUS_EXCLUDED
    if cs is not None and has_status:
        keep &= status.isin(cs)
    return df[keep.to_numpy()].copy()


def describe_result_selection(
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    config: str | Path | Config | None = None,
    *,
    df: pd.DataFrame | None = None,
    flow_note: bool = True,
) -> str:
    """Short text for captions, e.g. ``"Final results; flow-limited results excluded"``.

    With ``df``, statuses or flow rules that the data cannot apply are left out.
    ``flow_note=False`` leaves out the flow rule, so the text can sit inside a sentence
    ("62% of 125 Final and Interim results met ..."); give the rule separately with
    :func:`describe_flow_rule`.
    """
    cfg = ensure_config(config)
    cs, fl = resolve_result_selection(count_statuses, flow_limited, cfg)
    status_col = cfg.columns.get("filter_ok")
    if df is not None and not (status_col and status_col in df.columns):
        cs = None
    if cs is None:
        text = "All results"
    elif len(cs) == 1:
        text = f"{cs[0]} results"
    else:
        text = ", ".join(cs[:-1]) + f" and {cs[-1]} results"
    has_flow = df is None or bool(flow_limited_mask(df, config=cfg).any())
    if not flow_note:
        return text
    if has_flow and fl == "exclude":
        text += "; results with an insufficient flow record excluded"
    elif has_flow and fl == "interim":
        text += "; Final results with an insufficient flow record treated as Interim"
    return text


def describe_flow_rule(
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    config: str | Path | Config | None = None,
    *,
    df: pd.DataFrame | None = None,
) -> str:
    """One sentence on how results with an insufficient flow record are treated, e.g.
    ``"Final results with insufficient flow data are counted as Interim."``.

    Empty when they keep their status (``flow_limited="count"``) or, with ``df``, when no
    result has an insufficient flow record.
    """
    cfg = ensure_config(config)
    cs, fl = resolve_result_selection(count_statuses, flow_limited, cfg)
    if df is not None and not bool(flow_limited_mask(df, config=cfg).any()):
        return ""
    if fl == "exclude":
        return "Results with insufficient flow data are left out."
    if fl == "interim":
        if cs is None or STATUS_INTERIM in cs:
            return "Final results with insufficient flow data are counted as Interim."
        return "Final results with insufficient flow data are treated as Interim, so not counted."
    return ""


def select_site_types(
    df: pd.DataFrame,
    site_types: str | list[str] | tuple[str, ...] | None = None,
    *,
    chart: str | None = None,
    site_type_col: str | None = None,
    config: str | Path | Config | None = None,
    context: str = "select_site_types",
) -> pd.DataFrame:
    """Keep only rows of the given site types (River, Lake, Estuary, Beach, ...).

    Some charts only make sense for some kinds of site (an upstream-to-downstream profile
    for rivers, say). ``site_types`` takes one type or a list, matched case-insensitively
    against ``config.columns["site_type"]``; ``"all"`` or an empty list keeps every row.
    When ``site_types`` is None the default comes from ``config.chart_site_types``: the
    entry for ``chart`` (a function name), else its ``"default"`` entry, else no filter.
    A default from the config is skipped when the data has no site-type column; an
    explicit ``site_types`` on such data raises ``ValueError``.

    Returns:
        Filtered copy of ``df`` (``df`` itself when nothing is filtered).
    """
    cfg = ensure_config(config)
    explicit = site_types is not None
    if not explicit:
        table = getattr(cfg, "chart_site_types", {}) or {}
        site_types = table.get(chart) if chart and chart in table else table.get("default")
    if site_types is None:
        return df
    wanted = [site_types] if isinstance(site_types, str) else list(site_types)
    wanted = [str(w).strip() for w in wanted if str(w).strip()]
    if not wanted or any(w.lower() == "all" for w in wanted):
        return df
    col = site_type_col or cfg.columns.get("site_type", "")
    if col not in df.columns:
        if explicit:
            raise ValueError(
                f"{context}: site_types={wanted} needs a site-type column; {col!r} is not "
                f"in the data (columns: {list(df.columns)[:12]})."
            )
        return df
    keys = {w.lower() for w in wanted}
    out = df[df[col].astype(str).str.strip().str.lower().isin(keys)].copy()
    if out.empty:
        have = sorted(df[col].dropna().astype(str).unique().tolist())
        raise ValueError(f"{context}: no rows with site type {wanted} (have {have}).")
    return out


WATER_BODIES = ("River SoE", "River impact", "Lake", "Estuary", "Coastal")


def assign_water_body(
    df: pd.DataFrame,
    *,
    site_type_col: str | None = None,
    site_status_col: str | None = None,
    out_col: str | None = None,
    impact_values: list[str] | tuple[str, ...] = ("Impact",),
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Add a water-body column for reporting: River SoE, River impact, Lake, Estuary or
    Coastal.

    River sites are split by ``site_status_col`` (``impact_values`` → "River impact",
    anything else, e.g. One Plan ``RepSite``, → "River SoE"). Beach and coastal sites
    become "Coastal"; other site types keep their (``config.labels``) name. Without a
    site-type column every row is treated as a river site.

    Columns (config keys): ``site_type_col`` (``"site_type"``), ``site_status_col``
    (``"site_status"``, optional); ``out_col`` defaults to ``config.columns["water_body"]``,
    else ``"Water body"``.

    Returns:
        Copy of ``df`` with the water-body column.
    """
    from stplot.config import resolve_label

    cfg = ensure_config(config)
    t_col = site_type_col or cfg.columns.get("site_type", "")
    s_col = site_status_col or cfg.columns.get("site_status", "")
    out = out_col or cfg.columns.get("water_body") or "Water body"
    if site_type_col and site_type_col not in df.columns:
        raise ValueError(
            f"assign_water_body: site_type_col {site_type_col!r} is not in the data "
            f"(columns: {list(df.columns)[:12]})."
        )
    work = df.copy()
    if t_col in work.columns:
        types = work[t_col].map(lambda v: "" if pd.isna(v) else " ".join(str(v).split()))
    else:
        types = pd.Series("River", index=work.index)
    lower = types.str.lower()
    impact = {str(v).strip().lower() for v in impact_values}
    if s_col in work.columns:
        is_impact = work[s_col].astype(str).str.strip().str.lower().isin(impact)
    else:
        is_impact = pd.Series(False, index=work.index)
    labels = {t: resolve_label(t, cfg) for t in types.unique() if t}
    body = types.map(lambda t: labels.get(t, t) or "Unknown")
    body = body.mask(lower.isin({"beach", "coastal"}), "Coastal")
    body = body.mask((lower == "river") & is_impact, "River impact")
    body = body.mask((lower == "river") & ~is_impact, "River SoE")
    work[out] = body.to_numpy()
    return work


def _split_levels(
    df: pd.DataFrame,
    split_by: str,
    cfg: Config,
    *,
    context: str,
    missing_label: str = "Other",
) -> tuple[pd.Series, list[str]]:
    """Group values for ``split_by=`` (a config column key such as ``"site_status"`` or a
    column name) and their display order (``config.category_orders[key]`` first).

    Returns the per-row group as a trimmed string Series (missing values become
    ``missing_label``) and the ordered distinct groups.
    """
    key = split_by if split_by in cfg.columns else None
    col = cfg.columns[split_by] if key else split_by
    if key is None:  # a column name: use the order of the config key that maps to it
        keys = [k for k, v in cfg.columns.items() if v == col and k in cfg.category_orders]
        key = keys[0] if keys else None
    if col not in df.columns:
        raise ValueError(
            f"{context}: split_by={split_by!r} needs column {col!r}, which is not in the "
            f"data (columns: {list(df.columns)[:12]})."
        )
    groups = df[col].map(lambda v: missing_label if pd.isna(v) else " ".join(str(v).split()))
    order = cfg.category_orders.get(key or "", None) or cfg.category_orders.get(col, None) or []
    present = sorted(groups.unique().tolist(), key=str.lower)
    lower = {p.lower(): p for p in present}
    head = [lower.pop(str(o).strip().lower()) for o in order if str(o).strip().lower() in lower]
    rest = [p for p in present if p.lower() in lower and p != missing_label]
    tail = [missing_label] if missing_label in present and missing_label not in head else []
    return groups, head + rest + tail


def site_type_filter(func: Any = None, *, default_config: str | None = None) -> Any:
    """Decorator: give a chart / table ``site_types=`` and filter its data (first
    argument) with :func:`select_site_types` (default from ``config.chart_site_types``)."""
    import functools
    import inspect

    if func is None:
        return functools.partial(site_type_filter, default_config=default_config)
    sig = inspect.signature(func)
    params = list(sig.parameters.values())
    first = params[0].name
    has_config = "config" in sig.parameters

    @functools.wraps(func)
    def wrapper(*args: Any, site_types: Any = None, **kwargs: Any):
        bound = sig.bind_partial(*args, **kwargs)
        data = bound.arguments.get(first)
        if isinstance(data, pd.DataFrame):
            given = bound.arguments.get("config") if has_config else None
            cfg = ensure_config(given if given is not None else default_config)
            if given is not None and has_config:
                bound.arguments["config"] = cfg
            bound.arguments[first] = select_site_types(
                data, site_types, chart=func.__name__, config=cfg, context=func.__name__
            )
        return func(*bound.args, **bound.kwargs)

    extra = inspect.Parameter("site_types", inspect.Parameter.KEYWORD_ONLY, default=None)
    if params and params[-1].kind == inspect.Parameter.VAR_KEYWORD:
        new_params = [*params[:-1], extra, params[-1]]
    else:
        new_params = [*params, extra]
    wrapper.__signature__ = sig.replace(parameters=new_params)  # type: ignore[attr-defined]
    wrapper.__doc__ = (func.__doc__ or "").rstrip() + (
        '\n\n    ``site_types=`` (e.g. ``"River"`` or ``["Lake", "Estuary"]``, or ``"all"``) '
        'keeps only those site types (``config.columns["site_type"]``); the default comes '
        "from ``config.chart_site_types`` (see :func:`stplot.transform.select_site_types`)."
    )
    return wrapper


_ACTIVE_SELECTION: ContextVar[tuple[Any, Any] | None] = ContextVar(
    "stplot_active_selection", default=None
)


def active_result_selection() -> tuple[Any, Any]:
    """``(count_statuses, flow_limited)`` given to the :func:`counts_results` chart that is
    running now (``(None, None)`` outside one), so it can label statuses the same way."""
    return _ACTIVE_SELECTION.get() or (None, None)


def counts_results(func: Any = None, *, default_config: str | None = None) -> Any:
    """Decorator: give a chart / table ``count_statuses=`` and ``flow_limited=`` and filter
    its data (first argument) with :func:`select_results` before it counts anything.

    ``default_config`` names the preset used for the selection when the call passes no
    ``config`` (for functions that themselves default to a preset other than the default).
    """
    import functools
    import inspect

    if func is None:
        return functools.partial(counts_results, default_config=default_config)
    sig = inspect.signature(func)
    params = list(sig.parameters.values())
    first = params[0].name
    has_config = "config" in sig.parameters
    has_filter = "filter_col" in sig.parameters

    @functools.wraps(func)
    def wrapper(
        *args: Any,
        count_statuses: Any = None,
        flow_limited: Any = None,
        site_types: Any = None,
        **kwargs: Any,
    ):
        bound = sig.bind_partial(*args, **kwargs)
        data = bound.arguments.get(first)
        if isinstance(data, pd.DataFrame):
            given = bound.arguments.get("config") if has_config else None
            cfg = ensure_config(given if given is not None else default_config)
            if given is not None and has_config:
                bound.arguments["config"] = cfg  # loaded once
            data = select_site_types(
                data, site_types, chart=func.__name__, config=cfg, context=func.__name__
            )
            bound.arguments[first] = select_results(
                data,
                count_statuses=count_statuses,
                flow_limited=flow_limited,
                filter_col=bound.arguments.get("filter_col") if has_filter else None,
                config=cfg,
            )
        token = _ACTIVE_SELECTION.set((count_statuses, flow_limited))
        try:
            return func(*bound.args, **bound.kwargs)
        finally:
            _ACTIVE_SELECTION.reset(token)

    extra = [
        inspect.Parameter("count_statuses", inspect.Parameter.KEYWORD_ONLY, default=None),
        inspect.Parameter("flow_limited", inspect.Parameter.KEYWORD_ONLY, default=None),
        inspect.Parameter("site_types", inspect.Parameter.KEYWORD_ONLY, default=None),
    ]
    if params and params[-1].kind == inspect.Parameter.VAR_KEYWORD:
        new_params = params[:-1] + extra + params[-1:]
    else:
        new_params = params + extra
    wrapper.__signature__ = sig.replace(parameters=new_params)  # type: ignore[attr-defined]
    note = (
        "\n\n    Which results are counted follows ``config.result_filter``; override with "
        "``count_statuses=`` / ``flow_limited=`` (see :func:`stplot.transform.select_results`). "
        '``site_types=`` (e.g. ``"River"`` or ``["Lake", "Estuary"]``) keeps only those '
        'site types (``config.columns["site_type"]``); the default comes from '
        "``config.chart_site_types`` (see :func:`stplot.transform.select_site_types`)."
    )
    wrapper.__doc__ = (func.__doc__ or "").rstrip() + note
    return wrapper
