"""Category ordering helpers for state bands and trend classifications."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from stplot.config import Config, ensure_config, resolve_category_order, resolve_column
from stplot.transform.columns import validate_columns
from stplot.transform.filters import is_pass_fail_like, pass_fail_labels


def order_categories(
    df: pd.DataFrame,
    *,
    col: str | None = None,
    col_key: str = "state_band",
    order: list[str] | None = None,
    order_key: str = "state_bands",
    include_extras: bool = True,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Convert a classification column into an ordered ``pandas.Categorical``.

    Args:
        df: Input DataFrame (not mutated).
        col: Explicit column name override. Defaults to ``config.columns[col_key]``.
        col_key: Logical column key in ``config.columns``.
        order: Explicit ordered list of category labels. Defaults to
            ``config.category_orders[order_key]``.
        order_key: Logical order key in ``config.category_orders``.
        include_extras: If True, any non-null values present in ``df[col]`` that are not in
            ``order`` are appended to the category list instead of becoming ``NaN``.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Copy of ``df`` with the target column cast to an ordered ``Categorical``.
    """
    cfg = ensure_config(config)
    target_col = resolve_column(col, cfg, col_key)
    validate_columns(df, [target_col], context="order_categories")

    categories = resolve_category_order(order, cfg, order_key)

    out = df.copy()
    # Boolean pass columns (One Plan ``SitePasses`` True/False, ``Grade`` PASS/FAIL) are
    # shown as the configured "Pass" / "Fail" categories.
    if {"Pass", "Fail"} <= set(categories) and is_pass_fail_like(out[target_col]):
        out[target_col] = pass_fail_labels(out[target_col])
    if include_extras:
        present = [v for v in out[target_col].dropna().unique().tolist() if v not in categories]
        categories = [*categories, *present]

    out[target_col] = pd.Categorical(out[target_col], categories=categories, ordered=True)
    return out
