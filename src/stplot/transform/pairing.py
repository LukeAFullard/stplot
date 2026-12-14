"""Upstream/Downstream site pairing helper for discharge impact plots."""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from stplot.config import Config, ensure_config, resolve_column
from stplot.io.tabular import read_results
from stplot.transform.columns import validate_columns
from stplot.transform.status import STATUS_INSUFFICIENT

_US_PATTERN = re.compile(r"\bu/s\b|\bupstream\b", flags=re.IGNORECASE)
_DS_PATTERN = re.compile(r"\bd/s\b|\bdownstream\b", flags=re.IGNORECASE)


def _extract_discharge_name(site_name: str) -> tuple[str | None, str | None]:
    """Return ``(role, discharge_label)`` if ``site_name`` matches u/s or d/s naming."""
    if _US_PATTERN.search(site_name):
        cleaned = _US_PATTERN.sub("", site_name)
        role = "upstream"
    elif _DS_PATTERN.search(site_name):
        cleaned = _DS_PATTERN.sub("", site_name)
        role = "downstream"
    else:
        return None, None

    # Extract text after "at" (e.g., "Mangaatua at u/s Woodville STP" -> "Woodville STP")
    parts = re.split(r"\bat\b", cleaned, maxsplit=1, flags=re.IGNORECASE)
    label = parts[-1].strip(" -–—")
    label = re.sub(r"\s+", " ", label)
    return role, label or site_name


def pair_upstream_downstream(
    df: pd.DataFrame,
    pairs: pd.DataFrame | str | Path | None = None,
    *,
    site_col: str | None = None,
    value_col: str | None = None,
    grade_col: str | None = None,
    period_col: str | None = None,
    group_col: str | None = None,
    pair_label_col: str = "DischargeSite",
    pair_upstream_col: str = "UpstreamSite",
    pair_downstream_col: str = "DownstreamSite",
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Pair long-format upstream and downstream records into wide comparison format.

    Produces a DataFrame with ``DischargeSite``, ``UpstreamValue``, ``DownstreamValue``,
    and (when available) ``UpstreamGrade``, ``DownstreamGrade``, ``period_col``, and
    ``group_col`` — ready to pass directly to
    :func:`stplot.plots.upstream_downstream_comparison` or
    :func:`stplot.plots.upstream_downstream_timeseries`.

    Args:
        df: Long-format results DataFrame (not mutated).
        pairs: Optional lookup DataFrame or CSV/Excel path specifying explicit pairs via
            ``pair_label_col``, ``pair_upstream_col``, and ``pair_downstream_col`` (plus any
            extra columns such as ``District``). If omitted, pairs are inferred automatically
            from ``u/s`` and ``d/s`` patterns in ``site_col``.
        site_col: Site ID column in ``df`` (defaults to ``config.columns["site_id"]``).
        value_col: Numeric value column in ``df`` (defaults to ``config.columns["state_value"]``).
        grade_col: Optional NOF grade column (defaults to ``config.columns["state_band"]``
            if present).
        period_col: Optional rolling-period column to preserve for time-series pairing.
        group_col: Optional district/FMU column to carry through from ``df`` or ``pairs``.
        pair_label_col: Discharge label column name in ``pairs`` and output.
        pair_upstream_col: Upstream site column name in ``pairs``.
        pair_downstream_col: Downstream site column name in ``pairs``.
        config: Optional Config object, preset name, or path to YAML/TOML config.

    Returns:
        Paired wide DataFrame.
    """
    cfg = ensure_config(config)
    resolved_site = resolve_column(site_col, cfg, "site_id")
    resolved_val = resolve_column(value_col, cfg, "state_value")
    validate_columns(df, [resolved_site, resolved_val], context="pair_upstream_downstream")

    resolved_grade = grade_col if grade_col is not None else cfg.columns.get("state_band")
    has_grade = bool(resolved_grade and resolved_grade in df.columns)
    has_period = bool(period_col and period_col in df.columns)

    key_cols = [period_col] if has_period and period_col else []

    if pairs is not None:
        pairs_df = read_results(pairs) if isinstance(pairs, (str, Path)) else pairs.copy()
        validate_columns(
            pairs_df,
            [pair_label_col, pair_upstream_col, pair_downstream_col],
            context="pair_upstream_downstream(pairs)",
        )
        us_cols = [resolved_site, resolved_val, *key_cols]
        ds_cols = [resolved_site, resolved_val, *key_cols]
        if has_grade and resolved_grade:
            us_cols.append(resolved_grade)
            ds_cols.append(resolved_grade)

        us_sub = df[us_cols].rename(
            columns={
                resolved_site: pair_upstream_col,
                resolved_val: "UpstreamValue",
                **({resolved_grade: "UpstreamGrade"} if has_grade and resolved_grade else {}),
            }
        )
        ds_sub = df[ds_cols].rename(
            columns={
                resolved_site: pair_downstream_col,
                resolved_val: "DownstreamValue",
                **({resolved_grade: "DownstreamGrade"} if has_grade and resolved_grade else {}),
            }
        )

        merged = pairs_df.merge(us_sub, on=pair_upstream_col, how="left")
        merge_keys = [pair_downstream_col, *key_cols]
        merged = merged.merge(ds_sub, on=merge_keys, how="left")
        return merged

    # Automatic pairing via u/s and d/s naming in site_col
    work = df.copy()
    parsed = work[resolved_site].astype(str).map(_extract_discharge_name)
    work["_role"] = [r for r, _ in parsed]
    work[pair_label_col] = [lbl for _, lbl in parsed]
    work = work[work["_role"].notna()].copy()

    us = work[work["_role"] == "upstream"].copy()
    ds = work[work["_role"] == "downstream"].copy()

    join_keys = [pair_label_col, *key_cols]
    us_keep = [*join_keys, resolved_val]
    ds_keep = [*join_keys, resolved_val]
    if has_grade and resolved_grade:
        us_keep.append(resolved_grade)
        ds_keep.append(resolved_grade)
    if group_col and group_col in work.columns:
        us_keep.append(group_col)

    us_renamed = us[us_keep].rename(
        columns={
            resolved_val: "UpstreamValue",
            **({resolved_grade: "UpstreamGrade"} if has_grade and resolved_grade else {}),
        }
    )
    ds_renamed = ds[ds_keep].rename(
        columns={
            resolved_val: "DownstreamValue",
            **({resolved_grade: "DownstreamGrade"} if has_grade and resolved_grade else {}),
        }
    )

    return us_renamed.merge(ds_renamed, on=join_keys, how="outer")


# "River at u/s Name" / "River at ds Name": the role word straight after "at".
_ROLE_SITE = re.compile(
    r"^\s*(?P<river>.+?)\s+at\s+(?P<role>u/s|us|upstream|d/s|ds|downstream)\b\.?\s*(?P<label>.+?)\s*$",
    flags=re.IGNORECASE,
)


def _discharge_key(label: str) -> str:
    """Name of the discharge for matching: case, punctuation and the word STP ignored."""
    words = re.sub(r"[^a-z0-9]+", " ", label.lower()).split()
    return " ".join(w for w in words if w not in {"stp", "the"})


def find_discharge_site_pairs(
    sites: pd.Series | list[str],
) -> pd.DataFrame:
    """Pair sites above and below the same discharge from their names.

    Recognises ``"<river> at u/s <discharge>"`` / ``"<river> at d/s <discharge>"`` (also
    ``us`` / ``ds`` / ``upstream`` / ``downstream``), e.g. "Manawatu at u/s PNCC STP" and
    "Manawatu at d/s PNCC STP". Discharge names are compared ignoring case, punctuation
    and the word "STP" ("Riverlands STP" = "Riverlands"); when several sites share a
    discharge name, the river name decides. Sites without a partner are left out.

    Returns:
        DataFrame with ``Discharge``, ``River``, ``UpstreamSite`` and ``DownstreamSite``.
    """
    rows = []
    for name in pd.unique(pd.Series(list(sites), dtype=object).dropna().astype(str)):
        m = _ROLE_SITE.match(name)
        if not m:
            continue
        role = "up" if m["role"].lower() in {"u/s", "us", "upstream"} else "down"
        rows.append(
            {
                "site": name,
                "role": role,
                "river": " ".join(m["river"].split()),
                "label": " ".join(m["label"].split()),
                "key": _discharge_key(m["label"]),
            }
        )
    out_cols = ["Discharge", "River", "UpstreamSite", "DownstreamSite"]
    if not rows:
        return pd.DataFrame(columns=out_cols)
    parsed = pd.DataFrame(rows)
    pairs = []
    for _, grp in parsed.groupby("key", sort=False):
        ups, downs = grp[grp.role == "up"], grp[grp.role == "down"]
        if ups.empty or downs.empty:
            continue
        if len(ups) == 1 and len(downs) == 1:
            matches = [(ups.iloc[0], downs.iloc[0])]
        else:  # several rivers share the discharge name: pair within a river
            matches = [
                (u, d)
                for _, u in ups.iterrows()
                for _, d in downs.iterrows()
                if u["river"].lower() == d["river"].lower()
            ]
        for u, d in matches:
            label = d["label"] if len(d["label"]) >= len(u["label"]) else u["label"]
            pairs.append(
                {
                    "Discharge": label,
                    "River": d["river"],
                    "UpstreamSite": u["site"],
                    "DownstreamSite": d["site"],
                }
            )
    return pd.DataFrame(pairs, columns=out_cols)


# Column names accepted by read_discharge_pairs (compared ignoring case, spaces, "_", ".").
_PAIR_TABLE_NAMES = {
    "UpstreamSite": ("upstreamsite", "upstream", "us", "u/s", "above", "abovesite"),
    "DownstreamSite": ("downstreamsite", "downstream", "ds", "d/s", "below", "belowsite"),
    "Discharge": ("discharge", "dischargename", "stpname", "stp", "name"),
    "River": ("river", "rivername"),
    "ConsentSite": ("stpsitename", "consentsite", "dischargesite", "consentsitename"),
}


def _norm_col(name: object) -> str:
    return re.sub(r"[\s_.\-]+", "", str(name).lower())


def read_discharge_pairs(
    source: pd.DataFrame | str | Path,
    *,
    sheet_name: str | int = 0,
) -> pd.DataFrame:
    """Sites above and below each discharge from a pairing table (e.g. an STP pairing sheet).

    Use this when site names don't follow the "<river> at u/s <discharge>" pattern that
    :func:`find_discharge_site_pairs` relies on (e.g. "Hautapu at Papakai Road Bridge"
    above Taihape STP), or when one site is below one discharge and above the next.

    Columns are found by name, ignoring case, spaces and punctuation: the upstream site
    (``upstream`` / ``UpstreamSite`` / ``u/s``), the downstream site (``downstream`` /
    ``DownstreamSite`` / ``d/s``), and optionally the discharge name (``STP name`` /
    ``Discharge``), the river (``River``) and the discharge's site in the consent results
    (``STP sitename`` / ``Consent site``). Without a discharge name, the text after
    "d/s" in the downstream site name is used (else the site name); without a river, the
    text before " at ".

    Args:
        source: The pairing table, or a CSV / Excel / Parquet file holding it.
        sheet_name: Worksheet to read from an Excel file.

    Returns:
        DataFrame with ``Discharge``, ``River``, ``UpstreamSite``, ``DownstreamSite`` (and
        ``ConsentSite`` when given), ready for ``pair_discharge_sites(pairs=...)``.
    """
    table = (
        source.copy()
        if isinstance(source, pd.DataFrame)
        else read_results(source, sheet_name=sheet_name)
    )
    found: dict[str, str] = {}
    for col in table.columns:
        key = _norm_col(col)
        for out_name, names in _PAIR_TABLE_NAMES.items():
            if out_name not in found and key in {_norm_col(n) for n in names}:
                found[out_name] = col
    missing = [c for c in ("UpstreamSite", "DownstreamSite") if c not in found]
    if missing:
        raise ValueError(
            f"read_discharge_pairs: no column for {missing} (looked for e.g. 'upstream' / "
            f"'downstream'); columns are {list(table.columns)}."
        )
    out = pd.DataFrame({k: table[v] for k, v in found.items()})
    for col in out.columns:
        out[col] = out[col].map(lambda v: "" if pd.isna(v) else " ".join(str(v).split()))
    out = out[(out["UpstreamSite"] != "") & (out["DownstreamSite"] != "")]

    def _from_name(site: str, part: str) -> str:
        m = _ROLE_SITE.match(site)
        if m:
            return " ".join(m[part].split())
        if part == "river" and re.search(r"\s+at\s+", site, flags=re.IGNORECASE):
            return re.split(r"\s+at\s+", site, maxsplit=1, flags=re.IGNORECASE)[0].strip()
        return site if part == "label" else ""

    if "Discharge" not in out.columns:
        out["Discharge"] = ""
    blank = out["Discharge"] == ""
    out.loc[blank, "Discharge"] = out.loc[blank, "DownstreamSite"].map(
        lambda s_: _from_name(s_, "label")
    )
    if "River" not in out.columns:
        out["River"] = ""
    blank = out["River"] == ""
    out.loc[blank, "River"] = out.loc[blank, "DownstreamSite"].map(
        lambda s_: _from_name(s_, "river")
    )
    cols = ["Discharge", "River", "UpstreamSite", "DownstreamSite"]
    if "ConsentSite" in out.columns:
        cols.append("ConsentSite")
    return out[cols].drop_duplicates(["UpstreamSite", "DownstreamSite"]).reset_index(drop=True)


PAIR_EFFECTS = (
    "Not met below only",
    "Not met above and below",
    "Not met above only",
    "Met above and below",
    "Not compared",
)


def pair_discharge_sites(
    df: pd.DataFrame,
    *,
    pairs: pd.DataFrame | None = None,
    site_col: str | None = None,
    attribute_col: str | None = None,
    label_col: str | None = None,
    value_col: str | None = None,
    criteria_col: str | None = None,
    result_col: str | None = None,
    filter_col: str | None = None,
    count_statuses: list[str] | tuple[str, ...] | str | None = None,
    flow_limited: str | None = None,
    config: str | Path | Config | None = None,
) -> pd.DataFrame:
    """Results above and below each discharge, side by side for every criterion.

    One Plan state results include sites upstream and downstream of wastewater
    treatment plants and industrial discharges ("Manawatu at u/s PNCC STP" /
    "... d/s PNCC STP"). This pairs them (from their names with
    :func:`find_discharge_site_pairs`, or from ``pairs`` with ``UpstreamSite`` /
    ``DownstreamSite`` and optional ``Discharge`` columns) and lines up each criterion
    measured at both. Filter to one period first.

    Required columns (config keys): ``site_col`` (``"site_id"``), ``attribute_col``
    (``"attribute"``), ``result_col`` (``"state_band"``); ``label_col``
    (``"attribute_label"``), ``value_col`` (``"state_value"``), ``criteria_col``
    (``"criteria_value"``) and ``filter_col`` (``"filter_ok"``) are used when present.

    Returns:
        One row per discharge × criterion: ``Discharge``, ``River``, ``UpstreamSite``,
        ``DownstreamSite``, ``Criterion`` (code), ``Label``, ``UpstreamValue``,
        ``DownstreamValue``, ``Limit``, ``Upstream`` / ``Downstream`` ("Met",
        "Not met", "Not counted" or "No result"), ``Effect`` (one of
        :data:`PAIR_EFFECTS`), ``UpstreamStatus`` / ``DownstreamStatus`` (Final /
        Interim / Insufficient after the flow rule), ``UpstreamPass`` /
        ``DownstreamPass`` (the reported pass flag, counted or not) and ``BelowPasses``
        (True where results below the limit pass; from ``"below_passes"``).
    """
    from stplot.transform.compliance import _with_status

    cfg = ensure_config(config)
    r_site = resolve_column(site_col, cfg, "site_id")
    r_attr = resolve_column(attribute_col, cfg, "attribute")
    r_res = resolve_column(result_col, cfg, "state_band")
    validate_columns(df, [r_site, r_attr, r_res], context="pair_discharge_sites")
    r_lab = label_col or cfg.columns.get("attribute_label")
    r_val = value_col or cfg.columns.get("state_value")
    r_crit = criteria_col or cfg.columns.get("criteria_value")
    per = cfg.columns.get("period")
    if per in df.columns and df[per].nunique() > 1:
        raise ValueError(
            "pair_discharge_sites: the data has several periods; filter to one period first."
        )
    if pairs is None:
        pairs = find_discharge_site_pairs(df[r_site])
    else:
        validate_columns(pairs, ["UpstreamSite", "DownstreamSite"], context="pairs")
        pairs = pairs.copy()
        if "Discharge" not in pairs.columns:
            pairs["Discharge"] = pairs["DownstreamSite"]
        if "River" not in pairs.columns:
            pairs["River"] = ""
    cols = [
        "Discharge",
        "River",
        "UpstreamSite",
        "DownstreamSite",
        "Criterion",
        "Label",
        "UpstreamValue",
        "DownstreamValue",
        "Limit",
        "Upstream",
        "Downstream",
        "Effect",
        "UpstreamStatus",
        "DownstreamStatus",
        "UpstreamPass",
        "DownstreamPass",
        "BelowPasses",
    ]
    if pairs.empty:
        return pd.DataFrame(columns=cols)

    work = _with_status(
        df, r_res, filter_col, cfg, count_statuses=count_statuses, flow_limited=flow_limited
    )

    def _side(row: pd.Series) -> str:
        if row["_pass"] is pd.NA or pd.isna(row["_pass"]):
            return "No result"
        if not row["_counted"]:
            return "Not counted"
        return "Met" if row["_pass"] is True else "Not met"

    work["_side"] = work.apply(_side, axis=1)
    keep = [r_site, r_attr, "_side", "_status", "_pass"]
    extra = {"_status": "Status", "_pass": "Pass"}
    r_below = cfg.columns.get("below_passes")
    for col, name in (
        (r_lab, "Label"),
        (r_val, "Value"),
        (r_crit, "Limit"),
        (r_below, "BelowPasses"),
    ):
        if col and col in work.columns:
            keep.append(col)
            extra[col] = name
    side = work[keep].rename(columns={r_attr: "Criterion", **extra})
    side = side.drop_duplicates([r_site, "Criterion"])
    up = side.rename(
        columns={
            r_site: "UpstreamSite",
            "_side": "Upstream",
            "Value": "UpstreamValue",
            "Status": "UpstreamStatus",
            "Pass": "UpstreamPass",
        }
    ).drop(columns=[c for c in ("Limit", "BelowPasses") if c in side.columns])
    down = side.rename(
        columns={
            r_site: "DownstreamSite",
            "_side": "Downstream",
            "Value": "DownstreamValue",
            "Status": "DownstreamStatus",
            "Pass": "DownstreamPass",
        }
    )
    if "Label" in up.columns:
        up = up.drop(columns="Label")
    out = pairs.merge(down, on="DownstreamSite", how="inner").merge(
        up, on=["UpstreamSite", "Criterion"], how="left"
    )
    out["Upstream"] = out["Upstream"].fillna("No result")
    out["UpstreamStatus"] = out["UpstreamStatus"].fillna(STATUS_INSUFFICIENT)
    if "Label" not in out.columns:
        out["Label"] = out["Criterion"]
    out["Label"] = out["Label"].fillna(out["Criterion"]).map(lambda v: " ".join(str(v).split()))
    for c in ("UpstreamValue", "DownstreamValue", "Limit", "BelowPasses"):
        if c not in out.columns:
            out[c] = pd.NA
    for c in ("UpstreamPass", "DownstreamPass"):
        out[c] = out[c].astype(object).where(out[c].notna(), pd.NA)

    def _effect(u: str, d: str) -> str:
        if u not in {"Met", "Not met"} or d not in {"Met", "Not met"}:
            return "Not compared"
        if d == "Not met":
            return "Not met above and below" if u == "Not met" else "Not met below only"
        return "Not met above only" if u == "Not met" else "Met above and below"

    out["Effect"] = [_effect(u, d) for u, d in zip(out["Upstream"], out["Downstream"], strict=True)]
    return out[cols].reset_index(drop=True)
