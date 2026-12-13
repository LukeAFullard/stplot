"""Tests for the One Plan report glossary."""

from __future__ import annotations

import stplot as stp
from stplot.reporting.glossary import ONE_PLAN_GLOSSARY, one_plan_glossary


def test_default_terms_only_describe_the_report() -> None:
    gl = one_plan_glossary()
    always = {t for t, _m, pat in ONE_PLAN_GLOSSARY if pat is None}
    assert set(gl["Term"]) == always
    assert list(gl.columns) == ["Term", "Meaning"]
    assert list(gl["Term"]) == sorted(gl["Term"], key=str.casefold)
    assert (gl["Meaning"].str.len() > 0).all()


def test_terms_matched_from_names() -> None:
    names = ["E. coli (Bathing)", "Dissolved Reactive Phosphorous", "QMCI", "Ohau at u/s Levin STP"]
    terms = set(one_plan_glossary(names)["Term"])
    assert {"E. coli", "DRP", "QMCI", "STP"} <= terms
    assert "MCI" not in terms  # QMCI alone does not match \bmci\b
    assert "Enterococci" not in terms and "pH" not in terms


def test_flow_rule_and_extra_terms() -> None:
    plain = one_plan_glossary().set_index("Term")["Meaning"]
    flow = one_plan_glossary(flow_limited="interim").set_index("Term")["Meaning"]
    assert "flow" not in plain["Interim"] and "insufficient flow data" in flow["Interim"]
    gl = one_plan_glossary(extra={"NOF": "National Objectives Framework.", "Schedule E": ""})
    meanings = gl.set_index("Term")["Meaning"]
    assert meanings["NOF"] == "National Objectives Framework."
    assert "Schedule E" not in meanings


def test_exported() -> None:
    assert stp.reporting.one_plan_glossary is one_plan_glossary
