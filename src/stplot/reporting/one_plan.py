"""One-call One Plan compliance report: Word report, HTML companion and figures ZIP."""

from __future__ import annotations

import warnings
import zipfile
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import pandas as pd

from stplot.config import Config, ensure_config
from stplot.reporting.captions import CaptionTracker
from stplot.transform.status import select_site_types


def _period_key(value: str) -> tuple[int, str]:
    digits = "".join(ch if ch.isdigit() else " " for ch in str(value)).split()
    return (int(digits[-1]) if digits else 0, str(value))


def _site_type_rows(
    df: pd.DataFrame, types: Sequence[str], cfg: Config, status: str | None = None
) -> pd.DataFrame:
    """Rows of the given site types; ``status`` "repsite" / "impact" splits rivers by
    ``config.columns["site_status"]`` (Impact vs everything else)."""
    col = cfg.columns.get("site_type")
    if col and col in df.columns:
        keys = {t.lower() for t in types}
        df = df[df[col].astype(str).str.strip().str.lower().isin(keys)]
    elif "River" not in types:
        return df.iloc[0:0]  # no site-type column: treat every site as a river
    st_col = cfg.columns.get("site_status")
    if status and st_col and st_col in df.columns:
        is_impact = df[st_col].astype(str).str.strip().str.lower() == "impact"
        df = df[is_impact] if status == "impact" else df[~is_impact]
    elif status == "impact":
        return df.iloc[0:0]
    return df


def build_one_plan_report(
    df: pd.DataFrame,
    output_dir: str | Path,
    *,
    title: str = "One Plan Water Quality Compliance Report",
    region: str = "Horizons Region",
    author: str = "",
    executive_summary: str = "",
    period: str | None = None,
    previous_period: str | None = None,
    discharge_df: pd.DataFrame | None = None,
    boundary: Any = None,
    site_types: str | Sequence[str] | None = None,
    river_sites: str = "separate",
    extra_figures: Sequence[dict[str, Any]] | None = None,
    extra_tables: Sequence[dict[str, Any]] | None = None,
    template: str | Path | None = None,
    html: bool = True,
    figures_zip: bool = True,
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    progress: Callable[[str], None] | None = None,
    config: str | Path | Config | None = None,
) -> dict[str, Any]:
    """Draw every standard One Plan figure and write the Word report, HTML pack and ZIP.

    Uses the built-in One Plan Word template (:func:`create_one_plan_report_template`)
    unless ``template`` is given. For the reporting ``period`` (default: the latest) it
    draws, region-wide: criteria most often not met, the site compliance map, and pass /
    fail bars for river SoE sites, river impact sites, lakes, and estuary & coastal sites
    (each only when the data has those site types; config ``site_type`` /
    ``site_status``), plus the discharge chart when ``discharge_df`` is given. Each FMU
    gets a chapter with its summary card, ranking and map
    (:func:`stplot.plots.export_one_plan_fmu_figures`). Key findings are drafted from the
    counted results. Figures are numbered in document order.

    Args:
        df: One Plan results (all FMUs; several periods for the change since last time).
        output_dir: Folder for the report, HTML pack, ZIP and ``figures/``.
        title, region, author, executive_summary: Report text.
        period: Period to report (default: the latest in ``config.columns["period"]``).
        previous_period: Period the FMU cards compare with (default: the one before).
        discharge_df: One Plan discharge sheet, for the discharge chart.
        boundary: FMU / zone outlines for the maps (GeoDataFrame or file).
        site_types: Limit the whole report to these site types (default: all).
        river_sites: How river SoE (``site_status`` RepSite) and impact sites are shown:
            ``"separate"`` (default) draws a chart for each, ``"together"`` draws one
            chart with SoE and impact bars side by side for each criterion (never
            combined), ``"soe"`` / ``"impact"`` report only those river sites.
        extra_figures: More figures for the end of the report, each a dict with
            ``title``, ``caption`` and ``path`` (image file) or ``png_bytes``.
        extra_tables: Tables for the end of the report: dicts with ``title``,
            ``caption`` and ``df``.
        template: Custom ``.docx`` template (same placeholders as the built-in one).
        html: Also write the interactive HTML companion.
        figures_zip: Also write a ZIP of every figure.
        count_statuses, flow_limited: Which results count (default
            ``config.result_filter``; see :func:`stplot.transform.select_results`).
        progress: Optional callback receiving short progress messages.
        config: Config object, preset name or path (default ``"horizons_one_plan"``).

    Returns:
        Dict with ``docx``, ``html`` and ``zip`` paths (``None`` when not written),
        ``figures`` (list of image paths), ``fmus`` (the FMU entries) and
        ``key_findings``.
    """
    from stplot import plots as P
    from stplot.reporting.html_companion import build_html_companion
    from stplot.reporting.templates import create_one_plan_report_template
    from stplot.reporting.word import add_styled_table, render_docx_report
    from stplot.transform.compliance import summarise_criteria_failures
    from stplot.transform.status import describe_result_selection
    from stplot.transform.summaries import summarise_pass_rate

    cfg = ensure_config(config if config is not None else "horizons_one_plan")
    say = progress or (lambda _msg: None)
    sel = {"count_statuses": count_statuses, "flow_limited": flow_limited}
    df = select_site_types(df, site_types, config=cfg, context="build_one_plan_report")
    out = Path(output_dir)
    fig_dir = out / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)

    per_col = cfg.columns.get("period")
    has_per = bool(per_col and per_col in df.columns)
    periods = sorted(df[per_col].dropna().astype(str).unique(), key=_period_key) if has_per else []
    if period is None and periods:
        period = periods[-1]
    cur = df[df[per_col].astype(str) == str(period)] if has_per and period else df
    if cur.empty:
        raise ValueError(f"build_one_plan_report: no results for period {period!r}.")
    when = f" ({period})" if period else ""

    tracker = CaptionTracker()
    figures: list[Path] = []
    context: dict[str, Any] = {}
    html_items: list[dict[str, Any]] = []

    def _draw(slot: str, caption: str, draw: Callable[[], Any], title_: str) -> None:
        try:
            res = draw()
        except Exception as exc:  # a figure that cannot be drawn is left out
            warnings.warn(f"build_one_plan_report: {slot} skipped ({exc}).", stacklevel=3)
            return
        fig = res[0] if isinstance(res, tuple) else res
        path = fig_dir / f"{slot}.png"
        fig.savefig(path, dpi=int(cfg.export.dpi), bbox_inches="tight")
        plt.close(fig)
        figures.append(path)
        cap = tracker.next_figure(caption)
        context[f"{slot}_fig"] = path
        context[f"{slot}_caption"] = cap
        html_items.append({"type": "image", "title": title_, "path": path, "caption": cap})

    say("Drawing regional figures")
    _draw(
        "ranking",
        f"One Plan criteria most often not met across the region{when}.",
        lambda: P.criteria_failure_ranking(cur, site_types="all", config=cfg, **sel),
        "Criteria most often not met",
    )
    _draw(
        "site_map",
        f"Share of One Plan criteria met at each monitoring site{when}.",
        lambda: P.site_compliance_map(cur, boundary=boundary, site_types="all", config=cfg, **sel),
        "Criteria met at each site",
    )
    if river_sites not in {"separate", "together", "soe", "impact"}:
        raise ValueError(
            "build_one_plan_report: river_sites must be 'separate', 'together', 'soe' or "
            f"'impact', not {river_sites!r}."
        )
    soe = "river State of Environment (SoE) sites"
    groups: list[tuple[str, tuple[str, ...], str | None, str, str | None]] = []
    if river_sites == "together":
        groups.append(
            ("pass_fail_bar", ("River",), None, "river SoE and impact sites", "site_status")
        )
    if river_sites in {"separate", "soe"}:
        groups.append(("pass_fail_bar", ("River",), "repsite", soe, None))
    if river_sites in {"separate", "impact"}:
        groups.append(("rivers_impact", ("River",), "impact", "river impact sites", None))
    groups += [
        ("lakes", ("Lake",), None, "lake sites", None),
        ("lakes_coastal", ("Estuary", "Beach", "Coastal"), None, "estuary and coastal sites", None),
    ]
    st_col = cfg.columns.get("site_status")
    for slot, types, status, what, split in groups:
        sub = _site_type_rows(cur, types, cfg, status)
        if sub.empty:
            continue
        if split and not (st_col and st_col in sub.columns and sub[st_col].nunique() > 1):
            split, what = None, "river sites"
        extra = " SoE and impact sites are shown side by side." if split else ""
        if split:
            context["rivers_heading"] = "Rivers — SoE and Impact Sites"
        _draw(
            slot,
            f"Proportion of {what} meeting each One Plan criterion{when}.{extra}",
            lambda sub=sub, split=split: P.pass_fail_bar(sub, split_by=split, config=cfg, **sel),
            f"Criteria met — {what}",
        )
    if discharge_df is not None and not discharge_df.empty:
        dis = discharge_df
        if has_per and per_col in dis.columns and period:
            dis = dis[dis[per_col].astype(str) == str(period)]
        if not dis.empty:
            _draw(
                "discharge_card",
                f"Change in water quality below consented discharges{when}.",
                lambda: P.discharge_effect_chart(dis, config=cfg),
                "Discharges",
            )

    say("Drawing FMU chapters")
    fmus = P.export_one_plan_fmu_figures(
        df,
        fig_dir / "fmu",
        period=period,
        previous_period=previous_period,
        boundary=boundary,
        site_types="all",
        config=cfg,
        **sel,
    )
    fmu_items: list[dict[str, Any]] = []
    for entry in fmus:
        for key in ("card", "overview", "ranking", "map"):
            if f"{key}_fig" in entry:
                entry[f"{key}_caption"] = tracker.next_figure(entry.get(f"{key}_caption", ""))
                figures.append(Path(entry[f"{key}_fig"]))
                fmu_items.append(
                    {
                        "type": "image",
                        "title": f"{entry['name']} — {key}",
                        "path": entry[f"{key}_fig"],
                        "caption": entry[f"{key}_caption"],
                    }
                )

    say("Drafting key findings")
    basis = describe_result_selection(count_statuses, flow_limited, cfg, df=df)
    findings: list[str] = []
    res_col = cfg.columns.get("state_band")
    zone = cfg.columns.get("zone")
    try:
        whole = summarise_pass_rate(
            cur.assign(_all="Region"), group_col="_all", pass_values=["Pass"], config=cfg, **sel
        )
        row = whole.iloc[0]
        findings.append(
            f"{row['pct_pass']:.0f}% of {int(row['n']):,} {basis.lower()} met their One Plan "
            f"criteria across the region{when}."
        )
    except Exception:  # noqa: BLE001 - findings are best-effort text
        pass
    if zone in cur.columns and res_col in cur.columns:
        try:
            by_fmu = summarise_pass_rate(
                cur, group_col=zone, pass_values=["Pass"], config=cfg, **sel
            ).dropna(subset=["pct_pass"])
            unassigned = {cfg.unassigned_label or "Unassigned", "Unassigned"}
            by_fmu = by_fmu[(by_fmu["n"] > 0) & ~by_fmu[zone].astype(str).isin(unassigned)]
            by_fmu = by_fmu.sort_values("pct_pass")
            if len(by_fmu) > 1:
                hi, lo = by_fmu.iloc[-1], by_fmu.iloc[0]
                findings.append(
                    f"{hi[zone]} FMU had the highest share of criteria met "
                    f"({hi['pct_pass']:.0f}%); {lo[zone]} the lowest ({lo['pct_pass']:.0f}%)."
                )
        except Exception:  # noqa: BLE001
            pass
    try:
        fails = summarise_criteria_failures(cur, config=cfg, **sel)
        if not fails.empty and fails.iloc[0]["n_failed"] > 0:
            top = fails.iloc[0]
            findings.append(
                f"The criterion most often not met was {top['Label']} "
                f"({int(top['n_failed'])} of {int(top['n_counted'])} results)."
            )
    except Exception:  # noqa: BLE001
        pass

    context.update(
        {
            "report_title": title,
            "subtitle": " · ".join(b for b in (region, period) if b),
            "region_name": region,
            "reporting_period": period or "",
            "author": author,
            "executive_summary": executive_summary,
            "key_findings": findings,
            "data_sufficiency_notes": (
                f"Results counted: {basis}. Interim and insufficient results are listed "
                "but not counted as met or not met."
            ),
            "fmus": fmus,
        }
    )

    say("Writing the Word report")
    docx_path = out / "one_plan_report.docx"
    tpl = (
        Path(template)
        if template is not None
        else create_one_plan_report_template(out / "_template.docx", config=cfg)
    )
    render_docx_report(tpl, docx_path, context=context, config=cfg)
    if extra_figures or extra_tables:
        import docx

        doc = docx.Document(str(docx_path))
        if extra_figures:
            doc.add_heading("Additional figures", level=1)
            for i, item in enumerate(extra_figures, start=1):
                path = item.get("path")
                if path is None and item.get("png_bytes"):
                    path = fig_dir / f"extra_{i}.png"
                    Path(path).write_bytes(item["png_bytes"])
                if path is None:
                    continue
                figures.append(Path(path))
                cap = tracker.next_figure(item.get("caption", ""))
                doc.add_heading(str(item.get("title", f"Figure {i}")), level=2)
                doc.add_picture(str(path), width=docx.shared.Inches(6.2))
                doc.add_paragraph(cap)
                html_items.append(
                    {"type": "image", "title": item.get("title", ""), "path": path, "caption": cap}
                )
        if extra_tables:
            doc.add_heading("Summary tables", level=1)
            for item in extra_tables:
                doc.add_heading(str(item.get("title", "")), level=2)
                doc.add_paragraph(tracker.next_table(item.get("caption", "")))
                add_styled_table(doc, item["df"], config=cfg)
        doc.save(str(docx_path))

    html_path = None
    if html:
        say("Writing the HTML companion")
        sections = [
            {"title": "Region", "summary": " ".join(findings), "items": html_items},
        ]
        if fmu_items:
            sections.append({"title": "FMUs", "items": fmu_items})
        if extra_tables:
            sections.append(
                {
                    "title": "Tables",
                    "items": [
                        {"type": "table", "title": t.get("title", ""), "df": t["df"]}
                        for t in extra_tables
                    ],
                }
            )
        html_path = build_html_companion(
            out / "one_plan_report.html",
            title=title,
            sections=sections,
            region_name=region,
            reporting_period=period,
            author=author or None,
            config=cfg,
        )

    zip_path = None
    if figures_zip:
        zip_path = out / "one_plan_figures.zip"
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for p in figures:
                p = Path(p)
                arc = p.relative_to(fig_dir) if p.is_relative_to(fig_dir) else Path(p.name)
                zf.write(p, arcname=str(arc))
    return {
        "docx": docx_path,
        "html": html_path,
        "zip": zip_path,
        "figures": figures,
        "fmus": fmus,
        "key_findings": findings,
    }


__all__ = ["build_one_plan_report"]
