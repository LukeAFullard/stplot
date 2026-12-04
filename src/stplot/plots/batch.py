"""Batch plot generation helper for looping across indicators, attributes, or FMUs."""

from __future__ import annotations

import inspect
import re
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.figure import Figure as MplFigure

from stplot.config import Config, ensure_config, resolve_column
from stplot.plots.export import save_figure
from stplot.transform.columns import validate_columns
from stplot.transform.ordering import ordered_levels


def slugify(value: str) -> str:
    """Convert an arbitrary label (e.g., ``'E. coli / 100mL'``) into a safe filename slug."""
    cleaned = re.sub(r"[^\w\-]+", "_", str(value).strip())
    return cleaned.strip("_") or "item"


def batch_export_by_group(
    df: pd.DataFrame,
    plot_fn: Callable[..., Any],
    output_dir: str | Path,
    *,
    group_col: str | None = None,
    group_key: str = "indicator",
    groups: Sequence[str] | None = None,
    filename_template: str = "{slug}.png",
    title_template: str | None = "{group}",
    subtitle_template: str | None = None,
    xlabel_template: str | None = None,
    ylabel_template: str | None = None,
    plot_kwargs: dict[str, Any] | None = None,
    per_group_kwargs: dict[str, dict[str, Any]] | None = None,
    min_rows: int = 1,
    config: str | Path | Config | None = None,
) -> dict[str, Path]:
    """Generate and export one plot per group (e.g., per indicator or per FMU).

    Supports format-string templates (with ``{group}`` and ``{slug}`` placeholders) for
    filenames, titles, subtitles, and axis labels, plus ``per_group_kwargs`` for custom
    overrides on specific indicators (e.g., custom y-axis units per analyte).

    Works seamlessly with Matplotlib (auto-closing each figure after saving), Plotly,
    and Folium plot templates.

    Args:
        df: Input DataFrame containing all groups.
        plot_fn: Any ``stplot.plots.*`` function accepting a DataFrame as its first argument.
        output_dir: Directory where exported figures will be written (created if needed).
        group_col: Column to split on. Defaults to ``config.columns[group_key]``.
        group_key: Config column key used when ``group_col`` is None (default ``"indicator"``).
        groups: Optional subset/order of group values to export. Defaults to all unique values.
        filename_template: Output filename pattern using ``{slug}`` or ``{group}``
            (e.g., ``"state_{slug}.png"`` or ``"lollipop_{slug}.html"``).
        title_template: Optional format string passed as ``title=...`` when supported.
        subtitle_template: Optional format string passed as ``subtitle=...`` when supported.
        xlabel_template: Optional format string passed as ``xlabel=...`` when supported.
        ylabel_template: Optional format string passed as ``ylabel=...`` when supported.
        plot_kwargs: Shared keyword arguments forwarded to every ``plot_fn`` call.
        per_group_kwargs: Optional mapping of ``{group_value: {kwarg: val}}`` merged on top
            of ``plot_kwargs`` for individual groups (e.g., custom ``ylabel`` units per analyte).
        min_rows: Minimum rows required in a group slice to generate a plot (default ``1``).
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Dictionary mapping each exported group label to its saved :class:`pathlib.Path`.
    """
    cfg = ensure_config(config)
    resolved_group = resolve_column(group_col, cfg, group_key)
    validate_columns(df, [resolved_group], context="batch_export_by_group")

    out_root = Path(output_dir)
    out_root.mkdir(parents=True, exist_ok=True)

    target_groups = (
        list(groups)
        if groups is not None
        else ordered_levels(
            df[resolved_group].dropna().astype(str),
            col=resolved_group,
            kind="groups",
            data=df,
            config=cfg,
        )
    )

    sig = inspect.signature(plot_fn)
    accepted_params = set(sig.parameters.keys())
    has_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values())

    def _supports(param: str) -> bool:
        return has_var_kw or param in accepted_params

    base_kwargs = dict(plot_kwargs or {})
    if _supports("config") and "config" not in base_kwargs:
        base_kwargs["config"] = cfg

    exported: dict[str, Path] = {}
    group_series = df[resolved_group].astype(str)

    for grp in target_groups:
        sub = df.loc[group_series == str(grp)].copy()
        if len(sub) < min_rows:
            continue

        slug = slugify(str(grp))
        fmt_vars = {"group": str(grp), "slug": slug}

        call_kwargs = dict(base_kwargs)
        for param_name, tmpl in (
            ("title", title_template),
            ("subtitle", subtitle_template),
            ("xlabel", xlabel_template),
            ("ylabel", ylabel_template),
        ):
            if tmpl is not None and _supports(param_name) and param_name not in call_kwargs:
                call_kwargs[param_name] = tmpl.format(**fmt_vars)

        if per_group_kwargs and str(grp) in per_group_kwargs:
            call_kwargs.update(per_group_kwargs[str(grp)])

        result = plot_fn(sub, **call_kwargs)
        fig = result[0] if isinstance(result, tuple) else result

        out_path = out_root / filename_template.format(**fmt_vars)
        try:
            saved = save_figure(fig, out_path, config=cfg)
        finally:
            if isinstance(fig, MplFigure):
                plt.close(fig)

        exported[str(grp)] = saved

    return exported
