"""stplot Browser App — Serverless Streamlit (stlite) UI for state & trends plotting and reporting.

Runs 100% client-side in the browser via Pyodide/stlite (no data leaves the user's machine)
or locally via ``streamlit run webapp/app.py``.
"""

from __future__ import annotations

import base64
import html as _html
import io
import json
import re
import tempfile
import traceback
import warnings
import zipfile
from pathlib import Path
from typing import Any

import matplotlib
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
import yaml

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from registry import (  # noqa: E402
    PLOT_SPECS,
    RECOMMENDED_CATEGORY,
    categories,
    default_plot_title,
    groups_by_indicator,
    recommended_specs,
    specs_by_category,
    suggest_column,
)
from sample_data import make_npsfm_example, make_one_plan_example  # noqa: E402

import stplot as stp  # noqa: E402

st.set_page_config(
    page_title="stplot Studio — water quality reporting",
    page_icon="💧",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Function names in labels such as "Find Data Issues (`find_data_issues`)" are only
# shown when "Show Python function names" is on in the sidebar.
_CODE_REF = re.compile(r"\s*\(\s*`[^`()]+`(?:\s*(?:/|,|&|and|or)\s*`[^`()]+`)*\s*\)")
_PLAIN_LABEL_METHODS = (
    "header",
    "subheader",
    "button",
    "download_button",
    "expander",
    "checkbox",
    "toggle",
    "caption",
    "markdown",
    "radio",
    "selectbox",
    "multiselect",
    "text_input",
    "number_input",
    "file_uploader",
)


def _plain(text: Any) -> Any:
    """Drop parenthesised `function_name` references unless the user wants code."""
    if not isinstance(text, str) or st.session_state.get("show_code"):
        return text
    if "```" in text or "<" in text:
        return text
    return _CODE_REF.sub("", text)


def _install_plain_labels() -> None:
    import functools

    from streamlit.delta_generator import DeltaGenerator

    if not getattr(DeltaGenerator, "_stplot_plain_labels", False):
        for name in _PLAIN_LABEL_METHODS:
            orig = getattr(DeltaGenerator, name)

            def wrapper(self: Any, *args: Any, __orig: Any = orig, **kwargs: Any) -> Any:
                if args:
                    args = (_plain(args[0]), *args[1:])
                for k in ("label", "body"):
                    if k in kwargs:
                        kwargs[k] = _plain(kwargs[k])
                return __orig(self, *args, **kwargs)

            setattr(DeltaGenerator, name, functools.wraps(orig)(wrapper))
        DeltaGenerator._stplot_plain_labels = True  # type: ignore[attr-defined]
    main = st._main  # type: ignore[attr-defined]
    for name in _PLAIN_LABEL_METHODS:
        setattr(st, name, getattr(main, name))


_install_plain_labels()

st.markdown(
    """
<style>
  .block-container {padding-top: 2.2rem; max-width: 1280px;}
  [data-testid="stSidebar"] h1 {font-size: 1.45rem; margin-bottom: 0;}
  [data-testid="stSidebar"] .stButton button {white-space: normal;}
  h1, h2, h3 {letter-spacing: -0.01em;}
  [data-testid="stMetricValue"] {font-size: 1.6rem;}
  .stp-context {background: var(--secondary-background-color, #f2f6f8);
    border-radius: 8px; padding: 0.55rem 0.9rem; margin-bottom: 1rem;
    font-size: 0.9rem;}
</style>
""",
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Session state initialization & helpers
# ---------------------------------------------------------------------------
def _init_state() -> None:
    defaults: dict[str, Any] = {
        "preset_name": "npsfm_lawa",
        "config_dict": None,
        "raw_df": None,
        "work_df": None,
        "prelim_df": None,
        "paired_df": None,
        "timeseries_df": None,
        "discharge_df": None,
        "stats_df": None,
        "boundary_gdf": None,
        "lookup_df": None,
        "report_figures": [],  # list of dicts: {id, slot, title, caption, png_bytes, kind}
        "report_tables": [],  # list of dicts: {id, title, caption, df}
        "plotly_figures_html": [],  # list of dicts for HTML companion
        "folium_maps_html": [],
        "last_plotly_meta": None,
        "plotly_capture_seq": 0,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


_init_state()


def _config_to_dict(cfg: stp.Config) -> dict[str, Any]:
    from dataclasses import asdict

    data = asdict(cfg)
    if "theme" in data and "default_figsize" in data["theme"]:
        data["theme"]["default_figsize"] = list(data["theme"]["default_figsize"])
    if "figure_sizes" in data:
        data["figure_sizes"] = {k: list(v) for k, v in data["figure_sizes"].items()}
    return data


def _get_config() -> stp.Config:
    if st.session_state["config_dict"] is not None:
        base = stp.load_config(st.session_state["preset_name"])
        merged = stp.config.merge_config_dicts(
            _config_to_dict(base), st.session_state["config_dict"]
        )
        return stp.Config.from_dict(merged)
    return stp.load_config(st.session_state["preset_name"])


def _download_button(
    label: str,
    *,
    data: bytes | str,
    file_name: str,
    mime: str = "application/octet-stream",
    container: Any = None,
) -> None:
    """Client-side base64 download button immune to stlite subpath media-fetch errors."""
    raw = data.encode("utf-8") if isinstance(data, str) else bytes(data)
    b64 = base64.b64encode(raw).decode("ascii")
    safe_label = _html.escape(label)
    safe_name = _html.escape(file_name, quote=True)
    safe_mime = _html.escape(mime, quote=True)
    target = container if container is not None else st
    target.markdown(
        f'<a download="{safe_name}" href="data:{safe_mime};base64,{b64}" '
        f'style="display:inline-block;padding:0.42rem 0.9rem;border-radius:0.5rem;'
        f"border:1px solid rgba(49,51,63,0.22);background:#ffffff;color:#262730;"
        f'text-decoration:none;font-size:0.88rem;font-weight:500;margin:0.2rem 0;">'
        f"{safe_label}</a>",
        unsafe_allow_html=True,
    )


def _read_uploaded_table(uploaded_file: Any, sheet_name: str | int = 0) -> pd.DataFrame:
    name = uploaded_file.name.lower()
    raw = uploaded_file.getvalue()
    with tempfile.NamedTemporaryFile(suffix=Path(name).suffix, delete=False) as tmp:
        tmp.write(raw)
        tmp_path = Path(tmp.name)
    try:
        if name.endswith((".xlsx", ".xls")):
            return stp.io.read_results(tmp_path, sheet_name=sheet_name)
        return stp.io.read_results(tmp_path)
    finally:
        tmp_path.unlink(missing_ok=True)


def _read_uploaded_spatial(uploaded_file: Any) -> Any:
    import geopandas as gpd

    name = uploaded_file.name
    raw = uploaded_file.getvalue()
    tmp_dir = Path(tempfile.mkdtemp(prefix="stplot_geo_"))
    target = tmp_dir / name
    target.write_bytes(raw)
    read_target: Path | str = target
    if name.lower().endswith(".zip"):
        read_target = f"zip://{target}"
    try:
        return stp.io.read_spatial(read_target)
    except Exception:
        # Pyodide ships fiona instead of pyogrio
        return gpd.read_file(read_target, engine="fiona")


def _geojson_dict_to_gdf(geojson_dict: dict[str, Any]) -> Any:
    try:
        import geopandas as gpd

        crs = geojson_dict.get("crs", {}).get("properties", {}).get("name", "EPSG:2193")
        return gpd.GeoDataFrame.from_features(geojson_dict["features"], crs=crs)
    except Exception:
        return None


def _fig_to_bytes(fig: Any, fmt: str = "png", dpi: int = 200) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format=fmt, dpi=dpi, bbox_inches="tight")
    buf.seek(0)
    return buf.getvalue()


def _extract_period_from_filename(filename: str) -> str:
    m = re.search(r"(19\d{2}|20\d{2})\s*[-–_]\s*(19\d{2}|20\d{2})", filename)
    if m:
        return f"{m.group(1)}-{m.group(2)}"
    return Path(filename).stem


def _load_example(preset: str) -> None:
    bundle = make_npsfm_example() if preset == "npsfm_lawa" else make_one_plan_example()
    st.session_state["preset_name"] = bundle["preset"]
    st.session_state["config_dict"] = yaml.safe_load(str(bundle["config_yaml"]))
    df = bundle["state_df"]
    st.session_state["raw_df"] = df.copy()
    if preset == "horizons_one_plan":
        # Insufficient rows still carry a SitePasses value in One Plan outputs; blank it
        # so it can never be counted as a pass or fail (the raw copy keeps it for QA).
        df = stp.transform.mask_insufficient_results(df, config=_get_config())
    st.session_state["work_df"] = df.copy()
    st.session_state["discharge_df"] = bundle.get("discharge_df")
    st.session_state["stats_df"] = bundle.get("stats_df")
    st.session_state["prelim_df"] = None
    st.session_state["paired_df"] = bundle["paired_df"]
    st.session_state["timeseries_df"] = bundle["timeseries_df"]
    if bundle["boundary_geojson"] is not None:
        st.session_state["boundary_gdf"] = _geojson_dict_to_gdf(bundle["boundary_geojson"])
    else:
        st.session_state["boundary_gdf"] = None


def _render_plotly_with_capture(fig: Any, plot_name: str, title: str, caption: str) -> None:
    """Render Plotly figure with a 'Capture PNG for Word Report' button using Plotly.toImage."""
    fig_json = fig.to_json()
    safe_file = f"{stp.plots.slugify(plot_name)}.png"
    st.session_state["last_plotly_meta"] = {
        "slot": f"{stp.plots.slugify(plot_name)}_fig",
        "title": title or plot_name,
        "caption": caption,
        "filename": safe_file,
    }
    html = f"""
    <!doctype html>
    <html>
    <head>
      <meta charset="utf-8"/>
      <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
      <style>
        body {{ margin: 0; font-family: system-ui, -apple-system, sans-serif; }}
        .bar {{ display: flex; gap: 8px; align-items: center; padding: 4px 2px 8px 2px; }}
        .btn {{
          background: #1f6feb; color: #fff; border: none; border-radius: 6px;
          padding: 6px 12px; font-size: 13px; font-weight: 600; cursor: pointer;
        }}
        .btn:hover {{ background: #1158c7; }}
        .msg {{ font-size: 12px; color: #2da44e; font-weight: 500; }}
      </style>
    </head>
    <body>
      <div class="bar">
        <button class="btn" id="captureBtn">📸 Capture PNG to Word Report Basket</button>
        <span class="msg" id="captureMsg"></span>
      </div>
      <div id="chart" style="width:100%;height:520px;"></div>
      <script>
        const spec = {fig_json};
        Plotly.newPlot("chart", spec.data, spec.layout, {{responsive: true}});
        document.getElementById("captureBtn").addEventListener("click", async () => {{
          const msg = document.getElementById("captureMsg");
          msg.textContent = "Rendering 2x PNG...";
          try {{
            const dataUrl = await Plotly.toImage("chart", {{format: "png", width: 1200, height: 700, scale: 2}});
            window.parent.postMessage({{
              type: "stplot-plotly-png",
              filename: {json.dumps(safe_file)},
              dataUrl: dataUrl
            }}, "*");
            msg.textContent = "Sent PNG to Word Report Basket!";
          }} catch (err) {{
            msg.style.color = "#cf222e";
            msg.textContent = "Capture failed: " + err;
          }}
        }});
      </script>
    </body>
    </html>
    """
    components.html(html, height=580, scrolling=False)


_BOUNDARY_REQUIRED = {
    "publication_map",
    "fmu_factsheet_panel",
    "regional_infographic_poster",
    "fmu_choropleth_map",
}


def _missing_data_reason(spec: Any, plot_df: pd.DataFrame, cfg: stp.Config) -> str | None:
    """Explain why ``spec`` cannot run on the loaded data (or None if it can)."""
    cols = set(plot_df.columns)
    if spec.name in _BOUNDARY_REQUIRED and st.session_state["boundary_gdf"] is None:
        return (
            f"`{spec.name}` needs FMU / zone boundary polygons. Upload a boundary "
            "(GeoJSON / GPKG / zipped SHP) under Load data, or load the NPS-FM demo."
        )
    if spec.name == "trend_timeseries" and st.session_state["timeseries_df"] is None:
        return (
            "`trend_timeseries` needs an observation time series (date + value columns). "
            "Upload one under Load data → Optional extra files, or load the NPS-FM demo."
        )
    if spec.data_kind == "discharge" and st.session_state.get("discharge_df") is None:
        return (
            f"`{spec.name}` needs the One Plan discharge sheet. Load it in Load data → One Plan "
            "workbook, or load the One Plan demo."
        )
    if spec.data_kind == "stats" and st.session_state.get("stats_df") is None:
        return (
            f"`{spec.name}` needs the One Plan Summary Stats sheet. Load it in Load data → One "
            "Plan workbook, or load the One Plan demo."
        )
    if spec.name in (
        "criteria_failure_ranking",
        "criteria_failure_ranking_plotly",
        "longitudinal_profile_plot",
        "site_compliance_map",
        "site_compliance_map_plotly",
        "one_plan_fmu_card",
    ):
        res_c = cfg.columns.get("state_band")
        if res_c not in cols or not stp.transform.is_pass_fail_like(plot_df[res_c]):
            return (
                f"`{spec.name}` needs a pass/fail result column (config key `state_band`, "
                "e.g. One Plan SitePasses True/False). Load the One Plan Demo or data."
            )
        if (
            spec.name.startswith("site_compliance_map")
            and not {
                cfg.columns.get("x"),
                cfg.columns.get("y"),
            }
            <= cols
        ):
            return f"`{spec.name}` needs site coordinates (config keys `x` / `y`)."
        if spec.name == "one_plan_fmu_card" and cfg.columns.get("zone") not in cols:
            return "`one_plan_fmu_card` needs an FMU column (config key `zone`)."
    if spec.name == "criteria_ratio_plot":
        need = [cfg.columns.get(k) for k in ("state_value", "criteria_value", "attribute")]
        if not all(c in cols for c in need):
            return (
                "`criteria_ratio_plot` needs each result's statistic and its own limit "
                f"(columns {need[0]!r} / {need[1]!r}, config keys `state_value` / "
                "`criteria_value`), e.g. One Plan TestStat / CriteriaValue."
            )
    if spec.data_kind == "paired" and st.session_state["paired_df"] is None:
        return (
            f"`{spec.name}` needs paired upstream/downstream (or baseline/current) data. "
            "Upload a paired file under Load data, run Check data → Auto-Pair, or load the NPS-FM demo."
        )
    if spec.name == "trend_forest_plot":
        ci = [cfg.columns.get(k) for k in ("trend_lci", "trend_uci")]
        if not all(c in cols for c in ci):
            return (
                "`trend_forest_plot` needs pre-computed slope confidence limits "
                f"(columns {ci[0]!r} / {ci[1]!r}, config keys `trend_lci` / `trend_uci`)."
            )
    if spec.name == "distance_to_threshold_plot":
        ind_c = cfg.columns.get("indicator")
        inds = plot_df[ind_c].dropna().astype(str).unique() if ind_c in cols else []
        if len(inds) != 1:
            return "`distance_to_threshold_plot` needs a single indicator: pick one above."
        if str(inds[0]) not in cfg.band_thresholds:
            return (
                f"No band thresholds configured for `{inds[0]}`. Add `band_thresholds` "
                "(and optionally `bottom_lines`) for it to the config under Settings."
            )
    if spec.name in ("grade_transition_heatmap", "grade_shift_strip"):
        per_c = cfg.columns.get("period")
        if per_c not in cols or plot_df[per_c].nunique() < 2:
            return f"`{spec.name}` needs at least two periods in the active data."
    if spec.data_kind == "trend" or spec.name in ("state_trend_sparktable", "state_trend_map"):
        trend_cols = {
            cfg.columns.get(k) for k in ("trend_confidence", "trend_slope", "trend_direction")
        }
        if not cols & {c for c in trend_cols if c}:
            return (
                f"`{spec.name}` needs pre-computed trend results (e.g. a trend confidence "
                "or slope column), which the active dataset does not contain. Merge a trend "
                "file under Load data or map the trend columns under Settings."
            )
    return None


_ORDER_KIND_LABELS = {
    "groups": "Groups (FMU / zone / catchment)",
    "indicators": "Indicators & criteria",
    "sites": "Sites",
    "periods": "Periods",
}


def _order_kind_columns(df: pd.DataFrame, cfg: stp.Config, kind: str) -> list[str]:
    """Columns in ``df`` that the config maps to ``kind`` (e.g. zone / subzone for groups)."""
    from stplot.transform.ordering import _KIND_COLUMN_KEYS

    cols = [cfg.columns.get(k) for k in _KIND_COLUMN_KEYS[kind]]
    return list(dict.fromkeys(c for c in cols if isinstance(c, str) and c in df.columns))


def _save_category_order(cfg: stp.Config, key: str, order: list[str] | None) -> None:
    updated = st.session_state["config_dict"] or _config_to_dict(cfg)
    orders = dict(updated.get("category_orders") or {})
    if order:
        orders[key] = list(order)
    else:
        orders.pop(key, None)
    updated["category_orders"] = orders
    st.session_state["config_dict"] = updated


ISSUE_TEXT = {
    "pass_flag_mismatch": "Pass / fail does not match the statistic and limit",
    "insufficient_with_result": "Insufficient data, but a pass / fail is filled in (not counted)",
    "result_without_statistic": "Pass / fail with no statistic",
    "out_of_range": "Value outside the plausible range",
    "zero_value": "Zero where zero is not plausible",
    "sentinel_value": "Placeholder value (e.g. -99)",
    "repeated_extreme": "Same maximum at many sites (possible cap or placeholder)",
    "years_exceed_window": "More sample years than the period allows",
    "months_exceed_samples": "More sampled months than samples",
    "years_exceed_months": "More sample years than sampled months",
    "missing_indicator": "Blank indicator code",
    "untrimmed_text": "Extra spaces in a name or label",
    "shared_label": "One label used for several criteria",
}
SEVERITY_ICON = {"error": "🔴", "warning": "🟠", "info": "🔵"}


def _health_checks(df: pd.DataFrame, cfg: stp.Config) -> dict[str, Any]:
    """Run the row-level checks once per dataset (cached in session state)."""
    raw = st.session_state.get("raw_df")
    src = raw if raw is not None and len(raw) == len(df) else df
    dis = st.session_state.get("discharge_df")
    sig = (id(src), len(src), id(dis), cfg.name, json.dumps(cfg.result_filter, default=str))
    cached = st.session_state.get("health_cache")
    if cached and cached.get("sig") == sig:
        return cached
    out: dict[str, Any] = {"sig": sig, "errors": []}
    try:
        out["issues"] = stp.transform.find_data_issues(src, config=cfg)
    except Exception as exc:  # pragma: no cover - shown to the user
        out["issues"] = None
        out["errors"].append(f"Row checks could not run: {exc}")
    out["discharge"] = None
    if dis is not None:
        try:
            out["discharge"] = stp.transform.find_discharge_issues(dis, config=cfg)
        except Exception as exc:  # pragma: no cover
            out["errors"].append(f"Discharge checks could not run: {exc}")
    st.session_state["health_cache"] = out
    return out


def _render_issue_list(issues: pd.DataFrame | None, title: str) -> None:
    if issues is None:
        return
    if issues.empty:
        st.success(f"{title}: no issues found.")
        return
    st.markdown(f"**{title}**")
    summary = stp.transform.summarise_data_issues(issues)
    for _, row in summary.iterrows():
        icon = SEVERITY_ICON.get(str(row["Severity"]), "•")
        text = ISSUE_TEXT.get(str(row["Issue"]), str(row["Issue"]).replace("_", " "))
        with st.expander(f"{icon} {int(row['Rows'])} × {text}"):
            rows = issues[issues["Issue"] == row["Issue"]]
            cols = [c for c in ("Site", "Attribute", "Period", "Value", "Detail") if c in rows]
            st.dataframe(rows[cols].astype({"Value": str}), width="stretch", hide_index=True)


def _render_health_summary(df: pd.DataFrame, cfg: stp.Config) -> None:
    """Top of "Check data": what is loaded, what counts, and anything to review."""
    site_col = cfg.columns.get("site_id")
    zone_col = cfg.columns.get("zone")
    per_col = cfg.columns.get("period")
    counted = stp.transform.select_results(df, config=cfg)
    m = st.columns(4)
    m[0].metric("Results", f"{len(df):,}")
    if site_col in df.columns:
        m[1].metric("Sites", f"{df[site_col].nunique():,}")
    if per_col in df.columns:
        m[2].metric("Periods", f"{df[per_col].nunique():,}")
    m[3].metric(
        "Counted",
        f"{len(counted):,}",
        help=stp.transform.describe_result_selection(config=cfg, df=df),
    )

    notes: list[str] = []
    if zone_col in df.columns:
        label = cfg.unassigned_label
        blank = df[zone_col].isna() | (df[zone_col].astype(str).str.strip() == "")
        if label:
            blank |= df[zone_col].astype(str) == label
        if blank.any() and site_col in df.columns:
            n_sites = df.loc[blank, site_col].nunique()
            where = f"labelled “{label}”" if label else "left out of FMU summaries"
            notes.append(f"{n_sites} site(s) have no {zone_col.split('.')[0]} ({where}).")
    flow_mask = stp.transform.flow_limited_mask(df, config=cfg)
    flow_n = int(flow_mask.sum())
    if flow_n:
        notes.append(
            f"{flow_n:,} results have an insufficient flow record — see “Results to include” below."
        )
    for n in notes:
        st.markdown(f"- {n}")

    checks = _health_checks(df, cfg)
    for err in checks["errors"]:
        st.warning(err)
    _render_issue_list(checks.get("issues"), "Results sheet")
    if st.session_state.get("discharge_df") is not None:
        _render_issue_list(checks.get("discharge"), "Discharge sheet")
    issues = checks.get("issues")
    if issues is not None and not issues.empty:
        _download_button(
            "Download all issues (.csv)",
            data=issues.to_csv(index=False),
            file_name="data_issues.csv",
            mime="text/csv",
        )


PARAM_LABELS = {
    "fmu": "FMU",
    "fmu_name": "FMU",
    "top_n": "Number of items to list",
    "site_name": "Site",
    "normalize": "Show as percentages",
    "horizontal": "Horizontal bars",
    "hatch": "Hatch patterns (for greyscale printing)",
    "max_rows": "Most rows to show",
    "max_attributes": "Most criteria to draw",
    "consistent_sites": "Compare the same sites only",
    "measure": "Measure",
    "mode": "Layout",
    "ncols": "Columns of panels",
    "show_interim": "Show results not counted",
    "label_sites": "Label sites",
    "basemap": "Web basemap",
}


def _param_label(name: str) -> str:
    """Readable label for a chart parameter, e.g. ``top_n`` -> "Number of items to list"."""
    if name in PARAM_LABELS:
        return PARAM_LABELS[name]
    text = name.replace("_", " ").strip()
    return text[:1].upper() + text[1:]


def _render_context_bar(df: pd.DataFrame, cfg: stp.Config) -> None:
    """One line: what is loaded and which results count (set under Check data)."""
    per_col = cfg.columns.get("period")
    periods = (
        ", ".join(sorted(df[per_col].dropna().astype(str).unique())[-3:])
        if per_col in df.columns
        else "—"
    )
    counted = stp.transform.describe_result_selection(config=cfg, df=df)
    st.markdown(
        f"<div class='stp-context'><b>{len(df):,}</b> results · periods {_html.escape(periods)}"
        f" · counting <b>{_html.escape(counted)}</b> "
        "<span style='opacity:.7'>(change under 2. Check data)</span></div>",
        unsafe_allow_html=True,
    )


def _render_result_selection(df: pd.DataFrame, cfg: stp.Config, *, expanded: bool = False) -> None:
    """ "Check data" → "Results to include": statuses counted and flow-limited results.

    Saved to ``config_dict["result_filter"]`` so every chart, table and report and the
    downloaded settings use the same selection.
    """
    from stplot.transform.status import DATA_STATUS_LEVELS, FLOW_LIMITED_OPTIONS

    status_col = cfg.columns.get("filter_ok")
    flow_col = cfg.columns.get("flow_ok")
    has_status = bool(status_col and status_col in df.columns)
    has_flow = bool(flow_col and flow_col in df.columns)
    rf = dict(cfg.result_filter or {})
    with st.expander("Results to include in % met", expanded=expanded):
        if not has_status and not has_flow:
            st.caption(
                f"The data has no data-status column (`{status_col}`) or flow column "
                f"(`{flow_col}`), so every result counts."
            )
            return
        st.caption(
            "Applies to every chart, table and report (`select_results`). The status "
            f"(Final / Interim / Insufficient) comes from the number of samples (`{status_col}`); "
            f"`{flow_col}` says whether the flow record was long enough."
        )
        r1, r2 = st.columns(2)
        current = rf.get("count_statuses") or []
        statuses = r1.multiselect(
            "Statuses counted",
            list(DATA_STATUS_LEVELS),
            default=[v for v in current if v in DATA_STATUS_LEVELS],
            disabled=not has_status,
            help="Leave empty to count every result. One Plan counts Final results.",
            key=f"rf_statuses_{cfg.name}",
        )
        flow_labels = {
            "count": "Count them (keep their status)",
            "interim": "Treat Final ones as Interim",
            "exclude": "Exclude them",
        }
        fl_now = str(rf.get("flow_limited") or "count")
        flow = r2.radio(
            "Results with an insufficient flow record",
            list(FLOW_LIMITED_OPTIONS),
            index=list(FLOW_LIMITED_OPTIONS).index(fl_now) if fl_now in FLOW_LIMITED_OPTIONS else 0,
            format_func=lambda k: flow_labels[k],
            disabled=not has_flow,
            key=f"rf_flow_{cfg.name}",
        )
        if has_flow:
            lim_mask = stp.transform.flow_limited_mask(df, config=cfg)
            n_lim = int(lim_mask.sum())
            r2.caption(f"{n_lim:,} of {len(df):,} rows have an insufficient flow record.")
        new = {"count_statuses": list(statuses), "flow_limited": flow}
        if new != {"count_statuses": list(current), "flow_limited": fl_now}:
            updated = st.session_state["config_dict"] or _config_to_dict(cfg)
            updated["result_filter"] = new
            st.session_state["config_dict"] = updated
            st.rerun()
        kept = stp.transform.select_results(df, config=cfg)
        st.caption(
            f"Counted: **{stp.transform.describe_result_selection(config=cfg, df=df)}** "
            f"({len(kept):,} of {len(df):,} rows)."
        )


def _render_order_editor(df: pd.DataFrame, cfg: stp.Config) -> None:
    """Step 3 tab: set the display order of groups, indicators, sites and periods."""
    st.subheader("Display Order (`ordered_levels`)")
    st.caption(
        "Every plot lists bars, rows, facets and periods in this order. Saving writes "
        "`category_orders` into the active config (download it from Settings). Sites with no "
        "saved order follow the config's `site_order` column (One Plan: upstream to "
        "downstream) when the data has it."
    )
    kind = st.radio(
        "What to order",
        list(_ORDER_KIND_LABELS),
        format_func=_ORDER_KIND_LABELS.get,
        horizontal=True,
        key="ord_kind",
    )
    candidates = _order_kind_columns(df, cfg, kind)
    if not candidates:
        st.info("No mapped column for this kind is in the data. Map one under Settings.")
        return
    col = st.selectbox("Column", candidates, key=f"ord_col_{kind}")
    scope = st.radio(
        "Save as",
        ["kind", "column"],
        format_func=lambda v: (
            f"Order for all {kind} columns" if v == "kind" else f"Order for '{col}' only"
        ),
        horizontal=True,
        key=f"ord_scope_{kind}",
    )
    key = kind if scope == "kind" else col
    state_key = f"ord_list_{key}"
    current = [
        str(v)
        for v in stp.transform.ordered_levels(
            df[col].dropna().astype(str),
            col=col,
            kind=kind,
            default="sorted",
            data=df,
            config=cfg,
        )
    ]
    if st.session_state.get(state_key) is None or set(st.session_state[state_key]) != set(current):
        st.session_state[state_key] = current
    items: list[str] = st.session_state[state_key]

    sel = st.selectbox("Item to move", items, key=f"ord_sel_{key}")
    b1, b2, b3, b4, b5 = st.columns(5)
    idx = items.index(sel) if sel in items else 0
    moved = None
    if b1.button("⤒ Top", key=f"ord_top_{key}"):
        moved = [sel] + [v for v in items if v != sel]
    if b2.button("↑ Up", key=f"ord_up_{key}") and idx > 0:
        moved = items.copy()
        moved[idx - 1], moved[idx] = moved[idx], moved[idx - 1]
    if b3.button("↓ Down", key=f"ord_down_{key}") and idx < len(items) - 1:
        moved = items.copy()
        moved[idx + 1], moved[idx] = moved[idx], moved[idx + 1]
    if b4.button("⤓ Bottom", key=f"ord_bottom_{key}"):
        moved = [v for v in items if v != sel] + [sel]
    if b5.button("A→Z", key=f"ord_sort_{key}"):
        moved = sorted(items)
    if moved is not None:
        st.session_state[state_key] = moved
        items = moved

    st.dataframe(
        pd.DataFrame({"Position": range(1, len(items) + 1), col: items}),
        hide_index=True,
        width="stretch",
    )
    s1, s2 = st.columns(2)
    if s1.button("Save Order to Config", type="primary", key=f"ord_save_{key}"):
        _save_category_order(cfg, key, items)
        st.success(f"Saved category_orders['{key}'] ({len(items)} values).")
    if s2.button("Clear Saved Order", key=f"ord_clear_{key}"):
        _save_category_order(cfg, key, None)
        st.session_state[state_key] = None
        st.success(f"Removed category_orders['{key}'].")

    with st.expander("💾 Save / load this order as CSV", expanded=False):
        st.caption(
            "Download the order, edit the Position column (e.g. in Excel) and upload it "
            "again to reuse it in another session. Rows are sorted by Position; values not "
            "in the file keep their place after the listed ones."
        )
        _download_button(
            "Download Order (CSV)",
            data=pd.DataFrame({"Position": range(1, len(items) + 1), col: items})
            .to_csv(index=False)
            .encode("utf-8"),
            file_name=f"stplot_order_{stp.plots.slugify(str(key))}.csv",
            mime="text/csv",
        )
        up = st.file_uploader("Upload Order (CSV)", type=["csv"], key=f"ord_up_file_{key}")
        if up is not None and st.button("Use Uploaded Order", key=f"ord_up_btn_{key}"):
            try:
                loaded = _order_from_csv(pd.read_csv(up), col)
                _save_category_order(cfg, key, loaded)
                st.session_state[state_key] = None
                st.success(f"Saved category_orders['{key}'] from the file ({len(loaded)} values).")
            except Exception as exc:
                st.error(str(exc))

    if kind == "sites":
        _render_site_order_lookup(df, cfg, col)


def _order_from_csv(table: pd.DataFrame, col: str) -> list[str]:
    """Values in order from an uploaded order CSV (``Position`` + value column)."""
    if table.empty:
        raise ValueError("The order file is empty.")
    val_col = col if col in table.columns else [c for c in table.columns if c != "Position"][0]
    if "Position" in table.columns:
        table = table.assign(_p=pd.to_numeric(table["Position"], errors="coerce"))
        table = table.sort_values("_p", kind="stable", na_position="last")
    return [str(v) for v in table[val_col].dropna().astype(str).str.strip() if v]


def _render_site_order_lookup(df: pd.DataFrame, cfg: stp.Config, site_col: str) -> None:
    """Sites: export / import an upstream-to-downstream rank column for the data."""
    target = cfg.columns.get("site_order") or "SiteOrder"
    with st.expander("🏞️ Site order lookup (upstream → downstream)", expanded=False):
        st.caption(
            f"Download one row per site (with catchment and FMU), fill in `SiteOrder` and "
            f"upload it: `apply_site_order` writes the ranks into the `{target}` column of the "
            "active data, which plots use when no order is saved above. Ranks may restart in "
            "each catchment."
        )
        tpl = stp.transform.site_order_template(df, site_col=site_col, config=cfg)
        _download_button(
            "Download Site Order Template (CSV)",
            data=tpl.to_csv(index=False).encode("utf-8"),
            file_name="stplot_site_order.csv",
            mime="text/csv",
        )
        up = st.file_uploader(
            "Upload Site Order (CSV / Excel)", type=["csv", "xlsx"], key="ord_site_file"
        )
        if up is not None and st.button("Apply Site Order", key="ord_site_apply"):
            try:
                lookup = _read_uploaded_table(up)
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter("always")
                    new = stp.transform.apply_site_order(
                        st.session_state["work_df"], lookup, site_col=site_col, config=cfg
                    )
                st.session_state["work_df"] = new
                st.session_state["ord_list_sites"] = None
                st.session_state[f"ord_list_{site_col}"] = None
                st.success(f"Wrote site order into `{target}`.")
                for w in caught:
                    st.warning(str(w.message))
            except Exception as exc:
                st.error(str(exc))


def _as_number(text: str) -> Any:
    """Parse a numeric text input; non-numbers stay as text (category axis labels)."""
    text = text.strip()
    try:
        return float(text)
    except ValueError:
        return text


def _annotation_controls(key: str, cfg: stp.Config) -> dict[str, Any]:
    """Step 4 "Text & annotations" panel; returns the settings for _apply_annotations."""
    a: dict[str, Any] = {}
    with st.expander("✏️ Text & annotations", expanded=False):
        st.caption(
            "Applied after the template draws: blank fields leave the figure unchanged. "
            "Uses `stplot.plots.add_source_note`, `relabel`, `add_reference_line`, "
            "`add_reference_band` and `add_callout`."
        )
        a["source_note"] = st.text_input(
            "Source / footnote line",
            value=cfg.theme.source_note,
            key=f"an_src_{key}",
        )
        r1, r2, r3 = st.columns(3)
        a["xlabel"] = r1.text_input("X-axis label", key=f"an_x_{key}")
        a["ylabel"] = r2.text_input("Y-axis label", key=f"an_y_{key}")
        a["legend_title"] = r3.text_input("Legend title", key=f"an_lt_{key}")
        ren = st.text_area(
            "Rename legend entries (one per line: old = new)",
            key=f"an_ren_{key}",
            height=70,
        )
        a["legend_labels"] = {
            k.strip(): v.strip()
            for k, _, v in (ln.partition("=") for ln in ren.splitlines() if "=" in ln)
            if k.strip()
        }
        st.markdown("**Reference line**")
        l1, l2, l3 = st.columns(3)
        a["line_value"] = l1.text_input("Value (blank = none)", key=f"an_lv_{key}")
        a["line_label"] = l2.text_input("Label", key=f"an_ll_{key}")
        a["line_axis"] = l3.selectbox(
            "Direction",
            ["y", "x"],
            format_func=lambda v: "Horizontal (y)" if v == "y" else "Vertical (x)",
            key=f"an_la_{key}",
        )
        st.markdown("**Shaded band**")
        b1, b2, b3, b4 = st.columns(4)
        a["band_lower"] = b1.text_input("From (blank = none)", key=f"an_bl_{key}")
        a["band_upper"] = b2.text_input("To", key=f"an_bu_{key}")
        a["band_label"] = b3.text_input("Label", key=f"an_bt_{key}")
        a["band_axis"] = b4.selectbox("Direction", ["y", "x"], key=f"an_ba_{key}")
        st.markdown("**Callout with arrow**")
        c1, c2, c3 = st.columns(3)
        a["callout_text"] = c1.text_input("Text (blank = none)", key=f"an_ct_{key}")
        a["callout_x"] = c2.text_input("Point x (number or category)", key=f"an_cx_{key}")
        a["callout_y"] = c3.text_input("Point y (number or category)", key=f"an_cy_{key}")
    return a


def _apply_annotations(fig: Any, a: dict[str, Any], cfg: stp.Config) -> Any:
    """Apply the Step 4 text & annotation settings to a Matplotlib or Plotly figure."""
    if not a:
        return fig
    P = stp.plots
    target = fig if not isinstance(fig, plt.Figure) else (fig.axes[0] if fig.axes else None)
    if target is not None:
        P.relabel(
            target,
            xlabel=a.get("xlabel") or None,
            ylabel=a.get("ylabel") or None,
            legend_title=a.get("legend_title") or None,
            legend_labels=a.get("legend_labels") or None,
        )
        if (a.get("line_value") or "").strip():
            P.add_reference_line(
                target,
                float(a["line_value"]),
                axis=a.get("line_axis", "y"),
                label=a.get("line_label") or None,
                config=cfg,
            )
        if (a.get("band_lower") or "").strip() and (a.get("band_upper") or "").strip():
            P.add_reference_band(
                target,
                float(a["band_lower"]),
                float(a["band_upper"]),
                axis=a.get("band_axis", "y"),
                label=a.get("band_label") or None,
                config=cfg,
            )
        if (a.get("callout_text") or "").strip() and a.get("callout_x") and a.get("callout_y"):
            P.add_callout(
                target,
                a["callout_text"],
                xy=(_as_number(a["callout_x"]), _as_number(a["callout_y"])),
                config=cfg,
            )
    P.add_source_note(fig, a.get("source_note") or "", config=cfg)
    return fig


def _annotation_snippet(a: dict[str, Any]) -> str:
    """Python lines reproducing the Step 4 annotations (target named ``fig`` / ``ax``)."""
    lines = []
    rel = {k: a[k] for k in ("xlabel", "ylabel", "legend_title", "legend_labels") if a.get(k)}
    if rel:
        lines.append(f"stp.plots.relabel(ax, {', '.join(f'{k}={v!r}' for k, v in rel.items())})")
    if (a.get("line_value") or "").strip():
        lines.append(
            f"stp.plots.add_reference_line(ax, {float(a['line_value'])!r}, "
            f"axis={a.get('line_axis', 'y')!r}, label={a.get('line_label') or None!r}, "
            "config=cfg)"
        )
    if (a.get("band_lower") or "").strip() and (a.get("band_upper") or "").strip():
        lines.append(
            f"stp.plots.add_reference_band(ax, {float(a['band_lower'])!r}, "
            f"{float(a['band_upper'])!r}, axis={a.get('band_axis', 'y')!r}, "
            f"label={a.get('band_label') or None!r}, config=cfg)"
        )
    if (a.get("callout_text") or "").strip() and a.get("callout_x") and a.get("callout_y"):
        xy = (_as_number(a["callout_x"]), _as_number(a["callout_y"]))
        lines.append(f"stp.plots.add_callout(ax, {a['callout_text']!r}, xy={xy!r}, config=cfg)")
    if a.get("source_note"):
        lines.append(f"stp.plots.add_source_note(fig, {a['source_note']!r}, config=cfg)")
    if not lines:
        return ""
    return "fig, ax = out  # Plotly: use the figure for both\n" + "\n".join(lines) + "\n"


def _next_id(prefix: str) -> str:
    """Return a session-unique id (never reused, unlike ``len(list) + 1`` after removals)."""
    st.session_state["id_seq"] = st.session_state.get("id_seq", 0) + 1
    return f"{prefix}_{st.session_state['id_seq']}"


def _add_figure_to_basket(item: dict[str, Any]) -> None:
    """Append a rendered figure dict (slot/title/caption/png_bytes/kind) to the Word basket."""
    entry = {k: item[k] for k in ("slot", "title", "caption", "png_bytes", "kind")}
    entry["id"] = _next_id("fig")
    st.session_state["report_figures"].append(entry)


def _render_output(out: dict[str, Any]) -> None:
    """Render a persisted Step 4 output plus its download / report-basket actions."""
    uid = out["uid"]
    added = st.session_state.setdefault("added_outputs", set())
    if out["backend"] == "matplotlib":
        st.image(out["png_bytes"], width="stretch")
        st.caption(out["caption"])
        dl1, dl2, dl3 = st.columns(3)
        _download_button(
            "Download PNG",
            data=out["png_bytes"],
            file_name=f"{out['spec']}.png",
            mime="image/png",
            container=dl1,
        )
        _download_button(
            "Download SVG",
            data=out["svg_bytes"],
            file_name=f"{out['spec']}.svg",
            mime="image/svg+xml",
            container=dl2,
        )
        if (uid, "word") in added:
            dl3.success("In Word Report Basket")
        elif dl3.button("➕ Add to Word Report Basket", key=f"add_word_{uid}"):
            _add_figure_to_basket({**out, "slot": f"{out['spec']}_fig", "kind": "matplotlib"})
            added.add((uid, "word"))
            st.rerun()

    elif out["backend"] == "plotly":
        _render_plotly_with_capture(out["fig"], out["spec"], out["title"], out["caption"])
        st.caption(out["caption"])
        h1, h2 = st.columns(2)
        _download_button(
            "Download Interactive HTML",
            data=out["fig"].to_html(include_plotlyjs="cdn").encode("utf-8"),
            file_name=f"{out['spec']}.html",
            mime="text/html",
            container=h1,
        )
        if (uid, "html") in added:
            h2.success("In HTML Companion Pack")
        elif h2.button("➕ Add to HTML Companion Pack", key=f"add_html_{uid}"):
            st.session_state["plotly_figures_html"].append(
                {"title": out["title"], "fig": out["fig"]}
            )
            added.add((uid, "html"))
            st.rerun()

    elif out["backend"] == "folium":
        components.html(out["html"], height=560)
        f1, f2 = st.columns(2)
        _download_button(
            "Download Interactive Map HTML",
            data=out["html"].encode("utf-8"),
            file_name=f"{out['spec']}.html",
            mime="text/html",
            container=f1,
        )
        if (uid, "html") in added:
            f2.success("In HTML Companion Pack")
        elif f2.button("➕ Add to HTML Companion Pack", key=f"add_html_{uid}"):
            st.session_state["folium_maps_html"].append({"title": out["title"], "map": out["map"]})
            added.add((uid, "html"))
            st.rerun()
        st.info(
            "Tip: For static 300-DPI maps inside Word reports, use `static_fmu_map`, "
            "`state_trend_map`, or `publication_map`."
        )

    elif out["backend"] == "table":
        components.html(out["html"], height=420, scrolling=True)
        _download_button(
            "Download HTML Table",
            data=out["html"].encode("utf-8"),
            file_name=f"{out['spec']}.html",
            mime="text/html",
        )

    with st.expander("📋 Copy as Python"):
        st.code(out["snippet"], language="python")


# ---------------------------------------------------------------------------
# Sidebar Navigation & Quick Actions
# ---------------------------------------------------------------------------
MODES = {"One Plan compliance": "horizons_one_plan", "NPS-FM state & trends": "npsfm_lawa"}
PAGES = ["1. Load data", "2. Check data", "3. Explore", "4. Report", "Settings"]
SUBPAGES = {
    "3. Explore": ["Charts & maps", "Tables"],
    "4. Report": ["Word & HTML report", "Batch export (ZIP)"],
}
# Page (and sub-page) -> the step block that draws it.
STEP_OF = {
    ("1. Load data", None): "2. Data & Merging",
    ("2. Check data", None): "3. QA & Prep",
    ("3. Explore", "Charts & maps"): "4. Plots & Maps",
    ("3. Explore", "Tables"): "5. Summary Tables",
    ("4. Report", "Word & HTML report"): "6. Word & HTML Report",
    ("4. Report", "Batch export (ZIP)"): "7. Batch Export (ZIP)",
    ("Settings", None): "1. Config",
}


def _is_one_plan() -> bool:
    return st.session_state["preset_name"] == "horizons_one_plan"


with st.sidebar:
    st.title("💧 stplot Studio")
    st.caption(f"Water quality state & compliance reporting · v{stp.__version__}")

    mode_names = list(MODES)
    current_mode = next((m for m, p in MODES.items() if p == st.session_state["preset_name"]), None)
    mode = st.radio(
        "Assessment",
        mode_names,
        index=mode_names.index(current_mode) if current_mode else 1,
        help="Sets the column names, charts, wording and report template.",
    )
    if current_mode is not None and MODES[mode] != st.session_state["preset_name"]:
        st.session_state["preset_name"] = MODES[mode]
        st.session_state["config_dict"] = None
        st.rerun()
    if current_mode is None:
        st.caption(f"Custom settings: `{st.session_state['preset_name']}`")

    page = st.radio("Steps", PAGES, key="page")

    st.divider()
    work_df = st.session_state["work_df"]
    if work_df is None:
        st.caption("No data loaded yet.")
    else:
        st.caption(f"**{len(work_df):,}** results loaded")
    if st.button("Load demo data", width="stretch", help="Synthetic example data"):
        _load_example(MODES[mode])
        st.success("Demo data loaded.")
    st.caption(
        f"Report basket: **{len(st.session_state['report_figures'])}** figures · "
        f"**{len(st.session_state['report_tables'])}** tables"
    )
    st.toggle(
        "Show Python function names",
        key="show_code",
        help="Show which stplot function each button and chart uses.",
    )
    if st.button("Start over", width="stretch"):
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.rerun()


st.header(page.split(". ", 1)[-1])
sub_page = None
if page in SUBPAGES:
    sub_page = st.radio(
        "Section",
        SUBPAGES[page],
        horizontal=True,
        label_visibility="collapsed",
        key=f"sub_{page}",
    )
step = STEP_OF[(page, sub_page)]


# ---------------------------------------------------------------------------
# STEP 1: CONFIG
# ---------------------------------------------------------------------------
if step == "1. Config":
    st.caption(
        "Column names, labels, colours and display settings. The assessment chosen in "
        "the sidebar sets these; change them here only if your files use other columns."
    )

    presets = stp.list_presets()
    col_a, col_b = st.columns([1, 1])
    with col_a:
        chosen_preset = st.selectbox(
            "Settings preset",
            presets,
            index=presets.index(st.session_state["preset_name"])
            if st.session_state["preset_name"] in presets
            else 0,
        )
        if chosen_preset != st.session_state["preset_name"]:
            st.session_state["preset_name"] = chosen_preset
            st.session_state["config_dict"] = None

    with col_b:
        cfg_upload = st.file_uploader(
            "Or upload custom YAML / TOML config", type=["yaml", "yml", "toml"]
        )
        upload_sig = (
            (cfg_upload.name, cfg_upload.size, getattr(cfg_upload, "file_id", ""))
            if cfg_upload is not None
            else None
        )
        # Apply an uploaded config once per file; re-applying it on every rerun would
        # silently discard later "Apply Config Changes" edits.
        if cfg_upload is not None and st.session_state.get("cfg_upload_sig") != upload_sig:
            st.session_state["cfg_upload_sig"] = upload_sig
            raw_bytes = cfg_upload.getvalue()
            if cfg_upload.name.lower().endswith(".toml"):
                import tomllib

                st.session_state["config_dict"] = tomllib.loads(raw_bytes.decode("utf-8"))
            else:
                st.session_state["config_dict"] = yaml.safe_load(raw_bytes.decode("utf-8"))
            st.success(f"Loaded custom config: {cfg_upload.name}")

    cfg = _get_config()

    st.subheader("Edit Column Mappings & Indicator Directions")
    with st.expander("Column mappings", expanded=True):
        cols_dict = dict(cfg.columns)
        edit_cols = st.columns(3)
        for idx, (key, val) in enumerate(cols_dict.items()):
            cols_dict[key] = edit_cols[idx % 3].text_input(
                f"`{key}`", value=str(val), key=f"cfg_col_{key}"
            )

    with st.expander("Indicator polarity (`higher_is_better` / `lower_is_better`)"):
        ind_dirs = dict(cfg.indicator_directions)
        ind_text = st.text_area(
            "YAML mapping (indicator: higher_is_better | lower_is_better)",
            value=yaml.safe_dump(ind_dirs, sort_keys=True),
            height=160,
        )
        try:
            parsed_dirs = yaml.safe_load(ind_text) or {}
        except Exception as exc:
            st.error(f"Invalid YAML: {exc}")
            parsed_dirs = ind_dirs

    with st.expander("Palettes & Category Orders (YAML)"):
        p_col1, p_col2 = st.columns(2)
        pal_text = p_col1.text_area(
            "Semantic palettes (YAML)",
            value=yaml.safe_dump(cfg.palettes, sort_keys=False),
            height=180,
        )
        ord_text = p_col2.text_area(
            "Category orders (YAML)",
            value=yaml.safe_dump(cfg.category_orders, sort_keys=False),
            height=180,
        )
        try:
            parsed_palettes = yaml.safe_load(pal_text) or {}
            parsed_orders = yaml.safe_load(ord_text) or {}
        except Exception as exc:
            st.error(f"Invalid Palette/Order YAML: {exc}")
            parsed_palettes = cfg.palettes
            parsed_orders = cfg.category_orders

    with st.expander("Export & Theme Settings"):
        ec1, ec2, ec3 = st.columns(3)
        dpi = ec1.number_input("Export DPI", min_value=72, max_value=600, value=int(cfg.export.dpi))
        fig_w = ec2.number_input(
            "Default figure width (in)",
            min_value=4.0,
            max_value=24.0,
            value=float(cfg.theme.default_figsize[0]),
        )
        fig_h = ec3.number_input(
            "Default figure height (in)",
            min_value=3.0,
            max_value=20.0,
            value=float(cfg.theme.default_figsize[1]),
        )

    if st.button("Apply Config Changes", type="primary"):
        updated = _config_to_dict(cfg)
        updated["columns"] = cols_dict
        updated["indicator_directions"] = parsed_dirs
        updated["palettes"] = parsed_palettes
        updated["category_orders"] = parsed_orders
        updated["export"]["dpi"] = int(dpi)
        updated["theme"]["default_figsize"] = [float(fig_w), float(fig_h)]
        st.session_state["config_dict"] = updated
        st.success("Config updated!")

    cfg = _get_config()
    yaml_str = yaml.safe_dump(_config_to_dict(cfg), sort_keys=False)
    _download_button(
        "Download Active Config (YAML)",
        data=yaml_str.encode("utf-8"),
        file_name=f"{cfg.name or 'stplot'}_config.yaml",
        mime="text/yaml",
    )
    with st.expander("View resolved config YAML"):
        st.code(yaml_str, language="yaml")


# ---------------------------------------------------------------------------
# STEP 2: DATA & MERGING
# ---------------------------------------------------------------------------
elif step == "2. Data & Merging":
    cfg = _get_config()

    st.caption("Everything runs in your browser: files are never uploaded to a server.")
    load_options = [
        "One results file (CSV / Excel / Parquet)",
        "Separate state and trend files",
        "Several period files to combine",
    ]
    if _is_one_plan():
        load_options.insert(0, "One Plan workbook(s)")
    load_mode = st.radio("What are you loading?", load_options, horizontal=True)

    if load_mode.startswith("One results"):
        up = st.file_uploader("Upload results file", type=["csv", "xlsx", "xls", "parquet"])
        sheet = st.text_input("Excel sheet name or index (if Excel)", value="0")
        if up is not None and st.button("Load Results File", type="primary"):
            try:
                sheet_val: str | int = int(sheet) if sheet.isdigit() else sheet
                df = stp.io.restore_pass_flags(
                    _read_uploaded_table(up, sheet_name=sheet_val), config=cfg
                )
                st.session_state["raw_df"] = df.copy()
                st.session_state["work_df"] = df.copy()
                st.success(f"Loaded {len(df):,} rows × {len(df.columns)} columns from {up.name}")
            except Exception as exc:
                st.error(f"Failed to read file: {exc}")

    elif load_mode.startswith("Separate"):
        c1, c2 = st.columns(2)
        up_state = c1.file_uploader(
            "State file", type=["csv", "xlsx", "xls", "parquet"], key="up_state"
        )
        up_trend = c2.file_uploader(
            "Trend file", type=["csv", "xlsx", "xls", "parquet"], key="up_trend"
        )
        trend_period = st.text_input(
            "Filter trend period (optional, e.g. 10yr or 2015-2025)", value=""
        )
        how = st.selectbox("Join type", ["left", "inner", "outer"], index=0)
        if (
            up_state is not None
            and up_trend is not None
            and st.button("Merge State & Trends", type="primary")
        ):
            try:
                s_df = stp.io.restore_pass_flags(_read_uploaded_table(up_state), config=cfg)
                t_df = _read_uploaded_table(up_trend)
                merged = stp.transform.merge_state_and_trends(
                    s_df,
                    t_df,
                    trend_period=trend_period or None,
                    how=how,
                    config=cfg,
                )
                st.session_state["raw_df"] = merged.copy()
                st.session_state["work_df"] = merged.copy()
                st.success(f"Merged into {len(merged):,} rows × {len(merged.columns)} columns.")
            except Exception as exc:
                st.error(f"Merge failed: {exc}")

    elif load_mode.startswith("Several"):
        ups = st.file_uploader(
            "Upload 2+ historical period files (e.g. One Plan 2015-2020.xlsx, 2020-2025.xlsx)",
            type=["csv", "xlsx", "xls", "parquet"],
            accept_multiple_files=True,
        )
        if ups:
            st.caption("Edit auto-extracted period labels if needed:")
            period_labels = {}
            for idx, f in enumerate(ups):
                period_labels[f.name] = st.text_input(
                    f"Period for `{f.name}`",
                    value=_extract_period_from_filename(f.name),
                    key=f"per_{idx}_{f.name}",
                )
            if st.button("Combine Period Files", type="primary"):
                try:
                    tmp_dir = Path(tempfile.mkdtemp(prefix="stplot_periods_"))
                    period_map: dict[str, Path] = {}
                    for f in ups:
                        p = tmp_dir / f.name
                        p.write_bytes(f.getvalue())
                        period_map[period_labels[f.name]] = p
                    combined = stp.io.merge_period_files(period_map, config=cfg)
                    st.session_state["raw_df"] = combined.copy()
                    st.session_state["work_df"] = combined.copy()
                    st.success(f"Combined {len(ups)} files → {len(combined):,} rows.")
                except Exception as exc:
                    st.error(f"Period merge failed: {exc}")

    if load_mode.startswith("One Plan workbook"):
        st.caption(
            "Drop in one or more Horizons State workbooks. The results, discharge and "
            "summary-statistics sheets are read, and each file's period is taken from its "
            "name (e.g. `..._2020_2025.xlsx`). Several files are combined."
        )
        up_wb = st.file_uploader(
            "One Plan workbook(s)", type=["xlsx", "xls"], accept_multiple_files=True
        )
        with st.expander("Sheet names (change only if your workbook uses other names)"):
            wb0, wb1, wb2 = st.columns(3)
            state_sheet = wb0.text_input("Results sheet", value="One Plan")
            dis_sheet = wb1.text_input("Discharge sheet", value="One Plan - Discharge")
            stats_sheet = wb2.text_input("Summary stats sheet", value="Summary Stats - All Sites")
        use_state = st.checkbox(
            "Use the results sheet as the active dataset", value=True, key="wb_use_state"
        )
        wb_periods: list[str] = []
        if up_wb:
            st.markdown("**Period for each workbook**")
            p_cols = st.columns(min(3, len(up_wb)))
            for i, item in enumerate(up_wb):
                try:
                    auto = stp.io.tabular._extract_period_from_filename(
                        Path(item.name), r"(\d{4})\s*[-–_]\s*(\d{4})"
                    )
                except ValueError:
                    auto = ""
                wb_periods.append(
                    p_cols[i % len(p_cols)]
                    .text_input(
                        f"Period for `{item.name}`",
                        value=auto,
                        key=f"wb_period_{item.name}",
                        help="Filled in from the file name; type to set or override it.",
                    )
                    .strip()
                )
            overwrite_wb = st.checkbox(
                "Replace any period column already in the sheets",
                value=True,
                key="wb_overwrite_period",
                help="Untick to keep existing period values and only fill blanks.",
            )
        missing_periods = [
            f.name for f, lab in zip(up_wb or [], wb_periods, strict=True) if not lab
        ]
        if missing_periods:
            st.warning(f"Enter a period for: {', '.join(missing_periods)}")
        if up_wb and st.button("Load workbooks", type="primary", disabled=bool(missing_periods)):
            import tempfile
            import warnings as _warnings

            with tempfile.TemporaryDirectory() as tmp_dir:
                paths = []
                for item in up_wb:
                    p = Path(tmp_dir) / item.name
                    p.write_bytes(item.getvalue())
                    paths.append(p)
                sheets = {
                    "state": state_sheet,
                    "discharge": dis_sheet,
                    "summary_stats": stats_sheet,
                }
                try:
                    with _warnings.catch_warnings(record=True) as caught:
                        _warnings.simplefilter("always")
                        wb = stp.io.read_one_plan_workbook(
                            paths,
                            periods=wb_periods,
                            overwrite_period=overwrite_wb,
                            sheets=sheets,
                            config=cfg,
                        )
                    for w in caught:
                        st.warning(str(w.message))
                    loaded = []
                    for key, state_key in (
                        ("discharge", "discharge_df"),
                        ("summary_stats", "stats_df"),
                    ):
                        if key in wb:
                            st.session_state[state_key] = wb[key]
                            loaded.append(f"{sheets[key]}: {len(wb[key]):,} rows")
                    if use_state and "state" in wb:
                        st.session_state["raw_df"] = wb["state"].copy()
                        st.session_state["work_df"] = wb["state"].copy()
                        loaded.append(f"{state_sheet}: {len(wb['state']):,} rows (active)")
                    if loaded:
                        st.success("Loaded " + "; ".join(loaded) + ". Next: **2. Check data**.")
                except Exception as exc:
                    st.error(f"Could not read the workbook(s): {exc}")
        dis_df_cur = st.session_state.get("discharge_df")
        if dis_df_cur is not None:
            st.markdown(
                "**Discharge lookup** (`discharge_lookup_template` / `link_discharges`): "
                "discharge names are not on the main sheet, so FMU, coordinates and the "
                "receiving-water sites come from a lookup you fill in once."
            )
            lk1, lk2 = st.columns(2)
            try:
                tmpl = stp.transform.discharge_lookup_template(dis_df_cur, config=cfg)
                _download_button(
                    "Download blank discharge lookup (.csv)",
                    data=tmpl.to_csv(index=False),
                    file_name="discharge_lookup.csv",
                    mime="text/csv",
                    container=lk1,
                )
            except Exception as exc:
                lk1.error(str(exc))
            up_dlk = lk2.file_uploader("Filled discharge lookup", type=["csv", "xlsx"])
            if up_dlk is not None and lk2.button("Link Discharges"):
                try:
                    st.session_state["discharge_df"] = stp.transform.link_discharges(
                        dis_df_cur, _read_uploaded_table(up_dlk), on_missing="keep", config=cfg
                    )
                    st.success("Linked discharge lookup columns.")
                except Exception as exc:
                    st.error(str(exc))

    st.divider()
    st.subheader("Optional extra files")
    ac1, ac2, ac3, ac4 = st.columns(4)
    with ac1:
        up_geo = st.file_uploader(
            "Boundary (GeoJSON / GPKG / zipped SHP)", type=["geojson", "json", "gpkg", "zip"]
        )
        if up_geo is not None and st.button("Load Boundary"):
            try:
                gdf = _read_uploaded_spatial(up_geo)
                st.session_state["boundary_gdf"] = gdf
                st.success(f"Loaded {len(gdf)} features ({gdf.crs})")
            except Exception as exc:
                st.error(f"Spatial read failed: {exc}")
    with ac2:
        up_lkp = st.file_uploader("Zone Lookup Table", type=["csv", "xlsx", "xls"])
        if up_lkp is not None and st.button("Load Lookup"):
            st.session_state["lookup_df"] = _read_uploaded_table(up_lkp)
            st.success(f"Loaded {len(st.session_state['lookup_df'])} lookup rows")
    with ac3:
        up_pair = st.file_uploader("Paired u/s–d/s File", type=["csv", "xlsx", "xls"])
        if up_pair is not None and st.button("Load Paired"):
            st.session_state["paired_df"] = _read_uploaded_table(up_pair)
            st.success(f"Loaded {len(st.session_state['paired_df'])} paired rows")
    with ac4:
        up_ts = st.file_uploader("Observation Time Series", type=["csv", "xlsx", "xls"])
        if up_ts is not None and st.button("Load Time Series"):
            st.session_state["timeseries_df"] = _read_uploaded_table(up_ts)
            st.success(f"Loaded {len(st.session_state['timeseries_df'])} observations")

    if st.session_state["work_df"] is not None:
        st.subheader("Active Data Preview")
        st.dataframe(st.session_state["work_df"].head(50), width="stretch")


# ---------------------------------------------------------------------------
# STEP 3: QA & PREP
# ---------------------------------------------------------------------------
elif step == "3. QA & Prep":
    cfg = _get_config()
    df = st.session_state["work_df"]
    if df is None:
        st.info(
            "Load your data under **1. Load data** (or click **Load demo data** in the sidebar) to start."
        )
        st.stop()

    st.caption("Checks run automatically on the data as loaded.")
    _render_health_summary(df, cfg)
    _render_result_selection(df, cfg, expanded=_is_one_plan())
    cfg = _get_config()

    st.subheader("Data preparation tools")
    st.caption(
        "Optional: filter, assign zones, derive columns and set the display order. "
        "Most One Plan workbooks need none of these."
    )

    t1, t2, t3, t4, t5 = st.tabs(
        [
            "Status & checks",
            "Filter & Clean",
            "Zones & Overrides",
            "Derive & Reshape",
            "Display Order",
        ]
    )

    with t1:
        if st.button("Run column & coverage audit (`audit_results_data`)"):
            report = stp.transform.audit_results_data(df, config=cfg)
            st.table(report.to_dataframe())
            if report.warnings:
                for w in report.warnings:
                    st.warning(w)
            else:
                st.success("No QA warnings detected!")

        if st.button("Validate Mapped Columns (`validate_columns`)"):
            mapped = [v for v in cfg.columns.values() if isinstance(v, str)]
            present = [c for c in mapped if c in df.columns]
            missing = [c for c in mapped if c not in df.columns]
            try:
                stp.transform.validate_columns(df, present, context="Active Dataset")
                st.success(f"Found {len(present)} mapped columns: {', '.join(present)}")
                if missing:
                    st.info(
                        f"Optional/unmapped config columns not in dataset: {', '.join(missing)}"
                    )
            except Exception as exc:
                st.error(str(exc))

        st.subheader("Full vs Preliminary Split (`split_full_and_preliminary`)")
        if st.button("Split Full vs Preliminary Records"):
            try:
                full_df, prelim_df = stp.transform.split_full_and_preliminary(df, config=cfg)
                st.session_state["work_df"] = full_df
                st.session_state["prelim_df"] = prelim_df
                st.success(
                    f"Kept {len(full_df):,} full rows; separated {len(prelim_df):,} preliminary rows."
                )
            except Exception as exc:
                st.error(str(exc))
        if st.session_state["prelim_df"] is not None:
            st.caption(
                f"Separated preliminary records: {len(st.session_state['prelim_df']):,} rows"
            )
        f_ok = cfg.columns.get("filter_ok")
        if f_ok in df.columns:
            parts = stp.transform.split_by_data_status(df, config=cfg)
            st.caption(
                "Data status (`classify_data_status`): "
                + " · ".join(f"{k} {len(v):,}" for k, v in parts.items())
                + ". Interim results are shown as preliminary; Insufficient results are "
                "never counted as a pass or fail."
            )
            if st.button("Blank Results on Insufficient Rows (`mask_insufficient_results`)"):
                try:
                    st.session_state["work_df"] = stp.transform.mask_insufficient_results(
                        df, config=cfg
                    )
                    st.success(f"Blanked results on {len(parts['Insufficient']):,} rows.")
                except Exception as exc:
                    st.error(str(exc))
            if st.button("Add DataStatus Column (`add_data_status`)"):
                st.session_state["work_df"] = stp.transform.add_data_status(df, config=cfg)
                st.success("Added `DataStatus` (Final / Interim / Insufficient).")

        frames = {"Main results": df}
        for key, name in (("discharge_df", "Discharge"), ("stats_df", "Summary stats")):
            if st.session_state.get(key) is not None:
                frames[name] = st.session_state[key]
        if len(frames) > 1 and st.button("Compare Status Labels Across Sheets"):
            vocab = stp.transform.audit_status_vocabulary(frames, config=cfg)
            st.dataframe(vocab, width="stretch")
            styles = vocab.groupby("Table")["Vocabulary"].agg(lambda v: sorted(set(v)))
            if styles.map(tuple).nunique() > 1:
                st.warning(
                    "Sheets use different data-status vocabularies: "
                    + "; ".join(f"{t}: {', '.join(v)}" for t, v in styles.items())
                )

        st.subheader("Criteria, Labels & Site Coverage")
        cc1, cc2, cc3 = st.columns(3)
        if cc1.button("Infer Directions from Criteria (`infer_indicator_directions`)"):
            try:
                dirs = stp.transform.infer_indicator_directions(df, config=cfg)
                st.dataframe(
                    pd.DataFrame(
                        {
                            "Indicator": list(dirs),
                            "From criteria": list(dirs.values()),
                            "In config": [cfg.indicator_directions.get(k, "—") for k in dirs],
                        }
                    ),
                    width="stretch",
                )
            except Exception as exc:
                st.error(str(exc))
        if cc2.button("Make Labels Unique (`disambiguate_labels`)"):
            try:
                st.session_state["work_df"] = stp.transform.disambiguate_labels(df, config=cfg)
                st.success("Trimmed labels and suffixed labels shared by several criteria.")
            except Exception as exc:
                st.error(str(exc))
        if cc3.button("Site × Period Presence (`build_site_period_presence`)"):
            try:
                st.dataframe(
                    stp.transform.build_site_period_presence(df, config=cfg),
                    width="stretch",
                )
            except Exception as exc:
                st.error(str(exc))
        p_col3 = cfg.columns.get("period")
        if p_col3 in df.columns and df[p_col3].nunique() > 1:
            per_opts3 = sorted(df[p_col3].dropna().astype(str).unique().tolist())
            keep_per = st.multiselect(
                "Keep only sites present in all of these periods (`filter_consistent_sites`)",
                per_opts3,
                default=[per_opts3[0], per_opts3[-1]],
            )
            if keep_per and st.button("Apply Consistent-Site Filter"):
                try:
                    st.session_state["work_df"] = stp.transform.filter_consistent_sites(
                        df, periods=keep_per, config=cfg
                    )
                    st.success(
                        f"Kept {st.session_state['work_df'][cfg.columns['site_id']].nunique()} "
                        "sites present in every selected period."
                    )
                except Exception as exc:
                    st.error(str(exc))

    with t2:
        st.subheader("Filter Sites (`filter_sites`)")
        fmu_col = cfg.columns.get("zone")
        ind_col = cfg.columns.get("indicator")
        per_col = cfg.columns.get("period")
        st_col = cfg.columns.get("site_type", "SiteType")
        stat_col = cfg.columns.get("site_status", "Status")
        cat_col = cfg.columns.get("catchment", "Catchment")
        attr_col = cfg.columns.get("attribute", "Attribute")

        fc1, fc2, fc3 = st.columns(3)
        sel_fmu = fc1.multiselect(
            "FMU / Zone",
            sorted(df[fmu_col].dropna().unique().tolist()) if fmu_col in df.columns else [],
        )
        sel_ind = fc2.multiselect(
            "Indicator",
            sorted(df[ind_col].dropna().unique().tolist()) if ind_col in df.columns else [],
        )
        sel_per = fc3.multiselect(
            "Period",
            sorted(df[per_col].dropna().unique().tolist()) if per_col in df.columns else [],
        )
        fc4, fc5, fc6, fc7 = st.columns(4)
        sel_stype = fc4.multiselect(
            "Site Type (River/Lake/...)",
            sorted(df[st_col].dropna().unique().tolist()) if st_col in df.columns else [],
        )
        sel_status = fc5.multiselect(
            "Site Status (RepSite/Impact)",
            sorted(df[stat_col].dropna().unique().tolist()) if stat_col in df.columns else [],
        )
        sel_catch = fc6.multiselect(
            "Catchment",
            sorted(df[cat_col].dropna().unique().tolist()) if cat_col in df.columns else [],
        )
        sel_attr = fc7.multiselect(
            "Attribute",
            sorted(df[attr_col].dropna().unique().tolist()) if attr_col in df.columns else [],
        )
        valid_only = st.checkbox("Valid records only (`FilterOK=True` / `nOK='OK'`)", value=False)

        b1, b2, b3, b4 = st.columns(4)
        if b1.button("Apply Filters", type="primary"):
            filtered = stp.transform.filter_sites(
                df,
                zone=sel_fmu or None,
                indicator=sel_ind or None,
                period=sel_per or None,
                site_type=sel_stype or None,
                status=sel_status or None,
                catchment=sel_catch or None,
                attribute=sel_attr or None,
                valid_only=valid_only,
                config=cfg,
            )
            st.session_state["work_df"] = filtered
            st.success(f"Filtered to {len(filtered):,} rows.")
        if b2.button("Order Categories"):
            st.session_state["work_df"] = stp.transform.order_categories(df, config=cfg)
            st.success("Applied canonical category ordering.")
        if b3.button("Apply Display Labels"):
            st.session_state["work_df"] = stp.transform.apply_display_labels(df, config=cfg)
            st.success("Applied display labels.")
        if b4.button("Reset to Raw Upload"):
            st.session_state["work_df"] = st.session_state["raw_df"].copy()
            st.success("Restored raw data.")

    with t3:
        st.subheader("Zone Assignment & Manual Overrides")
        zc1, zc2 = st.columns(2)
        with zc1:
            st.markdown("**Lookup Table Join (`assign_zones`)**")
            unmatched_val = st.text_input(
                "Unmatched label", value="Unassigned", key="lkp_unmatched"
            )
            if st.button("Run Lookup Join"):
                if st.session_state["lookup_df"] is None:
                    st.error("Upload a Zone Lookup Table under Load data first.")
                else:
                    try:
                        st.session_state["work_df"] = stp.transform.assign_zones(
                            df, st.session_state["lookup_df"], unmatched=unmatched_val, config=cfg
                        )
                        st.success("Assigned zones from lookup table.")
                    except Exception as exc:
                        st.error(str(exc))
        with zc2:
            st.markdown("**Spatial Boundary Join (`assign_zones_spatial`)**")
            snap = st.checkbox("Snap unmatched sites to nearest boundary", value=True)
            if st.button("Run Spatial Join"):
                if st.session_state["boundary_gdf"] is None:
                    st.error(
                        "Upload a Spatial Boundary under Load data (or load the NPS-FM demo) first."
                    )
                else:
                    try:
                        st.session_state["work_df"] = stp.transform.assign_zones_spatial(
                            df,
                            st.session_state["boundary_gdf"],
                            nearest_max_distance=5000.0 if snap else None,
                            config=cfg,
                        )
                        st.success("Assigned zones via spatial join.")
                    except Exception as exc:
                        st.error(str(exc))

        st.markdown("**Manual Per-Site Zone Overrides (`override_site_zones`)**")
        override_json = st.text_area(
            "JSON mapping `{site_name: target_zone}`", value="{}", height=80
        )
        if st.button("Apply Manual Overrides"):
            try:
                mapping = json.loads(override_json)
                if mapping:
                    st.session_state["work_df"] = stp.transform.override_site_zones(
                        df, mapping, config=cfg
                    )
                    st.success(f"Overrode {len(mapping)} site(s).")
            except Exception as exc:
                st.error(str(exc))

    with t4:
        band_out = cfg.columns.get("state_band", "ComplianceResult")
        pf_src_opts = df.columns.tolist()
        pf_default = next(
            (c for c in ("SitePasses", "Passes", "Pass") if c in pf_src_opts),
            band_out if band_out in pf_src_opts else pf_src_opts[0],
        )
        pf_src = st.selectbox(
            "Boolean pass column for Pass/Fail derivation",
            pf_src_opts,
            index=pf_src_opts.index(pf_default),
            key="pf_src_col",
        )
        pf_out = band_out if band_out != pf_src else "ComplianceResult"
        dc1, dc2, dc3 = st.columns(3)
        if dc1.button("Derive One Plan Pass/Fail"):
            try:
                st.session_state["work_df"] = stp.transform.derive_pass_fail(
                    df, passes_col=pf_src, out_col=pf_out, config=cfg
                )
                st.success(f"Added `{pf_out}` column (Pass / Fail / insufficient-data labels).")
            except Exception as exc:
                st.error(str(exc))
        if dc2.button("Derive 3-Level Trend Direction"):
            try:
                st.session_state["work_df"] = stp.transform.derive_trend_direction_3level(
                    df, config=cfg
                )
                st.success("Added 3-level trend direction column.")
            except Exception as exc:
                st.error(str(exc))
        if dc3.button("Standardize Column Names"):
            try:
                rename_map = {v: k for k, v in cfg.columns.items() if v in df.columns}
                st.session_state["work_df"] = stp.transform.standardize_columns(
                    df, rename_map=rename_map
                )
                st.success("Standardized columns.")
            except Exception as exc:
                st.error(str(exc))

        st.divider()
        st.markdown("**Split by Site Group (`split_by_site_group`)**")
        split_col = st.selectbox(
            "Group column to split by", df.columns.tolist(), key="split_grp_col"
        )
        if st.button("Split Dataset by Group"):
            try:
                groups = stp.transform.split_by_site_group(df, col=split_col, config=cfg)
                st.session_state["split_groups"] = groups
                st.success(f"Created {len(groups)} subsets: {', '.join(groups.keys())}")
            except Exception as exc:
                st.error(str(exc))
        if st.session_state.get("split_groups"):
            pick_grp = st.selectbox(
                "Activate a split subset", list(st.session_state["split_groups"].keys())
            )
            if st.button("Use Selected Subset as Active Data"):
                st.session_state["work_df"] = st.session_state["split_groups"][pick_grp].copy()
                st.success(
                    f"Switched active data to '{pick_grp}' ({len(st.session_state['work_df']):,} rows)."
                )

        st.divider()
        st.markdown("**Pair Upstream / Downstream Records (`pair_upstream_downstream`)**")
        if st.button("Auto-Pair Upstream & Downstream (`u/s` / `d/s`)"):
            try:
                paired = stp.transform.pair_upstream_downstream(df, config=cfg)
                st.session_state["paired_df"] = paired
                st.success(
                    f"Paired {len(paired):,} upstream/downstream records (available under Explore → Discharges)."
                )
                st.dataframe(paired.head(20), width="stretch")
            except Exception as exc:
                st.error(str(exc))

        st.divider()
        st.markdown("**Group Summary (`summarise_by_group`)**")
        g_col = st.selectbox("Group by column", df.columns.tolist(), key="sum_g")
        c_col = st.selectbox("Category column", df.columns.tolist(), key="sum_c")
        if st.button("Compute Group Summary"):
            try:
                summary = stp.transform.summarise_by_group(
                    df, group_col=g_col, category_col=c_col, config=cfg
                )
                st.dataframe(summary, width="stretch")
            except Exception as exc:
                st.error(str(exc))

    with t5:
        _render_order_editor(df, cfg)

    st.divider()
    _download_button(
        "Download Active Dataset (CSV)",
        data=st.session_state["work_df"].to_csv(index=False).encode("utf-8"),
        file_name="stplot_prepared_data.csv",
        mime="text/csv",
    )


# ---------------------------------------------------------------------------
# STEP 4: PLOTS, MAPS & INFOGRAPHICS
# ---------------------------------------------------------------------------
elif step == "4. Plots & Maps":
    cfg = _get_config()
    df = st.session_state["work_df"]
    if df is None:
        st.info(
            "Load your data under **1. Load data** (or click **Load demo data** in the sidebar) to start."
        )
        st.stop()

    _render_context_bar(df, cfg)

    cat_col, plot_col = st.columns([1, 2])
    recommended = recommended_specs(st.session_state["preset_name"])
    cat_options = ([RECOMMENDED_CATEGORY] if recommended else []) + categories()
    sel_cat = cat_col.selectbox(
        "Chart group",
        cat_options,
        key=f"chart_group_{st.session_state['preset_name']}",
        help="“Recommended” lists the charts most used for this assessment.",
    )
    cat_specs = recommended if sel_cat == RECOMMENDED_CATEGORY else specs_by_category(sel_cat)
    kind = {"plotly": "interactive", "folium": "interactive map"}
    spec_labels = {
        s.name: s.label + (f" ({kind[s.backend]})" if s.backend in kind else "") for s in cat_specs
    }
    sel_name = plot_col.selectbox(
        "Chart", list(spec_labels.keys()), format_func=lambda k: spec_labels[k]
    )
    spec = PLOT_SPECS[sel_name]
    st.caption(
        (f"`stplot.plots.{spec.name}` — " if st.session_state.get("show_code") else "")
        + spec.description
    )

    # Pick source DataFrame based on data_kind
    plot_df = df
    if spec.data_kind == "discharge" and st.session_state.get("discharge_df") is not None:
        plot_df = st.session_state["discharge_df"]
    if spec.data_kind == "stats" and st.session_state.get("stats_df") is not None:
        plot_df = st.session_state["stats_df"]
    if spec.data_kind == "paired" and st.session_state["paired_df"] is not None:
        use_paired = st.checkbox("Use uploaded/demo Paired u/s–d/s dataset", value=True)
        if use_paired:
            plot_df = st.session_state["paired_df"]
    elif (
        spec.data_kind == "timeseries"
        and st.session_state["timeseries_df"] is not None
        and spec.name == "trend_timeseries"
    ):
        plot_df = st.session_state["timeseries_df"]

    # Quick indicator / period slice filter for clean single-indicator plots
    ind_col = cfg.columns.get("indicator")
    per_col = cfg.columns.get("period")
    pick_ind = pick_per = None
    sc1, sc2 = st.columns(2)
    if ind_col in plot_df.columns:
        ind_opts = ["(All)"] + sorted(plot_df[ind_col].dropna().astype(str).unique().tolist())
        # Plots that draw one mark per indicator need all indicators; everything else
        # (values, bands, rankings) is only meaningful for a single indicator at a time.
        default_ind_idx = 0 if groups_by_indicator(spec) or len(ind_opts) < 2 else 1
        pick_ind = sc1.selectbox(
            "Indicator",
            ind_opts,
            index=default_ind_idx,
            key=f"slice_ind_{spec.name}",
            help="Most plots compare sites for one indicator; '(All)' pools every indicator.",
        )
        if pick_ind != "(All)":
            plot_df = plot_df[plot_df[ind_col].astype(str) == pick_ind]
    # One Plan: one variable can have several criteria (E. coli bathing / year-round /
    # stock drinking water). Most templates need one row per site, so pick one criterion.
    attr_col = cfg.columns.get("attribute")
    pick_crit = None
    if (
        pick_ind not in (None, "(All)")
        and attr_col
        and attr_col != ind_col
        and attr_col in plot_df.columns
        and not groups_by_indicator(spec)
        and plot_df[attr_col].nunique() > 1
    ):
        crit_opts = sorted(plot_df[attr_col].dropna().astype(str).unique().tolist())
        lab_col = cfg.columns.get("attribute_label")
        crit_labels = (
            plot_df.dropna(subset=[attr_col])
            .astype({attr_col: str})
            .groupby(attr_col)[lab_col]
            .first()
            .map(lambda v: stp.config.resolve_label(" ".join(str(v).split()), cfg))
            .to_dict()
            if lab_col in plot_df.columns
            else {}
        )
        pick_crit = st.selectbox(
            "Slice by Criterion",
            ["(All)", *crit_opts],
            index=1,
            format_func=lambda c: crit_labels.get(c, c),
            key=f"slice_crit_{spec.name}_{pick_ind}",
            help=f"{pick_ind} has several criteria; most plots need one row per site.",
        )
        if pick_crit != "(All)":
            plot_df = plot_df[plot_df[attr_col].astype(str) == pick_crit]
            pick_ind = crit_labels.get(pick_crit, pick_crit)
    if per_col in plot_df.columns and spec.name not in (
        "grade_matrix",
        "grade_summary_over_time",
        "state_over_time",
        "state_over_time_comparison",
        "multi_node_barbell",
        "water_quality_stripes",
        "rank_bump_chart",
        "upstream_downstream_timeseries",
        "state_trend_sparktable",
        "grade_transition_heatmap",
        "grade_shift_strip",
    ):
        per_opts = ["(All)"] + sorted(plot_df[per_col].dropna().astype(str).unique().tolist())
        default_per_idx = len(per_opts) - 1 if len(per_opts) > 1 else 0
        pick_per = sc2.selectbox(
            "Period",
            per_opts,
            index=default_per_idx,
            key=f"slice_per_{spec.name}",
        )
        if pick_per != "(All)":
            plot_df = plot_df[plot_df[per_col].astype(str) == pick_per]

    # The paired time series shows one discharge's rolling periods.
    if spec.name == "upstream_downstream_timeseries" and "DischargeSite" in plot_df.columns:
        dis_opts = sorted(plot_df["DischargeSite"].dropna().astype(str).unique().tolist())
        if dis_opts:
            pick_dis = st.selectbox("Discharge site", dis_opts, key="ud_ts_site")
            plot_df = plot_df[plot_df["DischargeSite"].astype(str) == pick_dis]

    # Per-site cards need exactly one site's rows (one row per indicator).
    picked_site = None
    site_c = cfg.columns.get("site_id")
    if spec.name == "site_report_card" and site_c in plot_df.columns:
        site_opts = sorted(plot_df[site_c].dropna().astype(str).unique().tolist())
        if site_opts:
            picked_site = st.selectbox("Site", site_opts, key="site_card_site")
            plot_df = plot_df[plot_df[site_c].astype(str) == picked_site]

    # Build dynamic parameter form
    kwargs: dict[str, Any] = {}
    avail_cols = plot_df.columns.tolist()
    import inspect

    fn_params = (
        inspect.signature(getattr(stp.plots, spec.name)).parameters
        if hasattr(stp.plots, spec.name)
        else {}
    )
    if spec.col_params:
        col_box = st.expander("Columns used (filled in from the settings)", expanded=False)
        p_cols = col_box.columns(min(3, len(spec.col_params)))
        for idx, cp in enumerate(spec.col_params):
            fn_default = fn_params[cp.param].default if cp.param in fn_params else None
            default_col = suggest_column(cp, avail_cols, dict(cfg.columns), fn_default)
            options = (["(None)"] + avail_cols) if cp.optional else avail_cols
            def_idx = options.index(default_col) if default_col in options else 0
            chosen = p_cols[idx % len(p_cols)].selectbox(
                cp.label or cp.param,
                options,
                index=def_idx,
                key=f"p_{spec.name}_{cp.param}",
            )
            if chosen != "(None)":
                kwargs[cp.param] = chosen

    # Common & extra parameters
    ec_title, ec_sub = st.columns(2)
    auto_title = default_plot_title(
        spec, indicator=pick_ind, period=pick_per, labels=dict(cfg.labels)
    )
    # Keyed on the slice so the default follows the chosen indicator / period.
    plot_title = ec_title.text_input(
        "Title", value=auto_title, key=f"title_{spec.name}_{pick_ind}_{pick_per}"
    )
    plot_sub = ec_sub.text_input("Subtitle (optional)", value="", key=f"sub_{spec.name}")

    if spec.extra_params:
        ex_cols = st.columns(min(3, len(spec.extra_params)))
        for idx, (ek, ev) in enumerate(spec.extra_params.items()):
            box = ex_cols[idx % len(ex_cols)]
            nice = _param_label(ek)
            p_help = f"Function parameter `{ek}`"
            if isinstance(ev, bool):
                kwargs[ek] = box.checkbox(nice, value=ev, key=f"ex_{spec.name}_{ek}", help=p_help)
            elif isinstance(ev, int):
                kwargs[ek] = int(
                    box.number_input(
                        nice, value=ev, step=1, key=f"ex_{spec.name}_{ek}", help=p_help
                    )
                )
            elif isinstance(ev, float):
                kwargs[ek] = float(
                    box.number_input(nice, value=ev, key=f"ex_{spec.name}_{ek}", help=p_help)
                )
            else:
                default_ev = str(ev)
                fill_key = {"analyte": "stats_analyte", "catchment": "catchment", "fmu": "zone"}
                if ek in fill_key and not default_ev:
                    f_col = cfg.columns.get(fill_key[ek])
                    if f_col in plot_df.columns and plot_df[f_col].notna().any():
                        default_ev = str(
                            plot_df[f_col].dropna().astype(str).value_counts().index[0]
                        )
                if picked_site is not None and ek == "site_name":
                    default_ev = picked_site
                elif picked_site is not None and ek == "fmu_name":
                    z_c = cfg.columns.get("zone")
                    if z_c in plot_df.columns and not plot_df.empty:
                        default_ev = str(plot_df[z_c].iloc[0])
                kwargs[ek] = box.text_input(
                    nice,
                    value=default_ev,
                    key=f"ex_{spec.name}_{ek}_{picked_site or ''}",
                    help=p_help,
                )

    annot: dict[str, Any] = {}
    if spec.backend in ("matplotlib", "plotly"):
        annot = _annotation_controls(spec.name, cfg)

    # Dedicated interactive editors for custom-dict executive cards
    custom_kpis_df = None
    custom_gauges_df = None
    custom_domains_df = None
    custom_takeaways_txt = None
    custom_waffle_json = None
    if spec.name == "kpi_summary_cards":
        s_col = cfg.columns.get("site_id", "sID")
        n_sites = int(plot_df[s_col].nunique()) if s_col in plot_df.columns else len(plot_df)
        st.subheader("KPI Cards Editor")
        custom_kpis_df = st.data_editor(
            pd.DataFrame(
                [
                    {"label": "Monitored Sites", "value": str(n_sites), "delta": ""},
                    {"label": "Total Records", "value": f"{len(plot_df):,}", "delta": ""},
                ]
            ),
            num_rows="dynamic",
            width="stretch",
            key="ed_kpi_cards",
        )
    elif spec.name == "target_gauge_strip":
        st.subheader("Target Gauges Editor")
        custom_gauges_df = st.data_editor(
            pd.DataFrame(
                [
                    {"label": "State Target", "value": 76.0},
                    {"label": "Trend Target", "value": 84.0},
                    {"label": "Swimmable Sites", "value": 81.0},
                ]
            ),
            num_rows="dynamic",
            width="stretch",
            key="ed_target_gauges",
        )
    elif spec.name == "domain_summary_strip":
        st.subheader("Domain Summary Strip Editor")
        st.caption(
            "`proportions` is a JSON object of category → % for the mini bar; "
            "`trend` is Improving / Indeterminate / Degrading."
        )
        custom_domains_df = st.data_editor(
            pd.DataFrame(
                [
                    {
                        "name": "Rivers (SoE)",
                        "headline": "72%",
                        "headline_label": "Band A/B/C",
                        "n_sites": 48,
                        "proportions": '{"A": 20, "B": 30, "C": 22, "D": 28}',
                        "trend": "Improving",
                    },
                    {
                        "name": "Lakes",
                        "headline": "50%",
                        "headline_label": "Meeting TLI target",
                        "n_sites": 8,
                        "proportions": '{"A": 12, "B": 38, "C": 25, "D": 25}',
                        "trend": "Indeterminate",
                    },
                    {
                        "name": "Estuaries",
                        "headline": "67%",
                        "headline_label": "Good / Fair",
                        "n_sites": 6,
                        "proportions": '{"A": 17, "B": 50, "C": 33}',
                        "trend": "Degrading",
                    },
                    {
                        "name": "Coastal",
                        "headline": "86%",
                        "headline_label": "Swimmable",
                        "n_sites": 14,
                        "proportions": '{"A": 50, "B": 36, "C": 14}',
                        "trend": "Improving",
                    },
                ]
            ),
            num_rows="dynamic",
            width="stretch",
            key="ed_domain_strip",
        )
    elif spec.name == "regional_infographic_poster":
        s_col = cfg.columns.get("site_id", "sID")
        b_col = cfg.columns.get("state_band", "NOF_Grade")
        n_sites = int(plot_df[s_col].nunique()) if s_col in plot_df.columns else len(plot_df)
        default_waffle = (
            plot_df[b_col].value_counts().to_dict()
            if b_col in plot_df.columns
            else {"A": 20, "B": 35, "C": 30, "D": 15}
        )
        st.subheader("Regional Poster Content Editor")
        custom_kpis_df = st.data_editor(
            pd.DataFrame(
                [
                    {"label": "Sites", "value": str(n_sites)},
                    {"label": "Records", "value": f"{len(plot_df):,}"},
                ]
            ),
            num_rows="dynamic",
            width="stretch",
            key="ed_poster_kpis",
        )
        pc1, pc2 = st.columns(2)
        custom_waffle_json = pc1.text_area(
            "Waffle counts (JSON)",
            value=json.dumps(default_waffle),
            height=90,
            key="ed_poster_waffle",
        )
        custom_takeaways_txt = pc2.text_area(
            "Key takeaways (one per line)",
            value="State and trends generated in stplot Studio\nReview priority D-band sites for catchment action",
            height=90,
            key="ed_poster_takeaways",
        )

    heatmap_pass_values: list[str] | None = None
    if spec.name in (
        "fmu_indicator_heatmap",
        "compliance_dot_matrix",
        "fmu_choropleth_map",
        "fmu_icon_array_card",
    ):
        band_c = (
            kwargs.get("value_col")
            or kwargs.get("result_col")
            or kwargs.get("band_col")
            or cfg.columns.get("state_band")
        )
        observed = (
            sorted(plot_df[band_c].dropna().astype(str).unique().tolist())
            if band_c in plot_df.columns
            else []
        )
        default_pass = [v for v in observed if v.lower() in ("pass", "true")] or [
            v for v in observed if v in ("A", "B")
        ]
        already_pass_fail = {v.lower() for v in observed} <= {"pass", "fail", "true", "false"}
        if (
            observed
            and not pd.api.types.is_numeric_dtype(plot_df[band_c])
            and not (spec.name == "compliance_dot_matrix" and already_pass_fail)
        ):
            heatmap_pass_values = st.multiselect(
                "Categories counted as achieving the target",
                observed,
                default=default_pass,
                key=f"pass_values_{spec.name}",
            )

    if spec.name == "site_report_card":
        # One Plan: a variable can have several criteria; label card rows by criterion.
        ind_c4 = kwargs.get("indicator_col") or cfg.columns.get("indicator")
        for alt_key in ("attribute_label", "attribute"):
            alt = cfg.columns.get(alt_key)
            if (
                ind_c4 in plot_df.columns
                and plot_df[ind_c4].duplicated().any()
                and alt in plot_df.columns
                and not plot_df[alt].duplicated().any()
            ):
                kwargs["indicator_col"] = alt
                st.caption(f"Several criteria per indicator: card rows use `{alt}`.")
                break

    if spec.name in ("grade_transition_heatmap", "grade_shift_strip"):
        per_c4 = cfg.columns.get("period")
        per_opts4 = (
            sorted(plot_df[per_c4].dropna().astype(str).unique().tolist())
            if per_c4 in plot_df.columns
            else []
        )
        if len(per_opts4) >= 2:
            pp1, pp2 = st.columns(2)
            kwargs["from_period"] = pp1.selectbox(
                "From period", per_opts4, index=0, key=f"from_{spec.name}"
            )
            kwargs["to_period"] = pp2.selectbox(
                "To period", per_opts4, index=len(per_opts4) - 1, key=f"to_{spec.name}"
            )

    summary_fmu = None
    if spec.name == "style_summary_table":
        z_col_s = cfg.columns.get("zone")
        fmu_opts = (
            sorted(plot_df[z_col_s].dropna().astype(str).unique().tolist())
            if z_col_s in plot_df.columns
            else []
        )
        if fmu_opts:
            summary_fmu = st.selectbox("FMU to compare against Whole Region", fmu_opts)
        else:
            st.warning(f"Zone/FMU column `{z_col_s}` not found in the data.")

    with st.expander("Advanced: any other chart setting (JSON)"):
        adv_json = st.text_area(
            "Extra keyword arguments (JSON dict)", value="{}", height=80, key=f"adv_{spec.name}"
        )

    missing_reason = _missing_data_reason(spec, plot_df, cfg)
    if missing_reason:
        st.warning(missing_reason)
    if st.button("Generate Plot", type="primary", disabled=bool(missing_reason)):
        try:
            extra_kw = json.loads(adv_json) if adv_json.strip() else {}
            kwargs.update(extra_kw)
            if not hasattr(stp.plots, spec.name):
                raise RuntimeError(
                    f"`stplot.plots.{spec.name}` is not in installed stplot v{stp.__version__}. "
                    "Publish the latest release to PyPI so stlite installs it automatically."
                )
            fn = getattr(stp.plots, spec.name)
            sig = inspect.signature(fn)
            if "title" in sig.parameters and plot_title:
                kwargs.setdefault("title", plot_title)
            if "subtitle" in sig.parameters and plot_sub:
                kwargs.setdefault("subtitle", plot_sub)
            if "config" in sig.parameters:
                kwargs["config"] = cfg
            if "boundary" in sig.parameters and st.session_state["boundary_gdf"] is not None:
                kwargs.setdefault("boundary", st.session_state["boundary_gdf"])
            if "zones_gdf" in sig.parameters and st.session_state["boundary_gdf"] is not None:
                kwargs.setdefault("zones_gdf", st.session_state["boundary_gdf"])

            if heatmap_pass_values:
                kwargs.setdefault("pass_values", heatmap_pass_values)

            # Special-case custom / multi-df signatures cleanly
            if spec.name == "style_summary_table":
                if summary_fmu is None:
                    raise ValueError("Select an FMU / zone to compare against the whole region.")
                tbl = stp.transform.build_fmu_vs_region_table(
                    plot_df,
                    fmu=summary_fmu,
                    fmu_col=cfg.columns.get("zone"),
                    config=cfg,
                )
                result = fn(tbl, config=cfg)
            elif spec.name == "intervention_spotlight_card":
                result = fn(**kwargs)
            elif spec.name == "waffle_infographic":
                b_col = cfg.columns.get("state_band", "NOF_Grade")
                counts = (
                    plot_df[b_col].value_counts().to_dict()
                    if b_col in plot_df.columns
                    else {"A": 25, "B": 35, "C": 25, "D": 15}
                )
                result = fn(counts, **kwargs)
            elif spec.name == "kpi_summary_cards":
                metrics = [
                    {k: v for k, v in row.items() if str(v).strip() != ""}
                    for row in custom_kpis_df.to_dict(orient="records")
                ]
                result = fn(metrics, **kwargs)
            elif spec.name == "target_gauge_strip":
                items = custom_gauges_df.to_dict(orient="records")
                result = fn(items, **kwargs)
            elif spec.name == "domain_summary_strip":
                domains = []
                for row in custom_domains_df.to_dict(orient="records"):
                    entry = {k: v for k, v in row.items() if pd.notna(v) and str(v).strip()}
                    if isinstance(entry.get("proportions"), str):
                        entry["proportions"] = json.loads(entry["proportions"])
                    if "n_sites" in entry:
                        entry["n_sites"] = int(entry["n_sites"])
                    if entry.get("name"):
                        domains.append(entry)
                result = fn(domains, **kwargs)
            elif spec.name == "state_trend_sparktable":
                summary_df = plot_df.drop_duplicates(
                    subset=[kwargs.get("label_col", cfg.columns.get("site_id", "sID"))]
                ).head(8)
                # History: every period for the same sites / indicator slice as the table.
                history_df = df
                if ind_col in df.columns and ind_col in plot_df.columns:
                    history_df = df[df[ind_col].isin(plot_df[ind_col].unique())]
                result = fn(summary_df, history_df, **kwargs)
            elif spec.name in (
                "publication_map",
                "fmu_factsheet_panel",
                "regional_infographic_poster",
            ):
                gdf = st.session_state["boundary_gdf"]
                if gdf is None:
                    raise ValueError(
                        "This map/poster requires a Spatial Boundary (upload under Load data or load the NPS-FM demo)."
                    )
                if spec.name == "publication_map":
                    result = fn(gdf, sites_df=plot_df, **kwargs)
                elif spec.name == "fmu_factsheet_panel":
                    result = fn(plot_df, plot_df, gdf, **kwargs)
                else:
                    waffle_counts = json.loads(custom_waffle_json or "{}")
                    takeaways = [
                        line.strip()
                        for line in (custom_takeaways_txt or "").splitlines()
                        if line.strip()
                    ]
                    result = fn(
                        title=plot_title or "Regional Summary",
                        subtitle=plot_sub or "State & Trends",
                        kpis=custom_kpis_df.to_dict(orient="records"),
                        fmu_polygons=gdf,
                        waffle_counts=waffle_counts,
                        takeaways=takeaways or ["Generated in stplot Studio"],
                        sites_df=plot_df,
                        config=cfg,
                    )
            else:
                result = fn(plot_df, **kwargs)

            auto_caption = stp.reporting.generate_figure_caption(
                plot_title or spec.label,
                df=plot_df,
                config=cfg,
            )

            # Reproducible Python snippet
            printable_kw = {
                k: v for k, v in kwargs.items() if k not in ("config", "boundary", "zones_gdf")
            }
            kw_str = "".join(f", {k}={v!r}" for k, v in printable_kw.items())
            out: dict[str, Any] = {
                "uid": _next_id("out"),
                "spec": spec.name,
                "backend": spec.backend,
                "title": plot_title or spec.label,
                "caption": auto_caption,
                "snippet": (
                    "import stplot as stp\n"
                    f"cfg = stp.load_config({cfg.name!r})\n"
                    f"out = stp.plots.{spec.name}(df{kw_str}, config=cfg)\n"
                ),
            }
            if annot:
                out["snippet"] += _annotation_snippet(annot)
            if spec.backend == "matplotlib":
                fig = result[0] if isinstance(result, tuple) else result
                _apply_annotations(fig, annot, cfg)
                out["png_bytes"] = _fig_to_bytes(fig, "png", dpi=int(cfg.export.dpi))
                out["svg_bytes"] = _fig_to_bytes(fig, "svg", dpi=int(cfg.export.dpi))
                plt.close(fig)
            elif spec.backend == "plotly":
                out["fig"] = _apply_annotations(result, annot, cfg)
            elif spec.backend == "folium":
                out["map"] = result
                out["html"] = result._repr_html_()
            elif spec.backend == "table":
                out["html"] = result.to_html()
            # Persist so the output (and its action buttons) survive reruns.
            st.session_state["last_output"] = out

        except Exception as exc:
            st.session_state.pop("last_output", None)
            st.error(f"Could not generate `{spec.name}`: {exc}")
            with st.expander("Traceback"):
                st.code(traceback.format_exc())

    last_out = st.session_state.get("last_output")
    if last_out is not None and last_out["spec"] == spec.name:
        _render_output(last_out)

    st.divider()
    with st.expander("Combine several charts into one figure", expanded=False):
        st.caption(
            "Compose any Matplotlib `stplot` templates that accept `ax=` into a single multi-panel figure."
        )
        import inspect as _inspect

        ax_capable = [
            name
            for name, sp in PLOT_SPECS.items()
            if sp.backend == "matplotlib"
            and sp.data_kind in ("state", "trend", "spatial")
            and hasattr(stp.plots, name)
            and "ax" in _inspect.signature(getattr(stp.plots, name)).parameters
        ]
        gc1, gc2, gc3, gc4 = st.columns(4)
        grid_choice = gc1.selectbox(
            "Grid layout",
            ["1×2 (Side-by-side)", "2×1 (Stacked)", "2×2 (4-panel)", "1×3 (3-across)"],
        )
        nrows, ncols = {
            "1×2 (Side-by-side)": (1, 2),
            "2×1 (Stacked)": (2, 1),
            "2×2 (4-panel)": (2, 2),
            "1×3 (3-across)": (1, 3),
        }[grid_choice]
        grid_w = gc2.number_input(
            "Width (in)", min_value=6.0, max_value=24.0, value=float(6.5 * ncols), key="mp_w"
        )
        grid_h = gc3.number_input(
            "Height (in)", min_value=4.0, max_value=20.0, value=float(5.2 * nrows), key="mp_h"
        )
        suptitle = gc4.text_input("Overall title", value="Multi-Panel State & Trends", key="mp_sup")

        ind_col_mp = cfg.columns.get("indicator")
        ind_choices_mp = (
            ["(All)"] + sorted(df[ind_col_mp].dropna().astype(str).unique().tolist())
            if ind_col_mp in df.columns
            else ["(All)"]
        )
        preferred_panels = [
            "state_band_bar",
            "trend_diverging_bar",
            "horizontal_proportion_bar",
            "state_distribution_plot",
            "pass_fail_bar",
            "top_bottom_sites_plot",
        ]
        panel_defaults = [
            n
            for n in preferred_panels
            if n in ax_capable and _missing_data_reason(PLOT_SPECS[n], df, cfg) is None
        ] or ax_capable
        panel_cfgs = []
        n_panels = nrows * ncols
        for i in range(n_panels):
            pc1, pc2, pc3 = st.columns([2, 1, 2])
            p_fn = pc1.selectbox(
                f"Panel {i + 1} template",
                ax_capable,
                index=ax_capable.index(panel_defaults[i % len(panel_defaults)]),
                key=f"mp_fn_{i}",
            )
            p_ind = pc2.selectbox(
                f"Panel {i + 1} indicator",
                ind_choices_mp,
                index=1 if len(ind_choices_mp) > 1 else 0,
                key=f"mp_ind_{i}",
            )
            p_title = pc3.text_input(
                f"Panel {i + 1} title",
                value=PLOT_SPECS[p_fn].label,
                key=f"mp_ttl_{i}",
            )
            panel_cfgs.append((p_fn, p_ind, p_title))

        if st.button("Compose Multi-Panel Figure", type="primary", key="mp_go"):
            try:
                fig, axes = plt.subplots(nrows, ncols, figsize=(float(grid_w), float(grid_h)))
                flat_axes = [axes] if n_panels == 1 else list(axes.flat)
                for ax_i, (p_fn, p_ind, p_title) in zip(flat_axes, panel_cfgs, strict=False):
                    sub_df = (
                        df[df[ind_col_mp].astype(str) == p_ind]
                        if (p_ind != "(All)" and ind_col_mp in df.columns)
                        else df
                    )
                    fn_obj = getattr(stp.plots, p_fn)
                    sig_p = _inspect.signature(fn_obj)
                    p_kw: dict[str, Any] = {"ax": ax_i, "config": cfg}
                    if "title" in sig_p.parameters:
                        p_kw["title"] = p_title
                    if (
                        "boundary" in sig_p.parameters
                        and st.session_state["boundary_gdf"] is not None
                    ):
                        p_kw["boundary"] = st.session_state["boundary_gdf"]
                    fn_obj(sub_df, **p_kw)
                if suptitle:
                    fig.suptitle(suptitle, fontsize=cfg.theme.title_size + 1, fontweight="bold")
                fig.tight_layout()
                mp_png = _fig_to_bytes(fig, "png", dpi=int(cfg.export.dpi))
                mp_svg = _fig_to_bytes(fig, "svg", dpi=int(cfg.export.dpi))
                plt.close(fig)
                st.session_state["last_multipanel"] = {
                    "uid": _next_id("mp"),
                    "slot": "multipanel_fig",
                    "title": suptitle or "Multi-Panel Figure",
                    "caption": f"{suptitle} ({', '.join(t for _, _, t in panel_cfgs)}).",
                    "png_bytes": mp_png,
                    "svg_bytes": mp_svg,
                    "kind": "matplotlib",
                }
            except Exception as exc:
                st.error(f"Multi-panel composition failed: {exc}")
                with st.expander("Traceback"):
                    st.code(traceback.format_exc())

        st.markdown("---")
        st.markdown("**🔁 Small Multiples (`small_multiples`)** — one panel per category")
        sm1, sm2, sm3, sm4 = st.columns([2, 2, 1, 2])
        sm_fn = sm1.selectbox(
            "Template",
            ax_capable,
            index=ax_capable.index("state_band_bar") if "state_band_bar" in ax_capable else 0,
            key="sm_fn",
        )
        facet_opts = [
            c
            for c in (cfg.columns.get("indicator"), cfg.columns.get("zone"))
            if c and c in df.columns
        ] or df.columns.tolist()
        sm_facet = sm2.selectbox("One panel per", facet_opts, key="sm_facet")
        sm_ncols = int(sm3.number_input("Columns", 1, 6, 3, key="sm_ncols"))
        per_c = cfg.columns.get("period")
        sm_periods = (
            sorted(df[per_c].dropna().astype(str).unique().tolist()) if per_c in df.columns else []
        )
        sm_period = (
            sm4.selectbox("Period", sm_periods, index=len(sm_periods) - 1, key="sm_period")
            if sm_periods
            else None
        )
        sm_title = st.text_input(
            "Small-multiples title",
            value=f"{PLOT_SPECS[sm_fn].label}" + (f", {sm_period}" if sm_period else ""),
            key=f"sm_title_{sm_fn}_{sm_period}",
        )
        if st.button("Build Small Multiples", key="sm_go"):
            try:
                sm_df = df[df[per_c].astype(str) == sm_period] if sm_period else df
                sm_kw: dict[str, Any] = {}
                if (
                    sm_facet == cfg.columns.get("zone")
                    and "group_col" in _inspect.signature(getattr(stp.plots, sm_fn)).parameters
                ):
                    # Faceting by zone: group bars by indicator inside each panel instead.
                    sm_kw["group_col"] = cfg.columns.get("indicator")
                fig, _axes = stp.plots.small_multiples(
                    sm_df,
                    sm_fn,
                    facet_col=sm_facet,
                    ncols=sm_ncols,
                    title=sm_title or None,
                    config=cfg,
                    **sm_kw,
                )
                sm_png = _fig_to_bytes(fig, "png", dpi=int(cfg.export.dpi))
                sm_svg = _fig_to_bytes(fig, "svg", dpi=int(cfg.export.dpi))
                plt.close(fig)
                st.session_state["last_multipanel"] = {
                    "uid": _next_id("mp"),
                    "slot": "multipanel_fig",
                    "title": sm_title or PLOT_SPECS[sm_fn].label,
                    "caption": f"{sm_title} — one panel per {sm_facet}.",
                    "png_bytes": sm_png,
                    "svg_bytes": sm_svg,
                    "kind": "matplotlib",
                }
            except Exception as exc:
                st.error(f"Small multiples failed: {exc}")

        mp_out = st.session_state.get("last_multipanel")
        if mp_out is not None:
            st.image(mp_out["png_bytes"], width="stretch")
            md1, md2, md3 = st.columns(3)
            _download_button(
                "Download PNG",
                data=mp_out["png_bytes"],
                file_name="multipanel.png",
                mime="image/png",
                container=md1,
            )
            _download_button(
                "Download SVG",
                data=mp_out["svg_bytes"],
                file_name="multipanel.svg",
                mime="image/svg+xml",
                container=md2,
            )
            mp_added = st.session_state.setdefault("added_outputs", set())
            if (mp_out["uid"], "word") in mp_added:
                md3.success("In Word Report Basket")
            elif md3.button("➕ Add Multi-Panel to Report Basket", key=f"mp_add_{mp_out['uid']}"):
                _add_figure_to_basket(mp_out)
                mp_added.add((mp_out["uid"], "word"))
                st.rerun()

    # Dedicated Plotly PNG capture bridge (populated automatically by postMessage from Plotly.toImage)
    with st.expander(
        "Interactive chart images for the Word report (filled in automatically)",
        expanded=False,
    ):
        plotly_png_up = st.file_uploader(
            "Plotly PNG Capture Bridge",
            type=["png"],
            key=f"plotly_png_bridge_{st.session_state['plotly_capture_seq']}",
            help="Automatically populated when you click 'Capture PNG to Word Report Basket' on any Plotly chart, or drag a PNG here manually.",
        )
        if plotly_png_up is not None:
            meta = st.session_state.get("last_plotly_meta") or {
                "slot": "plotly_fig",
                "title": plotly_png_up.name,
                "caption": f"Interactive chart: {plotly_png_up.name}",
            }
            _add_figure_to_basket(
                {
                    "slot": meta["slot"],
                    "title": meta["title"],
                    "caption": meta["caption"],
                    "png_bytes": plotly_png_up.getvalue(),
                    "kind": "plotly",
                }
            )
            st.session_state["plotly_capture_seq"] += 1
            st.success(f"Added Plotly PNG '{meta['title']}' to Word Report Basket!")
            st.rerun()


# ---------------------------------------------------------------------------
# STEP 5: SUMMARY TABLES
# ---------------------------------------------------------------------------
elif step == "5. Summary Tables":
    cfg = _get_config()
    df = st.session_state["work_df"]
    if df is None:
        st.info(
            "Load your data under **1. Load data** (or click **Load demo data** in the sidebar) to start."
        )
        st.stop()

    table_choice = st.selectbox(
        "Table generator",
        [
            "build_fmu_vs_region_table",
            "build_network_summary_table",
            "build_data_sufficiency_table",
            "build_indicator_coverage_table",
            "build_exceedance_watchlist_table",
            "build_site_master_table",
            "build_grade_change_table",
            "build_top_movers_table",
            "select_top_bottom_sites",
            "build_attribute_band_table",
            "build_trend_likelihood_table",
            "build_grade_transition_matrix",
            "build_site_period_presence",
            "find_data_issues",
            "pivot_summary_stats",
            "summarise_criteria_failures",
            "summarise_site_compliance",
            "summarise_compliance_change",
        ],
    )
    top_n = st.number_input(
        "Top/Bottom N (for top movers / top-bottom sites)", min_value=1, max_value=50, value=5
    )

    z_col_t = cfg.columns.get("zone")
    p_col_t = cfg.columns.get("period")
    table_kwargs: dict[str, Any] = {}
    if table_choice == "build_fmu_vs_region_table":
        fmu_opts_t = (
            sorted(df[z_col_t].dropna().astype(str).unique().tolist())
            if z_col_t in df.columns
            else []
        )
        if fmu_opts_t:
            table_kwargs["fmu"] = st.selectbox("FMU to compare against Whole Region", fmu_opts_t)
            table_kwargs["fmu_col"] = z_col_t
    elif table_choice in ("build_grade_change_table", "build_grade_transition_matrix"):
        per_opts_t = (
            sorted(df[p_col_t].dropna().astype(str).unique().tolist())
            if p_col_t in df.columns
            else []
        )
        if len(per_opts_t) >= 2:
            gc_a, gc_b = st.columns(2)
            table_kwargs["from_period"] = gc_a.selectbox("From period", per_opts_t, index=0)
            table_kwargs["to_period"] = gc_b.selectbox(
                "To period", per_opts_t, index=len(per_opts_t) - 1
            )
        else:
            st.warning("Grade change tables need at least two periods in the active data.")
    elif table_choice == "summarise_compliance_change":
        per_opts_c = (
            sorted(df[p_col_t].dropna().astype(str).unique().tolist())
            if p_col_t in df.columns
            else []
        )
        if len(per_opts_c) >= 2:
            cc_a, cc_b, cc_c = st.columns(3)
            table_kwargs["previous_period"] = cc_a.selectbox(
                "Previous period", per_opts_c, index=len(per_opts_c) - 2
            )
            table_kwargs["period"] = cc_b.selectbox("Period", per_opts_c, index=len(per_opts_c) - 1)
            table_kwargs["consistent"] = cc_c.checkbox(
                "Same sites only", value=True, key="chg_consistent"
            )
    table_df = df
    if table_choice == "build_attribute_band_table" and p_col_t in df.columns:
        per_opts_ab = sorted(df[p_col_t].dropna().astype(str).unique().tolist())
        if per_opts_ab:
            ab_per = st.selectbox("Period", per_opts_ab, index=len(per_opts_ab) - 1)
            table_df = df[df[p_col_t].astype(str) == ab_per]

    table_missing = None
    if table_choice == "build_top_movers_table":
        trend_cols_t = {
            cfg.columns.get(k) for k in ("trend_confidence", "trend_slope", "sen_slope")
        }
        if not set(df.columns) & {c for c in trend_cols_t if c}:
            table_missing = (
                "`build_top_movers_table` ranks sites by pre-computed trend slope / confidence, "
                "which the active dataset does not contain."
            )
    elif (
        table_choice in ("build_grade_change_table", "build_grade_transition_matrix")
        and "from_period" not in table_kwargs
    ):
        table_missing = f"`{table_choice}` needs at least two periods."
    elif (
        table_choice == "build_trend_likelihood_table"
        and cfg.columns.get("trend_confidence") not in df.columns
    ):
        table_missing = (
            "`build_trend_likelihood_table` needs a trend likelihood column "
            f"(`{cfg.columns.get('trend_confidence')}`, config key `trend_confidence`)."
        )
    elif table_choice == "pivot_summary_stats" and st.session_state.get("stats_df") is None:
        table_missing = (
            "`pivot_summary_stats` needs the One Plan summary-statistics sheet: load it in "
            "Load data → One Plan workbook, or load the One Plan demo."
        )
    elif table_choice in (
        "summarise_criteria_failures",
        "summarise_site_compliance",
        "summarise_compliance_change",
    ) and (
        cfg.columns.get("state_band") not in df.columns
        or not stp.transform.is_pass_fail_like(df[cfg.columns.get("state_band")])
        or (
            table_choice == "summarise_criteria_failures"
            and cfg.columns.get("attribute") not in df.columns
        )
    ):
        table_missing = (
            f"`{table_choice}` needs One Plan style pass/fail results (config key "
            "`state_band`, e.g. SitePasses) and a criterion column (`attribute`)."
        )
    elif table_choice == "summarise_compliance_change" and "period" not in table_kwargs:
        table_missing = "`summarise_compliance_change` needs at least two periods."
    elif table_choice == "build_site_period_presence" and p_col_t not in df.columns:
        table_missing = f"Period column `{p_col_t}` not found in the active data."
    elif table_choice == "build_fmu_vs_region_table" and "fmu" not in table_kwargs:
        table_missing = f"Zone/FMU column `{z_col_t}` not found in the active data."
    if table_missing:
        st.warning(table_missing)

    if st.button("Build Table", type="primary", disabled=bool(table_missing)):
        try:
            fn = getattr(stp.transform, table_choice)
            if table_choice == "pivot_summary_stats":
                tbl_df = fn(st.session_state["stats_df"], config=cfg)
            elif table_choice == "find_data_issues":
                raw_t = st.session_state.get("raw_df")
                tbl_df = fn(raw_t if raw_t is not None else df, config=cfg)
                tbl_df = tbl_df.astype({"Value": str})
            elif table_choice == "build_site_period_presence":
                tbl_df = fn(df, config=cfg)
            elif table_choice in ("build_top_movers_table", "select_top_bottom_sites"):
                res = fn(df, n=int(top_n), config=cfg)
                tbl_df = (
                    pd.concat(res.values(), ignore_index=True) if isinstance(res, dict) else res
                )
            else:
                tbl_df = fn(table_df, **table_kwargs, config=cfg)
            if table_choice == "build_grade_transition_matrix":
                tbl_df = tbl_df.reset_index().rename(
                    columns={tbl_df.index.name: f"{tbl_df.index.name} ↓ / {tbl_df.columns.name} →"}
                )
                tbl_df.columns.name = None
            st.session_state["last_table"] = (table_choice, tbl_df)
        except Exception as exc:
            st.error(f"Could not build `{table_choice}`: {exc}")

    if "last_table" in st.session_state:
        t_name, t_df = st.session_state["last_table"]
        st.subheader(t_name)
        st.dataframe(t_df, width="stretch")
        if t_name == "build_fmu_vs_region_table":
            with st.expander("Styled HTML Preview (`style_summary_table`)"):
                styled = stp.plots.style_summary_table(t_df, config=cfg)
                components.html(styled.to_html(), height=320, scrolling=True)

        tc1, tc2, tc3 = st.columns(3)
        _download_button(
            "Download CSV",
            data=t_df.to_csv(index=False).encode("utf-8"),
            file_name=f"{t_name}.csv",
            mime="text/csv",
            container=tc1,
        )
        xls_buf = io.BytesIO()
        t_df.to_excel(xls_buf, index=False)
        _download_button(
            "Download Excel (.xlsx)",
            data=xls_buf.getvalue(),
            file_name=f"{t_name}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            container=tc2,
        )
        if tc3.button("➕ Add Table to Word Report Basket"):
            st.session_state["report_tables"].append(
                {
                    "id": _next_id("tbl"),
                    "title": t_name.replace("build_", "").replace("_", " ").title(),
                    "caption": f"Summary table generated by {t_name}.",
                    "df": t_df.copy(),
                }
            )
            st.success("Added table to Word Report Basket!")

    st.markdown("---")
    st.markdown("**📦 Excel Report Pack (`export_excel_report_pack`)**")
    pack_tables = {t["title"]: t["df"] for t in st.session_state["report_tables"]}
    if not pack_tables and "last_table" in st.session_state:
        lt_name, lt_df = st.session_state["last_table"]
        pack_tables = {lt_name.replace("build_", "").replace("_", " ").title(): lt_df}
    st.caption(
        f"{len(pack_tables)} table(s): every table in the Word basket (or the current table "
        "if the basket is empty), one per sheet, plus a README sheet with the config."
    )
    if st.button("Build Excel Report Pack", disabled=not pack_tables):
        try:
            pack_buf = io.BytesIO()
            stp.reporting.export_excel_report_pack(
                pack_tables,
                pack_buf,
                readme={"Rows in active dataset": len(df)},
                config=cfg,
            )
            st.session_state["excel_pack"] = pack_buf.getvalue()
        except Exception as exc:
            st.error(f"Could not build the Excel pack: {exc}")
    if st.session_state.get("excel_pack"):
        _download_button(
            "Download Excel Report Pack (.xlsx)",
            data=st.session_state["excel_pack"],
            file_name="stplot_report_pack.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )


# ---------------------------------------------------------------------------
# STEP 6: WORD (.DOCX) & HTML COMPANION REPORT
# ---------------------------------------------------------------------------
elif step == "6. Word & HTML Report":
    cfg = _get_config()

    tpl_mode = st.radio(
        "Word template source",
        [
            "Built-in NPS-FM Report Template",
            "Built-in Horizons One Plan Report Template",
            "Minimal Starter Template",
            "Upload custom .docx template",
        ],
        index=1 if _is_one_plan() else 0,
        horizontal=True,
        key=f"tpl_mode_{st.session_state['preset_name']}",
    )
    custom_tpl = None
    if tpl_mode == "Upload custom .docx template":
        custom_tpl = st.file_uploader("Upload .docx template", type=["docx"])

    def _build_template_path() -> Path:
        tmp_tpl = Path(tempfile.mkdtemp(prefix="stplot_tpl_")) / "template.docx"
        if tpl_mode == "Upload custom .docx template" and custom_tpl is not None:
            tmp_tpl.write_bytes(custom_tpl.getvalue())
            return tmp_tpl
        if tpl_mode == "Built-in NPS-FM Report Template":
            return stp.reporting.create_npsfm_report_template(tmp_tpl)
        if tpl_mode == "Built-in Horizons One Plan Report Template":
            return stp.reporting.create_one_plan_report_template(tmp_tpl)
        return stp.reporting.create_starter_docx_template(tmp_tpl)

    if st.button("Download Blank .docx Template"):
        p = _build_template_path()
        _download_button(
            "Save Template (.docx)",
            data=p.read_bytes(),
            file_name="stplot_report_template.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )

    st.subheader("Report details")
    mc1, mc2, mc3 = st.columns(3)
    rep_title = mc1.text_input(
        "Report Title",
        value="One Plan Water Quality Compliance Report"
        if _is_one_plan()
        else "Environmental State & Trends Report",
        key=f"rep_title_{st.session_state['preset_name']}",
    )
    rep_region = mc2.text_input("Region / Council", value="Horizons Region")
    rep_period = mc3.text_input("Reporting Period", value="2020–2025")
    rep_author = st.text_input("Author / Team", value="Science & Innovation Team")
    rep_summary = st.text_area(
        "Executive Summary",
        value="",
        placeholder="A few sentences summarising the main findings.",
        height=90,
    )

    st.subheader(
        f"Report Basket ({len(st.session_state['report_figures'])} figures, {len(st.session_state['report_tables'])} tables)"
    )
    work_df_rep = st.session_state.get("work_df")
    z_col_rep = cfg.columns.get("zone")
    avail_fmus = (
        sorted(work_df_rep[z_col_rep].dropna().astype(str).unique().tolist())
        if work_df_rep is not None and z_col_rep in work_df_rep.columns
        else []
    )
    fmu_targets = ["(Regional / Top-Level)"] + avail_fmus
    domain_targets = [
        "(Top-Level Slot)",
        "rivers_soe",
        "rivers_impact",
        "lakes",
        "estuaries",
        "coastal",
        "discharges",
    ]
    tracker = stp.reporting.CaptionTracker()
    for idx, fig_item in enumerate(st.session_state["report_figures"]):
        with st.expander(f"Figure {idx + 1}: {fig_item['title']} ({fig_item['kind']})"):
            fc1, fc2 = st.columns([1, 2])
            fc1.image(fig_item["png_bytes"], width="stretch")
            rc1, rc2, rc3 = fc2.columns(3)
            cur_fmu = fig_item.get("target_fmu", "(Regional / Top-Level)")
            fig_item["target_fmu"] = rc1.selectbox(
                "Target FMU",
                fmu_targets,
                index=fmu_targets.index(cur_fmu) if cur_fmu in fmu_targets else 0,
                key=f"fmu_tgt_{fig_item['id']}",
            )
            cur_dom = fig_item.get("target_domain", "(Top-Level Slot)")
            fig_item["target_domain"] = rc2.selectbox(
                "Target Domain",
                domain_targets,
                index=domain_targets.index(cur_dom) if cur_dom in domain_targets else 0,
                key=f"dom_tgt_{fig_item['id']}",
            )
            fig_item["slot"] = rc3.text_input(
                "Placeholder key", value=fig_item["slot"], key=f"slot_{fig_item['id']}"
            )
            fig_item["caption"] = fc2.text_area(
                "Caption",
                value=fig_item["caption"],
                key=f"cap_{fig_item['id']}",
                height=80,
            )
            if fc2.button("Remove Figure", key=f"rm_fig_{fig_item['id']}"):
                st.session_state["report_figures"].pop(idx)
                st.rerun()

    for t_idx, tbl_item in enumerate(st.session_state["report_tables"]):
        with st.expander(f"Table {t_idx + 1}: {tbl_item['title']}"):
            st.dataframe(tbl_item["df"].head(20), width="stretch")
            tbl_item["caption"] = st.text_input(
                "Caption", value=tbl_item["caption"], key=f"tcap_{tbl_item['id']}"
            )
            if st.button("Remove Table", key=f"rm_tbl_{tbl_item['id']}"):
                st.session_state["report_tables"].pop(t_idx)
                st.rerun()

    include_fmu_chapters = st.checkbox(
        "Add a chapter for each FMU (`fmus` template loop)", value=True
    )
    res_c6 = cfg.columns.get("state_band")
    op_ready = (
        work_df_rep is not None
        and res_c6 in work_df_rep.columns
        and stp.transform.is_pass_fail_like(work_df_rep[res_c6])
    )
    add_fmu_figs = st.checkbox(
        "Add One Plan FMU figures to each chapter: summary card, criteria most often not met, "
        "site map (`export_one_plan_fmu_figures`)",
        value=bool(op_ready and tpl_mode == "Built-in Horizons One Plan Report Template"),
        disabled=not op_ready,
        help="Needs One Plan pass/fail results. Also writes the drafted FMU summary sentence "
        "and the subzone table. The change since the previous period compares the same sites.",
    )

    if st.button("📄 Generate Word (.docx) Report", type="primary"):
        try:
            tpl_path = _build_template_path()
            out_dir = Path(tempfile.mkdtemp(prefix="stplot_report_"))
            out_docx = out_dir / "stplot_report.docx"

            fmus_by_name: dict[str, dict[str, Any]] = {}
            s_col = cfg.columns.get("site_id")
            if (
                include_fmu_chapters
                and work_df_rep is not None
                and z_col_rep in work_df_rep.columns
            ):
                for fmu_name, sub_fmu in work_df_rep.groupby(z_col_rep, observed=True):
                    n_sites = (
                        int(sub_fmu[s_col].nunique()) if s_col in sub_fmu.columns else len(sub_fmu)
                    )
                    fmus_by_name[str(fmu_name)] = {
                        "name": str(fmu_name),
                        "summary": f"{fmu_name} includes {n_sites} monitored site(s) across {len(sub_fmu):,} records.",
                        "rivers_soe": {"summary": f"State of Environment summary for {fmu_name}."},
                    }

            if include_fmu_chapters and add_fmu_figs and op_ready:
                with st.spinner("Drawing FMU cards, rankings and maps..."):
                    for entry in stp.plots.export_one_plan_fmu_figures(
                        work_df_rep, out_dir / "fmu_figures", config=cfg
                    ):
                        for k in [k for k in entry if k.endswith("_caption")]:
                            entry[k] = tracker.next_figure(entry[k])
                        fmus_by_name.setdefault(entry["name"], {}).update(entry)

            context: dict[str, Any] = {
                "report_title": rep_title,
                "title": rep_title,
                "region": rep_region,
                "period": rep_period,
                "author": rep_author,
                "executive_summary": rep_summary,
                "summary_text": rep_summary,
            }
            numbered_caps: list[str] = []
            for idx, fig_item in enumerate(st.session_state["report_figures"]):
                img_path = out_dir / f"basket_fig_{idx + 1}.png"
                img_path.write_bytes(fig_item["png_bytes"])
                numbered_cap = tracker.next_figure(fig_item["caption"])
                numbered_caps.append(numbered_cap)
                tgt_fmu = fig_item.get("target_fmu", "(Regional / Top-Level)")
                tgt_dom = fig_item.get("target_domain", "(Top-Level Slot)")
                if tgt_fmu != "(Regional / Top-Level)":
                    fmu_entry = fmus_by_name.setdefault(
                        tgt_fmu, {"name": tgt_fmu, "summary": f"Summary for {tgt_fmu}."}
                    )
                    if tgt_dom != "(Top-Level Slot)":
                        dom_dict = fmu_entry.setdefault(tgt_dom, {})
                        dom_dict[fig_item["slot"]] = img_path
                        dom_dict[f"{fig_item['slot']}_caption"] = numbered_cap
                    else:
                        fmu_entry[fig_item["slot"]] = img_path
                        fmu_entry[f"{fig_item['slot']}_caption"] = numbered_cap
                else:
                    context[fig_item["slot"]] = img_path
                    context[f"{fig_item['slot']}_caption"] = numbered_cap

            context["fmus"] = list(fmus_by_name.values())

            # Figures the template does not reference go to an appendix instead of being lost
            # (and placed figures are not duplicated there).
            from docxtpl import DocxTemplate

            declared = DocxTemplate(str(tpl_path)).get_undeclared_template_variables()
            unplaced: list[tuple[int, dict[str, Any], str]] = []
            for idx, fig_item in enumerate(st.session_state["report_figures"]):
                routed_to_fmu = fig_item.get("target_fmu", "(Regional / Top-Level)") != (
                    "(Regional / Top-Level)"
                )
                placed = ("fmus" in declared) if routed_to_fmu else fig_item["slot"] in declared
                if not placed:
                    unplaced.append((idx, fig_item, numbered_caps[idx]))
            stp.reporting.render_docx_report(tpl_path, out_docx, context=context, config=cfg)

            # Append any extra basket figures & tables cleanly to the end of the Word document
            import docx

            doc = docx.Document(str(out_docx))
            if unplaced:
                doc.add_heading("Figures", level=1)
                for idx, fig_item, numbered_cap in unplaced:
                    img_path = out_dir / f"basket_fig_{idx + 1}.png"
                    doc.add_heading(fig_item["title"], level=2)
                    doc.add_picture(str(img_path), width=docx.shared.Inches(6.2))
                    doc.add_paragraph(numbered_cap)
            if st.session_state["report_tables"]:
                doc.add_heading("Summary Tables", level=1)
            for tbl_item in st.session_state["report_tables"]:
                doc.add_heading(tbl_item["title"], level=2)
                doc.add_paragraph(tracker.next_table(tbl_item["caption"]))
                stp.reporting.add_styled_table(doc, tbl_item["df"], config=cfg)
            doc.save(str(out_docx))

            _download_button(
                "⬇️ Download Word Report (.docx)",
                data=out_docx.read_bytes(),
                file_name=f"{stp.plots.slugify(rep_title)}.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
            st.success("Word report generated!")
        except Exception as exc:
            st.error(f"Report generation failed: {exc}")
            with st.expander("Traceback"):
                st.code(traceback.format_exc())

    st.divider()
    st.subheader("Interactive HTML Companion Pack (`build_html_companion`)")
    if st.button("🌐 Build Interactive HTML Companion"):
        try:
            out_html = Path(tempfile.mkdtemp(prefix="stplot_html_")) / "companion.html"
            sections: list[dict[str, Any]] = []

            if st.session_state["report_figures"]:
                fig_dir = Path(tempfile.mkdtemp(prefix="stplot_cfig_"))
                img_items = []
                for idx, fi in enumerate(st.session_state["report_figures"]):
                    p = fig_dir / f"fig_{idx + 1}.png"
                    p.write_bytes(fi["png_bytes"])
                    img_items.append(
                        {"type": "image", "title": fi["title"], "path": p, "caption": fi["caption"]}
                    )
                sections.append({"title": "Figures", "items": img_items})

            if st.session_state["plotly_figures_html"]:
                plotly_items = [
                    {"type": "plotly", "title": pf["title"], "figure": pf["fig"]}
                    for pf in st.session_state["plotly_figures_html"]
                ]
                sections.append({"title": "Interactive Charts & Maps", "items": plotly_items})

            if st.session_state["folium_maps_html"]:
                map_items = [
                    {"type": "folium", "title": fm["title"], "map": fm["map"]}
                    for fm in st.session_state["folium_maps_html"]
                ]
                sections.append({"title": "Interactive Folium Maps", "items": map_items})

            if st.session_state["report_tables"]:
                tbl_items = [
                    {"type": "table", "title": t["title"], "df": t["df"], "caption": t["caption"]}
                    for t in st.session_state["report_tables"]
                ]
                sections.append({"title": "Summary Tables", "items": tbl_items})

            if st.session_state["prelim_df"] is not None and len(st.session_state["prelim_df"]) > 0:
                sections.append(
                    {
                        "title": "Preliminary / Insufficient Records",
                        "items": [
                            {
                                "type": "callout",
                                "tone": "warning",
                                "title": "Data Sufficiency Notice",
                                "text": "These records were separated from primary reporting due to insufficient samples or FilterOK=False.",
                            },
                            {
                                "type": "table",
                                "title": "Separated Preliminary Records",
                                "df": st.session_state["prelim_df"],
                            },
                        ],
                    }
                )

            if not sections:
                sections.append(
                    {
                        "title": "Overview",
                        "items": [
                            {
                                "type": "callout",
                                "tone": "info",
                                "title": "Summary",
                                "text": rep_summary,
                            }
                        ],
                    }
                )

            stp.reporting.build_html_companion(
                out_html,
                title=rep_title,
                subtitle=f"{rep_region} · {rep_period}",
                region_name=rep_region,
                reporting_period=rep_period,
                author=rep_author,
                sections=sections,
                config=cfg,
            )
            _download_button(
                "⬇️ Download HTML Companion (.html)",
                data=out_html.read_bytes(),
                file_name=f"{stp.plots.slugify(rep_title)}_companion.html",
                mime="text/html",
            )
            st.success("HTML Companion Pack ready!")
        except Exception as exc:
            st.error(f"HTML Companion failed: {exc}")


# ---------------------------------------------------------------------------
# STEP 7: BATCH EXPORT (ZIP)
# ---------------------------------------------------------------------------
elif step == "7. Batch Export (ZIP)":
    cfg = _get_config()
    df = st.session_state["work_df"]
    if df is None:
        st.info(
            "Load your data under **1. Load data** (or click **Load demo data** in the sidebar) to start."
        )
        st.stop()

    res_c7 = cfg.columns.get("state_band")
    if res_c7 in df.columns and stp.transform.is_pass_fail_like(df[res_c7]):
        with st.expander("One Plan FMU pack (`export_one_plan_fmu_figures`)", expanded=True):
            st.caption(
                "One summary card, criteria-most-often-not-met chart and zoomed site map per "
                "FMU, for the latest period, in one ZIP."
            )
            fp1, fp2, fp3 = st.columns(3)
            pack_figs = fp1.multiselect(
                "Figures", list(stp.plots.FMU_FIGURES), default=list(stp.plots.FMU_FIGURES)
            )
            pack_consistent = fp2.checkbox(
                "Change since previous period on the same sites", value=True
            )
            pack_fmt = fp3.selectbox("Format", ["png", "svg", "pdf"], key="fmu_pack_fmt")
            if st.button("Build FMU Pack (ZIP)", disabled=not pack_figs):
                try:
                    tmp_pack = Path(tempfile.mkdtemp(prefix="stplot_fmu_"))
                    with st.spinner("Drawing FMU figures..."):
                        entries = stp.plots.export_one_plan_fmu_figures(
                            df,
                            tmp_pack / "figures",
                            figures=pack_figs,
                            consistent_sites=pack_consistent,
                            file_format=pack_fmt,
                            zip_path=tmp_pack / "fmu_pack.zip",
                            config=cfg,
                        )
                    st.success(f"Built figures for {len(entries)} FMU(s).")
                    st.dataframe(
                        pd.DataFrame(
                            [{"FMU": e["name"], "Summary": e["summary"]} for e in entries]
                        ),
                        hide_index=True,
                        width="stretch",
                    )
                    _download_button(
                        "⬇️ Download FMU Pack (ZIP)",
                        data=(tmp_pack / "fmu_pack.zip").read_bytes(),
                        file_name="one_plan_fmu_pack.zip",
                        mime="application/zip",
                    )
                except Exception as exc:
                    st.error(f"FMU pack failed: {exc}")

    import inspect

    def _batchable(name: str) -> bool:
        spec_b = PLOT_SPECS[name]
        if spec_b.data_kind not in ("state", "trend") or not hasattr(stp.plots, name):
            return False
        params = inspect.signature(getattr(stp.plots, name)).parameters.values()
        # Functions with required keyword-only inputs (site_name, lake_name, ...) need
        # per-call values, so they cannot be batch-exported generically.
        return not any(
            p.kind == p.KEYWORD_ONLY and p.default is inspect.Parameter.empty for p in params
        )

    batch_plot = st.selectbox(
        "Plot function to batch-export",
        [k for k in PLOT_SPECS if _batchable(k)],
        format_func=lambda k: f"{PLOT_SPECS[k].label} [{PLOT_SPECS[k].backend}]",
    )
    b_spec = PLOT_SPECS[batch_plot]
    batch_missing = _missing_data_reason(b_spec, df, cfg)
    if batch_missing:
        st.warning(batch_missing)

    grp_options = df.columns.tolist()
    grp_default = next(
        (cfg.columns.get(k) for k in ("indicator", "zone") if cfg.columns.get(k) in grp_options),
        grp_options[0],
    )
    group_col = st.selectbox(
        "Split & export by column (e.g. FMU or Indicator)",
        grp_options,
        index=grp_options.index(grp_default),
    )
    # Static formats need Matplotlib; Plotly/Folium export to interactive HTML (no kaleido
    # in the browser).
    fmt_options = ["png", "svg", "pdf"] if b_spec.backend == "matplotlib" else ["html"]
    fmt = st.selectbox("Output format", fmt_options, index=0)

    if st.button("Run Batch Export & Build ZIP", type="primary", disabled=bool(batch_missing)):
        try:
            out_dir = Path(tempfile.mkdtemp(prefix="stplot_batch_"))
            fn = getattr(stp.plots, batch_plot)
            paths = stp.plots.batch_export_by_group(
                df,
                fn,
                out_dir,
                group_col=group_col,
                filename_template=f"{batch_plot}_{{slug}}.{fmt}",
                config=cfg,
            )
            if not paths:
                raise ValueError(f"No groups with data found in column `{group_col}`.")
            zip_buf = io.BytesIO()
            with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
                for p in paths.values():
                    zf.write(p, arcname=Path(p).name)
            st.success(f"Exported {len(paths)} files!")
            _download_button(
                f"⬇️ Download {len(paths)} Figures (ZIP)",
                data=zip_buf.getvalue(),
                file_name=f"stplot_batch_{batch_plot}.zip",
                mime="application/zip",
            )
        except Exception as exc:
            st.error(f"Batch export failed: {exc}")
            with st.expander("Traceback"):
                st.code(traceback.format_exc())
