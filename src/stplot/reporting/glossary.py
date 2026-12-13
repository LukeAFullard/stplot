"""Glossary of terms and abbreviations for the One Plan water quality report."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping

import pandas as pd

# (term, meaning, pattern): a term with a pattern is listed only when the pattern is
# found in the report's criterion, variable and site names (case-insensitive); terms
# without one describe the report itself and are always listed.
ONE_PLAN_GLOSSARY: tuple[tuple[str, str, str | None], ...] = (
    (
        "One Plan",
        "Horizons Regional Council's combined Regional Policy Statement and Regional Plan, "
        "which sets the water quality targets assessed in this report.",
        None,
    ),
    (
        "Schedule E",
        "The One Plan schedule of surface water quality targets for each water management subzone.",
        None,
    ),
    (
        "Water management subzone",
        "One of the areas the region's rivers and catchments are divided into in the One "
        "Plan. Each has its own Schedule E targets, so limits can differ between sites.",
        None,
    ),
    (
        "FMU",
        "Freshwater Management Unit: an area used to set and report freshwater objectives "
        "under the National Policy Statement for Freshwater Management (NPS-FM).",
        None,
    ),
    (
        "SoE site",
        "State of Environment site: a long-term monitoring site that represents the general "
        "state of a river.",
        None,
    ),
    (
        "Impact site",
        "A river monitoring site that measures the effect of an activity, usually a "
        "discharge, often paired with a site upstream of it.",
        None,
    ),
    (
        "Criterion",
        "One One Plan target: a water quality variable, the statistic used (for example a "
        "median) and the limit it is compared with.",
        None,
    ),
    ("Limit", "The value a result is compared with to decide whether a criterion is met.", None),
    (
        "Result",
        "One site's value for one criterion in one assessment period, and whether it met the "
        "limit.",
        None,
    ),
    (
        "Assessment period",
        "The years of monitoring data a result is calculated from (for example 2020-2025).",
        None,
    ),
    ("Final", "A result calculated from at least the required number of samples.", None),
    ("Interim", "", None),  # written by one_plan_glossary (depends on the flow rule)
    (
        "Insufficient",
        "Too few samples to calculate a reliable result. Insufficient results are shown but "
        "not counted as met or not met.",
        None,
    ),
    (
        "Insufficient flow data",
        "The river flow record was not good enough for a statistic that uses only samples "
        "taken at certain flows.",
        None,
    ),
    (
        "Discharge",
        "A consented release of treated wastewater or other contaminants into a river.",
        None,
    ),
    (
        "Consent condition",
        "A limit set in a discharge's resource consent, for example on the change in a "
        "variable below the discharge.",
        None,
    ),
    ("u/s, d/s", "Upstream and downstream (of a discharge), as used in site names.", None),
    ("STP", "Sewage treatment plant.", r"\bstp\b"),
    (
        "Ammoniacal-N",
        "Ammoniacal nitrogen (ammonia and ammonium). Toxic to aquatic life at high levels.",
        r"ammonia",
    ),
    (
        "Chlorophyll a",
        "The green pigment in algae; in the water column it measures the amount of floating algae.",
        r"chlorophyll",
    ),
    (
        "cBOD5",
        "Carbonaceous biochemical oxygen demand over five days: a measure of the organic "
        "matter that uses up oxygen as it breaks down.",
        r"bod",
    ),
    (
        "Dissolved oxygen saturation",
        "The oxygen dissolved in the water as a percentage of the most the water can hold "
        "at its temperature.",
        r"dissolved oxygen|\bdo\b",
    ),
    (
        "DRP",
        "Dissolved reactive phosphorus: the dissolved form of phosphorus most readily used "
        "by plants and algae.",
        r"dissolved reactive|\bdrp\b",
    ),
    (
        "E. coli",
        "Escherichia coli, a bacterium that indicates faecal contamination and the risk of "
        "illness from contact with the water.",
        r"e\.? ?coli",
    ),
    (
        "Enterococci",
        "Bacteria used to indicate faecal contamination of coastal water.",
        r"enterococ",
    ),
    (
        "Faecal coliforms",
        "Bacteria that indicate faecal contamination.",
        r"faecal colif",
    ),
    (
        "MCI",
        "Macroinvertebrate Community Index: a score of stream health from the "
        "macroinvertebrates (insects, snails, worms) living on the stream bed. Higher "
        "scores mean better health.",
        r"\bmci\b",
    ),
    (
        "QMCI",
        "Quantitative MCI: a version of the MCI that also takes account of how abundant "
        "each macroinvertebrate is.",
        r"qmci",
    ),
    (
        "Periphyton",
        "Algae and other organisms growing on the stream bed. Measured as chlorophyll a "
        "(how much there is) and as the share of the bed covered by mats or long "
        "filaments.",
        r"periphyton",
    ),
    (
        "pH",
        "How acidic or alkaline the water is (7 is neutral).",
        r"\bph\b",
    ),
    (
        "POM",
        "Particulate organic matter: fine organic material carried in the water.",
        r"particulate organic|\bpom\b",
    ),
    (
        "SIN",
        "Soluble inorganic nitrogen: nitrate, nitrite and ammoniacal nitrogen, the forms of "
        "nitrogen most readily used by plants and algae.",
        r"soluble inorganic nitrogen|\bsin\b",
    ),
    (
        "Total nitrogen, total phosphorus",
        "All forms of nitrogen or phosphorus in the water, dissolved and particulate.",
        r"total nitrogen|total phosph",
    ),
    (
        "Visual clarity",
        "How far one can see through the water, measured in metres with a black disc.",
        r"clarity",
    ),
)

_INTERIM = {
    "interim": "A result calculated from fewer samples than required, or a Final result "
    "with insufficient flow data. Interim results are less certain than Final ones.",
    "default": "A result calculated from fewer samples than required. Interim results are "
    "less certain than Final ones.",
}


def one_plan_glossary(
    names: Iterable[str] = (),
    *,
    flow_limited: str | None = None,
    extra: Mapping[str, str] | None = None,
) -> pd.DataFrame:
    """Glossary of the terms and abbreviations used in a One Plan report.

    Terms that describe the report itself (One Plan, FMU, SoE site, Final, Interim ...)
    are always listed. Water quality variables (E. coli, DRP, MCI ...) are listed only
    when found in ``names`` (the report's criterion, variable and site names), so the
    glossary matches the data.

    Args:
        names: Criterion, variable and site names used in the report.
        flow_limited: The flow rule (``"interim"`` adds that Final results with
            insufficient flow data are reported as Interim).
        extra: More terms, or new meanings for listed ones (``{term: meaning}``; an
            empty meaning removes the term).

    Returns:
        DataFrame with ``Term`` and ``Meaning``, sorted alphabetically.
    """
    text = " | ".join(str(n) for n in names if n is not None).lower()
    rows: dict[str, str] = {}
    for term, meaning, pattern in ONE_PLAN_GLOSSARY:
        if pattern is not None and not re.search(pattern, text):
            continue
        if term == "Interim":
            meaning = _INTERIM["interim" if flow_limited == "interim" else "default"]
        rows[term] = meaning
    for term, meaning in (extra or {}).items():
        if meaning:
            rows[str(term)] = str(meaning)
        else:
            rows.pop(str(term), None)
    out = pd.DataFrame({"Term": list(rows), "Meaning": list(rows.values())})
    return out.sort_values("Term", key=lambda s: s.str.casefold()).reset_index(drop=True)


__all__ = ["ONE_PLAN_GLOSSARY", "one_plan_glossary"]
