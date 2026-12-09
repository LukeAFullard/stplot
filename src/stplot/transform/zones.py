"""Management zone assignment and site grouping helpers."""

from __future__ import annotations

import unicodedata
import warnings
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Literal

import pandas as pd

from stplot.config import Config, ensure_config, resolve_column
from stplot.io.spatial import read_spatial
from stplot.io.tabular import read_results
from stplot.transform.columns import validate_columns
from stplot.transform.status import counts_results


def assign_zones(
    df: pd.DataFrame,
    lookup: pd.DataFrame | str | Path,
    *,
    site_col: str | None = None,
    zone_col: str | None = None,
    lookup_site_col: str | None = None,
    lookup_zone_col: str | None = None,
    unmatched: str = "Unassigned",
    on_missing: Literal["keep", "warn", "raise"] = "keep",
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Assign sites in ``df`` to management zones using a lookup table.

    Args:
        df: Results DataFrame containing a site identifier column (not mutated).
        lookup: Lookup DataFrame or path to a tabular file mapping sites to zones.
        site_col: Site ID column in ``df``. Defaults to ``config.columns["site_id"]``.
        zone_col: Output zone column name in the returned DataFrame. Defaults to
            ``config.columns["zone"]``.
        lookup_site_col: Site ID column in ``lookup``. Defaults to ``site_col``.
        lookup_zone_col: Zone column in ``lookup``. Defaults to ``zone_col``.
        unmatched: Label assigned to sites not found in ``lookup`` when
            ``on_missing`` is ``"keep"`` or ``"warn"``.
        on_missing: Behavior when sites in ``df`` have no match in ``lookup``:
            - ``"keep"``: Fill unmatched records with ``unmatched``.
            - ``"warn"``: Emit a ``UserWarning`` and fill with ``unmatched``.
            - ``"raise"``: Raise a ``ValueError`` listing the unmatched site IDs.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Copy of ``df`` with the ``zone_col`` column populated.

    Raises:
        KeyError: If required site or zone columns are missing.
        ValueError: If ``on_missing="raise"`` and unmatched sites are found, or if
            ``on_missing`` is invalid.
    """
    if on_missing not in {"keep", "warn", "raise"}:
        raise ValueError(
            f"Invalid on_missing='{on_missing}'. Expected one of: 'keep', 'warn', 'raise'."
        )

    cfg = ensure_config(config)
    df_site = resolve_column(site_col, cfg, "site_id")
    out_zone = resolve_column(zone_col, cfg, "zone")
    lk_site = lookup_site_col if lookup_site_col is not None else df_site
    lk_zone = lookup_zone_col if lookup_zone_col is not None else out_zone

    lookup_df = read_results(lookup) if isinstance(lookup, (str, Path)) else lookup

    validate_columns(df, [df_site], context="assign_zones(df)")
    validate_columns(lookup_df, [lk_site, lk_zone], context="assign_zones(lookup)")

    zone_map = (
        lookup_df[[lk_site, lk_zone]]
        .drop_duplicates(subset=[lk_site], keep="first")
        .set_index(lk_site)[lk_zone]
    )

    out = df.copy()
    mapped = out[df_site].map(zone_map)
    missing_mask = mapped.isna()

    if missing_mask.any():
        missing_sites = sorted(out.loc[missing_mask, df_site].dropna().astype(str).unique())
        msg = (
            f"{int(missing_mask.sum())} row(s) across {len(missing_sites)} site(s) "
            f"were not matched in zone lookup: {missing_sites[:10]}"
        )
        if on_missing == "raise":
            raise ValueError(msg)
        if on_missing == "warn":
            warnings.warn(msg, UserWarning, stacklevel=2)
        mapped = mapped.fillna(unmatched)

    out[out_zone] = mapped
    return out


@counts_results
def summarise_by_group(
    df: pd.DataFrame,
    *,
    group_col: str | None = None,
    category_col: str | None = None,
    group_key: str = "zone",
    category_key: str = "state_band",
    normalize: bool = False,
    dropna: bool = True,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Compute counts or proportions of a category column within each group.

    Args:
        df: Input DataFrame (not mutated).
        group_col: Grouping column name. Defaults to ``config.columns[group_key]``.
        category_col: Category column name. Defaults to ``config.columns[category_key]``.
        group_key: Config column key used when ``group_col`` is None.
        category_key: Config column key used when ``category_col`` is None.
        normalize: If True, return row-wise percentages (0–100) instead of raw counts.
        dropna: Whether to exclude NA values from the cross-tabulation.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        DataFrame indexed by ``group_col`` with columns for each category in ``category_col``.
    """
    cfg = ensure_config(config)
    g_col = resolve_column(group_col, cfg, group_key)
    c_col = resolve_column(category_col, cfg, category_key)
    validate_columns(df, [g_col, c_col], context="summarise_by_group")

    table = pd.crosstab(
        df[g_col],
        df[c_col],
        dropna=dropna,
    )
    if normalize:
        row_totals = table.sum(axis=1).replace(0, pd.NA)
        table = table.div(row_totals, axis=0).mul(100.0).fillna(0.0)
    from stplot.transform.ordering import infer_order_kind, reorder_index

    kind = infer_order_kind(g_col, cfg) or "groups"
    return reorder_index(table, col=g_col, kind=kind, data=df, config=cfg)


def override_site_zones(
    df: pd.DataFrame,
    overrides: dict[str, str] | pd.DataFrame | str | Path,
    *,
    site_col: str | None = None,
    zone_col: str | None = None,
    override_site_col: str | None = None,
    override_zone_col: str | None = None,
    on_unknown: Literal["ignore", "warn", "raise"] = "warn",
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Manually assign or correct management zone/FMU values for specific sites.

    Useful when site coordinates fall slightly outside a polygon boundary (e.g., coastal
    sites or estuaries) or just across a watershed divide into the neighbouring FMU.

    Args:
        df: Input results DataFrame (not mutated).
        overrides: Either:
            - A ``dict`` mapping ``{site_id: zone_name}``,
            - A ``DataFrame`` containing site and zone columns, or
            - A path (``str`` or ``Path``) to a CSV/Excel override lookup file.
        site_col: Site ID column in ``df``. Defaults to ``config.columns["site_id"]``.
        zone_col: Target zone/FMU column in ``df`` (created if absent). Defaults to
            ``config.columns["zone"]``.
        override_site_col: Site column in ``overrides`` table (defaults to ``site_col``).
        override_zone_col: Zone column in ``overrides`` table (defaults to ``zone_col``).
        on_unknown: Behavior if an override key does not appear in ``df[site_col]``:
            ``"ignore"``, ``"warn"`` (default), or ``"raise"``.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Copy of ``df`` with manual zone overrides applied.
    """
    if on_unknown not in {"ignore", "warn", "raise"}:
        raise ValueError(
            f"Invalid on_unknown='{on_unknown}'. Expected one of: 'ignore', 'warn', 'raise'."
        )

    cfg = ensure_config(config)
    df_site = resolve_column(site_col, cfg, "site_id")
    out_zone = resolve_column(zone_col, cfg, "zone")
    validate_columns(df, [df_site], context="override_site_zones(df)")

    if isinstance(overrides, dict):
        override_map = {str(k): v for k, v in overrides.items()}
    else:
        ov_df = read_results(overrides) if isinstance(overrides, (str, Path)) else overrides
        ov_site = override_site_col if override_site_col is not None else df_site
        ov_zone = override_zone_col if override_zone_col is not None else out_zone
        validate_columns(ov_df, [ov_site, ov_zone], context="override_site_zones(overrides)")
        dedup = ov_df[[ov_site, ov_zone]].drop_duplicates(subset=[ov_site], keep="last")
        override_map = dict(zip(dedup[ov_site].astype(str), dedup[ov_zone], strict=True))

    out = df.copy()
    if out_zone not in out.columns:
        out[out_zone] = pd.NA

    present_sites = set(out[df_site].dropna().astype(str).unique())
    unknown = sorted(k for k in override_map if k not in present_sites)
    if unknown:
        msg = f"Manual zone override(s) referenced site(s) not found in df: {unknown[:10]}"
        if on_unknown == "raise":
            raise ValueError(msg)
        if on_unknown == "warn":
            warnings.warn(msg, UserWarning, stacklevel=2)

    site_str = out[df_site].astype(str)
    for site_key, target_zone in override_map.items():
        mask = site_str == site_key
        if mask.any():
            out.loc[mask, out_zone] = target_zone

    return out


# Attribute names that usually hold a zone / FMU name, in priority order (case-insensitive).
_ZONE_NAME_HINTS = (
    "fmu",
    "fmu_name",
    "fmuname",
    "name",
    "zone",
    "zone_name",
    "subzone",
    "subzone_name",
    "label",
)


def guess_zone_name_column(polygons: Any, config: str | Path | Config | None = None) -> str:
    """Return the polygon attribute that most likely holds the zone / FMU name.

    Order: ``config.columns["boundary_name"]`` when the polygons have it, then a column
    called ``FMU`` / ``Name`` / ``Zone`` / ... (any case), then the first text column
    whose name contains "fmu", "zone" or "name", then the first text column with one
    distinct value per polygon.

    Raises:
        ValueError: If the polygons have no text attribute.
    """
    cfg = ensure_config(config)
    geom = getattr(polygons, "_geometry_column_name", None) or "geometry"
    cols = [c for c in polygons.columns if c not in (geom, "geometry")]
    text = [
        c
        for c in cols
        if pd.api.types.is_object_dtype(polygons[c]) or pd.api.types.is_string_dtype(polygons[c])
    ]
    configured = cfg.columns.get("boundary_name")
    if configured and configured in cols:
        return configured
    lower = {str(c).lower(): c for c in text}
    for hint in _ZONE_NAME_HINTS:
        if hint in lower:
            return lower[hint]
    for c in text:
        if any(h in str(c).lower() for h in ("fmu", "zone", "name")):
            return c
    for c in text:
        if polygons[c].nunique() == len(polygons):
            return c
    if text:
        return text[0]
    raise ValueError(
        "guess_zone_name_column: the polygons have no text attribute to use as the zone "
        f"name (columns: {cols}). Pass polygon_zone_col=."
    )


MATCH_INSIDE = "inside"
MATCH_NEAREST = "nearest"
MATCH_OVERRIDE = "override"
MATCH_NO_COORDS = "no coordinates"
MATCH_OUTSIDE = "outside"
MATCH_SKIPPED = "not matched (site type)"


def assign_zones_spatial(
    df: pd.DataFrame,
    polygons: Any,
    *,
    polygon_zone_col: str | None = None,
    x_col: str | None = None,
    y_col: str | None = None,
    crs: str | int | None = None,
    site_col: str | None = None,
    zone_col: str | None = None,
    predicate: str = "intersects",
    nearest_max_distance: float | None = None,
    manual_overrides: dict[str, str] | pd.DataFrame | str | Path | None = None,
    site_types: str | list[str] | tuple[str, ...] | None = None,
    keep_existing: bool = False,
    original_col: str | None = None,
    match_col: str | None = None,
    unmatched: str = "Unassigned",
    on_missing: Literal["keep", "warn", "raise"] = "keep",
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Assign sites in ``df`` to management zones/FMUs via spatial join against polygons.

    Use it to give every site the zone / FMU name from a supplied boundary layer
    (shapefile, GeoPackage, GeoJSON or web service), e.g. to replace old FMU names in a
    results file with the current ones. Supports optional nearest-polygon snapping
    (``nearest_max_distance``, in CRS units such as metres in ``EPSG:2193``) for
    coastal/boundary-edge sites, plus optional ``manual_overrides`` for sites whose
    coordinates fall in the wrong polygon.

    Required columns (config keys): ``x_col`` (``"x"``), ``y_col`` (``"y"``); writes
    ``zone_col`` (``"zone"``). ``site_type`` is used with ``site_types``.

    Args:
        df: Results DataFrame with coordinate columns (not mutated).
        polygons: ``GeoDataFrame``, local vector file path, REST GeoJSON URL, or named key
            in ``config.spatial_sources`` (e.g., ``"horizons_fmu"``).
        polygon_zone_col: Attribute column in ``polygons`` containing the zone/FMU name
            (default: ``config.columns["boundary_name"]``, else guessed with
            :func:`guess_zone_name_column`).
        x_col: Easting/longitude column in ``df`` (defaults to ``config.columns["x"]``).
        y_col: Northing/latitude column in ``df`` (defaults to ``config.columns["y"]``).
        crs: CRS of ``x_col``/``y_col`` (defaults to ``config.columns["crs"]`` or ``"EPSG:2193"``).
        site_col: Site ID column used for ``manual_overrides`` and warning messages.
        zone_col: Output zone column name (defaults to ``config.columns["zone"]``).
        predicate: Spatial predicate passed to ``geopandas.sjoin`` (default ``"intersects"``).
        nearest_max_distance: Optional maximum distance (in CRS units, e.g., metres in
            ``EPSG:2193``) to snap unmatched points to the nearest polygon.
        manual_overrides: Optional manual site-to-zone overrides applied after the spatial
            join (see :func:`override_site_zones`).
        site_types: Only match rows of these site types (``config.columns["site_type"]``);
            other rows keep their current ``zone_col`` value (e.g. leave beach sites
            with "No FMU"). Default: every row.
        keep_existing: Rows that cannot be matched (no coordinates, outside every
            polygon) keep their current ``zone_col`` value instead of ``unmatched``. Where
            every matched site with that value moved to one polygon name (an old name for
            the same FMU, e.g. "Manawatu" -> "Manawatū"), the new name is used.
        original_col: Also keep the previous ``zone_col`` values in this column.
        match_col: Also write how each row was matched to this column: ``"inside"``,
            ``"nearest"``, ``"override"``, ``"no coordinates"``, ``"outside"`` or
            ``"not matched (site type)"``.
        unmatched: Label assigned to remaining unmatched sites when ``on_missing`` is
            ``"keep"`` or ``"warn"``.
        on_missing: Behavior for unmatched sites: ``"keep"``, ``"warn"``, or ``"raise"``.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Copy of ``df`` with ``zone_col`` populated (plus ``original_col`` / ``match_col``).
    """
    if on_missing not in {"keep", "warn", "raise"}:
        raise ValueError(
            f"Invalid on_missing='{on_missing}'. Expected one of: 'keep', 'warn', 'raise'."
        )

    try:
        import geopandas as gpd
    except ImportError as exc:
        raise ImportError(
            'Spatial zone assignment requires geopandas. Install with: pip install "stplot[geo]"'
        ) from exc

    cfg = ensure_config(config)
    resolved_x = resolve_column(x_col, cfg, "x")
    resolved_y = resolve_column(y_col, cfg, "y")
    resolved_zone = resolve_column(zone_col, cfg, "zone")
    resolved_crs = crs if crs is not None else cfg.columns.get("crs", "EPSG:2193")

    validate_columns(df, [resolved_x, resolved_y], context="assign_zones_spatial(df)")

    poly_gdf = (
        read_spatial(polygons, crs=resolved_crs, config=cfg)
        if isinstance(polygons, (str, Path))
        else polygons.to_crs(resolved_crs)
        if getattr(polygons, "crs", None) is not None
        else polygons.set_crs(resolved_crs)
    )
    if polygon_zone_col is None:
        polygon_zone_col = guess_zone_name_column(poly_gdf, cfg)
    validate_columns(poly_gdf, [polygon_zone_col], context="assign_zones_spatial(polygons)")

    out = df.copy()
    previous = out[resolved_zone].copy() if resolved_zone in out.columns else None
    if original_col:
        out[original_col] = previous if previous is not None else pd.NA

    eligible = pd.Series(True, index=out.index)
    if site_types is not None:
        wanted = [site_types] if isinstance(site_types, str) else list(site_types)
        keys = {str(w).strip().lower() for w in wanted if str(w).strip()}
        type_col = cfg.columns.get("site_type", "")
        if keys and "all" not in keys:
            if type_col not in out.columns:
                raise ValueError(
                    f"assign_zones_spatial: site_types={wanted} needs a site-type column; "
                    f"{type_col!r} is not in the data."
                )
            eligible = out[type_col].astype(str).str.strip().str.lower().isin(keys)

    x_num = pd.to_numeric(out[resolved_x], errors="coerce")
    y_num = pd.to_numeric(out[resolved_y], errors="coerce")
    valid_coords = x_num.notna() & y_num.notna() & eligible
    assigned = pd.Series(pd.NA, index=out.index, dtype="object")
    method = pd.Series(MATCH_OUTSIDE, index=out.index, dtype="object")
    method[eligible & ~valid_coords] = MATCH_NO_COORDS
    method[~eligible] = MATCH_SKIPPED

    if valid_coords.any():
        pts = gpd.GeoDataFrame(
            {"_row_id": out.index[valid_coords]},
            geometry=gpd.points_from_xy(x_num[valid_coords], y_num[valid_coords]),
            crs=resolved_crs,
        )
        poly_subset = poly_gdf[[polygon_zone_col, "geometry"]].copy()
        joined = gpd.sjoin(pts, poly_subset, how="left", predicate=predicate)
        joined = joined.drop_duplicates(subset=["_row_id"], keep="first")
        assigned.loc[joined["_row_id"].to_numpy()] = joined[polygon_zone_col].to_numpy()
        method[assigned.notna()] = MATCH_INSIDE

        # Optional nearest-polygon fallback for points slightly outside boundaries
        if nearest_max_distance is not None:
            still_missing_ids = assigned.loc[out.index[valid_coords]].isna()
            unmatched_idx = still_missing_ids[still_missing_ids].index
            if len(unmatched_idx) > 0:
                rem_pts = pts[pts["_row_id"].isin(unmatched_idx)]
                nearest = gpd.sjoin_nearest(
                    rem_pts,
                    poly_subset,
                    how="left",
                    max_distance=nearest_max_distance,
                )
                nearest = nearest.drop_duplicates(subset=["_row_id"], keep="first")
                nearest = nearest[nearest[polygon_zone_col].notna()]
                ids = nearest["_row_id"].to_numpy()
                assigned.loc[ids] = nearest[polygon_zone_col].to_numpy()
                method.loc[ids] = MATCH_NEAREST

    if previous is not None:
        assigned[~eligible] = previous[~eligible]
    out[resolved_zone] = assigned

    # Apply manual site overrides before checking remaining unmatched rows
    if manual_overrides is not None:
        before = out[resolved_zone].copy()
        out = override_site_zones(
            out,
            manual_overrides,
            site_col=site_col,
            zone_col=resolved_zone,
            config=cfg,
        )
        now = out[resolved_zone]
        changed = now.notna() & (before.isna() | (now.astype(str) != before.astype(str)))
        method[changed] = MATCH_OVERRIDE

    missing_mask = out[resolved_zone].isna() & eligible
    if keep_existing and previous is not None:
        fill = missing_mask & previous.notna()
        # Old names that the matched sites all moved to one new name (e.g. "Horowhenua"
        # -> "Waiopehu") are translated; names that split between zones are kept.
        matched = method.isin([MATCH_INSIDE, MATCH_NEAREST]) & previous.notna()
        pairs = pd.DataFrame(
            {"old": previous[matched].astype(str), "new": out.loc[matched, resolved_zone]}
        )
        targets = pairs.groupby("old")["new"].agg(lambda v: set(v.astype(str)))
        rename = {old: next(iter(new)) for old, new in targets.items() if len(new) == 1}
        out.loc[fill, resolved_zone] = previous[fill].map(lambda v: rename.get(str(v), v))
        missing_mask &= ~fill
    if missing_mask.any():
        resolved_site = site_col if site_col is not None else cfg.columns.get("site_id")
        if resolved_site and resolved_site in out.columns:
            missing_desc = sorted(
                out.loc[missing_mask, resolved_site].dropna().astype(str).unique()
            )
        else:
            missing_desc = [str(i) for i in out.index[missing_mask][:10]]
        msg = (
            f"{int(missing_mask.sum())} row(s) were not matched to any polygon in "
            f"assign_zones_spatial: {missing_desc[:10]}"
        )
        if on_missing == "raise":
            raise ValueError(msg)
        if on_missing == "warn":
            warnings.warn(msg, UserWarning, stacklevel=2)
        out.loc[missing_mask, resolved_zone] = unmatched

    if match_col:
        out[match_col] = method
    return out


def summarise_zone_changes(
    df: pd.DataFrame,
    *,
    before_col: str,
    after_col: str | None = None,
    site_col: str | None = None,
    match_col: str | None = None,
    changed_only: bool = False,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """One row per site: its zone / FMU before and after re-assignment.

    Pairs with :func:`assign_zones_spatial` (``original_col=`` / ``match_col=``) to check
    and record which sites moved (e.g. old FMU names replaced from a boundary layer).

    Required columns (config keys): ``site_col`` (``"site_id"``), ``after_col``
    (``"zone"``) and ``before_col``; ``match_col`` is used when given.

    Returns:
        DataFrame with the site, ``Before``, ``After``, ``Changed`` (bool), ``How``
        (when ``match_col`` is given) and ``Rows``, sorted by ``After`` then site.
    """
    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "site_id")
    r_after = resolve_column(after_col, cfg, "zone")
    need = [r_site, before_col, r_after] + ([match_col] if match_col else [])
    validate_columns(df, need, context="summarise_zone_changes")
    agg: dict[str, Any] = {
        "Before": (before_col, "first"),
        "After": (r_after, "first"),
        "Rows": (r_after, "size"),
    }
    if match_col:
        agg["How"] = (match_col, "first")
    table = df.groupby(r_site, dropna=False).agg(**agg).reset_index()

    def _txt(v: Any) -> str:
        return "" if pd.isna(v) else " ".join(str(v).split())

    table["Changed"] = table["Before"].map(_txt) != table["After"].map(_txt)
    cols = [r_site, "Before", "After", "Changed"] + (["How"] if match_col else []) + ["Rows"]
    table = table[cols].sort_values(["After", r_site], key=lambda s: s.astype(str).str.lower())
    if changed_only:
        table = table[table["Changed"]]
    return table.reset_index(drop=True)


#: Values of ``area`` that mean "keep every FMU" in :func:`select_area`.
WHOLE_REGION_ALIASES = ("whole region", "region", "all", "(all)", "")


def _area_key(value: Any) -> str:
    """Case-, whitespace- and macron-insensitive key, so "Manawatū" matches "Manawatu"."""
    text = unicodedata.normalize("NFKD", " ".join(str(value).split()))
    return "".join(ch for ch in text if not unicodedata.combining(ch)).casefold()


def select_area(
    df: pd.DataFrame,
    area: str | Sequence[str] | None = None,
    *,
    zone_col: str | None = None,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Limit results to one FMU / zone (or several), or keep the whole region.

    Lets any chart or table be drawn for the whole region or for a single FMU from the
    same data. Matching ignores case, extra spaces and macrons, so it also selects
    boundary polygons (a ``GeoDataFrame`` with ``zone_col`` set to the polygon name
    field) for the same FMU.

    Required columns (config keys): ``zone_col`` (``"zone"``), unless ``area`` means the
    whole region.

    Args:
        df: Results (or polygons) to filter.
        area: FMU / zone name, a list of names, or ``None`` / ``"Whole region"`` for
            every row.
        zone_col: Column holding the FMU / zone name.
        config: Config object or path.

    Returns:
        A filtered copy of ``df`` (same type, e.g. a ``GeoDataFrame`` stays one).

    Raises:
        KeyError: ``zone_col`` is missing.
        ValueError: No row belongs to ``area``.
    """
    wanted = [area] if isinstance(area, str) or area is None else list(area)
    wanted = [a for a in wanted if a is not None and _area_key(a) not in WHOLE_REGION_ALIASES]
    if not wanted:
        return df.copy()
    cfg = ensure_config(config)
    col = resolve_column(zone_col, cfg, "zone")
    validate_columns(df, [col], context="select_area")
    keys = {_area_key(a) for a in wanted}
    mask = df[col].map(lambda v: pd.notna(v) and _area_key(v) in keys).astype(bool)
    if not mask.any():
        have = sorted(df[col].dropna().astype(str).unique())
        raise ValueError(f"select_area: no rows with {col!r} in {wanted}. Available: {have[:20]}")
    return df.loc[mask].copy()
