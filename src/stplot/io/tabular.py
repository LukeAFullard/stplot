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
                'Reading Excel files requires openpyxl. Install with: pip install "stplot[excel]"'
            ) from exc
        return pd.read_excel(file_path, sheet_name=sheet_name, **kwargs)
    if suffix == ".parquet":
        try:
            import pyarrow  # noqa: F401
        except ImportError as exc:
            raise ImportError(
                "Reading Parquet files requires pyarrow. "
                'Install with: pip install "stplot[parquet]"'
            ) from exc
        return pd.read_parquet(file_path, **kwargs)

    raise ValueError(
        f"Unsupported tabular file format '{suffix}' for {file_path}. "
        "Supported formats: .csv, .tsv, .xlsx, .xls, .parquet."
    )


def _extract_period_from_filename(path: Path, pattern: str) -> str:
    import re

    match = re.search(pattern, path.stem)
    if not match:
        raise ValueError(
            f"merge_period_files: Could not infer period label from filename '{path.name}' "
            f"using pattern r'{pattern}'. Pass a dict mapping {{period_label: path}} instead."
        )
    if match.lastindex and match.lastindex >= 2:
        return f"{match.group(1)}–{match.group(2)}"
    return match.group(0)


def merge_period_files(
    sources: dict[str, str | Path | pd.DataFrame] | list[str | Path] | tuple[str | Path, ...],
    *,
    period_col: str | None = None,
    sheet_name: str | int = 0,
    period_pattern: str = r"(\d{4})\s*[-–_]\s*(\d{4})",
    sort_periods: bool = True,
    source_file_col: str | None = None,
    config: str | Path | Any | None = None,
    **read_kwargs: Any,
) -> pd.DataFrame:
    """Load and stack multiple historical period State files (e.g., One Plan Excel/CSV).

    Supports two convenient input styles:
      1. **Explicit mapping**: ``{"2015–2020": "OnePlan_2015_2020.xlsx", ...}``
      2. **List of file paths**: ``["OnePlan_2015-2020.xlsx", "OnePlan_2020-2025.xlsx"]``
         (automatically extracts ``YYYY–YYYY`` period labels from filenames).

    Args:
        sources: Dict of ``{period_label: path_or_df}`` or list/tuple of file paths.
        period_col: Target period column name (defaults to ``config.columns["period"]``).
        sheet_name: Excel worksheet name or index (e.g., ``"One Plan"``).
        period_pattern: Regex used to extract period labels when ``sources`` is a list of paths.
        sort_periods: If True (default), sort periods chronologically and use ordered Categorical.
        source_file_col: Optional provenance column name (e.g., ``"SourceFile"``) storing
            each file's basename.
        config: Optional Config object, preset name, or path to YAML/TOML config.
        **read_kwargs: Extra keyword arguments forwarded to :func:`read_results`.

    Returns:
        Combined multi-period ``pd.DataFrame``.
    """
    from stplot.transform.merge import combine_period_dataframes

    if not sources:
        raise ValueError("merge_period_files: 'sources' cannot be empty.")

    period_dfs: dict[str, pd.DataFrame] = {}

    if isinstance(sources, dict):
        for label, src in sources.items():
            if isinstance(src, pd.DataFrame):
                df = src.copy()
                fname = None
            else:
                p = Path(src)
                df = read_results(p, sheet_name=sheet_name, **read_kwargs)
                fname = p.name
            if source_file_col and fname is not None:
                df[source_file_col] = fname
            period_dfs[str(label)] = df
    else:
        for src in sources:
            p = Path(src)
            label = _extract_period_from_filename(p, period_pattern)
            if label in period_dfs:
                raise ValueError(
                    f"merge_period_files: Duplicate period '{label}' inferred from '{p.name}'. "
                    "Pass an explicit dict mapping if two files share a period."
                )
            df = read_results(p, sheet_name=sheet_name, **read_kwargs)
            if source_file_col:
                df[source_file_col] = p.name
            period_dfs[label] = df

    return combine_period_dataframes(
        period_dfs,
        period_col=period_col,
        sort_periods=sort_periods,
        config=config,
    )
