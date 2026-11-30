"""Column validation and standardization helpers."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

import pandas as pd

from stplot.config import Config, ensure_config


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


def apply_display_labels(
    df: pd.DataFrame,
    *,
    cols: Iterable[str] | None = None,
    labels: dict[str, str] | None = None,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Replace raw indicator/place codes with clean display labels (including macrons).

    Uses ``config.labels`` merged with any explicit ``labels`` overrides. By default
    applies to indicator, FMU, zone, and catchment columns present in ``df``.

    Args:
        df: Input DataFrame (not mutated).
        cols: Specific column names to transform. If omitted, transforms any present
            columns matching ``indicator``, ``fmu``, ``zone``, or ``catchment`` in config.
        labels: Optional explicit ``{raw_value: display_label}`` overrides.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Copy of ``df`` with display labels applied.
    """
    cfg = ensure_config(config)
    label_map = {**cfg.labels, **(labels or {})}
    if not label_map:
        return df.copy()

    if cols is not None:
        target_cols = [c for c in cols if c in df.columns]
    else:
        default_keys = ("indicator", "fmu", "zone", "catchment")
        target_cols = [
            cfg.columns[k]
            for k in default_keys
            if k in cfg.columns and cfg.columns[k] in df.columns
        ]

    out = df.copy()
    for col in dict.fromkeys(target_cols):
        out[col] = out[col].replace(label_map)
    return out
