"""Pre-flight data QA auditing and Full vs Preliminary results splitting."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

from stplot.config import Config, ensure_config, resolve_column
from stplot.transform.status import STATUS_FINAL, classify_data_status


def _is_ok_mask(
    series: pd.Series,
    ok_values: tuple[Any, ...] | list[Any] | None = None,
    config: str | Path | Config | None = None,
) -> pd.Series:
    """Return a boolean mask of Final (full / sufficient) records.

    Uses :func:`stplot.transform.classify_data_status`, so ``FilterOK=True``, ``nOK="OK"``
    and ``nOK="Final"`` are all full results.
    """
    return classify_data_status(series, ok_values=ok_values, config=config) == STATUS_FINAL


def split_full_and_preliminary(
    df: pd.DataFrame,
    *,
    filter_col: str | None = None,
    ok_values: tuple[Any, ...] | list[Any] | None = None,
    config: str | Path | Config | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split a results DataFrame into ``(full_df, preliminary_df)`` by data sufficiency.

    Full rows are those classed ``"Final"`` by :func:`stplot.transform.classify_data_status`
    (``FilterOK=True``, One Plan ``nOK = "Final"`` or legacy ``"OK"``). Everything else
    (``Interim`` and ``Insufficient``) goes to the preliminary frame, so no record is
    silently dropped. Use :func:`stplot.transform.split_by_data_status` to separate Interim
    from Insufficient.

    Args:
        df: Input results DataFrame (not mutated).
        filter_col: Column indicating data sufficiency (defaults to
            ``config.columns["filter_ok"]``).
        ok_values: Optional explicit collection of values treated as full/sufficient.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Tuple of ``(full_df, preliminary_df)`` copies.

    Raises:
        KeyError: If the resolved ``filter_col`` is not present in ``df``.
    """
    cfg = ensure_config(config)
    r_filter = resolve_column(filter_col, cfg, "filter_ok")
    if r_filter not in df.columns:
        available = ", ".join(map(str, df.columns))
        raise KeyError(
            f"split_full_and_preliminary: Data-sufficiency column '{r_filter}' not found. "
            f"Available columns: [{available}]."
        )

    mask = _is_ok_mask(df[r_filter], ok_values=ok_values, config=cfg)
    full_df = df.loc[mask].copy().reset_index(drop=True)
    prelim_df = df.loc[~mask].copy().reset_index(drop=True)
    return full_df, prelim_df


@dataclass
class AuditReport:
    """Structured pre-flight QA audit report for a state or trends results DataFrame."""

    n_rows: int
    n_cols: int
    config_name: str
    missing_columns: list[str] = field(default_factory=list)
    filter_col: str | None = None
    n_full: int = 0
    n_preliminary: int = 0
    pct_full: float = 100.0
    preliminary_reasons: dict[str, int] = field(default_factory=dict)
    n_duplicates: int = 0
    duplicate_key_cols: list[str] = field(default_factory=list)
    n_unassigned_zones: int = 0
    n_missing_coords: int = 0
    unmapped_labels: list[str] = field(default_factory=list)
    unmapped_directions: list[str] = field(default_factory=list)
    status_counts: dict[str, int] = field(default_factory=dict)
    unrecognised_status_values: list[str] = field(default_factory=list)
    issue_counts: dict[str, int] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    @property
    def has_warnings(self) -> bool:
        """Return True if any QA warnings were recorded."""
        return len(self.warnings) > 0

    def to_dict(self) -> dict[str, Any]:
        """Serialize the audit report to a plain dictionary."""
        return {
            "n_rows": self.n_rows,
            "n_cols": self.n_cols,
            "config_name": self.config_name,
            "missing_columns": list(self.missing_columns),
            "filter_col": self.filter_col,
            "n_full": self.n_full,
            "n_preliminary": self.n_preliminary,
            "pct_full": round(self.pct_full, 1),
            "preliminary_reasons": dict(self.preliminary_reasons),
            "n_duplicates": self.n_duplicates,
            "duplicate_key_cols": list(self.duplicate_key_cols),
            "n_unassigned_zones": self.n_unassigned_zones,
            "n_missing_coords": self.n_missing_coords,
            "unmapped_labels": list(self.unmapped_labels),
            "unmapped_directions": list(self.unmapped_directions),
            "status_counts": dict(self.status_counts),
            "unrecognised_status_values": list(self.unrecognised_status_values),
            "issue_counts": dict(self.issue_counts),
            "warnings": list(self.warnings),
        }

    def to_dataframe(self) -> pd.DataFrame:
        """Return a concise 2-column QA summary DataFrame suitable for tables/HTML."""
        rows = [
            ("Total Rows", f"{self.n_rows:,}"),
            ("Config Preset", self.config_name),
            (
                "Full Results (OK)",
                f"{self.n_full:,} ({self.pct_full:.1f}%)" if self.filter_col else "Not checked",
            ),
            (
                "Preliminary / Insufficient",
                f"{self.n_preliminary:,}" if self.filter_col else "Not checked",
            ),
            (
                "Final / Interim / Insufficient",
                " / ".join(
                    f"{self.status_counts.get(k, 0):,}"
                    for k in ("Final", "Interim", "Insufficient")
                )
                if self.status_counts
                else "Not checked",
            ),
            ("Duplicate Key Rows", f"{self.n_duplicates:,}"),
            ("Unassigned / Missing FMUs", f"{self.n_unassigned_zones:,}"),
            ("Missing Coordinates (X/Y)", f"{self.n_missing_coords:,}"),
            (
                "Unmapped Indicator Labels",
                ", ".join(self.unmapped_labels) if self.unmapped_labels else "None",
            ),
            (
                "Unmapped Indicator Directions",
                ", ".join(self.unmapped_directions) if self.unmapped_directions else "None",
            ),
            (
                "Data Issues (find_data_issues)",
                ", ".join(f"{k}: {v:,}" for k, v in self.issue_counts.items())
                if self.issue_counts
                else "None",
            ),
        ]
        return pd.DataFrame(rows, columns=["Check", "Result"])

    def summary_text(self) -> str:
        """Return a human-readable multi-line QA summary."""
        lines = [
            f"stplot Pre-Flight QA Audit ({self.config_name}): "
            f"{self.n_rows:,} rows × {self.n_cols} cols",
        ]
        if self.filter_col:
            lines.append(
                f"  • Data sufficiency ({self.filter_col}): "
                f"{self.n_full:,} Full ({self.pct_full:.1f}%) | "
                f"{self.n_preliminary:,} Preliminary"
            )
            if self.preliminary_reasons:
                breakdown = ", ".join(f"{k}: {v}" for k, v in self.preliminary_reasons.items())
                lines.append(f"    Breakdown: {breakdown}")
        if self.warnings:
            lines.append("  • Warnings:")
            for w in self.warnings:
                lines.append(f"    - {w}")
        else:
            lines.append("  • Status: All checks passed with no warnings.")
        return "\n".join(lines)


def audit_results_data(
    df: pd.DataFrame,
    *,
    required_keys: list[str] | tuple[str, ...] | None = None,
    site_col: str | None = None,
    indicator_col: str | None = None,
    period_col: str | None = None,
    zone_col: str | None = None,
    filter_col: str | None = None,
    x_col: str | None = None,
    y_col: str | None = None,
    attribute_col: str | None = None,
    ok_values: tuple[Any, ...] | list[Any] | None = None,
    check_issues: bool = True,
    config: str | Path | Config | None = None,
) -> AuditReport:
    """Run a non-mutating pre-flight QA audit on a state or trends results DataFrame.

    Checks schema completeness, data sufficiency (Final / Interim / Insufficient from
    ``FilterOK`` / ``nOK``, including unrecognised status labels), duplicate
    ``(site, indicator[, attribute], period)`` rows, unassigned FMUs/zones, missing
    coordinates, indicator codes missing from ``config.labels`` or
    ``config.indicator_directions`` (directions are also inferred from a ``below_passes``
    column when present), and, with ``check_issues``, the row-level checks of
    :func:`stplot.transform.find_data_issues` (counts in ``issue_counts``).

    Returns:
        An :class:`AuditReport` instance with ``.summary_text()``, ``.to_dataframe()``,
        and ``.to_dict()``.
    """
    cfg = ensure_config(config)
    warnings: list[str] = []

    def _opt_col(override: str | None, key: str) -> str | None:
        if override is not None:
            return override
        return cfg.columns.get(key)

    r_site = _opt_col(site_col, "site_id")
    r_ind = _opt_col(indicator_col, "indicator")
    r_period = _opt_col(period_col, "period")
    r_zone = _opt_col(zone_col, "zone")
    r_filter = _opt_col(filter_col, "filter_ok")
    r_x = _opt_col(x_col, "x")
    r_y = _opt_col(y_col, "y")
    r_attr = _opt_col(attribute_col, "attribute")

    # 1. Missing required columns
    missing_cols: list[str] = []
    if required_keys:
        for k in required_keys:
            col_name = cfg.columns.get(k, k)
            if col_name not in df.columns:
                missing_cols.append(col_name)
        if missing_cols:
            warnings.append(f"Missing expected column(s): {missing_cols}")

    # 2. Full vs Preliminary split
    n_rows = len(df)
    status_counts: dict[str, int] = {}
    unrecognised: list[str] = []
    n_full = n_rows
    n_prelim = 0
    pct_full = 100.0 if n_rows > 0 else 0.0
    prelim_reasons: dict[str, int] = {}
    used_filter: str | None = None

    if r_filter and r_filter in df.columns:
        used_filter = r_filter
        mask = _is_ok_mask(df[r_filter], ok_values=ok_values, config=cfg)
        n_full = int(mask.sum())
        n_prelim = int((~mask).sum())
        pct_full = (100.0 * n_full / n_rows) if n_rows > 0 else 0.0
        if n_prelim > 0:
            raw_non_ok = df.loc[~mask, r_filter].fillna("<NaN>").astype(str)
            prelim_reasons = {str(k): int(v) for k, v in raw_non_ok.value_counts().items()}
            warnings.append(
                f"{n_prelim:,} preliminary/insufficient row(s) found in '{r_filter}' "
                f"({100.0 - pct_full:.1f}%). Use split_full_and_preliminary() before plotting."
            )
        from stplot.transform.status import _norm, status_lookup

        status = classify_data_status(df[r_filter], ok_values=ok_values, config=cfg)
        status_counts = {k: int(v) for k, v in status.value_counts().items()}
        if ok_values is None:
            lookup = status_lookup(cfg)
            unrecognised = sorted({str(v) for v in df[r_filter].dropna() if _norm(v) not in lookup})
            if unrecognised:
                warnings.append(
                    f"Unrecognised data-status value(s) in '{r_filter}' treated as "
                    f"Insufficient: {unrecognised[:10]}. Add them to config.status_values."
                )

    # 3. Duplicate key rows
    # One indicator can have several criteria (One Plan E. coli has 6), so the attribute
    # column is part of the key when present.
    dup_keys = [c for c in (r_site, r_ind, r_attr, r_period) if c and c in df.columns]
    dup_keys = list(dict.fromkeys(dup_keys))
    n_dups = int(df.duplicated(subset=dup_keys, keep=False).sum()) if len(dup_keys) >= 2 else 0
    if n_dups > 0:
        warnings.append(f"{n_dups:,} duplicate row(s) detected on {dup_keys}.")

    # 4. Unassigned / missing zones (check zone, falling back to fmu)
    n_unassigned = 0
    zone_target = r_zone if (r_zone and r_zone in df.columns) else cfg.columns.get("fmu")
    if zone_target and zone_target in df.columns:
        z_str = df[zone_target].fillna("").astype(str).str.strip().str.lower()
        n_unassigned = int(z_str.isin({"", "unassigned", "nan", "none"}).sum())
        if n_unassigned > 0:
            warnings.append(f"{n_unassigned:,} row(s) have missing or unassigned '{zone_target}'.")

    # 5. Missing coordinates
    n_missing_coords = 0
    if r_x and r_y and r_x in df.columns and r_y in df.columns:
        x_num = pd.to_numeric(df[r_x], errors="coerce")
        y_num = pd.to_numeric(df[r_y], errors="coerce")
        n_missing_coords = int((x_num.isna() | y_num.isna()).sum())
        if n_missing_coords > 0:
            warnings.append(f"{n_missing_coords:,} row(s) are missing numeric '{r_x}'/'{r_y}'.")

    # 6. Unmapped indicators (labels & directions)
    unmapped_labels: list[str] = []
    unmapped_dirs: list[str] = []
    if r_ind and r_ind in df.columns:
        inds = sorted(df[r_ind].dropna().astype(str).unique().tolist())
        lbl_keys = {k.lower() for k in cfg.labels}
        dir_keys = {k.lower() for k in cfg.indicator_directions}
        unmapped_labels = [i for i in inds if i.lower() not in lbl_keys]
        unmapped_dirs = [i for i in inds if i.lower() not in dir_keys]
        r_below = cfg.columns.get("below_passes")
        if r_below and r_below in df.columns:
            from stplot.transform.checks import infer_indicator_directions

            inferred = infer_indicator_directions(
                df, indicator_col=r_ind, below_passes_col=r_below, config=cfg
            )
            conflicts = [
                f"{k} (config {cfg.indicator_directions[k]}, criteria {v})"
                for k, v in inferred.items()
                if k in cfg.indicator_directions and v != cfg.indicator_directions[k]
            ]
            if conflicts:
                warnings.append(
                    f"Indicator direction(s) disagree with the criteria's {r_below}: {conflicts}"
                )
            unmapped_dirs = [i for i in unmapped_dirs if inferred.get(i) in (None, "mixed")]
        if unmapped_dirs:
            warnings.append(
                f"Indicator(s) not in config.indicator_directions (defaulting to lower_is_better): "
                f"{unmapped_dirs}"
            )

    issue_counts: dict[str, int] = {}
    if check_issues:
        from stplot.transform.checks import find_data_issues

        issues = find_data_issues(
            df,
            site_col=r_site,
            indicator_col=r_ind,
            period_col=r_period,
            filter_col=r_filter,
            config=cfg,
        )
        issue_counts = {str(k): int(v) for k, v in issues["Issue"].value_counts().items()}
        serious = issues[issues["Severity"] != "info"]["Issue"].value_counts()
        if not serious.empty:
            warnings.append(
                "Data issues found (run find_data_issues() for the rows): "
                + ", ".join(f"{k} ({v})" for k, v in serious.items())
            )

    return AuditReport(
        n_rows=n_rows,
        n_cols=len(df.columns),
        config_name=cfg.name,
        missing_columns=missing_cols,
        filter_col=used_filter,
        n_full=n_full,
        n_preliminary=n_prelim,
        pct_full=pct_full,
        preliminary_reasons=prelim_reasons,
        n_duplicates=n_dups,
        duplicate_key_cols=dup_keys,
        n_unassigned_zones=n_unassigned,
        n_missing_coords=n_missing_coords,
        unmapped_labels=unmapped_labels,
        unmapped_directions=unmapped_dirs,
        status_counts=status_counts,
        unrecognised_status_values=unrecognised,
        issue_counts=issue_counts,
        warnings=warnings,
    )
