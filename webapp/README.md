# stplot Studio (Browser App)

`webapp/index.html` is a single, self-contained **serverless Streamlit (`stlite`)** web application that runs `stplot[all]` 100% locally inside your browser via WebAssembly (Pyodide). No data files ever leave your computer.

## How it works
1. **Choose the assessment** in the sidebar: *One Plan compliance* or *NPS-FM state & trends*.
   This sets the column names, recommended charts, wording and report template.
2. **Load data**: One Plan workbooks (all sheets, periods from file names), a single results
   file, separate state and trend files, or several period files. Load an FMU boundary
   layer under Map outlines and use **Match sites to these FMUs** to replace old FMU names
   with the layer's names (preview and download the before / after table first).
3. **Check data**: checks run automatically and list anything to review (with the rows);
   choose which results count towards % met. Optional data-preparation tools sit below.
4. **Explore**: charts and maps, picked from a gallery with previews ("Recommended" lists the
   most useful for the assessment), and summary tables.
5. **Report**: in One Plan mode, **Build One Plan report** writes the Word report (headings
   and placeholders for your text, with every standard figure and table: data summary,
   regional, lakes, estuaries, coastal, rivers by FMU with SoE and impact sites, above /
   below discharges, appendices), the HTML pack and a ZIP of every figure in one click; or
   build a report from your own basket of charts; and batch export.

**Area** (on the chart, table and batch-export pages) draws for the whole region or one FMU;
the choice carries across pages and maps zoom to the FMU's boundary. Charts grouped by FMU
can **Group by** subzone, catchment, water body, site type or SoE / impact instead, and the
pass / fail bar can draw **one bar per FMU** (or subzone, water body ...).

**Site types** in the sidebar (River / Lake / Estuary / Beach) limit every chart, table and
report; each chart can narrow them further. **River sites** picks SoE (RepSite) and impact
sites, SoE only or impact only; the pass / fail bar and criteria ranking can show SoE and
impact side by side, and the one-click report can draw them as one chart or one each. **Settings** holds the columns, map background,
site types per chart, which direction is better, and colours. Turn on **Show Python
function names** in the sidebar to see which `stplot` function each button and chart uses.
The look is set in `webapp/.streamlit/config.toml` (also applied to the browser build).

## Features
- **Zero-install browser workflow**: Upload CSV / Excel / Parquet results, separate State + Trend files, multiple historical period files, custom YAML/TOML configs, and spatial boundaries (GeoJSON / GeoPackage / zipped Shapefile).
- **100% API coverage**: Exposes every public transform, QA audit, summary table, plot, infographic, map, and reporting helper in `stplot` (enforced by `tests/test_webapp_registry.py`).
- **Built-in Demo Data & Configs**: One-click synthetic datasets and configs for both `npsfm_lawa` and `horizons_one_plan`.
- **Plotly → Word (.docx) PNG Capture**: Uses Plotly's own `Plotly.toImage` engine in the browser to capture crisp 2× PNGs of interactive Plotly charts directly into the Word Report Basket without switching to Matplotlib.
- **Automated Word & HTML Reports**: Populate built-in NPS-FM / Horizons One Plan templates (or upload your own `.docx` template) and download the finished `.docx` report or interactive HTML Companion Pack.
- **Batch Export**: Export any plot across every FMU or indicator into a single `.zip` archive.

## Running Locally
Build the page plus a wheel of the current repository code, then serve `webapp/` over local
HTTP (browsers block WASM workers from `file://` URLs):

```bash
python webapp/build.py --wheel
python -m http.server 8000 --directory webapp
```
Then open `http://localhost:8000` in your browser. First load takes ~30–60 seconds while Pyodide
downloads its packages.

At start-up the page installs `stplot-<version>-py3-none-any.whl` if it is served next to
`index.html`, so the app always runs the library code it was built from. Without that wheel it
falls back to the latest `stplot[all]` release on PyPI (which may lag behind the repository).

You can also run the same app natively with `streamlit run webapp/app.py` (from `webapp/`).

## Rebuilding `index.html`
`webapp/index.html` is generated from `webapp/app.py`, `webapp/registry.py`,
`webapp/sample_data.py` and `webapp/gallery_thumbs.py`. After editing any of those files,
regenerate it (CI checks it is in sync):

```bash
python webapp/build.py
```

The chart-gallery previews are rendered from the demo data by driving the app headlessly.
Re-run this after adding or restyling a chart (takes several minutes), then rebuild:

```bash
python webapp/make_thumbnails.py
```

## Testing
`tests/test_webapp_e2e.py` drives the real app headlessly with Streamlit's `AppTest`: it clicks
through every workflow step and every plot template for both demos, and builds the Word report,
HTML companion, and batch ZIP. Install `stplot[dev]` (includes Streamlit) and run `pytest`.

## GitHub Pages Hosting
`.github/workflows/pages.yml` builds the matching wheel and deploys `webapp/` to GitHub Pages whenever `webapp/`, `src/`, or `pyproject.toml` changes on `main`. Enable **Settings → Pages → Source: GitHub Actions** once to publish at `https://lukeafullard.github.io/stplot/`.
