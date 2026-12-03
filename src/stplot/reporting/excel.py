"""Multi-sheet Excel "report pack" export for summary tables."""

from __future__ import annotations

import io
import re
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

from stplot.config import Config, ensure_config

_INVALID_SHEET_CHARS = re.compile(r"[\[\]:*?/\\]")


def _sheet_name(title: str, used: set[str]) -> str:
    """Excel-safe, unique sheet name (max 31 chars, no []:*?/\\)."""
    base = _INVALID_SHEET_CHARS.sub("-", str(title)).strip("' ") or "Sheet"
    base = base[:31]
    name, k = base, 2
    while name.lower() in used:
        suffix = f" ({k})"
        name = base[: 31 - len(suffix)] + suffix
        k += 1
    used.add(name.lower())
    return name


def export_excel_report_pack(
    tables: dict[str, pd.DataFrame],
    path: str | Path | io.BytesIO,
    *,
    readme: dict[str, Any] | None = None,
    title: str = "stplot report pack",
    include_config: bool = True,
    config: str | Path | Config | None = None,
) -> Path | io.BytesIO:
    """Write every summary table to its own sheet, preceded by a README sheet.

    The README sheet lists ``title``, the date, every ``readme`` entry (e.g. the filters
    and periods used), the config preset name and column mapping (when
    ``include_config``), and an index of the table sheets. Sheet names are made
    Excel-safe and unique; headers are bold and frozen; columns are auto-sized.

    Args:
        tables: Mapping of sheet title to DataFrame, in sheet order.
        path: Output ``.xlsx`` path (parent directories are created) or a ``BytesIO``.
        readme: Extra key/value rows for the README sheet.
        title: Heading on the README sheet.
        include_config: Add the active config name and column mapping to the README.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        The written path (or the ``BytesIO`` passed in).

    Raises:
        ImportError: If ``openpyxl`` is not installed (``pip install "stplot[excel]"``).
        ValueError: If ``tables`` is empty.
    """
    try:
        from openpyxl.styles import Font
        from openpyxl.utils import get_column_letter
    except ImportError as exc:  # pragma: no cover - depends on environment
        raise ImportError(
            'Excel report packs require openpyxl. Install with: pip install "stplot[excel]"'
        ) from exc
    if not tables:
        raise ValueError("export_excel_report_pack: no tables to export.")

    cfg = ensure_config(config)
    used: set[str] = {"readme"}
    sheet_names = {key: _sheet_name(key, used) for key in tables}

    rows: list[tuple[str, str]] = [(title, ""), ("Generated", date.today().isoformat())]
    rows += [(str(k), str(v)) for k, v in (readme or {}).items()]
    if include_config:
        rows.append(("Config preset", cfg.name))
        rows += [(f"Column: {k}", str(v)) for k, v in cfg.columns.items()]
    rows.append(("", ""))
    rows.append(("Sheet", "Contents"))
    rows += [(sheet_names[k], f"{k} ({len(df)} rows)") for k, df in tables.items()]
    readme_df = pd.DataFrame(rows, columns=["Item", "Value"])

    if isinstance(path, (str, Path)):
        out: Path | io.BytesIO = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
    else:
        out = path

    with pd.ExcelWriter(out, engine="openpyxl") as writer:
        readme_df.to_excel(writer, sheet_name="README", index=False, header=False)
        ws = writer.sheets["README"]
        ws["A1"].font = Font(bold=True, size=14)
        header_row = len(rows) - len(tables)
        ws.cell(row=header_row, column=1).font = Font(bold=True)
        ws.cell(row=header_row, column=2).font = Font(bold=True)

        for key, df in tables.items():
            name = sheet_names[key]
            frame = df.reset_index() if _has_meaningful_index(df) else df
            frame.to_excel(writer, sheet_name=name, index=False)
            sheet = writer.sheets[name]
            for cell in sheet[1]:
                cell.font = Font(bold=True)
            sheet.freeze_panes = "A2"

        for sheet in writer.sheets.values():
            for col_cells in sheet.columns:
                width = max(
                    (len(str(c.value)) for c in col_cells if c.value is not None), default=8
                )
                sheet.column_dimensions[get_column_letter(col_cells[0].column)].width = min(
                    max(width + 2, 8), 60
                )
    return out


def _has_meaningful_index(df: pd.DataFrame) -> bool:
    """True when the index carries labels (e.g. a transition matrix), not a RangeIndex."""
    return not isinstance(df.index, pd.RangeIndex) or df.index.name is not None
