"""Build the self-contained single-file stlite browser app ``webapp/index.html``.

Uses ``@stlite/browser``'s ``mount()`` API with JSON-encoded Python source files
(escaping ``</`` -> ``<\\/``) so literal ``<script>`` tags inside Python strings
are never parsed as HTML by the browser.

At start-up the page looks for a wheel of the *current* repository code next to
``index.html`` (``stplot-<version>-py3-none-any.whl``). If present it installs that
wheel, so the browser app always matches the library code it was built from; otherwise
it falls back to the latest ``stplot[all]`` release on PyPI.

Run:
    python webapp/build.py            # regenerate index.html only
    python webapp/build.py --wheel    # also build the matching wheel into webapp/
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:  # pragma: no cover - Python 3.10
    import tomli as tomllib

STLITE_VERSION = "1.13.0"
WEBAPP_DIR = Path(__file__).resolve().parent
REPO_ROOT = WEBAPP_DIR.parent
# Extra Pyodide packages the app needs beyond stplot's own extras (Pyodide ships fiona,
# not pyogrio, for reading GeoPackage / Shapefile uploads with geopandas).
EXTRA_BROWSER_PACKAGES = ["fiona"]


def _pyproject() -> dict:
    return tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def wheel_filename() -> str:
    """Return the wheel filename for the current ``pyproject.toml`` version."""
    project = _pyproject()["project"]
    name = re.sub(r"[-.]+", "_", project["name"]).lower()
    return f"{name}-{project['version']}-py3-none-any.whl"


def browser_requirements() -> list[str]:
    """Return the runtime deps of ``stplot[all]`` (micropip cannot apply extras to a URL)."""
    project = _pyproject()["project"]
    extras = project["optional-dependencies"]
    reqs: list[str] = []
    for group in ("excel", "parquet", "interactive", "geo", "report"):
        reqs.extend(extras[group])
    return reqs + EXTRA_BROWSER_PACKAGES


def _safe_json(obj: object) -> str:
    """Serialize to JSON safe for embedding inside an HTML ``<script>`` tag."""
    return json.dumps(obj).replace("</", "<\\/")


def streamlit_config() -> dict[str, object]:
    """Flatten ``webapp/.streamlit/config.toml`` into stlite's ``streamlitConfig``."""
    path = WEBAPP_DIR / ".streamlit" / "config.toml"
    if not path.exists():
        return {}
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return {
        f"{section}.{key}": value
        for section, values in data.items()
        for key, value in values.items()
    }


def build_html() -> str:
    """Assemble ``webapp/index.html`` from ``app.py``, ``registry.py``, and ``sample_data.py``."""
    app_src = (WEBAPP_DIR / "app.py").read_text(encoding="utf-8")
    registry_src = (WEBAPP_DIR / "registry.py").read_text(encoding="utf-8")
    sample_src = (WEBAPP_DIR / "sample_data.py").read_text(encoding="utf-8")
    thumbs_path = WEBAPP_DIR / "gallery_thumbs.py"
    thumbs_src = thumbs_path.read_text(encoding="utf-8") if thumbs_path.exists() else ""

    mount_config = {
        "streamlitConfig": streamlit_config(),
        "requirements": [],  # filled in at runtime (local wheel or PyPI fallback)
        "entrypoint": "streamlit_app.py",
        "files": {
            "registry.py": registry_src,
            "sample_data.py": sample_src,
            **({"gallery_thumbs.py": thumbs_src} if thumbs_src else {}),
            "streamlit_app.py": app_src,
        },
    }

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta http-equiv="X-UA-Compatible" content="IE=edge" />
  <meta name="viewport" content="width=device-width, initial-scale=1, shrink-to-fit=no" />
  <title>stplot Studio — In-Browser State &amp; Trends Plotting and Reporting</title>
  <link
    rel="stylesheet"
    href="https://cdn.jsdelivr.net/npm/@stlite/browser@{STLITE_VERSION}/build/stlite.css"
  />
</head>
<body>
  <div id="root"></div>

  <script type="module">
    import {{ mount }} from "https://cdn.jsdelivr.net/npm/@stlite/browser@{STLITE_VERSION}/build/stlite.js";

    const config = {_safe_json(mount_config)};

    // Prefer the wheel built from this exact commit (deployed alongside index.html) so the
    // app never runs against an older PyPI release; fall back to PyPI when it is absent.
    const wheelUrl = new URL({_safe_json("./" + wheel_filename())}, window.location.href).href;
    let haveLocalWheel = false;
    try {{
      haveLocalWheel = (await fetch(wheelUrl, {{ method: "HEAD", cache: "no-store" }})).ok;
    }} catch (err) {{
      haveLocalWheel = false;
    }}
    config.requirements = haveLocalWheel
      ? [wheelUrl, ...{_safe_json(browser_requirements())}]
      : {_safe_json(["stplot[all]", *EXTRA_BROWSER_PACKAGES])};
    console.info("[stplot] installing", haveLocalWheel ? wheelUrl : "stplot[all] from PyPI");

    mount(config, document.getElementById("root"));
  </script>

  <script>
    // Bridge: receive Plotly.toImage PNG dataUrls from Plotly iframes and inject into
    // Streamlit's "Plotly PNG Capture Bridge" file_uploader via DataTransfer.
    window.addEventListener("message", async (event) => {{
      const payload = event.data;
      if (!payload || payload.type !== "stplot-plotly-png" || !payload.dataUrl) {{
        return;
      }}
      try {{
        const res = await fetch(payload.dataUrl);
        const blob = await res.blob();
        const file = new File([blob], payload.filename || "plotly_chart.png", {{
          type: "image/png",
        }});

        const uploaders = Array.from(document.querySelectorAll('[data-testid="stFileUploader"]'));
        const target = uploaders.find((el) => el.innerText.includes("Plotly PNG Capture Bridge"));
        if (!target) {{
          console.warn("[stplot] Plotly PNG Capture Bridge uploader not found in DOM.");
          return;
        }}
        const input = target.querySelector('input[type="file"]');
        if (!input) {{
          return;
        }}
        const dt = new DataTransfer();
        dt.items.add(file);
        input.files = dt.files;
        input.dispatchEvent(new Event("change", {{ bubbles: true }}));
      }} catch (err) {{
        console.error("[stplot] Failed to inject Plotly PNG into Streamlit uploader:", err);
      }}
    }});
  </script>
</body>
</html>
"""


def build_wheel() -> Path:
    """Build the stplot wheel from the repository into ``webapp/`` and return its path."""
    target = WEBAPP_DIR / wheel_filename()
    for stale in WEBAPP_DIR.glob("stplot-*.whl"):
        stale.unlink()
    out_dir = WEBAPP_DIR / "_wheel_build"
    shutil.rmtree(out_dir, ignore_errors=True)
    if shutil.which("uv"):
        cmd = ["uv", "build", "--wheel", "--out-dir", str(out_dir), str(REPO_ROOT)]
    else:
        cmd = [sys.executable, "-m", "build", "--wheel", "--outdir", str(out_dir), str(REPO_ROOT)]
    subprocess.run(cmd, check=True)
    built = out_dir / wheel_filename()
    if not built.exists():
        raise FileNotFoundError(f"Expected {built.name}; got {[p.name for p in out_dir.iterdir()]}")
    shutil.move(str(built), target)
    shutil.rmtree(out_dir, ignore_errors=True)
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--wheel", action="store_true", help="also build the matching wheel into webapp/"
    )
    args = parser.parse_args()

    out_path = WEBAPP_DIR / "index.html"
    out_path.write_text(build_html(), encoding="utf-8")
    print(f"Built {out_path} ({out_path.stat().st_size:,} bytes)")
    if args.wheel:
        wheel = build_wheel()
        print(f"Built {wheel} ({wheel.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
