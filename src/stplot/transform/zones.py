"""Management zone assignment and site grouping helpers."""

from __future__ import annotations

import warnings
from pathlib import Path
from typing import Literal

import pandas as pd

from stplot.config import Config, ensure_config, resolve_column
from stplot.io.tabular import read_results
from stplot.transform.columns import validate_columns


def assign_zones(
    df: pd.DataFrame,
    lookup: pd.DataFrame | str | Path,
    *,
    site_col: str | None = None,
    zone_col: str | None = None,
    lookup_site_col: str | None = None,
    lookup_zone_col: str | None = None,
    unmatched: str = "Unassigned",
    on_missing: Literal["keep", "warn", "raise"] = "keep",
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Assign sites in ``df`` to management zones using a lookup table.

    Args:
        df: Results DataFrame containing a site identifier column (not mutated).
        lookup: Lookup DataFrame or path to a tabular file mapping sites to zones.
        site_col: Site ID column in ``df``. Defaults to ``config.columns["site_id"]``.
        zone_col: Output zone column name in the returned DataFrame. Defaults to
            ``config.columns["zone"]``.
        lookup_site_col: Site ID column in ``lookup``. Defaults to ``site_col``.
        lookup_zone_col: Zone column in ``lookup``. Defaults to ``zone_col``.
        unmatched: Label assigned to sites not found in ``lookup`` when
            ``on_missing`` is ``"keep"`` or ``"warn"``.
        on_missing: Behavior when sites in ``df`` have no match in ``lookup``:
            - ``"keep"``: Fill unmatched records with ``unmatched``.
            - ``"warn"``: Emit a ``UserWarning`` and fill with ``unmatched``.
            - ``"raise"``: Raise a ``ValueError`` listing the unmatched site IDs.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Copy of ``df`` with the ``zone_col`` column populated.

    Raises:
        KeyError: If required site or zone columns are missing.
        ValueError: If ``on_missing="raise"`` and unmatched sites are found, or if
            ``on_missing`` is invalid.
    """
    if on_missing not in {"keep", "warn", "raise"}:
        raise ValueError(
            f"Invalid on_missing='{on_missing}'. Expected one of: 'keep', 'warn', 'raise'."
        )

    cfg = ensure_config(config)
    df_site = resolve_column(site_col, cfg, "site_id")
    out_zone = resolve_column(zone_col, cfg, "zone")
    lk_site = lookup_site_col if lookup_site_col is not None else df_site
    lk_zone = lookup_zone_col if lookup_zone_col is not None else out_zone

    lookup_df = read_results(lookup) if isinstance(lookup, (str, Path)) else lookup

    validate_columns(df, [df_site], context="assign_zones(df)")
    validate_columns(lookup_df, [lk_site, lk_zone], context="assign_zones(lookup)")

    zone_map = (
        lookup_df[[lk_site, lk_zone]]
        .drop_duplicates(subset=[lk_site], keep="first")
        .set_index(lk_site)[lk_zone]
    )

    out = df.copy()
    mapped = out[df_site].map(zone_map)
    missing_mask = mapped.isna()

    if missing_mask.any():
        missing_sites = sorted(out.loc[missing_mask, df_site].dropna().astype(str).unique())
        msg = (
            f"{int(missing_mask.sum())} row(s) across {len(missing_sites)} site(s) "
            f"were not matched in zone lookup: {missing_sites[:10]}"
        )
        if on_missing == "raise":
            raise ValueError(msg)
        if on_missing == "warn":
            warnings.warn(msg, UserWarning, stacklevel=2)
        mapped = mapped.fillna(unmatched)

    out[out_zone] = mapped
    return out


def summarise_by_group(
    df: pd.DataFrame,
    *,
    group_col: str | None = None,
    category_col: str | None = None,
    group_key: str = "zone",
    category_key: str = "state_band",
    normalize: bool = False,
    dropna: bool = True,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Compute counts or proportions of a category column within each group.

    Args:
        df: Input DataFrame (not mutated).
        group_col: Grouping column name. Defaults to ``config.columns[group_key]``.
        category_col: Category column name. Defaults to ``config.columns[category_key]``.
        group_key: Config column key used when ``group_col`` is None.
        category_key: Config column key used when ``category_col`` is None.
        normalize: If True, return row-wise percentages (0–100) instead of raw counts.
        dropna: Whether to exclude NA values from the cross-tabulation.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        DataFrame indexed by ``group_col`` with columns for each category in ``category_col``.
    """
    cfg = ensure_config(config)
    g_col = resolve_column(group_col, cfg, group_key)
    c_col = resolve_column(category_col, cfg, category_key)
    validate_columns(df, [g_col, c_col], context="summarise_by_group")

    table = pd.crosstab(
        df[g_col],
        df[c_col],
        dropna=dropna,
    )
    if normalize:
        row_totals = table.sum(axis=1).replace(0, pd.NA)
        table = table.div(row_totals, axis=0).mul(100.0).fillna(0.0)
    return table
