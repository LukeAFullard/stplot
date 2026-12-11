"""Write ``docs/gallery.md``: a picture of every stplot chart, map and infographic.

Drives the real web app headlessly over its two demos (synthetic data, see
``sample_data.py``), the same way as ``make_thumbnails.py``, and saves one PNG per
template in ``docs/gallery/`` with its name, label and description from ``registry.py``.
Interactive (Plotly / folium) templates and styled tables are shown as a screenshot of
their HTML in headless Chromium (Playwright).

Run after adding or restyling templates::

    python webapp/make_gallery.py

Takes several minutes.
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

WEBAPP_DIR = Path(__file__).resolve().parent
REPO = WEBAPP_DIR.parent
DOC = REPO / "docs" / "gallery.md"
IMG_DIR = REPO / "docs" / "gallery"
DPI = 100
MAX_WIDTH = 900  # pixels
WEB_APP_URL = "https://lukeafullard.github.io/stplot/"
# Plotly tile maps need WebGL, which a headless browser lacks: draw them without tiles.
EXTRA_KWARGS = {
    name: {"basemap": False}
    for name in ("site_compliance_map_plotly", "fmu_state_map_plotly", "state_trend_map_plotly")
}
# Templates the demos cannot show well (they need one site's rolling periods): use the
# picture from their example instead.
FROM_EXAMPLES = {"grade_matrix": "10_grade_matrix_faceted/grade_matrix_faceted.png"}
DEMO_NAMES = {"horizons_one_plan": "One Plan demo", "npsfm_lawa": "NPS-FM demo"}


def _optimise(png: bytes) -> bytes:
    """Shrink to ``MAX_WIDTH`` and store with a 256-colour palette (charts lose nothing)."""
    from PIL import Image

    img = Image.open(io.BytesIO(png)).convert("RGB")
    if img.width > MAX_WIDTH:
        img = img.resize((MAX_WIDTH, round(img.height * MAX_WIDTH / img.width)), Image.LANCZOS)
    buf = io.BytesIO()
    img.quantize(256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(
        buf, "PNG", optimize=True
    )
    return buf.getvalue()


def _chrome() -> str:
    """Path of a Chrome / Chromium binary (``STPLOT_CHROME`` overrides)."""
    import os
    import shutil

    for cand in (
        os.environ.get("STPLOT_CHROME"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
        shutil.which("google-chrome"),
        "/opt/pw-browsers/chromium",
    ):
        if cand and Path(cand).exists():
            return cand
    raise FileNotFoundError("No Chrome / Chromium found: set STPLOT_CHROME to its path.")


def _trim(png: bytes, margin: int = 12) -> bytes:
    """Crop the empty (white) space around a screenshot."""
    from PIL import Image, ImageChops

    img = Image.open(io.BytesIO(png)).convert("RGB")
    box = ImageChops.difference(img, Image.new("RGB", img.size, (255, 255, 255))).getbbox()
    if box:
        img = img.crop(
            (
                max(box[0] - margin, 0),
                max(box[1] - margin, 0),
                min(box[2] + margin, img.width),
                min(box[3] + margin, img.height),
            )
        )
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def screenshot_html(pages: dict[str, str]) -> dict[str, bytes]:
    """PNG screenshots of standalone HTML pages (Plotly, folium, tables), by name.

    Uses Chrome's own headless screenshot mode, so no extra Python package is needed.
    """
    import subprocess
    import tempfile

    chrome = _chrome()
    shots: dict[str, bytes] = {}
    with tempfile.TemporaryDirectory() as tmp:
        for name, html in pages.items():
            src, png = Path(tmp) / f"{name}.html", Path(tmp) / f"{name}.png"
            src.write_text(html, encoding="utf-8")
            cmd = [
                chrome,
                "--headless",
                "--no-sandbox",
                "--use-angle=swiftshader",  # software WebGL for Plotly maps
                "--enable-unsafe-swiftshader",
                "--hide-scrollbars",
                f"--window-size={MAX_WIDTH},{600 if 'folium-map' in html else 1400}",
                "--virtual-time-budget=8000",  # let Plotly / Leaflet (and map tiles) load
                f"--screenshot={png}",
                src.as_uri(),
            ]
            subprocess.run(cmd, capture_output=True, timeout=120, check=False)
            if png.exists():
                shots[name] = _trim(png.read_bytes())
                print(f"  {name}: screenshot", flush=True)
            else:
                print(f"  {name}: no screenshot", flush=True)
    return shots


def _anchor(text: str) -> str:
    return "".join(c for c in text.lower().replace(" ", "-") if c.isalnum() or c in "-_")


def build(pngs: dict[str, dict[str, bytes]]) -> str:
    """The gallery markdown; writes the pictures into ``IMG_DIR``."""
    sys.path.insert(0, str(WEBAPP_DIR))
    import registry

    import stplot as stp

    IMG_DIR.mkdir(parents=True, exist_ok=True)
    for old in IMG_DIR.glob("*.png"):
        old.unlink()
    recommended = {name: preset for preset, names in registry.RECOMMENDED.items() for name in names}
    cats = [c for c in registry.categories() if c != registry.RECOMMENDED_CATEGORY]
    lines = [
        "# stplot gallery",
        "",
        f"Every chart, map and infographic template in stplot {stp.__version__}, drawn from the",
        "synthetic demo data of the [web app](" + WEB_APP_URL + ") (`webapp/sample_data.py`).",
        "Each heading is the function name in `stplot.plots`; see the",
        "[examples](../examples/README.md) for code, and the [README](../README.md) for the",
        "options of each one. Interactive (Plotly / folium) templates are shown as a still",
        "picture: open them in the web app to hover, zoom and pan.",
        "",
        "Regenerate with `python webapp/make_gallery.py`.",
        "",
        "## Contents",
        "",
    ]
    lines += [f"- [{c}](#{_anchor(c)})" for c in cats]
    n_img = 0
    for cat in cats:
        specs = registry.specs_by_category(cat)
        lines += ["", f"## {cat}", ""]
        for spec in specs:
            lines += [f"### `{spec.name}`", "", f"**{spec.label}**. {spec.description}", ""]
            if spec.name in FROM_EXAMPLES:
                src = REPO / "examples" / FROM_EXAMPLES[spec.name]
                path = IMG_DIR / f"{spec.name}.png"
                path.write_bytes(_optimise(src.read_bytes()))
                n_img += 1
                folder = FROM_EXAMPLES[spec.name].split("/")[0]
                lines += [
                    f"![{spec.label}](gallery/{path.name})",
                    "",
                    f"*From [example {folder[:2]}](../examples/{folder}/README.md)*",
                    "",
                ]
                continue
            order = [recommended.get(spec.name), "npsfm_lawa", "horizons_one_plan"]
            demo = next((d for d in order if d and spec.name in pngs.get(d, {})), None)
            if demo is None:
                lines += ["*(Needs data the demos do not have; see the README.)*", ""]
                continue
            path = IMG_DIR / f"{spec.name}.png"
            path.write_bytes(_optimise(pngs[demo][spec.name]))
            n_img += 1
            kind = {"plotly": "Interactive Plotly chart", "folium": "Interactive folium map"}
            note = kind.get(spec.backend, "HTML table" if spec.backend == "table" else "")
            note = f"{DEMO_NAMES[demo]}" + (f" · {note} (still picture)" if note else "")
            lines += [f"![{spec.label}](gallery/{path.name})", "", f"*{note}*", ""]
    print(f"{n_img} pictures in {IMG_DIR}")
    return "\n".join(lines).rstrip() + "\n"


def main() -> None:
    from make_thumbnails import DEMOS, render_png, snapshot_app

    tmp = snapshot_app()
    pngs: dict[str, dict[str, bytes]] = {}
    for preset in DEMOS:
        pages: dict[str, str] = {}
        pngs[preset] = render_png(preset, tmp, dpi=DPI, html=pages, extra_kwargs=EXTRA_KWARGS)
        pngs[preset].update(screenshot_html(pages))
    DOC.write_text(build(pngs), encoding="utf-8")
    print(f"Wrote {DOC}")


if __name__ == "__main__":
    main()
