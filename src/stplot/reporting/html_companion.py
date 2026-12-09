"""Self-contained interactive HTML Companion Pack builder for regional & FMU reporting."""
# ruff: noqa: E501

from __future__ import annotations

import base64
import html
import re
from pathlib import Path
from typing import Any

import pandas as pd

from stplot.config import Config, ensure_config, resolve_asset_path


def _slug(text: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", text.strip().lower()).strip("-")
    return cleaned or "section"


def _encode_image_data_uri(path: Path) -> str:
    suffix = path.suffix.lower().lstrip(".")
    mime = {
        "png": "image/png",
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "svg": "image/svg+xml",
        "webp": "image/webp",
    }.get(suffix, "image/png")
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _render_item_html(item: dict[str, Any], *, plotly_js_included: list[bool]) -> str:
    kind = str(item.get("type", "")).strip().lower()
    title = html.escape(str(item.get("title", "")))
    caption = html.escape(str(item.get("caption", "")))
    title_html = f'<h3 class="card-title">{title}</h3>' if title else ""
    cap_html = f'<p class="card-caption">{caption}</p>' if caption else ""

    if kind == "image" or (not kind and "path" in item):
        img_path = Path(item["path"])
        if not img_path.exists():
            raise FileNotFoundError(f"build_html_companion: Image not found: {img_path}")
        uri = _encode_image_data_uri(img_path)
        alt = title or img_path.stem
        return (
            f'<div class="card">{title_html}'
            f'<div class="img-wrap"><img src="{uri}" alt="{alt}" /></div>'
            f"{cap_html}</div>"
        )

    if kind == "plotly":
        fig = item.get("figure")
        if fig is not None and hasattr(fig, "to_html"):
            include_js: str | bool = "cdn" if not plotly_js_included[0] else False
            plotly_js_included[0] = True
            div_html = fig.to_html(full_html=False, include_plotlyjs=include_js)
            return f'<div class="card">{title_html}<div class="plotly-wrap">{div_html}</div>{cap_html}</div>'
        if "path" in item:
            raw = Path(item["path"]).read_text(encoding="utf-8")
            esc = html.escape(raw, quote=True)
            height = int(item.get("height", 520))
            return (
                f'<div class="card">{title_html}'
                f'<iframe class="embed-frame" style="height:{height}px;" srcdoc="{esc}"></iframe>'
                f"{cap_html}</div>"
            )
        raise ValueError("build_html_companion: Plotly item requires 'figure' or 'path'.")

    if kind == "folium":
        fmap = item.get("map")
        height = int(item.get("height", 520))
        if fmap is not None and hasattr(fmap, "get_root"):
            raw = fmap.get_root().render()
        elif "path" in item:
            raw = Path(item["path"]).read_text(encoding="utf-8")
        else:
            raise ValueError("build_html_companion: Folium item requires 'map' or 'path'.")
        esc = html.escape(raw, quote=True)
        return (
            f'<div class="card">{title_html}'
            f'<iframe class="embed-frame" style="height:{height}px;" srcdoc="{esc}"></iframe>'
            f"{cap_html}</div>"
        )

    if kind == "table":
        df = item.get("df")
        if not isinstance(df, pd.DataFrame):
            raise ValueError(
                "build_html_companion: Table item requires a pandas DataFrame in 'df'."
            )
        tbl_html = df.to_html(
            index=bool(item.get("show_index", False)), classes="data-table", border=0
        )
        return f'<div class="card">{title_html}<div class="table-wrap">{tbl_html}</div>{cap_html}</div>'

    if kind == "callout":
        tone = str(item.get("tone", "info")).lower()
        tone_cls = tone if tone in {"info", "warn", "good"} else "info"
        body_parts: list[str] = []
        if item.get("text"):
            body_parts.append(f"<p>{html.escape(str(item['text']))}</p>")
        if item.get("bullets"):
            lis = "".join(f"<li>{html.escape(str(b))}</li>" for b in item["bullets"])
            body_parts.append(f"<ul>{lis}</ul>")
        return f'<div class="callout callout-{tone_cls}">{title_html}{"".join(body_parts)}</div>'

    raise ValueError(
        f"build_html_companion: Unsupported item type '{kind}'. "
        "Supported types: 'image', 'plotly', 'folium', 'table', 'callout'."
    )


def build_html_companion(
    output_path: str | Path,
    *,
    title: str,
    sections: list[dict[str, Any]],
    subtitle: str | None = None,
    region_name: str | None = None,
    reporting_period: str | None = None,
    author: str | None = None,
    kpis: list[dict[str, Any]] | None = None,
    config: str | Path | Config | None = None,
) -> Path:
    """Build a self-contained, tabbed interactive HTML Companion Pack for a report.

    Bundles static PNG/SVG figures (base64-inlined), interactive ``plotly`` charts,
    interactive ``folium`` maps, styled ``pandas`` tables, and QA callout cards into
    a single shareable HTML file with tab navigation by Region / FMU / QA.

    Args:
        output_path: Destination ``.html`` file path.
        title: Main dashboard header title.
        sections: List of tab section dicts, each containing:
            - ``title`` (str): Tab label & section heading
            - ``summary`` (str, optional): Short introductory paragraph
            - ``items`` (list[dict]): Cards of type ``"image"``, ``"plotly"``,
              ``"folium"``, ``"table"``, or ``"callout"``.
        subtitle: Optional subtitle displayed in the header banner.
        region_name: Optional region badge in header metadata.
        reporting_period: Optional reporting period badge in header metadata.
        author: Optional team/author credit in header & footer.
        kpis: Optional list of KPI dicts (``label``, ``value``, optional ``delta``).
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Resolved :class:`pathlib.Path` to the written ``.html`` file.
    """
    if not sections:
        raise ValueError("build_html_companion: 'sections' cannot be empty.")

    cfg = ensure_config(config)
    d = cfg.document
    accent = cfg.theme.accent_color
    text_col = d.text_color
    fonts = [f.strip() for f in f"{d.font_family},{cfg.theme.font_family}".split(",")]
    font_css = ", ".join(f'"{f}"' if " " in f else f for f in dict.fromkeys(x for x in fonts if x))
    th_bg, th_fg = d.table_header_fill, d.table_header_text
    band = d.table_band_fill or "#fafbfd"
    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    meta_bits = [b for b in (region_name, reporting_period, author) if b]
    meta_html = (
        '<div class="meta-row">'
        + "".join(f'<span class="meta-pill">{html.escape(str(b))}</span>' for b in meta_bits)
        + "</div>"
        if meta_bits
        else ""
    )

    kpi_html = ""
    if kpis:
        cards = []
        for k in kpis:
            lbl = html.escape(str(k.get("label", "")))
            val = html.escape(str(k.get("value", "")))
            delta = html.escape(str(k.get("delta", "")))
            d_html = f'<div class="kpi-delta">{delta}</div>' if delta else ""
            cards.append(
                f'<div class="kpi-card"><div class="kpi-val">{val}</div>'
                f'<div class="kpi-lbl">{lbl}</div>{d_html}</div>'
            )
        kpi_html = f'<div class="kpi-grid">{"".join(cards)}</div>'

    plotly_js_included = [False]
    tab_buttons: list[str] = []
    tab_panels: list[str] = []

    for idx, sec in enumerate(sections):
        sec_title = str(sec.get("title", f"Section {idx + 1}"))
        sec_id = f"tab-{idx}-{_slug(sec_title)}"
        active_cls = " active" if idx == 0 else ""
        tab_buttons.append(
            f'<button class="tab-btn{active_cls}" data-tab="{sec_id}">'
            f"{html.escape(sec_title)}</button>"
        )
        sec_sum = (
            f'<p class="sec-summary">{html.escape(str(sec["summary"]))}</p>'
            if sec.get("summary")
            else ""
        )
        items_html = "\n".join(
            _render_item_html(it, plotly_js_included=plotly_js_included)
            for it in sec.get("items", [])
        )
        tab_panels.append(
            f'<section id="{sec_id}" class="tab-panel{active_cls}">'
            f'<h2 class="sec-title">{html.escape(sec_title)}</h2>'
            f"{sec_sum}{items_html}</section>"
        )

    sub_html = f'<p class="hero-sub">{html.escape(subtitle)}</p>' if subtitle else ""
    # A logo made for dark backgrounds (document.logo_background set) goes in the header.
    logo_html = ""
    logo_file = resolve_asset_path(d.logo_path) if d.logo_background else None
    if logo_file is not None and logo_file.suffix.lower() in {".png", ".jpg", ".jpeg", ".svg"}:
        mime = {".svg": "image/svg+xml", ".png": "image/png"}.get(
            logo_file.suffix.lower(), "image/jpeg"
        )
        data = base64.b64encode(logo_file.read_bytes()).decode("ascii")
        logo_html = f'<img class="hero-logo" src="data:{mime};base64,{data}" alt="Logo" />'

    footer_txt = html.escape(f"Generated with stplot — {author or 'Environmental Reporting'}")

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{html.escape(title)}</title>
<style>
  :root {{
    --accent: {accent};
    --text: {text_col};
    --muted: {d.caption_color};
    --heading: {d.heading_color};
    --cover: {d.cover_color};
    --bg: #f4f6f9;
    --card: #ffffff;
    --border: #dce3ec;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; font-family: {font_css}, -apple-system, "Segoe UI", Roboto, sans-serif;
    background: var(--bg); color: var(--text); line-height: 1.5;
  }}
  .hero {{
    background: linear-gradient(135deg, var(--cover) 0%, var(--accent) 100%);
    color: #fff; padding: 28px 32px 24px;
  }}
  .hero-logo {{ display: block; height: 44px; width: auto; margin: 0 0 16px; }}
  .hero h1 {{ margin: 0 0 6px; font-size: 1.75rem; letter-spacing: -0.01em; }}
  .hero-sub {{ margin: 0 0 12px; opacity: 0.9; font-size: 1rem; }}
  .meta-row {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; }}
  .meta-pill {{
    background: rgba(255,255,255,0.16); border: 1px solid rgba(255,255,255,0.28);
    padding: 3px 10px; border-radius: 999px; font-size: 0.82rem; font-weight: 600;
  }}
  .container {{ max-width: 1180px; margin: 0 auto; padding: 20px 24px 48px; }}
  .kpi-grid {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
    gap: 14px; margin-bottom: 20px;
  }}
  .kpi-card {{
    background: var(--card); border: 1px solid var(--border); border-top: 4px solid var(--accent);
    border-radius: 10px; padding: 14px 16px; box-shadow: 0 1px 3px rgba(15,23,42,0.05);
  }}
  .kpi-val {{ font-size: 1.65rem; font-weight: 800; color: var(--text); }}
  .kpi-lbl {{ font-size: 0.85rem; color: var(--muted); font-weight: 600; margin-top: 2px; }}
  .kpi-delta {{ font-size: 0.8rem; color: var(--accent); font-weight: 600; margin-top: 4px; }}
  .tabs {{
    display: flex; flex-wrap: wrap; gap: 8px; border-bottom: 2px solid var(--border);
    padding-bottom: 10px; margin-bottom: 22px;
  }}
  .tab-btn {{
    background: var(--card); border: 1px solid var(--border); border-radius: 8px;
    padding: 8px 16px; font-size: 0.92rem; font-weight: 600; color: var(--text);
    cursor: pointer; transition: all 0.15s ease; font-family: inherit;
  }}
  .tab-btn:hover {{ border-color: var(--accent); color: var(--accent); }}
  .tab-btn.active {{ background: var(--accent); border-color: var(--accent); color: #fff; }}
  .tab-panel {{ display: none; }}
  .tab-panel.active {{ display: block; }}
  .sec-title {{ margin: 0 0 8px; font-size: 1.35rem; color: var(--heading); }}
  .sec-summary {{ margin: 0 0 18px; color: var(--muted); }}
  .card {{
    background: var(--card); border: 1px solid var(--border); border-radius: 12px;
    padding: 18px 20px; margin-bottom: 18px; box-shadow: 0 1px 4px rgba(15,23,42,0.04);
  }}
  .card-title {{ margin: 0 0 12px; font-size: 1.05rem; color: var(--heading); }}
  .card-caption {{ margin: 10px 0 0; font-size: 0.86rem; color: var(--muted); font-style: italic; }}
  .img-wrap img {{ max-width: 100%; height: auto; display: block; margin: 0 auto; border-radius: 6px; }}
  .embed-frame {{ width: 100%; border: 1px solid var(--border); border-radius: 8px; background: #fff; }}
  .table-wrap {{ overflow-x: auto; }}
  .data-table {{ width: 100%; border-collapse: collapse; font-size: 0.9rem; }}
  .data-table th {{
    background: {th_bg}; color: {th_fg}; text-align: left; padding: 9px 12px;
    border-bottom: 2px solid var(--border); font-weight: 700;
  }}
  .data-table td {{ padding: 8px 12px; border-bottom: 1px solid #edf2f7; }}
  .data-table tr:nth-child(even) td {{ background: {band}; }}
  .callout {{
    border-radius: 10px; padding: 14px 18px; margin-bottom: 18px; border-left: 4px solid var(--accent);
    background: #eef7fb;
  }}
  .callout-warn {{ border-left-color: #d97706; background: #fffbeb; }}
  .callout-good {{ border-left-color: #2e7d32; background: #f0fdf4; }}
  .callout ul {{ margin: 6px 0 0 18px; padding: 0; }}
  footer {{
    text-align: center; color: var(--muted); font-size: 0.82rem; padding: 18px;
    border-top: 1px solid var(--border); margin-top: 24px;
  }}
</style>
</head>
<body>
  <header class="hero">
    <div style="max-width:1180px;margin:0 auto;">
      {logo_html}
      <h1>{html.escape(title)}</h1>
      {sub_html}
      {meta_html}
    </div>
  </header>
  <main class="container">
    {kpi_html}
    <nav class="tabs" role="tablist">
      {"".join(tab_buttons)}
    </nav>
    {"".join(tab_panels)}
  </main>
  <footer>{footer_txt}</footer>
  <script>
    document.querySelectorAll(".tab-btn").forEach(function(btn) {{
      btn.addEventListener("click", function() {{
        document.querySelectorAll(".tab-btn").forEach(function(b) {{ b.classList.remove("active"); }});
        document.querySelectorAll(".tab-panel").forEach(function(p) {{ p.classList.remove("active"); }});
        btn.classList.add("active");
        var panel = document.getElementById(btn.dataset.tab);
        if (panel) {{
          panel.classList.add("active");
          if (window.Plotly) {{
            panel.querySelectorAll(".js-plotly-plot").forEach(function(gd) {{
              window.Plotly.Plots.resize(gd);
            }});
          }}
        }}
      }});
    }});
  </script>
</body>
</html>
"""
    out_path.write_text(page, encoding="utf-8")
    return out_path
