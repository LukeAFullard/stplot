"""Tabular result readers for CSV, Excel, and Parquet files."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd


def read_results(
    path: str | Path,
    *,
    sheet_name: str | int = 0,
    **kwargs: Any,
) -> pd.DataFrame:
    """Read pre-computed state or trends results from a tabular file.

    Supports ``.csv``, ``.tsv``, ``.xlsx``, ``.xls``, and ``.parquet`` files.

    Args:
        path: Path to the input results file.
        sheet_name: Worksheet name or index when reading Excel files (ignored for CSV/Parquet).
        **kwargs: Additional keyword arguments forwarded to the underlying ``pandas`` reader.

    Returns:
        DataFrame containing the loaded results.

    Raises:
        FileNotFoundError: If ``path`` does not exist.
        ImportError: If an optional dependency (``openpyxl`` or ``pyarrow``) is required
            but missing.
        ValueError: If the file extension is not supported.
    """
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"Results file not found: {file_path}")

    suffix = file_path.suffix.lower()

    if suffix == ".csv":
        return pd.read_csv(file_path, **kwargs)
    if suffix == ".tsv":
        kwargs.setdefault("sep", "\t")
        return pd.read_csv(file_path, **kwargs)
    if suffix in {".xlsx", ".xls"}:
        try:
            import openpyxl  # noqa: F401
        except ImportError as exc:
            raise ImportError(
                'Reading Excel files requires openpyxl. '
                'Install with: pip install "stplot[excel]"'
            ) from exc
        return pd.read_excel(file_path, sheet_name=sheet_name, **kwargs)
    if suffix == ".parquet":
        try:
            import pyarrow  # noqa: F401
        except ImportError as exc:
            raise ImportError(
                'Reading Parquet files requires pyarrow. '
                'Install with: pip install "stplot[parquet]"'
            ) from exc
        return pd.read_parquet(file_path, **kwargs)

    raise ValueError(
        f"Unsupported tabular file format '{suffix}' for {file_path}. "
        "Supported formats: .csv, .tsv, .xlsx, .xls, .parquet."
    )
