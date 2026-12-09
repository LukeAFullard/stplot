"""Tabular result readers for CSV, Excel, and Parquet files."""

from __future__ import annotations

import warnings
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
    overwrite_period: bool = True,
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
        overwrite_period: If True (default), the period label replaces any existing
            ``period_col`` values; if False, existing non-blank values are kept.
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
        overwrite_period=overwrite_period,
        config=config,
    )


ONE_PLAN_SHEETS: dict[str, str] = {
    "state": "One Plan",
    "discharge": "One Plan - Discharge",
    "summary_stats": "Summary Stats - All Sites",
}


def read_one_plan_workbook(
    paths: str | Path | list[str | Path] | tuple[str | Path, ...] | dict[str, str | Path],
    *,
    sheets: dict[str, str] | None = None,
    periods: str | list[str] | tuple[str, ...] | dict[str, str] | None = None,
    overwrite_period: bool = True,
    period_col: str | None = None,
    period_pattern: str = r"(\d{4})\s*[-–_]\s*(\d{4})",
    unique_labels: bool = True,
    fmu_boundary: Any = None,
    fmu_name_col: str | None = None,
    fmu_nearest_m: float | None = None,
    fmu_site_types: str | list[str] | tuple[str, ...] | None = None,
    config: str | Path | Any | None = None,
) -> dict[str, pd.DataFrame]:
    """Read every sheet of one or more Horizons State workbooks, tagged by period.

    Reads the ``"One Plan"``, ``"One Plan - Discharge"`` and ``"Summary Stats - All
    Sites"`` sheets; several workbooks are stacked per sheet with
    :func:`merge_period_files`. The workbooks' ``"NOF"`` sheet is for NPS-FM assessments
    and is not read for One Plan; add ``sheets={"nof": "NOF"}`` to read it as well.

    Each workbook's period label comes from, in order:

    1. ``periods`` (set or override the label per file);
    2. the key, when ``paths`` is ``{period_label: path}``;
    3. the file name (e.g. ``HorizonsState_Full_Nov26_audit2020_2025.xlsx`` ->
       ``"2020–2025"``).

    Examples::

        read_one_plan_workbook("State_latest.xlsx", periods="2020–2025")
        read_one_plan_workbook(files, periods=["2015–2020", "2020–2025"])  # same order
        read_one_plan_workbook(files, periods={"State_latest.xlsx": "2020–2025"})

    Args:
        paths: One workbook, a list of workbooks, or ``{period_label: path}``.
        periods: Period labels that set or override the automatic ones: one label (one
            workbook only), a list in the same order as ``paths``, or a dict keyed by file
            name, file stem or full path (files not listed keep their automatic label).
        overwrite_period: If True (default), the label replaces any period column already in
            the sheets. If False, existing non-blank values are kept and the label only
            fills blanks or a missing column.
        sheets: Override sheet names, keyed ``state`` / ``discharge`` /
            ``summary_stats`` (see ``ONE_PLAN_SHEETS``); extra keys read extra sheets.
        period_col: Name of the period column added to every sheet (default
            ``config.columns["period"]``; ``"Period"`` in the One Plan preset).
        period_pattern: Regex that finds the period in file names.
        unique_labels: Give criteria that share a display name (``Nice_CriteriaName``,
            ``config.columns["attribute_label"]``) distinct names by putting the site type
            in front, e.g. estuary ``Est.DRP`` becomes "Estuary Dissolved Reactive
            Phosphorous" while river ``DRP`` keeps its name (see
            :func:`stplot.transform.disambiguate_labels`). Default True.
        fmu_boundary: FMU polygons (GeoDataFrame, shapefile / GeoPackage / GeoJSON path,
            URL or ``config.spatial_sources`` key such as ``"horizons_fmu"``). When given,
            every sheet with site coordinates gets its FMU (``config.columns["zone"]``)
            from the polygon each site falls in, replacing the names in the workbook (the
            workbook's names are kept in ``"<FMU column> (workbook)"``). Sites without
            coordinates or outside every polygon keep the workbook name. Needs
            ``stplot[geo]``. See :func:`stplot.transform.assign_zones_spatial`.
        fmu_name_col: Polygon attribute with the FMU name (default
            ``config.columns["boundary_name"]``, else guessed).
        fmu_nearest_m: Also match sites up to this many metres outside a polygon.
        fmu_site_types: Only re-assign these site types (e.g. ``["River", "Lake",
            "Estuary"]`` to leave beach sites with no FMU). Default: all.
        config: Config object, preset name or YAML/TOML path.

    Pass flags (``config.columns["state_band"]`` / ``SitePasses``) with blank cells, which
    pandas reads as 1.0 / 0.0, are returned as True / False with blanks left missing
    (see :func:`restore_pass_flags`).

    Sites with no FMU / subzone (``config.columns["zone"]`` / ``["subzone"]``, e.g.
    coastal beach sites) are listed in a warning and given ``config.unassigned_label``
    (``"No FMU"`` in the One Plan preset) so FMU summaries keep them instead of dropping
    them; with an empty label they stay blank.

    Returns:
        Dict with keys ``state``, ``discharge`` and ``summary_stats``. A sheet that is
        missing from every workbook is left out (with a warning); an empty sheet is
        returned as an empty DataFrame.
    """
    import warnings

    from stplot.config import ensure_config

    cfg = ensure_config(config)
    names = {**ONE_PLAN_SHEETS, **(sheets or {})}
    if isinstance(paths, (str, Path)):
        paths = [paths]
    if isinstance(paths, dict):
        items = [(Path(v), str(k)) for k, v in paths.items()]
    else:
        items = [(Path(p), None) for p in paths]

    if periods is not None:
        if isinstance(periods, str):
            if len(items) != 1:
                raise ValueError(
                    "read_one_plan_workbook: a single period label needs a single workbook; "
                    "pass a list or {file name: period} for several."
                )
            items = [(items[0][0], periods)]
        elif isinstance(periods, dict):
            by_key = {str(k): str(v) for k, v in periods.items()}
            unknown = set(by_key) - {k for p, _ in items for k in (p.name, p.stem, str(p))}
            if unknown:
                raise ValueError(
                    f"read_one_plan_workbook: periods given for unknown files {sorted(unknown)}; "
                    f"files are {[p.name for p, _ in items]}."
                )
            items = [
                (p, by_key.get(str(p), by_key.get(p.name, by_key.get(p.stem, lab))))
                for p, lab in items
            ]
        else:
            if len(periods) != len(items):
                raise ValueError(
                    f"read_one_plan_workbook: {len(periods)} period labels for "
                    f"{len(items)} workbooks."
                )
            items = [(p, str(lab)) for (p, _), lab in zip(items, periods, strict=True)]

    mapping: dict[str, Path] = {}
    for p, label in items:
        if label is None:
            try:
                label = _extract_period_from_filename(p, period_pattern)
            except ValueError:
                raise ValueError(
                    f"read_one_plan_workbook: no period in the file name {p.name!r}; set it "
                    f"with periods={{{p.name!r}: '2020–2025'}} (or periods=[...])."
                ) from None
        if label in mapping:
            raise ValueError(
                f"read_one_plan_workbook: two workbooks have period {label!r} "
                f"({mapping[label].name}, {p.name}); set different labels with periods=."
            )
        mapping[label] = p
    for p in mapping.values():
        if not p.exists():
            raise FileNotFoundError(f"Workbook not found: {p}")
    try:
        import openpyxl  # noqa: F401
    except ImportError as exc:
        raise ImportError(
            'Reading Excel files requires openpyxl. Install with: pip install "stplot[excel]"'
        ) from exc

    available: dict[str, set[str]] = {}
    for label, p in mapping.items():
        with pd.ExcelFile(p) as book:
            available[label] = set(book.sheet_names)
    out: dict[str, pd.DataFrame] = {}
    for key, sheet in names.items():
        have = {label: p for label, p in mapping.items() if sheet in available[label]}
        missing = sorted(set(mapping) - set(have))
        if not have:
            warnings.warn(
                f"read_one_plan_workbook: no workbook has a {sheet!r} sheet; skipped.",
                stacklevel=2,
            )
            continue
        if missing:
            warnings.warn(
                f"read_one_plan_workbook: sheet {sheet!r} missing for periods {missing}.",
                stacklevel=2,
            )
        frame = restore_pass_flags(
            merge_period_files(
                have,
                period_col=period_col,
                sheet_name=sheet,
                overwrite_period=overwrite_period,
                config=cfg,
            ),
            config=cfg,
        )
        if fmu_boundary is not None:
            frame = _match_fmus(
                frame,
                fmu_boundary,
                name_col=fmu_name_col,
                nearest_m=fmu_nearest_m,
                site_types=fmu_site_types,
                sheet=sheet,
                cfg=cfg,
            )
        if key == "state":
            frame = label_unassigned_sites(frame, sheet=sheet, config=cfg)
            lab, attr = cfg.columns.get("attribute_label"), cfg.columns.get("attribute")
            if unique_labels and lab in frame.columns and attr in frame.columns:
                from stplot.transform.checks import disambiguate_labels

                frame = disambiguate_labels(frame, config=cfg)
        out[key] = frame
    return out


def _match_fmus(
    frame: pd.DataFrame,
    boundary: Any,
    *,
    name_col: str | None,
    nearest_m: float | None,
    site_types: Any,
    sheet: str,
    cfg: Any,
) -> pd.DataFrame:
    """FMU names from polygons for a sheet with site coordinates (workbook names kept)."""
    from stplot.transform.zones import assign_zones_spatial

    zone = cfg.columns.get("zone")
    x, y = cfg.columns.get("x"), cfg.columns.get("y")
    if not zone or zone not in frame.columns:
        return frame
    if x not in frame.columns or y not in frame.columns:
        warnings.warn(
            f"read_one_plan_workbook: {sheet!r} has no site coordinates ({x!r}, {y!r}); "
            "its FMU names were not matched to fmu_boundary.",
            stacklevel=3,
        )
        return frame
    type_col = cfg.columns.get("site_type")
    if site_types is not None and type_col not in frame.columns:
        site_types = None
    return assign_zones_spatial(
        frame,
        boundary,
        polygon_zone_col=name_col,
        nearest_max_distance=nearest_m,
        site_types=site_types,
        keep_existing=True,
        original_col=f"{zone} (workbook)",
        zone_col=zone,
        unmatched=cfg.unassigned_label or "Unassigned",
        config=cfg,
    )


def label_unassigned_sites(
    df: pd.DataFrame,
    *,
    label: str | None = None,
    zone_cols: list[str] | None = None,
    site_col: str | None = None,
    sheet: str | None = None,
    config: str | Path | Any | None = None,
) -> pd.DataFrame:
    """Give rows with a blank zone an explicit label, and warn which sites they are.

    FMU / zone summaries otherwise drop such rows without saying so (in the Horizons
    workbooks, coastal beach sites have no FMU or subzone).

    Args:
        df: Results table.
        label: Label for blank zones (default ``config.unassigned_label``; ``"No FMU"``
            in the One Plan preset). An empty label only warns.
        zone_cols: Columns to fill (default the mapped ``zone`` and ``subzone`` columns).
        site_col: Site column named in the warning (default ``config.columns["site_id"]``).
        sheet: Sheet name for the warning text.

    Returns:
        Copy of ``df`` with blank zones labelled (``df`` itself when none are blank).
    """
    import warnings

    from stplot.config import ensure_config

    cfg = ensure_config(config)
    lab = cfg.unassigned_label if label is None else label
    cols = zone_cols or [cfg.columns.get("zone"), cfg.columns.get("subzone")]
    cols = [c for c in dict.fromkeys(cols) if c and c in df.columns]
    if not cols:
        return df
    blank = df[cols[0]].isna() | (df[cols[0]].astype(str).str.strip() == "")
    if blank.any():
        r_site = site_col or cfg.columns.get("site_id")
        sites = (
            sorted(df.loc[blank, r_site].dropna().astype(str).unique())
            if r_site in df.columns
            else []
        )
        where = f" in {sheet!r}" if sheet else ""
        shown = ", ".join(sites[:6]) + (" …" if len(sites) > 6 else "")
        action = f"labelled {lab!r}" if lab else "left blank (dropped by zone summaries)"
        warnings.warn(
            f"{len(sites)} site(s) ({int(blank.sum())} rows){where} have no {cols[0]!r}; "
            f"{action}: {shown}",
            stacklevel=2,
        )
    if not lab:
        return df
    out = df.copy()
    for c in cols:
        miss = out[c].isna() | (out[c].astype(str).str.strip() == "")
        if miss.any():
            if isinstance(out[c].dtype, pd.CategoricalDtype):
                out[c] = out[c].astype(object)
            out.loc[miss, c] = lab
    return out


def restore_pass_flags(
    df: pd.DataFrame,
    cols: list[str | None] | None = None,
    *,
    config: str | Path | Any | None = None,
) -> pd.DataFrame:
    """Turn pass/fail columns that pandas read as 1.0 / 0.0 back into True / False.

    Excel / CSV columns of TRUE / FALSE with some blank cells are read by pandas as
    floats (1.0 / 0.0 / NaN), which plots would treat as numbers. Columns holding only
    0 and 1 become nullable booleans; blanks stay missing (not counted as met or not
    met). Other columns are left alone.

    Args:
        df: Table to fix.
        cols: Columns to check (default the mapped ``state_band`` column and
            ``SitePasses``).

    Returns:
        Copy of ``df`` with the columns converted.
    """
    from stplot.config import ensure_config

    if cols is None:
        cfg = ensure_config(config)
        cols = [cfg.columns.get("state_band"), "SitePasses"]
    df = df.copy()
    for col in dict.fromkeys(c for c in cols if c):
        if col not in df.columns:
            continue
        s = df[col]
        if pd.api.types.is_bool_dtype(s) or not pd.api.types.is_numeric_dtype(s):
            continue
        vals = set(s.dropna().unique())
        if vals and vals <= {0, 1}:
            df[col] = s.map({1: True, 0: False}).astype("boolean")
    return df


_restore_pass_flags = restore_pass_flags
