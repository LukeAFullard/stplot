"""Per-FMU One Plan figure export: summary card, most-failed criteria and site map for every
FMU, ready for a ZIP or the One Plan Word template's FMU chapters."""

from __future__ import annotations

import zipfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import pandas as pd

from stplot.config import Config, ensure_config, resolve_column
from stplot.plots.batch import slugify
from stplot.plots.compliance import (
    _period_sort_key,
    criteria_failure_ranking,
    one_plan_fmu_card,
    site_compliance_map,
)
from stplot.plots.export import save_figure
from stplot.transform.columns import validate_columns
from stplot.transform.compliance import (
    _counts,
    _with_status,
    counted_label,
    counted_statuses,
    summarise_compliance_change,
)
from stplot.transform.ordering import ordered_levels
from stplot.transform.status import (
    describe_flow_rule,
    describe_result_selection,
    site_type_filter,
)

FMU_FIGURES = ("card", "ranking", "map")


def _n(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


def _fmt_pct(v: Any) -> str:
    return "–" if pd.isna(v) else f"{float(v):.0f}%"


@site_type_filter
def export_one_plan_fmu_figures(
    df: pd.DataFrame,
    output_dir: str | Path,
    *,
    fmus: Sequence[str] | None = None,
    figures: Sequence[str] = FMU_FIGURES,
    period: str | None = None,
    previous_period: str | None = None,
    consistent_sites: bool = True,
    fmu_col: str | None = None,
    subzone_col: str | None = None,
    period_col: str | None = None,
    site_col: str | None = None,
    result_col: str | None = None,
    filter_col: str | None = None,
    boundary: Any = None,
    map_ring_size: float = 0.03,
    file_format: str = "png",
    zip_path: str | Path | None = None,
    card_kwargs: dict[str, Any] | None = None,
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    config: str | Path | Config | None = None,
) -> list[dict[str, Any]]:
    """Export the One Plan FMU figures for every FMU, plus text for the Word report.

    For each FMU (in the configured group order) this saves:

    - ``card``: :func:`one_plan_fmu_card` (change since the previous period on the same
      sites when ``consistent_sites``);
    - ``ranking``: :func:`criteria_failure_ranking` for the FMU's sites;
    - ``map``: :func:`site_compliance_map` with the FMU's sites in colour.

    A figure that cannot be drawn for an FMU (e.g. no failed criteria, no coordinates) is
    left out of that FMU's entry rather than stopping the export.

    The returned list plugs straight into the One Plan Word template's FMU loop::

        fmus = stp.plots.export_one_plan_fmu_figures(df, "figs/fmu", config=cfg)
        stp.reporting.render_docx_report(tpl, "report.docx", context={"fmus": fmus, ...})

    Required columns (config keys): ``fmu_col`` (``"zone"``), ``site_col``
    (``"site_id"``), ``result_col`` (``"state_band"``); see the plot functions for the
    rest. ``subzone_col`` (``"subzone"``) fills the subzone table when present.

    Args:
        df: One Plan results for all FMUs and periods.
        output_dir: Folder for the images (created if needed).
        fmus: FMUs to export (default: all, in the configured order).
        figures: Any of ``"card"``, ``"ranking"``, ``"map"``.
        period: Period to report (default: the latest).
        previous_period: Period the card compares with (default: the one before).
        consistent_sites: Score the card's change on the same site × criterion results.
        boundary: Optional FMU / region outlines for the maps (needs ``stplot[geo]``).
        map_ring_size: Ring radius on the maps, as a share of the map's extent (larger
            than the region map's, as an FMU map covers a smaller area).
        file_format: Image format (``"png"``, ``"svg"``, ``"pdf"``).
        zip_path: Also write every image into this ZIP file.
        card_kwargs: Extra keyword arguments for :func:`one_plan_fmu_card`.
        count_statuses: Statuses counted as met / not met (default
            ``config.result_filter``, else Final). Used by every figure and sentence.
        flow_limited: ``"count"`` / ``"interim"`` / ``"exclude"`` for results whose flow
            record was insufficient (config key ``"flow_ok"``, One Plan ``FlowOK``).

    Returns:
        One dict per FMU with ``name``, ``summary`` (a drafted sentence), ``subzones``
        (rows with ``subzone``, ``site_group``, ``pct_pass``, ``status``) and, for each
        figure drawn, ``<figure>_fig`` (image path) and ``<figure>_caption``.
    """
    unknown = set(figures) - set(FMU_FIGURES)
    if unknown:
        raise ValueError(
            f"export_one_plan_fmu_figures: unknown figures {sorted(unknown)}; "
            f"choose from {list(FMU_FIGURES)}."
        )
    cfg = ensure_config(config)
    r_fmu = resolve_column(fmu_col, cfg, "zone")
    r_site = resolve_column(site_col, cfg, "site_id")
    r_res = resolve_column(result_col, cfg, "state_band")
    validate_columns(df, [r_fmu, r_site, r_res], context="export_one_plan_fmu_figures")
    r_per = period_col or cfg.columns.get("period")
    r_sub = subzone_col or cfg.columns.get("subzone")
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    counted, fl = counted_statuses(count_statuses, flow_limited, cfg)
    sel = {"count_statuses": counted, "flow_limited": fl}
    basis_text = describe_result_selection(counted, fl, cfg, df=df, flow_note=False)
    flow_sentence = describe_flow_rule(counted, fl, cfg, df=df)
    lbl = counted_label(counted, cfg)
    several = len(counted) > 1  # e.g. Final and Interim, counted together
    combined = f"{basis_text} combined" if several else basis_text

    has_per = bool(r_per and r_per in df.columns)
    periods = (
        sorted(df[r_per].dropna().astype(str).unique(), key=_period_sort_key) if has_per else []
    )
    if has_per and period is None and periods:
        period = periods[-1]
    if has_per and previous_period is None and period in periods:
        i = periods.index(str(period))
        previous_period = periods[i - 1] if i > 0 else None
    cur_all = df[df[r_per].astype(str) == str(period)] if has_per and period else df

    names = (
        [str(f) for f in fmus]
        if fmus is not None
        else ordered_levels(
            cur_all[r_fmu].dropna().astype(str),
            col=r_fmu,
            kind="groups",
            default="sorted",
            config=cfg,
        )
    )
    change_tab = None
    if has_per and period and previous_period:
        change_tab = summarise_compliance_change(
            df,
            period=str(period),
            previous_period=str(previous_period),
            group_col=r_fmu,
            site_col=site_col,
            period_col=r_per,
            result_col=r_res,
            filter_col=filter_col,
            consistent=consistent_sites,
            config=cfg,
            **sel,
        ).set_index(r_fmu)

    entries: list[dict[str, Any]] = []
    written: list[Path] = []
    for name in names:
        cur = cur_all[cur_all[r_fmu].astype(str).str.strip() == name.strip()]
        if cur.empty:
            continue
        slug = slugify(name)
        entry: dict[str, Any] = {"name": name}

        w = _with_status(cur, r_res, filter_col, cfg, **sel)
        tot = _counts(w.assign(_all="all"), ["_all"]).iloc[0]
        when = f" in {period}" if period else ""
        summary = (
            f"{int(tot['n_met'])} of {int(tot['n_counted'])} {lbl} One Plan results met their "
            f"criteria ({_fmt_pct(tot['pct_met'])}) at {_n(cur[r_site].nunique(), 'site')}{when}."
        )
        if int(tot["n_interim_counted"]):
            n_int, m_int = int(tot["n_interim_counted"]), int(tot["n_interim_met"])
            summary += (
                f" Of these, {int(tot['n_met']) - m_int} of {int(tot['n_counted']) - n_int} "
                f"Final and {m_int} of {n_int} Interim results met their criteria."
            )
        if change_tab is not None and name in change_tab.index:
            ch = change_tab.loc[name]
            if pd.notna(ch["change_pts"]):
                d = float(ch["change_pts"])
                move = (
                    "unchanged"
                    if abs(d) < 0.5
                    else f"{'up' if d > 0 else 'down'} {_n(round(abs(d)), 'point')}"
                )
                basis = (
                    f"on the same {_n(int(ch['n_sites']), 'site')}"
                    if consistent_sites
                    else "across all results"
                )
                summary += (
                    f" Compared {basis}, compliance was {move} since {previous_period} "
                    f"({_fmt_pct(ch['pct_met_previous'])} to {_fmt_pct(ch['pct_met'])})."
                )
        not_counted = [
            f"{int(tot[k])} {word}"
            for k, word in (
                ("n_interim", "Interim"),
                ("n_insufficient", "Insufficient"),
                ("n_excluded", "flow-limited"),
            )
            if tot[k]
        ]
        if not_counted:
            joined = (
                not_counted[0]
                if len(not_counted) == 1
                else ", ".join(not_counted[:-1]) + " and " + not_counted[-1]
            )
            summary += f" {joined} results are not counted."
        if tot["n_flow_limited"]:
            summary += (
                f" {int(tot['n_flow_limited'])} of the counted results had insufficient flow data."
            )
        entry["summary"] = summary

        rows = []
        if r_sub and r_sub in cur.columns:
            sub_tab = _counts(w[w[r_sub].notna()], [r_sub])
            order = ordered_levels(
                sub_tab[r_sub].astype(str),
                col=r_sub,
                kind="groups",
                default="sorted",
                config=cfg,
            )
            sub_tab = sub_tab.set_index(sub_tab[r_sub].astype(str)).loc[order]
            for sz, r in sub_tab.iterrows():
                rows.append(
                    {
                        "subzone": sz,
                        "site_group": "All sites",
                        "pct_pass": _fmt_pct(r["pct_met"]),
                        "status": f"{int(r['n_met'])} of {int(r['n_counted'])} met"
                        + (f"; {int(r['n_interim'])} Interim" if r["n_interim"] else ""),
                    }
                )
        entry["subzones"] = rows

        jobs = {
            "card": lambda name=name, cur=cur: one_plan_fmu_card(
                df,
                name,
                fmu_col=r_fmu,
                period_col=r_per,
                period=period,
                previous_period=previous_period,
                site_col=r_site,
                result_col=r_res,
                filter_col=filter_col,
                boundary=boundary,
                consistent_sites=consistent_sites,
                config=cfg,
                **{**sel, **(card_kwargs or {})},
            ),
            "ranking": lambda name=name, cur=cur: criteria_failure_ranking(
                cur,
                result_col=r_res,
                filter_col=filter_col,
                top_n=10,
                title=f"{name}: criteria most often not met",
                config=cfg,
                **sel,
            ),
            "map": lambda name=name, cur=cur: site_compliance_map(
                cur_all,
                site_col=r_site,
                result_col=r_res,
                filter_col=filter_col,
                boundary=boundary,
                highlight_sites=cur[r_site].dropna().astype(str).unique().tolist(),
                zoom_to_highlight=True,
                zoom_to_area=name if boundary is not None else None,
                ring_size=map_ring_size,
                title=f"{name}: criteria met at each site",
                config=cfg,
                **sel,
            ),
        }
        captions = {
            "card": f"{name} FMU One Plan summary{when}. Counted: {combined}"
            + (" (the card also gives Final and Interim separately)" if several else "")
            + (
                "; the change since the previous period compares the same sites."
                if consistent_sites
                else "."
            )
            + (f" {flow_sentence}" if flow_sentence else ""),
            "ranking": f"One Plan criteria most often not met in the {name} FMU{when} "
            f"({combined}"
            + (
                "; Interim results not counted shown separately)."
                if "Interim" not in counted
                else "; Interim shown in a lighter shade)."
            ),
            "map": f"Criteria met and not met at each {name} FMU site{when} ({combined}).",
        }
        for key in figures:
            try:
                fig, _ = jobs[key]()
            except (ValueError, KeyError):
                continue
            path = out_dir / f"{slug}_{key}.{file_format}"
            save_figure(fig, path, config=cfg)
            plt.close(fig)
            written.append(path)
            entry[f"{key}_fig"] = path
            entry[f"{key}_caption"] = captions[key]
        entries.append(entry)

    if zip_path is not None:
        zp = Path(zip_path)
        zp.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as zf:
            for p in written:
                zf.write(p, arcname=p.name)
    return entries
