"""Configuration data models and resolution helpers for stplot."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ThemeConfig:
    """Shared visual theme tokens applied across plotting backends."""

    font_family: str = "DejaVu Sans"
    title_size: float = 14.0
    subtitle_size: float = 11.0
    label_size: float = 11.0
    tick_size: float = 10.0
    legend_size: float = 10.0
    caption_size: float = 9.0
    figure_dpi: int = 300
    default_figsize: tuple[float, float] = (10.0, 6.0)
    background_color: str = "#ffffff"
    axes_facecolor: str = "#ffffff"
    grid_color: str = "#e5e5e5"
    grid_width: float = 0.8
    text_color: str = "#222222"
    caption_color: str = "#555555"
    spine_color: str = "#cccccc"
    accent_color: str = "#009ec2"
    title_weight: str = "bold"
    show_grid: bool = True
    despine: bool = True
    source_note: str = ""
    # Static-map background: "nz" (bundled New Zealand coastline + regional council
    # outlines), "none", or a path to any polygon file readable by geopandas.
    map_background: str = "nz"
    map_land_color: str = "#f4f2ed"
    map_sea_color: str = "#e6eef2"
    map_coast_color: str = "#8c969e"
    map_region_color: str = "#b9c0c6"
    # Colours for categories without a palette entry (matplotlib colour cycle; empty =
    # matplotlib's default cycle).
    color_cycle: list[str] = field(default_factory=list)
    # Extra non-colour cues for met / not met (a cross on not-met dots and markers,
    # hatching on not-met map ring segments) so results never rely on colour alone.
    pattern_cues: bool = False

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ThemeConfig:
        """Build a ThemeConfig from a plain dictionary."""
        kwargs = dict(data)
        if kwargs.get("color_cycle") is not None:
            kwargs["color_cycle"] = [str(c) for c in kwargs["color_cycle"]]
        if "default_figsize" in kwargs and kwargs["default_figsize"] is not None:
            figsize = kwargs["default_figsize"]
            kwargs["default_figsize"] = (float(figsize[0]), float(figsize[1]))
        return cls(**kwargs)


@dataclass
class DocumentConfig:
    """Word (``.docx``) and HTML report styling: fonts, text sizes (pt), colours and the
    standard table treatment. Used by :mod:`stplot.reporting`."""

    font_family: str = "Calibri"
    title_size: float = 24.0
    heading1_size: float = 16.0
    heading2_size: float = 13.0
    heading3_size: float = 12.0
    intro_size: float = 12.0
    body_size: float = 10.5
    caption_size: float = 9.0
    header_footer_size: float = 8.5
    text_color: str = "#1e2a38"
    heading_color: str = "#1b365d"
    caption_color: str = "#4a5a68"
    # Cover: "banner" (coloured title block) or "plain" (logo, title, purpose, period).
    cover_style: str = "banner"
    cover_color: str = "#1b365d"
    # Logo image placed unchanged on the cover (empty = no logo).
    logo_path: str = ""
    logo_width_mm: float = 55.0
    # Fill behind the logo (a full-width band at the top of the cover), for logos made
    # for dark backgrounds. Empty = logo placed on the page.
    logo_background: str = ""
    page_numbers: bool = True
    # Width figures are placed at; report figures are drawn at this width so their text
    # prints at its set size.
    figure_width_mm: float = 155.0
    # Pictures taller than this are shrunk (keeping their shape) to fit the page;
    # 0 = no limit.
    max_figure_height_mm: float = 0.0
    # Store PNG pictures with a reduced palette (charts look the same, files are about a
    # third of the size).
    compress_images: bool = False
    caption_align: str = "center"
    # Tables: optional title row, header row, banded body rows, thin borders.
    table_title_row: bool = False
    table_title_fill: str = "#1b365d"
    table_title_text: str = "#ffffff"
    table_title_size: float = 10.0
    table_header_fill: str = "#1b365d"
    table_header_text: str = "#ffffff"
    table_header_size: float = 8.5
    table_body_size: float = 8.5
    table_band_fill: str = ""
    table_border_color: str = "#bfbfbf"
    table_border_pt: float = 0.5
    table_header_height_cm: float = 0.0
    table_row_height_cm: float = 0.0

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DocumentConfig:
        """Build a DocumentConfig from a plain dictionary."""
        return cls(**data)


@dataclass
class ExportConfig:
    """Default figure export settings."""

    dpi: int = 300
    bbox_inches: str = "tight"
    transparent: bool = False

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ExportConfig:
        """Build an ExportConfig from a plain dictionary."""
        return cls(**data)


@dataclass
class Config:
    """Top-level stplot configuration holding column mappings, palettes, and theme settings."""

    name: str = "npsfm_lawa"
    description: str = ""
    columns: dict[str, str] = field(default_factory=dict)
    category_orders: dict[str, list[str]] = field(default_factory=dict)
    palettes: dict[str, dict[str, str]] = field(default_factory=dict)
    spatial_sources: dict[str, str] = field(default_factory=dict)
    labels: dict[str, str] = field(default_factory=dict)
    indicator_directions: dict[str, str] = field(default_factory=dict)
    figure_sizes: dict[str, tuple[float, float]] = field(default_factory=dict)
    # Optional per-indicator band edges [lower, upper) (NaN = open end), e.g.
    # {"DRP": {"A": [nan, 0.006], "B": [0.006, 0.010]}},
    # and National Bottom Lines, e.g. {"NO3N": 6.9}. Used by threshold-aware templates.
    band_thresholds: dict[str, dict[str, list[float]]] = field(default_factory=dict)
    bottom_lines: dict[str, float] = field(default_factory=dict)
    # Data-sufficiency vocabulary: raw filter_ok values per class ("final" / "interim" /
    # "insufficient"), matched case-insensitively. See stplot.transform.classify_data_status.
    status_values: dict[str, list[str]] = field(default_factory=dict)
    # Plausible value range per indicator for QA, e.g. {"Fils": {"min": 0, "max": 100}};
    # "allow_zero": false flags zeros (e.g. clarity, DO saturation).
    valid_ranges: dict[str, dict[str, Any]] = field(default_factory=dict)
    # Placeholder / over-range values per indicator flagged by QA, e.g. {"Ecoli": [241960]}.
    sentinel_values: dict[str, list[float]] = field(default_factory=dict)
    # Which results count as met / not met, e.g.
    # {"count_statuses": ["Final"], "flow_limited": "count" | "interim" | "exclude"}.
    # Empty = count every result (no filtering). See stplot.transform.select_results.
    result_filter: dict[str, Any] = field(default_factory=dict)
    # Group label for sites with no FMU / zone (e.g. "No FMU"); "" leaves them blank.
    unassigned_label: str = ""
    # Site types each chart is drawn for, keyed by function name (or "default"), e.g.
    # {"longitudinal_profile_plot": ["River"]}. Used by stplot.transform.select_site_types.
    chart_site_types: dict[str, list[str]] = field(default_factory=dict)
    theme: ThemeConfig = field(default_factory=ThemeConfig)
    document: DocumentConfig = field(default_factory=DocumentConfig)
    export: ExportConfig = field(default_factory=ExportConfig)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Config:
        """Construct a Config instance from a parsed YAML/TOML dictionary."""
        raw_sizes = data.get("figure_sizes", {})
        parsed_sizes = {k: (float(v[0]), float(v[1])) for k, v in raw_sizes.items()}
        return cls(
            name=str(data.get("name", "custom")),
            description=str(data.get("description", "")),
            columns=dict(data.get("columns", {})),
            category_orders={k: list(v) for k, v in data.get("category_orders", {}).items()},
            palettes={k: dict(v) for k, v in data.get("palettes", {}).items()},
            spatial_sources=dict(data.get("spatial_sources", {})),
            labels=dict(data.get("labels", {})),
            indicator_directions=dict(data.get("indicator_directions", {})),
            figure_sizes=parsed_sizes,
            band_thresholds={
                str(ind): {
                    str(b): [float("nan") if x is None else float(x) for x in edges]
                    for b, edges in bands.items()
                }
                for ind, bands in data.get("band_thresholds", {}).items()
            },
            bottom_lines={str(k): float(v) for k, v in data.get("bottom_lines", {}).items()},
            status_values={
                str(k).lower(): [str(x) for x in (v or [])]
                for k, v in data.get("status_values", {}).items()
            },
            valid_ranges={str(k): dict(v or {}) for k, v in data.get("valid_ranges", {}).items()},
            sentinel_values={
                str(k): [float(x) for x in (v or [])]
                for k, v in data.get("sentinel_values", {}).items()
            },
            result_filter=dict(data.get("result_filter") or {}),
            unassigned_label=str(data.get("unassigned_label") or ""),
            chart_site_types={
                str(k): [str(v)] if isinstance(v, str) else [str(x) for x in (v or [])]
                for k, v in (data.get("chart_site_types") or {}).items()
            },
            theme=ThemeConfig.from_dict(data.get("theme", {})),
            document=DocumentConfig.from_dict(data.get("document") or {}),
            export=ExportConfig.from_dict(data.get("export", {})),
        )


def merge_config_dicts(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Merge an override config dict onto a base config dict.

    - ``columns``, ``spatial_sources``, ``labels``, ``indicator_directions``,
      ``figure_sizes``, ``theme``, ``document`` and ``export`` merge key-by-key so unspecified
      keys are inherited.
    - ``palettes`` and ``category_orders`` merge at the named-palette/order level, replacing
      an individual palette or category order completely when specified in ``override``.
    """
    merged: dict[str, Any] = {
        "name": override.get("name", base.get("name", "custom")),
        "description": override.get("description", base.get("description", "")),
        "columns": {**base.get("columns", {}), **override.get("columns", {})},
        "category_orders": {
            **{k: list(v) for k, v in base.get("category_orders", {}).items()},
            **{k: list(v) for k, v in override.get("category_orders", {}).items()},
        },
        "palettes": {
            **{k: dict(v) for k, v in base.get("palettes", {}).items()},
            **{k: dict(v) for k, v in override.get("palettes", {}).items()},
        },
        "spatial_sources": {
            **base.get("spatial_sources", {}),
            **override.get("spatial_sources", {}),
        },
        "labels": {**base.get("labels", {}), **override.get("labels", {})},
        "indicator_directions": {
            **base.get("indicator_directions", {}),
            **override.get("indicator_directions", {}),
        },
        "figure_sizes": {**base.get("figure_sizes", {}), **override.get("figure_sizes", {})},
        "band_thresholds": {
            **base.get("band_thresholds", {}),
            **override.get("band_thresholds", {}),
        },
        "bottom_lines": {**base.get("bottom_lines", {}), **override.get("bottom_lines", {})},
        "status_values": {
            **base.get("status_values", {}),
            **override.get("status_values", {}),
        },
        "valid_ranges": {**base.get("valid_ranges", {}), **override.get("valid_ranges", {})},
        "sentinel_values": {
            **base.get("sentinel_values", {}),
            **override.get("sentinel_values", {}),
        },
        "result_filter": {
            **(base.get("result_filter") or {}),
            **(override.get("result_filter") or {}),
        },
        "unassigned_label": override.get("unassigned_label", base.get("unassigned_label", "")),
        "chart_site_types": {
            **(base.get("chart_site_types") or {}),
            **(override.get("chart_site_types") or {}),
        },
        "theme": {**base.get("theme", {}), **override.get("theme", {})},
        "document": {**(base.get("document") or {}), **(override.get("document") or {})},
        "export": {**base.get("export", {}), **override.get("export", {})},
    }
    return merged


def resolve_column(
    override: str | None,
    config: Config,
    key: str,
) -> str:
    """Resolve a column name using precedence: explicit override > config.columns[key].

    Args:
        override: Explicit column name passed to a function, or None.
        config: Loaded stplot Config object.
        key: Logical column key in ``config.columns`` (e.g., ``"site_id"``, ``"state_band"``).

    Returns:
        Resolved column name string.

    Raises:
        KeyError: If ``override`` is None and ``key`` is not defined in ``config.columns``.
    """
    if override is not None:
        return override
    if key in config.columns:
        return config.columns[key]
    available = ", ".join(sorted(config.columns.keys()))
    raise KeyError(
        f"Column key '{key}' not found in config '{config.name}'. "
        f"Available column keys: [{available}]. "
        f"Pass an explicit column name or add '{key}' to config.columns."
    )


def resolve_palette(
    override: dict[str, str] | None,
    config: Config,
    key: str,
) -> dict[str, str]:
    """Resolve a semantic color palette: explicit override > config.palettes[key].

    Args:
        override: Explicit category-to-hex color mapping, or None.
        config: Loaded stplot Config object.
        key: Palette key in ``config.palettes`` (e.g., ``"state_bands"``).

    Returns:
        Dictionary mapping category names to color strings.

    Raises:
        KeyError: If ``override`` is None and ``key`` is not defined in ``config.palettes``.
    """
    if override is not None:
        return dict(override)
    if key in config.palettes:
        return dict(config.palettes[key])
    available = ", ".join(sorted(config.palettes.keys()))
    raise KeyError(
        f"Palette '{key}' not found in config '{config.name}'. Available palettes: [{available}]."
    )


def resolve_category_order(
    override: list[str] | None,
    config: Config,
    key: str,
) -> list[str]:
    """Resolve a canonical category ordering: explicit override > config.category_orders[key].

    Args:
        override: Explicit ordered list of category labels, or None.
        config: Loaded stplot Config object.
        key: Order key in ``config.category_orders`` (e.g., ``"state_bands"``).

    Returns:
        Ordered list of category names.

    Raises:
        KeyError: If ``override`` is None and ``key`` is not defined in ``config.category_orders``.
    """
    if override is not None:
        return list(override)
    if key in config.category_orders:
        return list(config.category_orders[key])
    available = ", ".join(sorted(config.category_orders.keys()))
    raise KeyError(
        f"Category order '{key}' not found in config '{config.name}'. "
        f"Available category orders: [{available}]."
    )


def resolve_spatial_source(
    override: str | None,
    config: Config,
    key: str,
) -> str:
    """Resolve a spatial layer path or REST URL: explicit override > config.spatial_sources[key].

    Args:
        override: Explicit file path or URL override, or None.
        config: Loaded stplot Config object.
        key: Spatial source key in ``config.spatial_sources`` (e.g., ``"horizons_fmu"``).

    Returns:
        Resolved path or URL string.

    Raises:
        KeyError: If ``override`` is None and ``key`` is not defined in ``config.spatial_sources``.
    """
    if override is not None:
        return override
    if key in config.spatial_sources:
        return config.spatial_sources[key]
    available = ", ".join(sorted(config.spatial_sources.keys()))
    raise KeyError(
        f"Spatial source '{key}' not found in config '{config.name}'. "
        f"Available spatial sources: [{available}]."
    )


def resolve_label(
    value: str,
    config: Config,
    overrides: dict[str, str] | None = None,
) -> str:
    """Resolve a human-readable display label (including macrons) for a raw code/name."""
    if overrides and value in overrides:
        return overrides[value]
    if value in config.labels:
        return config.labels[value]
    # Tolerate stray whitespace in source labels (e.g. "Ammoniacal-N (Mean) ").
    stripped = " ".join(str(value).split()) if isinstance(value, str) else value
    return config.labels.get(stripped, stripped)


# Human-readable axis / legend titles for configured column roles, in priority order
# (when several roles map to the same column, the first listed wins). Value columns such
# as ``state_value`` are intentionally absent: their names (e.g. "Median") are meaningful.
DEFAULT_COLUMN_LABELS: dict[str, str] = {
    "fmu": "FMU",
    "subzone": "Water Management Subzone",
    "zone": "Management Zone",
    "catchment": "Catchment",
    "indicator": "Indicator",
    "attribute": "Attribute",
    "site_id": "Site",
    "period": "Period",
    "trend_period": "Trend Period",
    "state_band": "State Band",
    "trend_direction": "Trend Direction",
    "trend_confidence": "Trend Confidence",
    "trend_category": "Trend Category",
    "pct_annual_change": "Annual Change (%/yr)",
    "trend_slope": "Annual Change (%/yr)",
    "sen_slope": "Annual Sen Slope",
    "site_type": "Site Type",
    "site_status": "Site Status",
    "filter_ok": "Data Sufficiency",
}


def column_display_label(name: str | None, config: Config) -> str | None:
    """Return a readable axis/legend title for a raw column name.

    Precedence: ``config.labels[name]`` > the role label of the configured column key that
    maps to ``name`` (e.g. ``"Freshwater.Management.Unit.FMU"`` -> ``"FMU"``) > the name with
    ``.``/``_`` separators replaced by spaces when it is a dotted/underscored identifier >
    ``name`` unchanged. Non-column text (already a sentence) passes through untouched.
    """
    if not name or not isinstance(name, str):
        return name
    if name in config.labels:
        return config.labels[name]
    mapped_keys = {key for key, col in config.columns.items() if col == name}
    for key, label in DEFAULT_COLUMN_LABELS.items():
        if key in mapped_keys:
            return label
    if " " not in name and any(sep in name for sep in "._"):
        return " ".join(part for part in name.replace("_", ".").split(".") if part)
    return name


_VALID_DIRECTIONS = {"higher_is_better", "lower_is_better"}


def resolve_indicator_direction(
    indicator: str | None,
    config: Config,
    *,
    override: str | None = None,
    overrides: dict[str, str] | None = None,
    default: str = "lower_is_better",
) -> str:
    """Resolve whether higher or lower values represent improvement for an indicator.

    Precedence:
      1. Explicit ``override`` (``"higher_is_better"`` or ``"lower_is_better"``)
      2. Explicit ``overrides`` mapping (per-call dict)
      3. ``config.indicator_directions`` (exact or case-insensitive lookup)
      4. ``default`` (``"lower_is_better"``)

    Raises:
        ValueError: If the resolved direction is not ``"higher_is_better"`` or
            ``"lower_is_better"``.
    """

    def _validate(val: str) -> str:
        norm = str(val).strip().lower()
        if norm not in _VALID_DIRECTIONS:
            raise ValueError(
                f"Invalid indicator direction '{val}'. Expected one of {sorted(_VALID_DIRECTIONS)}."
            )
        return norm

    if override is not None:
        return _validate(override)

    if indicator is not None:
        key = str(indicator).strip()
        key_lower = key.lower()
        for mapping in (overrides or {}, config.indicator_directions):
            if key in mapping:
                return _validate(mapping[key])
            for m_key, m_val in mapping.items():
                if str(m_key).strip().lower() == key_lower:
                    return _validate(m_val)

    return _validate(default)


def is_lower_better(
    indicator: str | None,
    config: Config,
    *,
    lower_is_better: bool | None = None,
    overrides: dict[str, str] | None = None,
    default: bool = True,
) -> bool:
    """Return True if lower numeric values are better for ``indicator``."""
    if lower_is_better is not None:
        return bool(lower_is_better)
    default_dir = "lower_is_better" if default else "higher_is_better"
    resolved = resolve_indicator_direction(
        indicator,
        config,
        overrides=overrides,
        default=default_dir,
    )
    return resolved == "lower_is_better"
