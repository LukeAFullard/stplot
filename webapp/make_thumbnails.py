"""Render the chart-gallery thumbnails shown on the Explore page.

Drives the real app headlessly (``streamlit.testing.v1.AppTest``) over each demo, clicks
"Generate Plot" for every Matplotlib template and stores a small WebP of the result in
``webapp/gallery_thumbs.py`` (base64, so stlite can mount it as a plain Python file).

Run after adding or restyling templates, then rebuild ``index.html``::

    python webapp/make_thumbnails.py
    python webapp/build.py

Takes several minutes. Templates that refuse a demo's data simply get no thumbnail.
"""

from __future__ import annotations

import base64
import io
import shutil
import sys
import tempfile
from pathlib import Path

WEBAPP_DIR = Path(__file__).resolve().parent
OUT = WEBAPP_DIR / "gallery_thumbs.py"
DEMOS = {"npsfm_lawa": "NPS-FM state & trends", "horizons_one_plan": "One Plan compliance"}
SIZE = (320, 200)


def _thumb(png: bytes) -> str:
    from PIL import Image

    img = Image.open(io.BytesIO(png)).convert("RGB")
    img.thumbnail(SIZE, Image.LANCZOS)
    canvas = Image.new("RGB", SIZE, (255, 255, 255))
    canvas.paste(img, ((SIZE[0] - img.width) // 2, (SIZE[1] - img.height) // 2))
    buf = io.BytesIO()
    canvas.save(buf, format="WEBP", quality=72, method=6)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def render(preset: str, app_dir: Path) -> dict[str, str]:
    """Thumbnails (base64 WebP) of every Matplotlib chart the ``preset`` demo can draw."""
    return {name: _thumb(png) for name, png in render_png(preset, app_dir).items()}


def _standalone_html(out: dict) -> str | None:
    """A self-contained HTML page for an interactive output (Plotly, folium, table)."""
    if out.get("fig") is not None:  # Plotly
        fig = out["fig"]
        return fig.to_html(
            full_html=True,
            include_plotlyjs=True,
            default_height=fig.layout.height or 520,
            config={"displayModeBar": False},
        )
    if out.get("map") is not None:  # folium: fixed height so a screenshot can show it
        page = out["map"].get_root().render()
        return page.replace("</head>", "<style>.folium-map{height:560px!important}</style></head>")
    if out.get("html"):  # styled table
        return (
            "<html><head><meta charset='utf-8'><style>body{font-family:sans-serif;"
            "margin:16px}table{border-collapse:collapse}td,th{padding:4px 8px}</style>"
            f"</head><body>{out['html']}</body></html>"
        )
    return None


def render_png(
    preset: str,
    app_dir: Path,
    dpi: int | None = None,
    html: dict[str, str] | None = None,
    extra_kwargs: dict[str, dict] | None = None,
) -> dict[str, bytes]:
    """PNG of every Matplotlib chart the ``preset`` demo can draw (``dpi`` None = 70).

    Give ``html`` (a dict) to also collect a standalone HTML page of every interactive
    (Plotly / folium) template and styled table, by name. ``extra_kwargs`` gives
    keyword arguments for some templates (typed into the app's advanced box).
    """
    import json

    from streamlit.testing.v1 import AppTest

    sys.path.insert(0, str(app_dir))
    import registry

    at = AppTest.from_file(str(app_dir / "app.py"), default_timeout=300)
    at.run()
    [r for r in at.radio if r.label == "Assessment"][0].set_value(DEMOS[preset]).run()
    [b for b in at.sidebar.button if b.label == "Load demo data"][0].click().run()
    [r for r in at.radio if r.label == "Steps"][0].set_value("3. Explore").run()
    # Render at a modest DPI: thumbnails are tiny.
    at.session_state["thumb_mode"] = dpi or True
    pngs: dict[str, bytes] = {}
    for cat in registry.categories():
        for spec in registry.specs_by_category(cat):
            if spec.backend != "matplotlib" and html is None:
                continue
            [s for s in at.selectbox if s.label == "Chart group"][0].set_value(cat).run()
            [s for s in at.selectbox if s.label == "Chart"][0].set_value(spec.name).run()
            if extra_kwargs and spec.name in extra_kwargs:
                at.text_area(key=f"adv_{spec.name}").set_value(
                    json.dumps(extra_kwargs[spec.name])
                ).run()
            gen = [b for b in at.button if b.label == "Generate Plot"]
            if not gen or gen[0].disabled:
                continue
            gen[0].click().run()
            if at.error or at.exception:
                continue
            # AppTest session_state has no .get()
            out = at.session_state["last_output"] if "last_output" in at.session_state else None  # noqa: SIM401
            if out and out.get("spec") == spec.name and out.get("png_bytes"):
                pngs[spec.name] = out["png_bytes"]
                print(f"  {preset}: {spec.name}", flush=True)
            elif out and out.get("spec") == spec.name and html is not None:
                page = _standalone_html(out)
                if page:
                    html[spec.name] = page
                    print(f"  {preset}: {spec.name} (html)", flush=True)
    return pngs


def snapshot_app() -> Path:
    """Copy the app to a temporary folder so edits made while rendering cannot break it."""
    tmp = Path(tempfile.mkdtemp(prefix="stplot_thumbs_"))
    for name in ("app.py", "registry.py", "sample_data.py"):
        shutil.copy(WEBAPP_DIR / name, tmp / name)
    shutil.copytree(WEBAPP_DIR / ".streamlit", tmp / ".streamlit")
    return tmp


def main() -> None:
    tmp = snapshot_app()
    data = {preset: render(preset, tmp) for preset in DEMOS}
    lines = [
        '"""Chart-gallery thumbnails (WebP, base64). Generated by make_thumbnails.py."""',
        "",
        "THUMBS: dict[str, dict[str, str]] = {",
    ]
    for preset, thumbs in data.items():
        lines.append(f"    {preset!r}: {{")
        lines += [f"        {k!r}: {v!r}," for k, v in sorted(thumbs.items())]
        lines.append("    },")
    lines.append("}")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {OUT} ({OUT.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
