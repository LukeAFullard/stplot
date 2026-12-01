"""Build the self-contained single-file stlite browser app ``webapp/index.html``.

Run:
    python webapp/build.py
"""

from __future__ import annotations

from pathlib import Path

STLITE_VERSION = "1.13.0"
WEBAPP_DIR = Path(__file__).resolve().parent


def build_html() -> str:
    """Assemble ``webapp/index.html`` from ``app.py``, ``registry.py``, and ``sample_data.py``."""
    app_src = (WEBAPP_DIR / "app.py").read_text(encoding="utf-8")
    registry_src = (WEBAPP_DIR / "registry.py").read_text(encoding="utf-8")
    sample_src = (WEBAPP_DIR / "sample_data.py").read_text(encoding="utf-8")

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
  <script
    type="module"
    src="https://cdn.jsdelivr.net/npm/@stlite/browser@{STLITE_VERSION}/build/stlite.js"
  ></script>
</head>
<body>
  <streamlit-app>
    <app-requirements>
stplot[all]
fiona
    </app-requirements>
    <app-file name="registry.py">
{registry_src}
    </app-file>
    <app-file name="sample_data.py">
{sample_src}
    </app-file>
    <app-file name="streamlit_app.py" entrypoint>
{app_src}
    </app-file>
  </streamlit-app>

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

        // Locate the file input associated with the Plotly PNG Capture Bridge uploader
        const uploaders = Array.from(document.querySelectorAll('[data-testid="stFileUploader"]'));
        const target =
          uploaders.find((el) => el.innerText.includes("Plotly PNG Capture Bridge")) ||
          uploaders[0];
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


def main() -> None:
    out_path = WEBAPP_DIR / "index.html"
    out_path.write_text(build_html(), encoding="utf-8")
    print(f"Built {out_path} ({out_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
