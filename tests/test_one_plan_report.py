"""Tests for the one-call One Plan report (Word + HTML pack + figures ZIP)."""

from __future__ import annotations

import sys
import zipfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import pytest  # noqa: E402

import stplot as stp  # noqa: E402

pytest.importorskip("docxtpl")

WEBAPP = Path(__file__).resolve().parents[1] / "webapp"
if str(WEBAPP) not in sys.path:
    sys.path.insert(0, str(WEBAPP))
import sample_data  # noqa: E402


@pytest.fixture(scope="module")
def bundle() -> dict:
    return sample_data.make_one_plan_example()


@pytest.fixture(scope="module")
def cfg() -> stp.Config:
    return stp.load_config("horizons_one_plan")


@pytest.fixture(scope="module")
def built(bundle, cfg, tmp_path_factory) -> dict:
    out = tmp_path_factory.mktemp("oneplan")
    df = stp.transform.disambiguate_labels(bundle["state_df"], config=cfg)
    msgs: list[str] = []
    res = stp.reporting.build_one_plan_report(
        df,
        out,
        author="Science team",
        discharge_df=bundle["discharge_df"],
        extra_tables=[{"title": "Extra", "caption": "An extra table.", "df": df.head(3)}],
        progress=msgs.append,
        config=cfg,
    )
    res["msgs"] = msgs
    return res


def test_outputs_written(built) -> None:
    assert built["docx"].exists() and built["html"].exists() and built["zip"].exists()
    names = zipfile.ZipFile(built["zip"]).namelist()
    assert "ranking.png" in names and "site_map.png" in names
    assert any(n.startswith("fmu/") for n in names)
    assert len(names) == len(built["figures"])
    assert built["msgs"][0] == "Drawing regional figures"


def test_word_report_text(built) -> None:
    import docx

    doc = docx.Document(str(built["docx"]))
    cells = [c.text for t in doc.tables for r in t.rows for c in r.cells]
    text = "\n".join([p.text for p in doc.paragraphs] + cells)
    # Region and period fill the template's own placeholders (region_name etc.).
    assert "Horizons Region" in text and "2020-2025" in text
    assert "Figure 1:" in text
    for line in built["key_findings"]:
        assert line in text
    assert "Summary tables" in text


def test_site_groups_and_findings(built) -> None:
    figs = {p.name for p in built["figures"]}
    # The demo has river RepSite + Impact, lake, estuary and beach sites and discharges.
    assert {"pass_fail_bar.png", "rivers_impact.png", "lakes.png", "lakes_coastal.png"} <= figs
    assert "discharge_card.png" in figs
    assert built["key_findings"][0].endswith("(2020-2025).")
    assert any("FMU had the highest" in f for f in built["key_findings"])


def test_site_types_and_period(bundle, cfg, tmp_path) -> None:
    res = stp.reporting.build_one_plan_report(
        bundle["state_df"],
        tmp_path,
        site_types="River",
        period="2015-2020",
        html=False,
        figures_zip=False,
        config=cfg,
    )
    figs = {p.name for p in res["figures"]}
    assert "lakes.png" not in figs and "lakes_coastal.png" not in figs
    assert res["html"] is None and res["zip"] is None
    assert "(2015-2020)" in res["key_findings"][0]
    with pytest.raises(ValueError, match="no results for period"):
        stp.reporting.build_one_plan_report(
            bundle["state_df"], tmp_path / "x", period="1999", config=cfg
        )
