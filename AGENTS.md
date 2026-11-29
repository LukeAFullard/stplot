# AGENTS.md

Instructions and architectural guidelines for AI coding agents working on `stplot`.

## 1. Project Mission & Scope Guardrails

`stplot` is a Python library for **post-processing** and **templated visualization** of pre-computed environmental state and trends results.

- **IN SCOPE**:
  - Loading tabular results (CSV, Excel, Parquet) and optional spatial/API reference data (Shapefiles, GeoPackage, GeoJSON, REST APIs for zones/sites).
  - Pre-transformations: standardizing column names, assigning sites to management zones (via lookup tables or spatial joins), grouping/aggregating sites, ordering categories, and filtering/reshaping data for plotting.
  - Consistent, templated plotting and mapping across `matplotlib`, `seaborn`, `plotly`, `geopandas`, and `folium`.
  - Configuration management (YAML/TOML config files + function-level overrides) and shared visual themes.
  - Templated report generation (`stplot.reporting`): populating Word (`.docx`) report templates with pre-generated figures, captions, and summary tables.
- **OUT OF SCOPE (Do NOT implement)**:
  - Statistical calculation of state (e.g., computing summary statistics or grading bands from raw monitoring observations) or trends (e.g., Mann-Kendall, Seasonal Kendall, Sen slope, LWP/TimeTrends calculations). Always assume state and trend metrics are already computed in the input files.

---

## 2. Repository & Package Structure

Use a standard `src/` layout packaged via `pyproject.toml` (compatible with `uv` and `pip`):

```text
stplot/
├── AGENTS.md
├── README.md
├── pyproject.toml
├── configs/
│   └── default.yaml          # Default column mappings, palettes, and theme settings
├── src/
│   └── stplot/
│       ├── __init__.py       # Clean public API exports
│       ├── config/           # Config dataclasses/models, YAML/TOML loader, override helpers
│       ├── io/               # Tabular (CSV/Excel), spatial (GeoDataFrame), and API loaders
│       ├── transform/        # Pure DataFrame/GeoDataFrame preprocessing & grouping helpers
│       ├── theme/            # Central palettes, category orders, and per-backend theme adapters
│       ├── plots/            # Templated chart & map functions, plus unified export helpers
│       └── reporting/        # (Planned) Templated Word (.docx) report assembly with figures
├── tests/                    # Pytest suite with synthetic fixtures
└── examples/                 # Example configs and runnable scripts/notebooks
```

### Dependency Strategy
- Keep core dependencies lightweight (`pandas`, `matplotlib`, `seaborn`, `pyyaml` / `tomli` if needed).
- Group heavier or specialized dependencies as optional extras in `pyproject.toml` (e.g., `[project.optional-dependencies]` with `geo` for `geopandas`/`shapely`/`folium`, `interactive` for `plotly`, `excel` for `openpyxl`, `report` for `python-docx`/`docxtpl`, `dev` for `pytest`/`ruff`).
- For optional dependencies (`geopandas`, `folium`, `plotly`, `openpyxl`, `docx`/`docxtpl`), import them lazily inside the relevant functions/modules and raise a clear `ImportError` telling the user which extra to install (e.g., `pip install "stplot[geo]"` or `pip install "stplot[report]"`).

---

## 3. Hybrid Configuration & Column Mapping Contract

Never hardcode input column names inside transformation or plotting logic.

### Precedence Order
Every public function that reads columns or applies styling MUST resolve settings in this order:
1. **Explicit function parameter** (e.g., `site_col="SiteCode"`, `palette={...}`)
2. **User config object** passed via `config=...` (loaded from YAML/TOML)
3. **Package default config** (`configs/default.yaml` / built-in defaults)

### Implementation Rules
- Provide a small helper in `stplot.config` (e.g., `resolve_column(override, config, key)`) so every module resolves columns identically.
- Validate required columns at function entry and raise a descriptive `ValueError` or `KeyError` listing the missing column name(s) and available columns in the DataFrame.
- Support both `pathlib.Path` and `str` for file paths, and accept either a loaded `Config` object or a path to a YAML/TOML file where convenient.

---

## 4. Data Transformation Conventions (`stplot.transform`)

- **Non-mutating (pure) functions**: Always work on a copy (`df = df.copy()`) rather than mutating the caller's DataFrame in place.
- **Composable**: Functions should accept and return `pd.DataFrame` (or `gpd.GeoDataFrame` for spatial operations) so calls can be chained or piped cleanly.
- **Explicit handling of unmatched records**: When assigning sites to management zones (via lookup table or spatial join), make unmatched behavior explicit (e.g., `unmatched="Unassigned"` or `on_missing="warn" | "raise" | "keep"`) rather than silently dropping sites.
- **Category ordering**: Centralize canonical category orders (e.g., State bands `["A", "B", "C", "D"]`, Trend directions) in config/theme so bars, legends, and facets always appear in the right order.

---

## 5. Plotting & Visual Consistency Rules (`stplot.theme` & `stplot.plots`)

The primary goal of `stplot` is **consistent, repeatable, template-driven visuals** across different plotting libraries.

### Shared Theme Tokens (`stplot.theme`)
- Define semantic palettes (e.g., state bands, trend directions, confidence levels), font sizes, margins, DPI, and figure sizes once in config/theme.
- Build small adapter functions for each backend:
  - `matplotlib` / `seaborn` / `geopandas`: context manager or `apply_mpl_theme(config)` + consistent axis/legend/title helpers.
  - `plotly`: template builder `build_plotly_template(config)` returning a reusable layout/template dict.
  - `folium`: shared color-mapping, legend HTML, and tile/attribution helpers.
- Do not scatter raw hex colors, font sizes, or magic layout numbers inside individual plot functions.

### Consistent Function Signatures & Return Types
- **Static plots (`matplotlib` / `seaborn` / `geopandas`)**:
  - Accept an optional `ax: Axes | None = None` so templates can be composed into multi-panel figures.
  - Return `(fig, ax)` (do **not** call `plt.show()` inside library functions).
- **Interactive charts (`plotly`)**:
  - Return a `plotly.graph_objects.Figure` (do **not** call `fig.show()` inside library functions).
- **Interactive maps (`folium`)**:
  - Return a `folium.Map`.
- **Saving / Exporting**:
  - Provide unified export helpers (e.g., `save_figure(fig, path, config=...)`) that handle `matplotlib`, `plotly` (HTML/static), and `folium` (HTML) with consistent DPI, bounding box (`bbox_inches="tight"`), and directory creation.

---

## 6. Code Style, Typing & Documentation

- Target Python 3.10+ with modern type annotations (`list[str]`, `dict[str, str]`, `str | None`).
- Format and lint with `ruff` (configure in `pyproject.toml`).
- Write concise Google- or NumPy-style docstrings for all public functions, explicitly documenting:
  - Purpose of the transform or plot template
  - Required columns (and their corresponding config keys)
  - Key override parameters
  - Return type

---

## 7. Testing Requirements (`tests/`)

- Use `pytest` for all tests.
- **No external or private data**: Build small, deterministic synthetic DataFrames / GeoDataFrames in `tests/conftest.py` fixtures.
- **Headless plotting**: Force the non-interactive `Agg` backend for `matplotlib` in tests and always close figures (`plt.close(fig)`) to avoid memory warnings.
- Every new function should include tests covering:
  1. Default config behavior
  2. Explicit parameter overrides (e.g., custom column names or custom palette)
  3. Edge cases (missing columns raise clear errors, missing/NaN values or unmatched sites handled gracefully)
  4. Smoke test verifying the plot/map object is created and can be saved to a temporary directory (`tmp_path`).

---

## 8. Checklist for Implementing a New Feature

When adding a new transform or plot template:
1. Check `stplot.config` to see if new default column keys or palette tokens are needed in `configs/default.yaml`.
2. Implement the pure data preparation step in `stplot.transform` (separate from rendering logic).
3. Implement the templated visualization in `stplot.plots`, consuming `stplot.theme` adapters and returning the native figure/map object.
4. Export public functions cleanly from the subpackage `__init__.py` (and top-level `stplot/__init__.py` if appropriate).
5. Add unit and smoke tests in `tests/` and run `pytest` and `ruff check .`.
6. Update `README.md` if public APIs, extras, or config keys changed.
