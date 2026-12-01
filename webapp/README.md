# stplot Studio (Browser App)

`webapp/index.html` is a single, self-contained **serverless Streamlit (`stlite`)** web application that runs `stplot[all]` 100% locally inside your browser via WebAssembly (Pyodide). No data files ever leave your computer.

## Features
- **Zero-install browser workflow**: Upload CSV / Excel / Parquet results, separate State + Trend files, multiple historical period files, custom YAML/TOML configs, and spatial boundaries (GeoJSON / GeoPackage / zipped Shapefile).
- **100% API coverage**: Exposes every public transform, QA audit, summary table, plot, infographic, map, and reporting helper in `stplot` (enforced by `tests/test_webapp_registry.py`).
- **Built-in Demo Data & Configs**: One-click synthetic datasets and configs for both `npsfm_lawa` and `horizons_one_plan`.
- **Plotly → Word (.docx) PNG Capture**: Uses Plotly's own `Plotly.toImage` engine in the browser to capture crisp 2× PNGs of interactive Plotly charts directly into the Word Report Basket without switching to Matplotlib.
- **Automated Word & HTML Reports**: Populate built-in NPS-FM / Horizons One Plan templates (or upload your own `.docx` template) and download the finished `.docx` report or interactive HTML Companion Pack.
- **Batch Export**: Export any plot across every FMU or indicator into a single `.zip` archive.

## Running Locally
Serve `webapp/` over local HTTP (browsers block WASM workers from `file://` URLs):

```bash
python -m http.server 8000 --directory webapp
```
Then open `http://localhost:8000` in your browser. First load takes ~30–60 seconds while Pyodide downloads and caches `stplot[all]`.

## Rebuilding `index.html`
`webapp/index.html` is generated from `webapp/app.py`, `webapp/registry.py`, and `webapp/sample_data.py`. After editing any of those files, regenerate `index.html`:

```bash
python webapp/build.py
```

## GitHub Pages Hosting
`.github/workflows/pages.yml` automatically deploys `webapp/` to GitHub Pages whenever `webapp/` changes on `main`. Enable **Settings → Pages → Source: GitHub Actions** once to publish at `https://lukeafullard.github.io/stplot/`.
