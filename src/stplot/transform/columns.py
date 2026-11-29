"""Column validation and standardization helpers."""

from __future__ import annotations

from collections.abc import Iterable

import pandas as pd


def validate_columns(
    df: pd.DataFrame,
    required: Iterable[str],
    *,
    context: str = "",
) -> None:
    """Validate that all required columns exist in ``df``.

    Args:
        df: Input DataFrame to validate.
        required: Iterable of required column names.
        context: Optional function or operation name included in the error message.

    Raises:
        KeyError: If one or more required columns are missing from ``df``.
    """
    required_list = list(required)
    missing = [col for col in required_list if col not in df.columns]
    if missing:
        prefix = f"{context}: " if context else ""
        available = list(df.columns)
        raise KeyError(
            f"{prefix}Missing required column(s): {missing}. "
            f"Available columns: {available}."
        )


def standardize_columns(
    df: pd.DataFrame,
    rename_map: dict[str, str],
    *,
    strict: bool = False,
) -> pd.DataFrame:
    """Return a copy of ``df`` with columns renamed according to ``rename_map``.

    Args:
        df: Input DataFrame (not mutated).
        rename_map: Mapping of ``{source_column: target_column}``.
        strict: If True, raise ``KeyError`` if any key in ``rename_map`` is missing.

    Returns:
        Copy of ``df`` with renamed columns.
    """
    if strict:
        validate_columns(df, rename_map.keys(), context="standardize_columns")
    out = df.copy()
    existing_map = {src: dst for src, dst in rename_map.items() if src in out.columns}
    return out.rename(columns=existing_map)
