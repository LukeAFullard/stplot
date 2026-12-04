"""Pure DataFrame merging helpers for State + Trends and multi-period historical files."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import pandas as pd

from stplot.config import Config, ensure_config, resolve_column
from stplot.transform.columns import validate_columns


def merge_state_and_trends(
    state_df: pd.DataFrame,
    trend_df: pd.DataFrame,
    *,
    on: list[str] | tuple[str, ...] | None = None,
    site_col: str | None = None,
    indicator_col: str | None = None,
    period_col: str | None = None,
    trend_period_col: str | None = None,
    trend_period: str | None = None,
    state_period: str | None = None,
    how: str = "left",
    drop_duplicate_cols: bool = True,
    suffixes: tuple[str, str] = ("_state", "_trend"),
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Merge a State results DataFrame with a separate Trends results DataFrame.

    Automatically resolves join keys from ``config`` (``site_id`` + ``indicator``, plus
    ``period`` when matching across both tables unless ``state_period`` / ``trend_period``
    filtering is used). Prevents Cartesian row multiplication when ``trend_df`` contains
    multiple trend windows (e.g., 10-yr, 20-yr, 30-yr) by letting you filter via
    ``trend_period=...``.

    Args:
        state_df: Pre-computed State DataFrame (not mutated).
        trend_df: Pre-computed Trends DataFrame (not mutated).
        on: Optional explicit list of join columns (overrides auto-resolved keys).
        site_col: Site identifier column override (defaults to ``config.columns["site_id"]``).
        indicator_col: Indicator column override (defaults to ``config.columns["indicator"]``).
        period_col: Rolling period column override (defaults to ``config.columns["period"]``).
        trend_period_col: Trend window column override (defaults to
            ``config.columns["trend_period"]``).
        trend_period: Optional filter applied to ``trend_df`` before merging (e.g., ``"10 year"``
            or ``"2015-2025"``) to select a single trend window.
        state_period: Optional filter applied to ``state_df`` before merging (e.g., ``"2021-2025"``)
            to select the latest 5-year state window.
        how: Pandas merge type (default ``"left"`` so all state sites are preserved).
        drop_duplicate_cols: If True (default), drop non-key columns from ``trend_df`` that
            already exist in ``state_df`` (e.g., ``FMU``, ``NZTM.X``, ``NZTM.Y``) so the
            merged DataFrame stays clean without ``_state``/``_trend`` duplicates.
        suffixes: Suffixes applied if ``drop_duplicate_cols=False``.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Merged ``pd.DataFrame`` ready for combined State + Trend plots.
    """
    cfg = ensure_config(config)
    s_work = state_df.copy()
    t_work = trend_df.copy()

    r_site = resolve_column(site_col, cfg, "site_id")
    r_ind = indicator_col if indicator_col is not None else cfg.columns.get("indicator")
    r_period = period_col if period_col is not None else cfg.columns.get("period")
    r_tperiod = (
        trend_period_col if trend_period_col is not None else cfg.columns.get("trend_period")
    )

    if state_period is not None:
        if not r_period or r_period not in s_work.columns:
            raise KeyError(
                f"merge_state_and_trends: Cannot filter state_period='{state_period}'; "
                f"period column '{r_period}' not found in state_df."
            )
        s_work = s_work[s_work[r_period].astype(str) == str(state_period)].copy()

    if trend_period is not None:
        tp_target = (
            r_tperiod
            if (r_tperiod and r_tperiod in t_work.columns)
            else (r_period if (r_period and r_period in t_work.columns) else None)
        )
        if tp_target is None:
            raise KeyError(
                f"merge_state_and_trends: Cannot filter trend_period='{trend_period}'; "
                f"neither '{r_tperiod}' nor '{r_period}' found in trend_df."
            )
        t_work = t_work[t_work[tp_target].astype(str) == str(trend_period)].copy()

    if on is not None:
        join_cols = list(on)
    else:
        join_cols = [r_site]
        if r_ind and r_ind in s_work.columns and r_ind in t_work.columns:
            join_cols.append(r_ind)
        # Include period in join keys only if present in both AND neither was pre-filtered
        if (
            state_period is None
            and trend_period is None
            and r_period
            and r_period in s_work.columns
            and r_period in t_work.columns
        ):
            s_vals = set(s_work[r_period].dropna().astype(str))
            t_vals = set(t_work[r_period].dropna().astype(str))
            if s_vals & t_vals:
                join_cols.append(r_period)

    validate_columns(s_work, join_cols, context="merge_state_and_trends (state_df)")
    validate_columns(t_work, join_cols, context="merge_state_and_trends (trend_df)")

    if drop_duplicate_cols:
        keep_t_cols = join_cols + [
            c for c in t_work.columns if c not in s_work.columns and c not in join_cols
        ]
        t_work = t_work[keep_t_cols]

    merged = pd.merge(s_work, t_work, on=join_cols, how=how, suffixes=suffixes)
    return merged.reset_index(drop=True)


def combine_period_dataframes(
    period_dfs: Mapping[str, pd.DataFrame],
    *,
    period_col: str | None = None,
    sort_periods: bool = True,
    overwrite_period: bool = True,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Stack multiple period-specific DataFrames into one tidy multi-period DataFrame.

    Ideal for combining separate historical One Plan or NPS-FM state exports (e.g.,
    ``{"2015–2020": df_15_20, "2020–2025": df_20_25}``) into a single DataFrame with
    a canonical period column ready for ``state_over_time``, ``water_quality_stripes``,
    ``slopegraph``, ``grade_transition_sankey``, and ``build_grade_change_table``.

    Args:
        period_dfs: Mapping of ``{period_label: DataFrame}``.
        period_col: Target period column name (defaults to ``config.columns["period"]``).
        sort_periods: If True, sort period labels chronologically/lexicographically before
            concatenating and set an ordered categorical dtype on ``period_col``.
        overwrite_period: If True (default), always set ``period_col`` to the mapping key
            even if the column already exists in a DataFrame. If False, existing non-blank
            values are kept and only blanks (or a missing column) get the key.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Combined ``pd.DataFrame`` with all periods stacked cleanly.
    """
    if not period_dfs:
        raise ValueError("combine_period_dataframes: 'period_dfs' mapping cannot be empty.")

    cfg = ensure_config(config)
    r_period = resolve_column(period_col, cfg, "period")

    labels = sorted(period_dfs.keys()) if sort_periods else list(period_dfs.keys())
    frames: list[pd.DataFrame] = []
    for label in labels:
        part = period_dfs[label].copy()
        if overwrite_period or r_period not in part.columns:
            part[r_period] = str(label)
        else:
            part[r_period] = part[r_period].astype(object).where(part[r_period].notna(), str(label))
        frames.append(part)

    combined = pd.concat(frames, ignore_index=True, sort=False)
    if sort_periods:
        values = combined[r_period].map(lambda v: str(v) if pd.notna(v) else None)
        # Include periods kept from the data (overwrite_period=False) as well as the keys.
        cats = sorted({str(lbl) for lbl in labels} | set(values.dropna()))
        combined[r_period] = pd.Categorical(values, categories=cats, ordered=True)
    return combined
