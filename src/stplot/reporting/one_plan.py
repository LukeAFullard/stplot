"""One-call One Plan compliance report: Word report, HTML companion and figures ZIP."""

from __future__ import annotations

import copy
import math
import warnings
import zipfile
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import pandas as pd

from stplot.config import Config, ensure_config, resolve_asset_path, resolve_label
from stplot.reporting.captions import CaptionTracker
from stplot.transform.status import WATER_BODIES, assign_water_body, select_site_types

RIVER_SITE_MODES = ("separate", "together", "soe", "impact")
_RIVERS = WATER_BODIES[:2]  # "River SoE", "River impact"
# Water bodies reported region-wide, not by FMU: (context key, water body, chapter, sites).
_WATER_BODY_CHAPTERS = (
    ("lakes", "Lake", "Lakes", "lake sites"),
    ("estuaries", "Estuary", "Estuaries", "estuary sites"),
    ("coastal", "Coastal", "Coastal and beach sites", "coastal and beach sites"),
)
_ALL_STATUSES = ("Final", "Interim", "Insufficient")
# Appendix C: one plot per FMU × variable × site type (each site type has its own criteria).
_APPENDIX_SITE_TYPES = (
    ("River", "river sites"),
    ("Lake", "lake sites"),
    ("Estuary", "estuary sites"),
    ("Beach", "coastal sites"),
)
_APPENDIX_MODES = ("figures", "table", "none")


def _appendix_mode(value: bool | str, name: str) -> str:
    """``True`` / ``False`` (older calls) mean a table / nothing."""
    mode = {True: "table", False: "none"}.get(value, value) if isinstance(value, bool) else value
    if mode not in _APPENDIX_MODES:
        raise ValueError(
            f"build_one_plan_report: {name} must be 'figures', 'table' or 'none', not {value!r}."
        )
    return str(mode)


def _period_key(value: str) -> tuple[int, str]:
    digits = "".join(ch if ch.isdigit() else " " for ch in str(value)).split()
    return (int(digits[-1]) if digits else 0, str(value))


def _fmt_num(value: Any) -> str:
    """Short text for a result or limit (3 significant figures; blank when missing)."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return "" if value is None or pd.isna(value) else str(value)
    return "" if math.isnan(v) else f"{v:.3g}"


def _first(g: pd.DataFrame, col: str) -> str:
    if col and col in g.columns and g[col].notna().any():
        return str(g[col].dropna().iloc[0])
    return ""


def _pct(n_met: int, n: int) -> str:
    return f"{100 * n_met / n:.0f}%" if n else "–"


def _change(n_met: int, n: int, p_met: int, p_n: int) -> str:
    if not (n and p_n):
        return "–"
    d = round(100 * (n_met / n - p_met / p_n))
    return f"{d:+d} point{'' if abs(d) == 1 else 's'}" if d else "no change"


def _met_counts(w: pd.DataFrame) -> tuple[int, int]:
    counted = w["_counted"].astype(bool)
    met = counted & w["_pass"].map(lambda v: v is True)
    return int(met.sum()), int(counted.sum())


def _met_of(w: pd.DataFrame, status: str) -> str:
    """``"met of counted"`` for the counted results with one data status."""
    n_met, n = _met_counts(w[w["_status"] == status])
    return f"{n_met} of {n}" if n else "–"


def _counting_note(statuses: list[str], present: set[str]) -> str:
    """Which statuses are combined in the met / not met counts and which are only listed."""
    counted = [s for s in statuses if s in present] or statuses
    rest = [s for s in (*_ALL_STATUSES, "Excluded") if s in present and s not in statuses]
    if len(counted) > 1:
        text = (
            f"{' and '.join(counted)} results are counted together as met or not met: "
            "percentages combine them, and they are also given separately where shown."
        )
    else:
        text = f"Only {counted[0]} results are counted as met or not met."
    if rest:
        text += f" {' and '.join(rest)} results are listed but not counted."
    return text


def _crosstab_sites(
    df: pd.DataFrame, rows: str, cols: str, site: str, row_order: list, col_order: list
) -> pd.DataFrame:
    """Distinct sites for each ``rows`` × ``cols`` pair, with totals."""
    tab = (
        df.groupby([rows, cols])[site]
        .nunique()
        .unstack(cols)
        .reindex(index=row_order, columns=col_order)
        .fillna(0)
        .astype(int)
    )
    tab["Total"] = df.groupby(rows)[site].nunique().reindex(row_order).fillna(0).astype(int)
    total = {col: int(df.loc[df[cols] == col, site].nunique()) for col in col_order}
    total["Total"] = int(df[site].nunique())
    tab.loc["Total"] = pd.Series(total)
    tab.index.name = rows
    tab.columns.name = None
    return tab.reset_index()


def _fit_print_width(fig: Any, width_in: float) -> None:
    """Resize a figure wider than its printed width to that width, so its text prints at
    the theme's sizes instead of being shrunk when placed in Word.

    Scatter markers shrink with the figure (they are drawn at a size in points, so would
    otherwise crowd each other), and grid-based figures are laid out again, growing in
    height where needed so each plot keeps a usable height next to full-size labels."""
    import contextlib

    w, h = fig.get_size_inches()
    if width_in <= 0 or w <= width_in * 1.02:
        return
    f = width_in / w
    axes = fig.get_axes()
    ax_h = max((a.get_position().height * h for a in axes), default=0.0)
    for a in axes:
        for coll in a.collections:
            sizes = coll.get_sizes() if hasattr(coll, "get_sizes") else None
            if sizes is not None and len(sizes):
                coll.set_sizes(sizes * f * f)
    # Keep at least 70% of the height: wide charts squashed to the same shape leave too
    # little room for their (now full-size) text.
    new_h = h * max(f, 0.7)
    fig.set_size_inches(width_in, new_h)
    if not (
        fig.get_layout_engine() is None
        and axes
        and all(getattr(a, "get_subplotspec", lambda: None)() is not None for a in axes)
    ):
        return
    want = min(ax_h, 2.8)
    with contextlib.suppress(Exception), warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for _ in range(3):
            fig.tight_layout()
            have = max(a.get_position().height for a in axes) * new_h
            if have >= want * 0.97:
                break
            new_h += want - have
            fig.set_size_inches(width_in, new_h)


_DOTS_NOTE = (
    " One shape per period; the latest is the largest, darkest circle. Dots resting on "
    "fewer than 5 results are faded."
)


def build_one_plan_report(
    df: pd.DataFrame,
    output_dir: str | Path,
    *,
    title: str = "One Plan Water Quality Compliance Report",
    region: str = "Horizons Region",
    author: str = "",
    executive_summary: str = "",
    abstract: str = "",
    text: dict[str, str] | None = None,
    period: str | None = None,
    previous_period: str | None = None,
    discharge_df: pd.DataFrame | None = None,
    boundary: Any = None,
    site_types: str | Sequence[str] | None = None,
    river_sites: str = "separate",
    max_sites_per_figure: int = 25,
    appendix_results: bool | str = "figures",
    appendix_pairs: str = "figures",
    appendix_discharge: str = "figures",
    appendix_qa: bool = False,
    max_sites_per_appendix_figure: int = 38,
    appendix_dpi: int = 200,
    data_rules: bool | dict[str, list[str]] | Sequence[tuple[str, Sequence[str]]] = True,
    fmu_site_types: Sequence[str] | None = None,
    fmu_ranking: bool = False,
    max_figure_height_mm: float | None = None,
    compress_images: bool | None = None,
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
    """Draw every standard One Plan figure and table and write the Word report, HTML
    pack and figures ZIP.

    Fills the built-in One Plan template (:func:`create_one_plan_report_template`)
    unless ``template`` is given. Sites are grouped by water body
    (:func:`stplot.transform.assign_water_body`: River SoE, River impact, Lake, Estuary,
    Coastal). For the reporting ``period`` (default: the latest):

    - **Executive summary**: drafted key findings and a headline table by water body
      (with the previous period when there is one).
    - **Methods 1.7**: the assumptions and data rules
      (:func:`stplot.reporting.one_plan_data_rules`, from the data and the result
      selection).
    - **Data summary**: sites, criteria and results by water body (with Final / Interim
      / Insufficient counts), sites by FMU and by period, a network map and a
      data-status chart.
    - **Regional results**: criteria met by water body (donuts, with every result
      together), the same by period, the criteria most often not met and the site
      compliance map.
    - **Lakes, Estuaries, Coastal** (region-wide, not by FMU): criteria met, a site ×
      criterion matrix and the change by period.
    - **Rivers**: criteria met (SoE and impact side by side), by FMU, criteria most
      often not met and the change by period at SoE sites; then for each FMU (each on a
      new page) its card, criteria met (and ranking with ``fmu_ranking``), map and site ×
      criterion matrices for SoE and impact sites (at most ``max_sites_per_figure`` sites
      per matrix).
    - **Above and below discharges**: river sites paired upstream / downstream of each
      discharge (:func:`stplot.transform.pair_discharge_sites`), their effect grid and a
      summary table, and the discharge consent chart when ``discharge_df`` is given.
    - **Appendices**: A sites, B criteria, C every result against its limit (one plot per
      FMU × variable × site type, each FMU on a new page), D results above and below
      each discharge (one plot per variable), E discharge consent results (one plot per
      condition), and F data checks (with ``appendix_qa``).

    Captions say which results each figure counts (e.g. "Final and Interim results
    combined; Interim shown in a lighter shade"). Sites are listed alphabetically in
    the matrices and tables unless ``config.category_orders`` gives a site order.

    Text is left as bracketed placeholders unless given: ``abstract``,
    ``executive_summary`` or any template text key in ``text`` (e.g.
    ``{"methods_network": "...", "conclusions": "..."}``). Figures and tables are
    numbered in document order. A figure that cannot be drawn is left out with a
    warning.

    Args:
        df: One Plan results (all FMUs; several periods for the change over time).
        output_dir: Folder for the report, HTML pack, ZIP and ``figures/``.
        title, region, author: Cover text.
        executive_summary, abstract: Report text (default: placeholders).
        text: More text for the template by key (see
            :func:`create_one_plan_report_template`).
        period: Period to report (default: the latest in ``config.columns["period"]``).
        previous_period: Period compared with (default: the one before).
        discharge_df: One Plan discharge sheet, for the discharge chart and appendix E.
        boundary: FMU / zone outlines for the maps (GeoDataFrame or file).
        site_types: Limit the whole report to these site types (default: all).
        river_sites: How river SoE (``site_status`` RepSite) and impact sites are shown:
            ``"separate"`` (default) side by side in the river charts and in their own
            sub-sections within each FMU; ``"together"`` side by side in the charts and
            in one matrix per FMU; ``"soe"`` / ``"impact"`` report only those river
            sites (the above / below discharge chapter still pairs both).
        max_sites_per_figure: Most sites in one site × criterion matrix.
        appendix_results: Appendix C as ``"figures"`` (default: each site's result
            against its limit, :func:`stplot.plots.result_limit_lollipop`), a ``"table"``
            of every result (long for a full region) or ``"none"``.
        appendix_pairs: Appendix D as ``"figures"`` (one
            :func:`stplot.plots.discharge_pair_dots` per variable), ``"table"`` or
            ``"none"``.
        appendix_discharge: Appendix E as ``"figures"`` (one annotated
            :func:`stplot.plots.discharge_effect_chart` per consent condition),
            ``"table"`` or ``"none"``.
        appendix_qa: Include Appendix F (data checks).
        max_sites_per_appendix_figure: Sites in one Appendix C plot (longer lists are
            split).
        appendix_dpi: Resolution of the appendix plots (lower keeps the file small).
        data_rules: Methods section 1.7: ``True`` drafts it with
            :func:`stplot.reporting.one_plan_data_rules`; a dict
            ``{heading: [bullets]}`` drafts it and adds your bullets (e.g. notes about
            your workbooks); a list of ``(heading, [bullets])`` replaces it; ``False``
            leaves it out.
        fmu_site_types: Site types whose FMU came from the FMU polygons (for the data
            rules text; see :func:`stplot.io.read_one_plan_workbook`).
        fmu_ranking: Also give each FMU a 'criteria most often not met' chart. Off by
            default: the FMU's criteria-met chart shows the same results (the
            region-wide ranking is always included).
        max_figure_height_mm: Shrink taller pictures to fit the page (default
            ``config.document.max_figure_height_mm``; 0 = no limit).
        compress_images: Store PNG pictures with fewer colours for a smaller file
            (default ``config.document.compress_images``).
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
        ``figures`` (list of image paths), ``tables`` (name → DataFrame), ``fmus`` (the
        FMU entries) and ``key_findings``.
    """
    from stplot import plots as P
    from stplot.plots.batch import slugify
    from stplot.reporting.data_rules import not_counted_text, one_plan_data_rules
    from stplot.reporting.html_companion import build_html_companion
    from stplot.reporting.templates import create_one_plan_report_template
    from stplot.reporting.word import (
        add_styled_table,
        compress_docx_images,
        fit_figures_to_page,
        render_docx_report,
    )
    from stplot.transform.checks import find_data_issues, summarise_data_issues
    from stplot.transform.compliance import (
        _with_status,
        counted_statuses,
        order_sites_by_compliance,
        summarise_criteria_failures,
    )
    from stplot.transform.filters import _to_pass_bool
    from stplot.transform.ordering import ordered_levels
    from stplot.transform.pairing import PAIR_EFFECTS, pair_discharge_sites
    from stplot.transform.status import describe_flow_rule, describe_result_selection
    from stplot.transform.summaries import summarise_pass_rate

    if river_sites not in RIVER_SITE_MODES:
        raise ValueError(
            "build_one_plan_report: river_sites must be 'separate', 'together', 'soe' or "
            f"'impact', not {river_sites!r}."
        )
    app_c = _appendix_mode(appendix_results, "appendix_results")
    app_d = _appendix_mode(appendix_pairs, "appendix_pairs")
    app_e = _appendix_mode(appendix_discharge, "appendix_discharge")
    cfg = ensure_config(config if config is not None else "horizons_one_plan")
    say = progress or (lambda _msg: None)
    sel = {"count_statuses": count_statuses, "flow_limited": flow_limited}
    df = select_site_types(df, site_types, config=cfg, context="build_one_plan_report")
    out = Path(output_dir)
    fig_dir = out / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)

    # --- columns, water bodies and periods ----------------------------------------
    c = cfg.columns
    site = c["site_id"]
    res_col = c.get("state_band", "")
    wb = c.get("water_body") or "Water body"
    fmu_col = c.get("zone", "")
    per_col = c.get("period", "")
    attr, lab = c.get("attribute", ""), c.get("attribute_label", "")
    ok_col = c.get("filter_ok") if c.get("filter_ok") in df.columns else None
    has_fmu = fmu_col in df.columns
    has_per = per_col in df.columns
    df = assign_water_body(df, out_col=wb, config=cfg)
    if site not in cfg.category_orders:  # sites alphabetical in every matrix and table
        cfg = copy.deepcopy(cfg)
        cfg.category_orders[site] = sorted(df[site].dropna().astype(str).unique(), key=str.casefold)
    both_rivers = df[df[wb].isin(_RIVERS)]  # for the above / below discharge chapter
    keep = {"soe": {"River SoE"}, "impact": {"River impact"}}.get(river_sites, set(_RIVERS))
    df = df[~df[wb].isin(_RIVERS) | df[wb].isin(keep)]

    periods = sorted(df[per_col].dropna().astype(str).unique(), key=_period_key) if has_per else []
    if period is None and periods:
        period = periods[-1]
    if has_per and period and previous_period is None and str(period) in periods:
        i = periods.index(str(period))
        previous_period = periods[i - 1] if i > 0 else None

    def _in_period(frame: pd.DataFrame, p: str | None) -> pd.DataFrame:
        return frame[frame[per_col].astype(str) == str(p)] if has_per and p else frame

    cur = _in_period(df, period)
    if cur.empty:
        raise ValueError(f"build_one_plan_report: no results for period {period!r}.")
    when = f" ({period})" if period else ""
    wb_levels = ordered_levels(df[wb], col=wb, kind="water_body", default="sorted", config=cfg)
    wb_pos = {w: i for i, w in enumerate(wb_levels)}

    def _status(frame: pd.DataFrame) -> pd.DataFrame:
        return _with_status(frame, res_col, ok_col, cfg, **sel)

    w_cur = _status(cur)
    prev = _in_period(df, previous_period) if previous_period else cur.iloc[0:0]
    w_prev = _status(prev) if not prev.empty else None
    # The counted statuses fit inside a sentence; the flow rule is its own sentence.
    basis = describe_result_selection(count_statuses, flow_limited, cfg, df=df, flow_note=False)
    flow_sentence = describe_flow_rule(count_statuses, flow_limited, cfg, df=df)
    # Status names (Final, Interim) keep their capitals mid-sentence.
    basis_lc = basis[0].lower() + basis[1:] if basis.startswith("All ") else basis
    # What each caption counts: "Final and Interim results combined; Interim shown in a
    # lighter shade" (the shade only on charts that draw Interim apart).
    counted_list = list(counted_statuses(count_statuses, flow_limited, cfg)[0])
    interim_counted = "Interim" in counted_list
    grey = not_counted_text(count_statuses, flow_limited, cfg)
    only_insufficient = grey.startswith("insufficient")
    words = " and ".join(counted_list) + " results" + (" combined" if len(counted_list) > 1 else "")
    words = words[0].upper() + words[1:]
    shade = "; Interim shown in a lighter shade" if interim_counted else ""
    cnt, cnt_shade = f" {words}.", f" {words}{shade}."
    matrix_note = "Filled: Final; hollow: Interim" + (
        " (both counted)." if interim_counted else " (not counted)."
    )
    pt = f", {period}" if period else ""  # in chart titles

    print_w_in = float(cfg.document.figure_width_mm) / 25.4
    tracker = CaptionTracker()
    figures: list[Path] = []
    tables: dict[str, pd.DataFrame] = {}
    context: dict[str, Any] = {}
    sections: dict[str, list[dict[str, Any]]] = {}

    def _html(section: str, item: dict[str, Any]) -> None:
        sections.setdefault(section, []).append(item)

    def _draw(
        slot: str,
        caption: str,
        draw: Callable[[], Any],
        title_: str,
        section: str,
        *,
        file: str | None = None,
        store: bool = True,
    ) -> tuple[Path, str] | None:
        try:
            res = draw()
        except Exception as exc:  # a figure that cannot be drawn is left out
            warnings.warn(f"build_one_plan_report: {slot} skipped ({exc}).", stacklevel=3)
            return None
        fig = res[0] if isinstance(res, tuple) else res
        _fit_print_width(fig, print_w_in)
        path = fig_dir / (file or f"{slot}.png")
        path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(path, dpi=int(cfg.export.dpi), bbox_inches="tight", facecolor="white")
        plt.close(fig)
        figures.append(path)
        cap = tracker.next_figure(caption)
        if store:
            context[f"{slot}_fig"] = path
            context[f"{slot}_caption"] = cap
        _html(section, {"type": "image", "title": title_, "path": path, "caption": cap})
        return path, cap

    def _table(slot: str, table: pd.DataFrame | None, caption: str | None, section: str) -> None:
        if table is None or table.empty:
            return
        tables[slot] = table
        context[f"{slot}_table"] = table
        if caption is not None:
            context[f"{slot}_caption"] = tracker.next_table(caption)
        _html(section, {"type": "table", "title": caption or slot, "df": table})

    def _sort(frame: pd.DataFrame, by: list[str]) -> pd.DataFrame:
        return frame.sort_values(
            [b for b in by if b in frame.columns],
            key=lambda s: s.map(wb_pos) if s.name == "Water body" else s.astype(str),
            kind="stable",
        ).reset_index(drop=True)

    def _bar_size(
        frame: pd.DataFrame, group: str | None = None, *, split: str | None = None
    ) -> tuple[float, float]:
        """Print-width size of a criteria-met bar chart: a row per group, a thin bar per
        split level inside it."""
        g = group or (lab if lab in frame.columns else attr)
        n = (
            frame[g].dropna().map(lambda v: resolve_label(" ".join(str(v).split()), cfg)).nunique()
            if g in frame.columns
            else 1
        )
        s_col = c.get(split, split) if split else None
        k = int(frame[s_col].nunique()) if s_col and s_col in frame.columns else 1
        return (print_w_in, 1.6 + (0.21 * k + 0.14) * max(n, 1))

    # --- executive summary: headline table ------------------------------------------
    say("Summarising the data")
    # Statuses counted together; with more than one, tables also show each separately.
    counted_now = set(w_cur.loc[w_cur["_counted"].astype(bool), "_status"])
    split_statuses = [s for s in _ALL_STATUSES if s in counted_now]
    rows = []
    for lvl in [*wb_levels, "All sites"]:
        sub = w_cur if lvl == "All sites" else w_cur[w_cur[wb] == lvl]
        if sub.empty:
            continue
        n_met, n = _met_counts(sub)
        row: dict[str, Any] = {
            "Water body": lvl,
            "Sites": int(sub[site].nunique()),
            "Results counted": n,
            "Criteria met": n_met,
            f"% met {period or ''}".strip(): _pct(n_met, n),
        }
        if len(split_statuses) > 1:
            for st_ in split_statuses:
                row[f"{st_} met"] = _met_of(sub, st_)
        if w_prev is not None:
            psub = w_prev if lvl == "All sites" else w_prev[w_prev[wb] == lvl]
            p_met, p_n = _met_counts(psub)
            row[f"% met {previous_period}"] = _pct(p_met, p_n)
            row["Change"] = _change(n_met, n, p_met, p_n)
        rows.append(row)
    _table(
        "headline",
        pd.DataFrame(rows),
        f"One Plan criteria met by water body{when} ({basis_lc}"
        + (
            f" combined, and each shown separately in the {' / '.join(split_statuses)} met columns"
            if len(split_statuses) > 1
            else ""
        )
        + "; all sites monitored in each period).",
        "Summary",
    )

    # --- 2 data summary --------------------------------------------------------------
    net = []
    for lvl in [*wb_levels, "All sites"]:
        sub = w_cur if lvl == "All sites" else w_cur[w_cur[wb] == lvl]
        if sub.empty:
            continue
        counts = sub["_status"].value_counts()
        row = {"Water body": lvl, "Sites": int(sub[site].nunique())}
        if attr in sub.columns:
            row["Criteria"] = int(sub[attr].nunique())
        row["Results"] = len(sub)
        for s in (*_ALL_STATUSES, "Excluded"):
            row[s] = int(counts.get(s, 0))
        net.append(row)
    network = pd.DataFrame(net)
    if "Excluded" in network and not network["Excluded"].any():
        network = network.drop(columns="Excluded")
    _table(
        "network",
        network,
        f"Monitoring sites, criteria and results by water body{when}.",
        "Data summary",
    )
    if has_fmu:
        fmu_vals = cur[fmu_col].fillna("No FMU").astype(str)
        fmu_order = ordered_levels(
            fmu_vals, col=fmu_col, kind="groups", default="sorted", config=cfg
        )
        fmu_order = sorted(fmu_order, key=lambda f: f == "No FMU")  # keeps order otherwise
        _table(
            "sites_by_fmu",
            _crosstab_sites(
                cur.assign(**{fmu_col: fmu_vals}),
                fmu_col,
                wb,
                site,
                fmu_order,
                [w for w in wb_levels if w in set(cur[wb])],
            ).rename(columns={fmu_col: "FMU"}),
            f"Monitoring sites by Freshwater Management Unit and water body{when}.",
            "Data summary",
        )
    if len(periods) > 1:
        _table(
            "sites_by_period",
            _crosstab_sites(
                df.assign(**{per_col: df[per_col].astype(str)}),
                wb,
                per_col,
                site,
                wb_levels,
                periods,
            ).rename(columns={"Total": "Any period"}),
            "Sites with results in each assessment period, by water body.",
            "Data summary",
        )
    _draw(
        "network_map",
        f"Monitoring sites by water body{when}.",
        lambda: P.site_network_map(cur, category_col=wb, boundary=boundary, config=cfg),
        "Monitoring sites",
        "Data summary",
    )
    _draw(
        "data_status",
        f"Share of results that are Final, Interim or Insufficient, by water body{when}.",
        lambda: P.horizontal_proportion_bar(
            w_cur.assign(**{"Data status": w_cur["_status"]}),
            group_col=wb,
            category_col="Data status",
            category_order=list(_ALL_STATUSES),
            palette_key="data_status",
            sort_by_first_category=False,
            title="Data status of results",
            count_statuses=list(_ALL_STATUSES),
            flow_limited="count",
            config=cfg,
        ),
        "Data status",
        "Data summary",
    )

    # --- 3 regional results ----------------------------------------------------------
    say("Drawing regional figures")
    _draw(
        "domain_overview",
        f"Proportion of One Plan results meeting their criteria in each water body{when}."
        f"{cnt_shade}",
        lambda: P.criteria_met_donuts(
            cur,
            group_col=wb,
            order=wb_levels,
            title=f"Criteria met by water body{pt}",
            site_types="all",
            config=cfg,
            **sel,
        ),
        "Criteria met by water body",
        "Region",
    )
    if len(periods) > 1:
        _draw(
            "domain_change",
            "Proportion of One Plan results meeting their criteria in each water body, by "
            f"assessment period (all sites monitored in each period).{cnt}",
            lambda: P.criteria_met_donuts(
                df,
                group_col=wb,
                column_col=per_col,
                order=wb_levels,
                columns=periods,
                title="Criteria met by water body and period",
                site_types="all",
                config=cfg,
                **sel,
            ),
            "Change by period",
            "Region",
        )
    _draw(
        "ranking",
        f"One Plan criteria most often not met across the region{when}.{cnt_shade}",
        lambda: P.criteria_failure_ranking(
            cur,
            top_n=15,
            title=f"Criteria most often not met{pt}",
            site_types="all",
            config=cfg,
            **sel,
        ),
        "Criteria most often not met",
        "Region",
    )
    _draw(
        "site_map",
        f"Share of One Plan criteria met at each monitoring site{when}.{cnt}",
        lambda: P.site_compliance_map(
            cur, boundary=boundary, ring_size=0.024, site_types="all", config=cfg, **sel
        ),
        "Criteria met at each site",
        "Region",
    )

    # --- 4-6 lakes, estuaries, coastal (region-wide) ----------------------------------
    say("Drawing lake, estuary and coastal figures")
    for key, lvl, heading, what in _WATER_BODY_CHAPTERS:
        sub = cur[cur[wb] == lvl]
        if sub.empty:
            continue
        _draw(
            key,
            f"Proportion of {what} meeting each One Plan criterion{when}.{cnt_shade}",
            lambda sub=sub, heading=heading: P.criteria_met_bars(
                sub,
                title=f"{heading}: criteria met{pt}",
                figsize=_bar_size(sub),
                site_types="all",
                config=cfg,
                **sel,
            ),
            f"{heading}: criteria met",
            heading,
        )
        _draw(
            f"{key}_matrix",
            f"One Plan results at each of the {what}{when}. {matrix_note}",
            lambda sub=sub, heading=heading: P.compliance_dot_matrix(
                sub, title=f"{heading}: results by site", flow_limited=flow_limited, config=cfg
            ),
            f"{heading}: results by site",
            heading,
        )
        hist = df[df[wb] == lvl]
        if has_per and hist[per_col].nunique() > 1:
            _draw(
                f"{key}_change",
                f"Proportion of {what} meeting each One Plan criterion, by assessment period."
                f"{_DOTS_NOTE}{cnt}",
                lambda hist=hist, heading=heading: P.compliance_period_dots(
                    hist,
                    period_col=per_col,
                    site_types="all",
                    title=f"{heading}: change by period",
                    config=cfg,
                    **sel,
                ),
                f"{heading}: change by period",
                heading,
            )

    # --- 7 rivers --------------------------------------------------------------------
    say("Drawing river and FMU figures")
    riv_cur = cur[cur[wb].isin(_RIVERS)]
    riv_all = df[df[wb].isin(_RIVERS)]
    split = "site_status" if river_sites in {"separate", "together"} else None
    if split and riv_cur[wb].nunique() < 2:
        split = None
    riv_what = {
        "soe": "river SoE sites",
        "impact": "river impact sites",
    }.get(river_sites, "river SoE and impact sites" if split else "river sites")
    side = " SoE and impact sites are shown side by side." if split else ""
    if not riv_cur.empty:
        _draw(
            "rivers",
            f"Proportion of {riv_what} meeting each One Plan criterion{when}.{side}{cnt_shade}",
            lambda: P.criteria_met_bars(
                riv_cur,
                split_by=split,
                title=f"Rivers: criteria met{pt}",
                figsize=_bar_size(riv_cur, split=split),
                site_types="all",
                config=cfg,
                **sel,
            ),
            "Rivers: criteria met",
            "Rivers",
        )
        if has_fmu:
            _draw(
                "rivers_fmu",
                f"Proportion of One Plan results met at {riv_what} in each FMU{when}.{side}"
                f"{cnt_shade}",
                lambda: P.criteria_met_bars(
                    riv_cur,
                    group_col=fmu_col,
                    split_by=split,
                    group_order=sorted(riv_cur[fmu_col].dropna().astype(str).unique()),
                    title=f"Rivers: criteria met by FMU{pt}",
                    xlabel="Share of counted results meeting their criteria",
                    figsize=_bar_size(riv_cur, fmu_col, split=split),
                    site_types="all",
                    config=cfg,
                    **sel,
                ),
                "Rivers by FMU",
                "Rivers",
            )
        _draw(
            "rivers_ranking",
            f"One Plan criteria most often not met at {riv_what}{when}.{cnt_shade}",
            lambda: P.criteria_failure_ranking(
                riv_cur,
                split_by=split,
                title=f"Rivers: criteria most often not met{pt}",
                site_types="all",
                config=cfg,
                **sel,
            ),
            "Rivers: criteria most often not met",
            "Rivers",
        )
        trend_body = "River impact" if river_sites == "impact" else "River SoE"
        trend = riv_all[riv_all[wb] == trend_body]
        if has_per and trend[per_col].nunique() > 1:
            kind = "impact" if river_sites == "impact" else "State of Environment (SoE)"
            _draw(
                "rivers_change",
                f"Proportion of river {kind} sites meeting each One Plan criterion, by "
                f"assessment period.{_DOTS_NOTE}{cnt}",
                lambda: P.compliance_period_dots(
                    trend,
                    period_col=per_col,
                    site_types="all",
                    title=f"Rivers ({'impact' if river_sites == 'impact' else 'SoE'} sites): "
                    "change by period",
                    config=cfg,
                    **sel,
                ),
                "Rivers: change by period",
                "Rivers",
            )

    fmus: list[dict[str, Any]] = []
    if has_fmu and not riv_cur.empty:
        try:
            fmus = P.export_one_plan_fmu_figures(
                riv_all,
                fig_dir / "fmu",
                period=period,
                previous_period=previous_period,
                boundary=boundary,
                site_types="all",
                config=cfg,
                **sel,
            )
        except Exception as exc:  # noqa: BLE001 - the chapters are drawn without cards
            warnings.warn(f"build_one_plan_report: FMU figures skipped ({exc}).", stacklevel=2)
    groups = {
        "separate": [("soe", "River SoE", "SoE"), ("impact", "River impact", "impact")],
        "together": [("site", None, "river")],
        "soe": [("soe", "River SoE", "SoE")],
        "impact": [("impact", "River impact", "impact")],
    }[river_sites]
    size = max(int(max_sites_per_figure), 1)
    for entry in fmus:
        name = str(entry["name"])
        label = resolve_label(name, cfg)
        slug = slugify(name)
        rows_f = riv_cur[riv_cur[fmu_col].astype(str).str.strip() == name.strip()]
        sec = f"{label} FMU"

        def _renumber(key: str, entry: dict[str, Any] = entry, sec: str = sec) -> None:
            if f"{key}_fig" in entry:
                entry[f"{key}_caption"] = tracker.next_figure(entry.get(f"{key}_caption", ""))
                figures.append(Path(entry[f"{key}_fig"]))
                _html(
                    sec,
                    {
                        "type": "image",
                        "title": f"{entry['name']} — {key}",
                        "path": entry[f"{key}_fig"],
                        "caption": entry[f"{key}_caption"],
                    },
                )

        _renumber("card")
        got = _draw(
            "fmu_bar",
            f"Proportion of {riv_what} in the {label} FMU meeting each One Plan "
            f"criterion{when}.{side}{cnt_shade}",
            lambda rows_f=rows_f, label=label: P.criteria_met_bars(
                rows_f,
                split_by=split,
                title=f"{label} FMU: criteria met{pt}",
                figsize=_bar_size(rows_f, split=split),
                site_types="all",
                config=cfg,
                **sel,
            ),
            f"{label} — criteria met",
            sec,
            file=f"fmu/{slug}_bar.png",
            store=False,
        )
        if got:
            entry["bar_fig"], entry["bar_caption"] = got
        if fmu_ranking:
            _renumber("ranking")
        else:  # the FMU's criteria-met chart already shows the same results
            entry.pop("ranking_fig", None)
            entry.pop("ranking_caption", None)
        _renumber("map")
        for sub_key, body, what in groups:
            rows_g = rows_f if body is None else rows_f[rows_f[wb] == body]
            if rows_g.empty:
                continue
            order = ordered_levels(
                rows_g[site].astype(str), col=site, kind="sites", data=rows_g, config=cfg
            )
            chunks = [order[i : i + size] for i in range(0, len(order), size)]
            items = []
            for j, chunk in enumerate(chunks, start=1):
                part = f" (part {j} of {len(chunks)})" if len(chunks) > 1 else ""
                got = _draw(
                    f"fmu_{sub_key}_matrix",
                    f"One Plan results at {what} sites in the {label} FMU{when}{part}. "
                    f"{matrix_note}",
                    lambda rows_g=rows_g, chunk=chunk, label=label, what=what: (
                        P.compliance_dot_matrix(
                            rows_g[rows_g[site].astype(str).isin(chunk)],
                            site_order=chunk,
                            title=f"{label} FMU: {what} sites",
                            flow_limited=flow_limited,
                            config=cfg,
                        )
                    ),
                    f"{label} — {what} sites{part}",
                    sec,
                    file=f"fmu/{slug}_{sub_key}_matrix_{j}.png",
                    store=False,
                )
                if got:
                    items.append({"image_fig": got[0], "caption": got[1]})
            if items:
                entry[f"{sub_key}_figs"] = items

    # --- 8 above and below discharges -------------------------------------------------
    say("Drawing above and below discharge figures")
    pair_cur = _in_period(both_rivers, period)
    pairs = pd.DataFrame()
    if not pair_cur.empty:
        try:
            pairs = pair_discharge_sites(pair_cur, config=cfg, **sel)
        except Exception as exc:  # noqa: BLE001 - no pairs to report
            warnings.warn(f"build_one_plan_report: discharge pairs skipped ({exc}).", stacklevel=2)
    if not pairs.empty:
        _draw(
            "stp_matrix",
            f"Each One Plan criterion measured above and below each discharge{when}, coloured "
            "by how the result changes from the upstream to the downstream site. Criteria are "
            "ordered by how often they are not met below the discharge.",
            lambda: P.discharge_pair_matrix(
                pairs, title=f"Above and below discharges{pt}", config=cfg
            ),
            "Above and below discharges",
            "Discharges",
        )
        summary = (  # the site names repeat the discharge and river, so are left out
            pairs.groupby(["Discharge", "River"], sort=False)["Effect"]
            .value_counts()
            .unstack("Effect")
            .reindex(columns=list(PAIR_EFFECTS))
            .fillna(0)
            .astype(int)
            .reset_index()
        )
        summary = summary.sort_values(
            "Discharge", key=lambda s_: s_.astype(str).str.casefold(), kind="stable"
        ).reset_index(drop=True)
        summary.columns.name = None
        summary = summary.loc[
            :, [not (str(k) in PAIR_EFFECTS and not v.any()) for k, v in summary.items()]
        ]
        _table(
            "stp_summary",
            summary,
            f"Number of One Plan criteria in each category above and below each discharge{when}.",
            "Discharges",
        )
    dis = None
    if discharge_df is not None and not discharge_df.empty:
        dis = discharge_df
        if has_per and per_col in dis.columns and period:
            dis = dis[dis[per_col].astype(str) == str(period)]
        if not dis.empty:
            _draw(
                "discharge_card",
                f"Change in water quality below consented discharges{when}.",
                lambda: P.discharge_effect_chart(dis, config=cfg, **sel),
                "Discharges",
                "Discharges",
            )

    # --- appendices ------------------------------------------------------------------
    say("Building the appendix tables")
    first = df.drop_duplicates(subset=[site])
    app_sites = pd.DataFrame({"Site": first[site].to_numpy(), "Water body": first[wb].to_numpy()})
    for key, name in (("zone", "FMU"), ("subzone", "Subzone"), ("x", "Easting"), ("y", "Northing")):
        col = c.get(key, "")
        if col in first.columns:
            vals = first[col]
            if name in {"Easting", "Northing"}:
                num = pd.to_numeric(vals, errors="coerce")
                vals = num.map(lambda v: "" if pd.isna(v) else f"{v:.0f}")
            app_sites[name] = vals.to_numpy()
    if has_per:
        seen = df.groupby(site)[per_col].agg(
            lambda s: ", ".join(sorted(s.dropna().astype(str).unique(), key=_period_key))
        )
        app_sites["Periods"] = app_sites["Site"].map(seen).to_numpy()
    _table("appendix_sites", _sort(app_sites, ["Water body", "FMU", "Site"]), None, "Appendices")

    crit_col, ineq, stat = (
        c.get("criteria_value", ""),
        c.get("inequality", ""),
        c.get("stat_type", ""),
    )
    if attr in cur.columns:
        crit_rows = []
        for code, g in cur.groupby(attr, sort=True):
            limits = (
                pd.to_numeric(g[crit_col], errors="coerce").dropna()
                if crit_col in g.columns
                else pd.Series(dtype=float)
            )
            limit = ""
            if not limits.empty:
                lo, hi = limits.min(), limits.max()
                sign = f"{_first(g, ineq)} " if _first(g, ineq) else ""
                limit = f"{sign}{_fmt_num(lo)}" + (f"–{_fmt_num(hi)}" if hi != lo else "")
            crit_rows.append(
                {
                    "Criterion": _first(g, lab) or str(code),
                    "Code": str(code),
                    "Water body": ", ".join(w for w in wb_levels if w in set(g[wb])),
                    "Statistic": _first(g, stat),
                    "Limit": limit,
                    "Sites": int(g[site].nunique()),
                }
            )
        app_crit = pd.DataFrame(crit_rows)
        app_crit = app_crit.loc[:, (app_crit.astype(str) != "").any(axis=0)]
        _table("appendix_criteria", app_crit, None, "Appendices")

    if app_c == "table":
        val_col = c.get("value") or c.get("state_value", "")
        crit_vals = w_cur[lab] if lab in w_cur.columns else w_cur.get(attr, pd.Series(""))
        res = pd.DataFrame(
            {
                "Water body": w_cur[wb].to_numpy(),
                "FMU": w_cur[fmu_col].to_numpy() if has_fmu else "",
                "Site": w_cur[site].to_numpy(),
                "Criterion": crit_vals.to_numpy(),
                "Value": [_fmt_num(v) for v in w_cur[val_col]] if val_col in w_cur else "",
                "Limit": [_fmt_num(v) for v in w_cur[crit_col]] if crit_col in w_cur else "",
                "Data status": w_cur["_status"].to_numpy(),
                "Result": [
                    ("Met" if p is True else "Not met" if p is False else "No result")
                    + ("" if k or not isinstance(p, bool) else " (not counted)")
                    for p, k in zip(w_cur["_pass"], w_cur["_counted"], strict=True)
                ],
            }
        )
        res = res.loc[:, (res.astype(str) != "").any(axis=0)]
        _table(
            "appendix_results",
            _sort(res, ["Water body", "FMU", "Site", "Criterion"]),
            None,
            "Appendices",
        )

    appendix_groups: list[dict[str, Any]] = []
    app_dpi = int(appendix_dpi)

    def _app_fig(fig: Any, file: str, caption: str) -> dict[str, Any]:
        _fit_print_width(fig, print_w_in)
        path = fig_dir / file
        path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(path, dpi=app_dpi, bbox_inches="tight", facecolor="white")
        plt.close(fig)
        figures.append(path)
        _html(
            "Appendices",
            {"type": "image", "title": caption.split(":")[0], "path": path, "caption": caption},
        )
        return {"image_fig": path, "caption": caption}

    var_col = c.get("indicator", "")
    stype_col = c.get("site_type", "")
    if app_c == "figures":
        say("Drawing the Appendix C plots")
        latest = w_cur[w_cur["_status"] != "Excluded"].drop(
            columns=["_status", "_counted", "_pass"], errors="ignore"
        )
        no_fmu = cfg.unassigned_label or "No FMU"
        f_vals = latest[fmu_col] if has_fmu else pd.Series(no_fmu, index=latest.index)
        latest = latest.assign(_fmu=f_vals.fillna(no_fmu).astype(str).to_numpy())
        names = sorted(set(latest["_fmu"]) - {no_fmu})
        names += [no_fmu] if no_fmu in set(latest["_fmu"]) else []
        var_of = var_col if var_col in latest.columns else (lab if lab in latest else attr)
        size_c = max(int(max_sites_per_appendix_figure), 1)
        n_c = 0
        for f_name in names:
            rows_f = latest[latest["_fmu"] == f_name]
            f_label = (
                f"{no_fmu} (coastal sites)"
                if f_name == no_fmu
                else f"{resolve_label(f_name, cfg)} FMU"
            )
            where = (
                "with no FMU" if f_name == no_fmu else f"in the {resolve_label(f_name, cfg)} FMU"
            )
            items = []
            for v in sorted(
                rows_f[var_of].dropna().astype(str).unique(),
                key=lambda v_: resolve_label(v_, cfg).casefold(),
            ):
                v_label = resolve_label(v, cfg)
                rows_v = rows_f[rows_f[var_of].astype(str) == v]
                types = (
                    [(t_, w_) for t_, w_ in _APPENDIX_SITE_TYPES]
                    + [
                        (t_, f"{t_.lower()} sites")
                        for t_ in sorted(
                            set(rows_v[stype_col].dropna().astype(str))
                            - {t_ for t_, _ in _APPENDIX_SITE_TYPES}
                        )
                    ]
                    if stype_col in rows_v.columns
                    else [(None, "sites")]
                )
                for stype, s_label in types:
                    sub = (
                        rows_v if stype is None else rows_v[rows_v[stype_col].astype(str) == stype]
                    )
                    if sub.empty:
                        continue
                    try:
                        order = order_sites_by_compliance(sub, config=cfg, site_types="all", **sel)
                    except Exception:  # noqa: BLE001 - fall back to names
                        order = sorted(sub[site].dropna().astype(str).unique(), key=str.casefold)
                    chunks = [order[i : i + size_c] for i in range(0, len(order), size_c)]
                    for j, chunk in enumerate(chunks, start=1):
                        part = f" (part {j} of {len(chunks)})" if len(chunks) > 1 else ""
                        try:
                            fig, _ = P.result_limit_lollipop(
                                sub[sub[site].astype(str).isin(chunk)],
                                site_order=chunk,
                                title=f"{f_label}: {v_label}, {s_label}{part}",
                                site_types="all",
                                config=cfg,
                                **sel,
                            )
                        except Exception as exc:  # noqa: BLE001 - leave the plot out
                            warnings.warn(
                                f"build_one_plan_report: Appendix C plot {f_label} / {v_label} "
                                f"skipped ({exc}).",
                                stacklevel=2,
                            )
                            continue
                        n_c += 1
                        items.append(
                            _app_fig(
                                fig,
                                f"appendix_c/{slugify(f'{f_name}_{v}_{stype}_{j}')}.png",
                                f"Figure C{n_c}: {v_label} at {s_label} {where}, "
                                f"{period or ''}{part}. Each stem runs from the site's One "
                                "Plan limit (black tick) to its result.".replace(", .", "."),
                            )
                        )
            if items:
                appendix_groups.append({"name": f_label, "figs": items})
        context["appendix_results_groups"] = appendix_groups
        context.setdefault(
            "appendix_results_text",
            f"State of each water quality variable at every monitoring site in {period}, by "
            "Freshwater Management Unit (FMU). Each panel is one One Plan criterion. The stem "
            "runs from the site's One Plan limit (black tick) to its result. Blue: criterion "
            "met; red: not met. Filled symbols are Final results"
            + (", hollow symbols are Interim results (both counted)" if interim_counted else "")
            + (" and grey symbols have " if only_insufficient else " and grey symbols are ")
            + f"{grey}. Squares mark results with insufficient flow data. Sites are ordered "
            "best to worst (share of counted criteria met, then distance from the limit); "
            + (
                "sites with insufficient data"
                if only_insufficient
                else "sites with no counted result"
            )
            + " come last. Coastal (beach) sites have no FMU and are shown last.",
        )
    elif app_c == "table":
        context["appendix_results_heading"] = "Results by Site"

    if not pairs.empty and app_d == "figures":
        say("Drawing the Appendix D plots")
        var_map = (
            both_rivers.drop_duplicates(attr).set_index(attr)[var_col]
            if attr in both_rivers.columns and var_col in both_rivers.columns
            else pd.Series(dtype=str)
        )
        pp = pairs.assign(_var=pairs["Criterion"].map(var_map).fillna(pairs["Criterion"]))
        items = []
        for v in sorted(
            pp["_var"].astype(str).unique(), key=lambda v_: resolve_label(v_, cfg).casefold()
        ):
            v_label = resolve_label(v, cfg)
            rows_v = pp[pp["_var"].astype(str) == v]
            try:
                fig, _ = P.discharge_pair_dots(
                    pp,
                    criteria=sorted(rows_v["Criterion"].unique()),
                    figsize=(print_w_in, 2.4 + 0.26 * rows_v["Discharge"].nunique()),
                    title=f"{v_label}: above and below discharges{pt}",
                    config=cfg,
                    **sel,
                )
            except Exception as exc:  # noqa: BLE001 - leave the plot out
                warnings.warn(
                    f"build_one_plan_report: Appendix D plot {v_label} skipped ({exc}).",
                    stacklevel=2,
                )
                continue
            items.append(
                _app_fig(
                    fig,
                    f"appendix_d/{slugify(v)}.png",
                    f"Figure D{len(items) + 1}: {v_label} at the river sites above (circle) "
                    f"and below (diamond) each discharge{pt}. The black tick is the One Plan "
                    "limit.",
                )
            )
        context["appendix_pairs_figs"] = items
        context.setdefault(
            "appendix_pairs_text",
            "Each One Plan criterion measured at the river sites above and below each "
            f"discharge in {period}, one figure per water quality variable. Circles are the "
            "upstream site and diamonds the downstream site, joined by a grey line; blue: met, "
            "red: not met"
            + ("; hollow: Interim (counted)" if interim_counted else "")
            + f"; grey: {grey}. Discharges are listed alphabetically.",
        )
    if not pairs.empty and app_d == "table":
        app_pairs = pd.DataFrame(
            {
                "Discharge": pairs["Discharge"],
                "River": pairs["River"],
                "Criterion": pairs["Label"],
                "Upstream value": [_fmt_num(v) for v in pairs["UpstreamValue"]],
                "Downstream value": [_fmt_num(v) for v in pairs["DownstreamValue"]],
                "Limit": [_fmt_num(v) for v in pairs["Limit"]],
                "Upstream": pairs["Upstream"],
                "Downstream": pairs["Downstream"],
                "Effect": pairs["Effect"],
            }
        )
        _table("appendix_pairs", app_pairs, None, "Appendices")

    if dis is not None and not dis.empty and app_e == "figures":
        from stplot.plots.criteria import _consent_name

        say("Drawing the Appendix E plots")
        crit_c = c.get("discharge_criteria", "")
        items = []
        for crit in sorted(dis[crit_c].dropna().astype(str).unique()) if crit_c in dis else []:
            what = _consent_name(crit, cfg, long=True)
            try:
                fig, _ = P.discharge_effect_chart(
                    dis,
                    criteria=[crit],
                    annotate=True,
                    title=f"Discharge consent results: {what}{pt}",
                    config=cfg,
                    **sel,
                )
            except Exception as exc:  # noqa: BLE001 - leave the plot out
                warnings.warn(
                    f"build_one_plan_report: Appendix E plot {crit} skipped ({exc}).",
                    stacklevel=2,
                )
                continue
            items.append(
                _app_fig(
                    fig,
                    f"appendix_e/{slugify(crit)}.png",
                    f"Figure E{len(items) + 1}: Discharge consent results for {what}{pt}. Bar: "
                    "the result; black tick: the consent limit. "
                    + (
                        "Hatched bars have insufficient data and are not counted."
                        if only_insufficient
                        else f"Hatched bars are {grey}."
                    ),
                )
            )
        context["appendix_discharge_figs"] = items
        context.setdefault(
            "appendix_discharge_text",
            f"Discharge consent results for {period}, one figure per consent condition, as "
            "given in the workbook. Each row gives the result, its consent limit and the "
            "number of samples. Discharges are listed alphabetically.",
        )
    if dis is not None and not dis.empty and app_e == "table":
        names = {
            "discharge_site": "Site",
            "discharge_analyte": "Analyte",
            "discharge_criteria": "Criterion",
            "discharge_stat": "Statistic",
            "discharge_limit": "Limit",
            "n_samples": "Samples",
            "state_band": "Met",
            "filter_ok": "Data status",
        }
        picked = {c[k]: v for k, v in names.items() if c.get(k) in dis.columns}
        app_dis = dis[list(picked)].rename(columns=picked).reset_index(drop=True)
        if "Limit" in app_dis:
            app_dis["Limit"] = [_fmt_num(v) for v in app_dis["Limit"]]
        if "Met" in app_dis:
            app_dis["Met"] = app_dis["Met"].map(
                lambda v: {True: "Yes", False: "No"}.get(_to_pass_bool(v), "")
            )
        _table("appendix_discharge", app_dis, None, "Appendices")

    try:
        qa = summarise_data_issues(find_data_issues(cur, config=cfg))
    except Exception as exc:  # noqa: BLE001 - checks are optional
        warnings.warn(f"build_one_plan_report: data checks skipped ({exc}).", stacklevel=2)
        qa = pd.DataFrame()
    if appendix_qa:
        _table("appendix_qa", qa, None, "Appendices")
    elif not qa.empty:
        tables["appendix_qa"] = qa

    # --- key findings ----------------------------------------------------------------
    say("Drafting key findings")
    findings: list[str] = []
    try:
        whole = summarise_pass_rate(
            cur.assign(_all="Region"), group_col="_all", pass_values=["Pass"], config=cfg, **sel
        )
        row = whole.iloc[0]
        split = ""
        if len(split_statuses) > 1:
            parts = []
            for st_ in split_statuses:
                n_met_s, n_s = _met_counts(w_cur[w_cur["_status"] == st_])
                parts.append(f"{_pct(n_met_s, n_s)} of {n_s:,} {st_}")
            split = f": {' and '.join(parts)} results"
        findings.append(
            f"{row['pct_pass']:.0f}% of {int(row['n']):,} {basis_lc} met their One Plan "
            f"criteria across the region{when}{split}."
            + (f" {flow_sentence}" if flow_sentence else "")
        )
    except Exception:  # noqa: BLE001 - findings are best-effort text
        pass
    if has_fmu and not riv_cur.empty:
        try:
            by_fmu = summarise_pass_rate(
                riv_cur, group_col=fmu_col, pass_values=["Pass"], config=cfg, **sel
            ).dropna(subset=["pct_pass"])
            unassigned = {cfg.unassigned_label or "Unassigned", "Unassigned", "No FMU"}
            by_fmu = by_fmu[(by_fmu["n"] > 0) & ~by_fmu[fmu_col].astype(str).isin(unassigned)]
            by_fmu = by_fmu.sort_values("pct_pass")
            if len(by_fmu) > 1:
                hi, lo = by_fmu.iloc[-1], by_fmu.iloc[0]
                findings.append(
                    f"Among river sites, {resolve_label(str(hi[fmu_col]), cfg)} FMU had the "
                    f"highest share of criteria met ({hi['pct_pass']:.0f}%); "
                    f"{resolve_label(str(lo[fmu_col]), cfg)} the lowest "
                    f"({lo['pct_pass']:.0f}%)."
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
    if not pairs.empty:
        n_dis = pairs["Discharge"].nunique()
        worse = pairs.loc[pairs["Effect"] == PAIR_EFFECTS[0], "Discharge"].nunique()
        findings.append(
            f"Below {worse} of {n_dis} discharges with upstream and downstream sites, at "
            "least one criterion met upstream was not met downstream."
        )

    context.update(
        {
            "report_title": title,
            "subtitle": " · ".join(b for b in (region, period) if b),
            "region_name": region,
            "reporting_period": period or "",
            "author": author,
            "abstract": abstract,
            "executive_summary": executive_summary,
            "key_findings": findings,
            "data_sufficiency_notes": (
                f"Results counted: {basis}. "
                + (f"{flow_sentence} " if flow_sentence else "")
                + _counting_note(
                    list(counted_statuses(count_statuses, flow_limited, cfg)[0]),
                    set(w_cur["_status"]),
                )
            ),
            "fmus": fmus,
        }
    )
    logo = str(cfg.document.logo_path or "").strip()
    if logo:
        logo_file = resolve_asset_path(logo)
        if logo_file is not None:
            context["cover_logo_fig"] = logo_file
        else:
            warnings.warn(
                f"build_one_plan_report: logo file {logo!r} (document.logo_path) not found; "
                "the cover is left without a logo.",
                stacklevel=2,
            )
    if data_rules is True or isinstance(data_rules, dict):
        try:
            rules = one_plan_data_rules(
                df,
                period=str(period),
                previous_period=previous_period,
                discharges=dis is not None and not dis.empty,
                discharge_df=dis,
                fmu_site_types=list(fmu_site_types) if fmu_site_types else None,
                river_sites=river_sites,
                notes=data_rules if isinstance(data_rules, dict) else None,
                max_sites_per_figure=int(max_sites_per_appendix_figure),
                count_statuses=count_statuses,
                flow_limited=flow_limited,
                config=cfg,
            )
        except Exception as exc:  # noqa: BLE001 - the section is left out
            warnings.warn(f"build_one_plan_report: data rules skipped ({exc}).", stacklevel=2)
            rules = []
    else:
        rules = list(data_rules or [])
    context["data_rules"] = [{"heading": h, "bullets": list(b)} for h, b in rules]
    for key, value in (text or {}).items():
        if value:
            context[key] = value

    say("Writing the Word report")
    docx_path = out / "one_plan_report.docx"
    tpl = (
        Path(template)
        if template is not None
        else create_one_plan_report_template(out / "_template.docx", config=cfg)
    )
    render_docx_report(
        tpl,
        docx_path,
        context=context,
        figure_widths_mm={"cover_logo_fig": float(cfg.document.logo_width_mm)},
        max_figure_height_mm=max_figure_height_mm,
        compress_images=compress_images,
        config=cfg,
    )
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
                _html(
                    "Additional figures",
                    {"type": "image", "title": item.get("title", ""), "path": path, "caption": cap},
                )
        if extra_tables:
            doc.add_heading("Summary tables", level=1)
            for item in extra_tables:
                doc.add_heading(str(item.get("title", "")), level=2)
                doc.add_paragraph(tracker.next_table(item.get("caption", "")))
                add_styled_table(doc, item["df"], config=cfg)
                _html(
                    "Additional tables",
                    {"type": "table", "title": item.get("title", ""), "df": item["df"]},
                )
        # The pictures added here missed the clean-up in render_docx_report.
        fit_figures_to_page(doc, max_figure_height_mm, config=cfg)
        compress = cfg.document.compress_images if compress_images is None else compress_images
        if compress:
            compress_docx_images(doc)
        doc.save(str(docx_path))

    html_path = None
    if html:
        say("Writing the HTML companion")
        html_sections = []
        for name, items in sections.items():
            sec: dict[str, Any] = {"title": name, "items": items}
            if name == "Summary":
                sec["summary"] = " ".join(findings)
            html_sections.append(sec)
        html_path = build_html_companion(
            out / "one_plan_report.html",
            title=title,
            sections=html_sections,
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
        "tables": tables,
        "fmus": fmus,
        "key_findings": findings,
    }


__all__ = ["RIVER_SITE_MODES", "build_one_plan_report"]
