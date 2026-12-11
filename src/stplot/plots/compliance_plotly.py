"""Interactive (Plotly) versions of the One Plan most-failed criteria chart and the site
compliance map, e.g. for the HTML companion pack.

As in the static versions, which results count towards "met" / "not met" follows
``config.result_filter`` or ``count_statuses=`` / ``flow_limited=`` (Final only when unset);
results not counted are shown separately.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from stplot.config import Config, ensure_config, resolve_column, resolve_label
from stplot.plots.compliance import _colors
from stplot.theme.plotly import build_plotly_template
from stplot.transform.columns import validate_columns
from stplot.transform.compliance import (
    counted_label,
    summarise_criteria_failures,
    summarise_site_compliance,
)
from stplot.transform.status import site_type_filter


def _import_go() -> Any:
    try:
        import plotly.graph_objects as go
    except ImportError as exc:
        raise ImportError(
            "Interactive Plotly charts require plotly. "
            'Install with: pip install "stplot[interactive]"'
        ) from exc
    return go


def _met_scale(fail: str, met: str) -> list[list[Any]]:
    """Not met -> met colour scale through a light midpoint (avoids a muddy brown)."""
    from matplotlib.colors import to_hex, to_rgb

    f, m = to_rgb(fail), to_rgb(met)
    mid = to_hex([0.5 * (a + b) * 0.35 + 0.65 for a, b in zip(f, m, strict=True)])
    return [[0.0, to_hex(f)], [0.5, mid], [1.0, to_hex(m)]]


@site_type_filter
def criteria_failure_ranking_plotly(
    df: pd.DataFrame,
    *,
    attribute_col: str | None = None,
    label_col: str | None = None,
    result_col: str | None = None,
    filter_col: str | None = None,
    top_n: int = 15,
    measure: str = "count",
    title: str | None = None,
    height: int | None = None,
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    config: str | Path | Config | None = None,
) -> Any:
    """Interactive version of :func:`criteria_failure_ranking`: criteria ranked by how many
    sites do not meet them (counted results, by default Final), with uncounted Interim
    failures as a lighter bar.

    Hovering a bar shows the counts behind it (not met / counted results, % not met, and
    how many counted results had an insufficient flow record).

    Required columns (config keys): ``attribute_col`` (``"attribute"``), ``result_col``
    (``"state_band"``); ``label_col`` (``"attribute_label"``) and ``filter_col``
    (``"filter_ok"``) are used when present.

    Args:
        top_n: Number of criteria to show.
        measure: ``"count"`` (sites not meeting) or ``"percent"`` (% of counted results).
        height: Figure height in pixels (default grows with the number of criteria).
        count_statuses: Statuses counted (default ``config.result_filter``, else Final).
        flow_limited: ``"count"`` / ``"interim"`` / ``"exclude"`` for flow-limited results.

    Returns:
        ``plotly.graph_objects.Figure``.
    """
    if measure not in ("count", "percent"):
        raise ValueError("criteria_failure_ranking_plotly: measure must be 'count' or 'percent'.")
    go = _import_go()
    cfg = ensure_config(config)
    table = summarise_criteria_failures(
        df,
        attribute_col=attribute_col,
        label_col=label_col,
        result_col=result_col,
        filter_col=filter_col,
        count_statuses=count_statuses,
        flow_limited=flow_limited,
        config=cfg,
    )
    lbl = counted_label(count_statuses, cfg)
    if measure == "percent":
        table = table[table["n_counted"] > 0].sort_values(
            ["pct_failed", "n_failed"], ascending=False, kind="stable"
        )
    table = table[(table["n_failed"] > 0) | (table["n_interim_failed"] > 0)].head(top_n)
    if table.empty:
        raise ValueError("criteria_failure_ranking_plotly: no failed criteria to show.")
    table = table.iloc[::-1].reset_index(drop=True)
    labels = table["Label"].map(lambda v: resolve_label(str(v), cfg)).tolist()
    colors = _colors(cfg)
    custom = table[
        ["n_failed", "n_counted", "pct_failed", "n_interim_failed", "n_interim", "n_flow_limited"]
    ]
    custom = custom.fillna(0).to_numpy()

    fig = go.Figure()
    if measure == "count":
        fig.add_trace(
            go.Bar(
                y=labels,
                x=table["n_failed"],
                orientation="h",
                name=f"{lbl}: not met",
                marker_color=colors["fail"],
                text=[f"{int(a)} of {int(b)}" for a, b in custom[:, :2]],
                textposition="outside",
                customdata=custom,
                hovertemplate=(
                    f"<b>%{{y}}</b><br>{lbl}: %{{customdata[0]:.0f}} of %{{customdata[1]:.0f}} "
                    "not met (%{customdata[2]:.0f}%)<br>Insufficient flow data: "
                    "%{customdata[5]:.0f}<extra></extra>"
                ),
            )
        )
        if table["n_interim_failed"].any():
            fig.add_trace(
                go.Bar(
                    y=labels,
                    x=table["n_interim_failed"],
                    orientation="h",
                    name="Interim (not counted): not met",
                    marker_color=colors["interim"],
                    customdata=custom,
                    hovertemplate=(
                        "<b>%{y}</b><br>Interim: %{customdata[3]:.0f} of %{customdata[4]:.0f} "
                        "not met (not counted)<extra></extra>"
                    ),
                )
            )
        x_max = float(max(table["n_failed"].max(), table["n_interim_failed"].max(), 1))
        xaxis: dict[str, Any] = {
            "title": {"text": "Sites not meeting the criterion"},
            "range": [0, x_max * 1.18],
        }
    else:
        fig.add_trace(
            go.Bar(
                y=labels,
                x=table["pct_failed"].fillna(0),
                orientation="h",
                name=f"{lbl}: % not met",
                marker_color=colors["fail"],
                text=[
                    f"{p:.0f}% of {int(n)}" for p, n in zip(custom[:, 2], custom[:, 1], strict=True)
                ],
                textposition="outside",
                customdata=custom,
                hovertemplate=(
                    f"<b>%{{y}}</b><br>{lbl}: %{{customdata[0]:.0f}} of %{{customdata[1]:.0f}} "
                    "not met (%{customdata[2]:.0f}%)<br>Interim not met (not counted): "
                    "%{customdata[3]:.0f}<br>Insufficient flow data: "
                    "%{customdata[5]:.0f}<extra></extra>"
                ),
            )
        )
        xaxis = {
            "title": {"text": f"% of {lbl} results not meeting the criterion"},
            "range": [0, 115],
        }
    fig.update_layout(
        template=build_plotly_template(cfg),
        title=title or "Criteria most often not met",
        barmode="group",
        height=height or max(320, 34 * len(table) + 140),
        xaxis=xaxis,
        yaxis={"automargin": True},
        legend={"orientation": "h", "y": -0.15},
    )
    return fig


@site_type_filter
def site_compliance_map_plotly(
    df: pd.DataFrame,
    *,
    site_col: str | None = None,
    x_col: str | None = None,
    y_col: str | None = None,
    result_col: str | None = None,
    filter_col: str | None = None,
    crs: str | int | None = None,
    boundary: Any = None,
    highlight_sites: list[str] | None = None,
    basemap: bool = True,
    map_style: str = "carto-positron",
    zoom: float = 7.5,
    marker_size: tuple[float, float] = (8.0, 22.0),
    title: str | None = None,
    height: int = 600,
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    config: str | Path | Config | None = None,
) -> Any:
    """Interactive version of :func:`site_compliance_map`: one marker per site, coloured
    from "not met" to "met" by the % of counted criteria met (by default Final results)
    and sized by the number of counted results. Hovering shows the site's counts,
    including results with an insufficient flow record.

    Sites with only uncounted Interim results are hollow grey circles; sites with no result small
    grey dots. ``basemap=True`` draws on a web basemap (coordinates converted from
    ``crs`` to WGS84, needs ``pyproj``); ``basemap=False`` plots the projected
    coordinates (offline-safe).

    Required columns (config keys): ``site_col`` (``"site_id"``), ``x_col`` (``"x"``),
    ``y_col`` (``"y"``), ``result_col`` (``"state_band"``); ``filter_col``
    (``"filter_ok"``) is used when present.

    Args:
        crs: Coordinate system of the x / y columns (default ``config.columns["crs"]``).
        boundary: Optional outlines (GeoDataFrame, file or GeoJSON dict).
        highlight_sites: Show only these sites in colour; others become grey dots.
        marker_size: Smallest and largest marker size in pixels.
        count_statuses: Statuses counted (default ``config.result_filter``, else Final).
        flow_limited: ``"count"`` / ``"interim"`` / ``"exclude"`` for flow-limited results.

    Returns:
        ``plotly.graph_objects.Figure``.
    """
    import json as _json

    from stplot.plots.maps import _add_offline_polygons, _load_boundary_for_plotly, _to_wgs84

    go = _import_go()
    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "site_id")
    r_x = resolve_column(x_col, cfg, "x")
    r_y = resolve_column(y_col, cfg, "y")
    r_res = resolve_column(result_col, cfg, "state_band")
    r_crs = crs if crs is not None else cfg.columns.get("crs", "EPSG:2193")
    validate_columns(df, [r_site, r_x, r_y, r_res], context="site_compliance_map_plotly")
    sites = summarise_site_compliance(
        df,
        site_col=r_site,
        result_col=r_res,
        filter_col=filter_col,
        extra_cols=[r_x, r_y],
        count_statuses=count_statuses,
        flow_limited=flow_limited,
        config=cfg,
    )
    lbl = counted_label(count_statuses, cfg)
    sites["_x"] = pd.to_numeric(sites[r_x], errors="coerce")
    sites["_y"] = pd.to_numeric(sites[r_y], errors="coerce")
    n_no_xy = int(sites[["_x", "_y"]].isna().any(axis=1).sum())
    sites = sites.dropna(subset=["_x", "_y"]).reset_index(drop=True)
    if sites.empty:
        raise ValueError("site_compliance_map_plotly: no sites with coordinates.")
    colors = _colors(cfg)

    if basemap:
        lon, lat = _to_wgs84(sites["_x"], sites["_y"], r_crs)
        sites["_px"], sites["_py"] = list(lon), list(lat)
        scatter_cls = getattr(go, "Scattermap", None)
        is_new_map = scatter_cls is not None
        if scatter_cls is None:
            scatter_cls = go.Scattermapbox

        def _trace(sub: pd.DataFrame, **kw: Any) -> Any:
            return scatter_cls(lat=sub["_py"], lon=sub["_px"], mode="markers", **kw)
    else:
        sites["_px"], sites["_py"] = sites["_x"], sites["_y"]

        def _trace(sub: pd.DataFrame, **kw: Any) -> Any:
            return go.Scatter(x=sub["_px"], y=sub["_py"], mode="markers", **kw)

    def _hover(row: pd.Series) -> str:
        txt = f"<b>{row[r_site]}</b>"
        if row["n_counted"] > 0:
            txt += (
                f"<br>{lbl}: {int(row['n_met'])} of {int(row['n_counted'])} criteria met "
                f"({100 * row['n_met'] / row['n_counted']:.0f}%)"
            )
        if row["n_flow_limited"] > 0:
            txt += f"<br>Insufficient flow data: {int(row['n_flow_limited'])} counted result(s)"
        if row["n_interim"] > 0:
            txt += f"<br>Interim: {int(row['n_interim'])} result(s), not counted"
        if row["n_insufficient"] > 0:
            txt += f"<br>Insufficient data: {int(row['n_insufficient'])}"
        if row["n_excluded"] > 0:
            txt += f"<br>Flow-limited, excluded: {int(row['n_excluded'])}"
        if not row["n_counted"] and not row["n_interim"]:
            txt += f"<br>No {lbl} or Interim result"
        return txt

    sites["_hover"] = sites.apply(_hover, axis=1)
    hl = {str(s) for s in highlight_sites} if highlight_sites is not None else None
    in_hl = sites[r_site].astype(str).isin(hl) if hl is not None else pd.Series(True, sites.index)
    final = sites[in_hl & (sites["n_counted"] > 0)]
    interim = sites[in_hl & (sites["n_counted"] == 0) & (sites["n_interim"] > 0)]
    other = sites[~sites.index.isin(final.index) & ~sites.index.isin(interim.index)]
    lo, hi = marker_size
    n_max = max(float(final["n_counted"].max()) if len(final) else 1.0, 1.0)
    common = {"text": None, "hovertemplate": "%{customdata}<extra></extra>"}

    fig = go.Figure()
    if not basemap:
        bnd = _load_boundary_for_plotly(
            boundary,
            boundary_filter_col=None,
            boundary_filter_value=None,
            target_crs=r_crs,
            cfg=cfg,
        )
        _add_offline_polygons(fig, go, bnd)
    if len(other):
        fig.add_trace(
            _trace(
                other,
                name="No result" if hl is None else "Other sites / no result",
                marker={"size": 6, "color": colors["none"]},
                customdata=other["_hover"],
                **common,
            )
        )
    if len(interim):
        marker = {"size": lo + 2, "color": colors["interim"], "opacity": 0.6}
        if not basemap:
            marker = {
                "size": lo + 2,
                "color": "rgba(0,0,0,0)",
                "line": {"color": colors["interim"], "width": 2},
            }
        fig.add_trace(
            _trace(
                interim,
                name="Interim results only",
                marker=marker,
                customdata=interim["_hover"],
                **common,
            )
        )
    if len(final):
        sizes = lo + (hi - lo) * (final["n_counted"].astype(float) / n_max) ** 0.5
        marker = {
            "size": sizes.tolist(),
            "color": final["pct_met"].tolist(),
            "cmin": 0,
            "cmax": 100,
            "colorscale": _met_scale(colors["fail"], colors["pass"]),
            "colorbar": {"title": {"text": f"% criteria<br>met ({lbl})"}, "ticksuffix": "%"},
        }
        if not basemap:
            marker["line"] = {"color": colors["muted"], "width": 0.6}
        fig.add_trace(
            _trace(
                final,
                name=f"{lbl} results",
                marker=marker,
                customdata=final["_hover"],
                **common,
            )
        )

    title_text = "Criteria met at each site" if title is None else title
    if n_no_xy:
        note = f"{n_no_xy} site(s) without coordinates not shown"
        title_text = f"{title_text}<br><sup>{note}</sup>" if title_text else note
    layout: dict[str, Any] = {
        "template": build_plotly_template(cfg),
        "title": title_text or None,
        "height": height,
        "legend": {"orientation": "h", "y": -0.02, "yanchor": "top"},
        "margin": {"l": 10, "r": 10, "t": 60 if title_text else 12, "b": 10},
    }
    if basemap:
        focus = final if len(final) else sites
        if hl is not None and in_hl.any():
            focus = sites[in_hl]
        map_cfg: dict[str, Any] = {
            "style": map_style,
            "center": {"lat": float(focus["_py"].mean()), "lon": float(focus["_px"].mean())},
            "zoom": zoom,
        }
        bnd = _load_boundary_for_plotly(
            boundary,
            boundary_filter_col=None,
            boundary_filter_value=None,
            target_crs="EPSG:4326",
            cfg=cfg,
        )
        if bnd is not None:
            geo = bnd if isinstance(bnd, dict) else _json.loads(bnd.to_json())
            map_cfg["layers"] = [
                {
                    "sourcetype": "geojson",
                    "source": geo,
                    "type": "line",
                    "color": colors["muted"],
                    "line": {"width": 1.2},
                }
            ]
        layout["map" if is_new_map else "mapbox"] = map_cfg
    else:
        layout["xaxis"] = {"visible": False}
        layout["yaxis"] = {"visible": False, "scaleanchor": "x", "scaleratio": 1}
    fig.update_layout(**layout)
    return fig
