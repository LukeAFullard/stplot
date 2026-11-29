"""Upstream/Downstream site pairing helper for discharge impact plots."""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from stplot.config import Config, ensure_config, resolve_column
from stplot.io.tabular import read_results
from stplot.transform.columns import validate_columns

_US_PATTERN = re.compile(r"\bu/s\b|\bupstream\b", flags=re.IGNORECASE)
_DS_PATTERN = re.compile(r"\bd/s\b|\bdownstream\b", flags=re.IGNORECASE)


def _extract_discharge_name(site_name: str) -> tuple[str | None, str | None]:
    """Return ``(role, discharge_label)`` if ``site_name`` matches u/s or d/s naming."""
    if _US_PATTERN.search(site_name):
        cleaned = _US_PATTERN.sub("", site_name)
        role = "upstream"
    elif _DS_PATTERN.search(site_name):
        cleaned = _DS_PATTERN.sub("", site_name)
        role = "downstream"
    else:
        return None, None

    # Extract text after "at" (e.g., "Mangaatua at u/s Woodville STP" -> "Woodville STP")
    parts = re.split(r"\bat\b", cleaned, maxsplit=1, flags=re.IGNORECASE)
    label = parts[-1].strip(" -–—")
    label = re.sub(r"\s+", " ", label)
    return role, label or site_name


def pair_upstream_downstream(
    df: pd.DataFrame,
    pairs: pd.DataFrame | str | Path | None = None,
    *,
    site_col: str | None = None,
    value_col: str | None = None,
    grade_col: str | None = None,
    period_col: str | None = None,
    group_col: str | None = None,
    pair_label_col: str = "DischargeSite",
    pair_upstream_col: str = "UpstreamSite",
    pair_downstream_col: str = "DownstreamSite",
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Pair long-format upstream and downstream records into wide comparison format.

    Produces a DataFrame with ``DischargeSite``, ``UpstreamValue``, ``DownstreamValue``,
    and (when available) ``UpstreamGrade``, ``DownstreamGrade``, ``period_col``, and
    ``group_col`` — ready to pass directly to
    :func:`stplot.plots.upstream_downstream_comparison` or
    :func:`stplot.plots.upstream_downstream_timeseries`.

    Args:
        df: Long-format results DataFrame (not mutated).
        pairs: Optional lookup DataFrame or CSV/Excel path specifying explicit pairs via
            ``pair_label_col``, ``pair_upstream_col``, and ``pair_downstream_col`` (plus any
            extra columns such as ``District``). If omitted, pairs are inferred automatically
            from ``u/s`` and ``d/s`` patterns in ``site_col``.
        site_col: Site ID column in ``df`` (defaults to ``config.columns["site_id"]``).
        value_col: Numeric value column in ``df`` (defaults to ``config.columns["state_value"]``).
        grade_col: Optional NOF grade column (defaults to ``config.columns["state_band"]``
            if present).
        period_col: Optional rolling-period column to preserve for time-series pairing.
        group_col: Optional district/FMU column to carry through from ``df`` or ``pairs``.
        pair_label_col: Discharge label column name in ``pairs`` and output.
        pair_upstream_col: Upstream site column name in ``pairs``.
        pair_downstream_col: Downstream site column name in ``pairs``.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Paired wide DataFrame.
    """
    cfg = ensure_config(config)
    resolved_site = resolve_column(site_col, cfg, "site_id")
    resolved_val = resolve_column(value_col, cfg, "state_value")
    validate_columns(df, [resolved_site, resolved_val], context="pair_upstream_downstream")

    resolved_grade = grade_col if grade_col is not None else cfg.columns.get("state_band")
    has_grade = bool(resolved_grade and resolved_grade in df.columns)
    has_period = bool(period_col and period_col in df.columns)

    key_cols = [period_col] if has_period and period_col else []

    if pairs is not None:
        pairs_df = read_results(pairs) if isinstance(pairs, (str, Path)) else pairs.copy()
        validate_columns(
            pairs_df,
            [pair_label_col, pair_upstream_col, pair_downstream_col],
            context="pair_upstream_downstream(pairs)",
        )
        us_cols = [resolved_site, resolved_val, *key_cols]
        ds_cols = [resolved_site, resolved_val, *key_cols]
        if has_grade and resolved_grade:
            us_cols.append(resolved_grade)
            ds_cols.append(resolved_grade)

        us_sub = df[us_cols].rename(
            columns={
                resolved_site: pair_upstream_col,
                resolved_val: "UpstreamValue",
                **({resolved_grade: "UpstreamGrade"} if has_grade and resolved_grade else {}),
            }
        )
        ds_sub = df[ds_cols].rename(
            columns={
                resolved_site: pair_downstream_col,
                resolved_val: "DownstreamValue",
                **({resolved_grade: "DownstreamGrade"} if has_grade and resolved_grade else {}),
            }
        )

        merged = pairs_df.merge(us_sub, on=pair_upstream_col, how="left")
        merge_keys = [pair_downstream_col, *key_cols]
        merged = merged.merge(ds_sub, on=merge_keys, how="left")
        return merged

    # Automatic pairing via u/s and d/s naming in site_col
    work = df.copy()
    parsed = work[resolved_site].astype(str).map(_extract_discharge_name)
    work["_role"] = [r for r, _ in parsed]
    work[pair_label_col] = [lbl for _, lbl in parsed]
    work = work[work["_role"].notna()].copy()

    us = work[work["_role"] == "upstream"].copy()
    ds = work[work["_role"] == "downstream"].copy()

    join_keys = [pair_label_col, *key_cols]
    us_keep = [*join_keys, resolved_val]
    ds_keep = [*join_keys, resolved_val]
    if has_grade and resolved_grade:
        us_keep.append(resolved_grade)
        ds_keep.append(resolved_grade)
    if group_col and group_col in work.columns:
        us_keep.append(group_col)

    us_renamed = us[us_keep].rename(
        columns={
            resolved_val: "UpstreamValue",
            **({resolved_grade: "UpstreamGrade"} if has_grade and resolved_grade else {}),
        }
    )
    ds_renamed = ds[ds_keep].rename(
        columns={
            resolved_val: "DownstreamValue",
            **({resolved_grade: "DownstreamGrade"} if has_grade and resolved_grade else {}),
        }
    )

    return us_renamed.merge(ds_renamed, on=join_keys, how="outer")
