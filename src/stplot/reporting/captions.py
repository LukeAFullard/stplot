"""Automated figure and table caption generators with sequential numbering."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from stplot.config import Config, ensure_config, resolve_label
from stplot.transform.qa import split_full_and_preliminary


def generate_figure_caption(
    chart_description: str,
    *,
    df: pd.DataFrame | None = None,
    indicator: str | None = None,
    scope: str | None = None,
    period: str | None = None,
    site_col: str | None = None,
    filter_col: str | None = None,
    figure_number: int | str | None = None,
    prefix: str = "Figure",
    note: str | None = None,
    config: str | Path | Config | None = None,
) -> str:
    """Generate a standardized, data-aware caption for a report figure or table.

    Automatically resolves human-readable indicator/FMU labels (including macrons) and,
    when ``df`` is supplied, computes unique site counts plus Full vs Preliminary record
    counts (via ``FilterOK`` / ``nOK``) so captions never drift out of sync with the data.

    Args:
        chart_description: Core description of what the figure shows (e.g.,
            ``"NPS-FM State Band distribution by FMU"``).
        df: Optional DataFrame used to derive ``n`` site and data-sufficiency counts.
        indicator: Optional raw indicator code or display name (resolved via ``config.labels``).
        scope: Optional geographic or domain scope (e.g., ``"Manawatu"`` or ``"Rivers (SoE)"``).
        period: Optional reporting period string (e.g., ``"2021–2025"``).
        site_col: Optional site column override (defaults to ``config.columns["site_id"]``).
        filter_col: Optional data-sufficiency column override (defaults to
            ``config.columns["filter_ok"]``).
        figure_number: Optional number or chapter label (e.g., ``1`` or ``"2.1"``).
        prefix: Caption prefix (default ``"Figure"``; use ``"Table"`` for tables).
        note: Optional trailing note appended after a period.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Formatted caption string.
    """
    cfg = ensure_config(config)

    # Leading label
    lead = f"{prefix} {figure_number}: " if figure_number is not None else ""

    # Subject prefix from scope / indicator
    subject_parts: list[str] = []
    if scope:
        subject_parts.append(resolve_label(scope, cfg))
    if indicator:
        subject_parts.append(resolve_label(indicator, cfg))

    if subject_parts:
        body = f"{' — '.join(subject_parts)}: {chart_description.strip().rstrip('.')}"
    else:
        body = chart_description.strip().rstrip(".")

    # Parenthetical metadata (period, n sites, full vs preliminary)
    meta_parts: list[str] = []
    if period:
        meta_parts.append(str(period))

    if df is not None and len(df) > 0:
        r_site = site_col if site_col is not None else cfg.columns.get("site_id")
        r_filter = filter_col if filter_col is not None else cfg.columns.get("filter_ok")

        if r_filter and r_filter in df.columns:
            full_df, prelim_df = split_full_and_preliminary(df, filter_col=r_filter, config=cfg)
            if r_site and r_site in df.columns:
                n_full_sites = int(full_df[r_site].nunique())
                n_prelim_sites = int(prelim_df[r_site].nunique())
                if n_prelim_sites > 0:
                    meta_parts.append(
                        f"n = {n_full_sites:,} full sites, {n_prelim_sites:,} preliminary"
                    )
                else:
                    meta_parts.append(f"n = {n_full_sites:,} sites")
            else:
                if len(prelim_df) > 0:
                    meta_parts.append(f"n = {len(full_df):,} full, {len(prelim_df):,} preliminary")
                else:
                    meta_parts.append(f"n = {len(full_df):,} records")
        elif r_site and r_site in df.columns:
            meta_parts.append(f"n = {int(df[r_site].nunique()):,} sites")
        else:
            meta_parts.append(f"n = {len(df):,} records")

    meta_str = f" ({'; '.join(meta_parts)})" if meta_parts else ""
    note_str = f" {note.strip()}" if note else ""
    return f"{lead}{body}{meta_str}.{note_str}"


@dataclass
class CaptionTracker:
    """Stateful counter for automatically numbering figures and tables across a report."""

    chapter: int | str | None = None
    figure_count: int = 0
    table_count: int = 0
    config: str | Path | Config | None = None

    def set_chapter(self, chapter: int | str | None, *, reset: bool = True) -> None:
        """Switch to a new chapter prefix (e.g., ``2`` -> ``Figure 2.1``)."""
        self.chapter = chapter
        if reset:
            self.figure_count = 0
            self.table_count = 0

    def _fmt_num(self, count: int) -> str:
        return f"{self.chapter}.{count}" if self.chapter is not None else str(count)

    def next_figure(
        self,
        description: str,
        *,
        df: pd.DataFrame | None = None,
        indicator: str | None = None,
        scope: str | None = None,
        period: str | None = None,
        site_col: str | None = None,
        filter_col: str | None = None,
        note: str | None = None,
    ) -> str:
        """Increment the figure counter and return the formatted figure caption."""
        self.figure_count += 1
        return generate_figure_caption(
            description,
            df=df,
            indicator=indicator,
            scope=scope,
            period=period,
            site_col=site_col,
            filter_col=filter_col,
            figure_number=self._fmt_num(self.figure_count),
            prefix="Figure",
            note=note,
            config=self.config,
        )

    def next_table(
        self,
        description: str,
        *,
        df: pd.DataFrame | None = None,
        indicator: str | None = None,
        scope: str | None = None,
        period: str | None = None,
        site_col: str | None = None,
        filter_col: str | None = None,
        note: str | None = None,
    ) -> str:
        """Increment the table counter and return the formatted table caption."""
        self.table_count += 1
        return generate_figure_caption(
            description,
            df=df,
            indicator=indicator,
            scope=scope,
            period=period,
            site_col=site_col,
            filter_col=filter_col,
            figure_number=self._fmt_num(self.table_count),
            prefix="Table",
            note=note,
            config=self.config,
        )
