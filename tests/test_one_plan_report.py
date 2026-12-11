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
        abstract="A short abstract.",
        text={"conclusions": "Water quality is mixed."},
        data_rules={"Source data": ["One workbook per period."]},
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
    assert built["msgs"][0] == "Summarising the data"
    assert "Drawing regional figures" in built["msgs"]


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
    assert "A short abstract." in text and "Water quality is mixed." in text
    assert "[Methods: overview" in text  # text not given stays a placeholder
    assert "stplot-table" not in text
    assert "Table 1:" in text and "Appendix A: Monitoring Sites" in text


def test_site_groups_and_findings(built) -> None:
    figs = {p.name for p in built["figures"]}
    # The demo has river RepSite + Impact, lake, estuary and beach sites and discharges.
    for name in (
        "network_map.png",
        "data_status.png",
        "domain_overview.png",
        "ranking.png",
        "site_map.png",
        "lakes.png",
        "lakes_matrix.png",
        "estuaries.png",
        "coastal.png",
        "rivers.png",
        "rivers_fmu.png",
        "rivers_ranking.png",
        "discharge_card.png",
    ):
        assert name in figs, name
    assert built["key_findings"][0].endswith("(2020-2025).")
    assert any("FMU had the highest" in f for f in built["key_findings"])
    # Each FMU chapter: criteria met, plus SoE / impact site matrices.
    entry = next(e for e in built["fmus"] if e.get("impact_figs"))
    assert entry["bar_fig"].exists() and entry["soe_figs"][0]["image_fig"].exists()


def test_tables(built) -> None:
    t = built["tables"]
    for key in ("headline", "network", "sites_by_fmu", "appendix_sites"):
        assert key in t and not t[key].empty, key
    assert "appendix_results" not in t  # Appendix C is figures by default
    assert t["headline"]["Water body"].iloc[-1] == "All sites"
    bodies = set(t["network"]["Water body"])
    assert {"River SoE", "River impact", "Lake", "Estuary", "Coastal"} <= bodies
    net = t["network"].set_index("Water body")
    assert (net[["Final", "Interim", "Insufficient"]].sum(axis=1) <= net["Results"]).all()
    assert t["sites_by_fmu"]["FMU"].iloc[-1] == "Total"
    # The above / below summary leaves out the site names (they repeat the row).
    assert "Upstream site" not in t["stp_summary"].columns
    assert "appendix_qa" in t  # computed, but Appendix F is off by default


def test_default_report_sections(built) -> None:
    import docx

    doc = docx.Document(str(built["docx"]))
    paras = doc.paragraphs
    text = "\n".join(p.text for p in paras)
    heads = [p.text for p in paras if p.style.name.startswith("Heading")]
    # Methods 1.7 from one_plan_data_rules, as bold sub-headings and bullets.
    assert "1.7 Assumptions and Data Rules" in heads
    assert "Which results are counted" in text
    assert "One workbook per period." in text  # data_rules={heading: [bullets]} adds notes
    assert "Discharge results are " in text  # statuses of the discharge sheet
    # Appendix C: plots by FMU (each FMU a Heading 2, on a new page after the first).
    i = heads.index("Appendix C: Results by FMU and Water Quality Variable")
    groups = [p for p in paras if p.style.name == "Heading 2" and p.text.endswith(" FMU")]
    assert groups and "Figure C1:" in text
    assert "Figure D1:" in text and "Figure E1:" in text
    assert not any(h.startswith("Appendix F") for h in heads)
    # Each FMU chapter (7.x) starts on a new page.
    fmu_heads = [p for p in paras if p.style.name == "Heading 2" and p.text.startswith("7.")]
    assert fmu_heads and all(p.paragraph_format.page_break_before for p in fmu_heads)
    assert i > 0
    names = {p.parent.name for p in built["figures"]}
    assert {"appendix_c", "appendix_d", "appendix_e"} <= names
    # Captions say which results they count.
    assert "Final results." in text or "Final results combined" in text


def test_appendix_results_optional(bundle, cfg, tmp_path) -> None:
    import docx

    res = stp.reporting.build_one_plan_report(
        bundle["state_df"],
        tmp_path,
        appendix_results="table",
        appendix_pairs="none",
        appendix_discharge="table",
        appendix_qa=True,
        data_rules=[("My rule", ["One bullet."])],
        discharge_df=bundle["discharge_df"],
        max_sites_per_figure=2,
        html=False,
        figures_zip=False,
        config=cfg,
    )
    assert set(res["tables"]["appendix_results"]["Result"]) <= {
        "Met",
        "Not met",
        "No result",
        "Met (not counted)",
        "Not met (not counted)",
    }
    assert "appendix_pairs" not in res["tables"] and "appendix_discharge" in res["tables"]
    doc = docx.Document(str(res["docx"]))
    heads = [p.text for p in doc.paragraphs if p.style.name.startswith("Heading")]
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "Appendix C: Results by Site" in heads and "Appendix F: Data Checks" in heads
    assert "My rule" in text and "One bullet." in text and "Figure C1" not in text
    with pytest.raises(ValueError, match="appendix_pairs"):
        stp.reporting.build_one_plan_report(
            bundle["state_df"], tmp_path / "x", appendix_pairs="maybe", config=cfg
        )
    parts = [e for e in res["fmus"] if len(e.get("soe_figs", [])) > 1]
    assert parts and "(part 1 of" in parts[0]["soe_figs"][0]["caption"]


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
    assert "lakes.png" not in figs and "coastal.png" not in figs and "rivers.png" in figs
    assert res["html"] is None and res["zip"] is None
    assert "(2015-2020)" in res["key_findings"][0]
    with pytest.raises(ValueError, match="no results for period"):
        stp.reporting.build_one_plan_report(
            bundle["state_df"], tmp_path / "x", period="1999", config=cfg
        )


def test_default_counts_final_only_wording(built) -> None:
    import docx

    assert "Interim met" not in built["tables"]["headline"].columns
    doc = docx.Document(str(built["docx"]))
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "Only Final results are counted as met or not met." in text
    assert "Interim and Insufficient results are listed but not counted." in text


def test_final_and_interim_counted_together(bundle, cfg, tmp_path) -> None:
    import docx

    res = stp.reporting.build_one_plan_report(
        bundle["state_df"],
        tmp_path,
        site_types="River",
        count_statuses=["Final", "Interim"],
        html=False,
        figures_zip=False,
        config=cfg,
    )
    head = res["tables"]["headline"].set_index("Water body")
    assert {"Final met", "Interim met"} <= set(head.columns)
    # Combined counts are the sum of the separate ones.
    fin_n = int(head.loc["All sites", "Final met"].split(" of ")[1].replace(",", ""))
    int_n = int(head.loc["All sites", "Interim met"].split(" of ")[1].replace(",", ""))
    assert fin_n + int_n == head.loc["All sites", "Results counted"]
    first = res["key_findings"][0]
    assert "Final and Interim results met" in first and " Final and " in first
    assert first.endswith(" Interim results.")
    text = "\n".join(p.text for p in docx.Document(str(res["docx"])).paragraphs)
    assert "Final and Interim results are counted together" in text
    assert "Interim and Insufficient results are listed" not in text
    # FMU summaries give the split too.
    assert any("Interim results met their criteria" in e.get("summary", "") for e in res["fmus"])


def test_flow_rule_is_a_separate_sentence(bundle, cfg, tmp_path) -> None:
    import docx

    df = bundle["state_df"].copy()
    df["FlowOK"] = True
    df.iloc[: max(1, len(df) // 10), df.columns.get_loc("FlowOK")] = False
    res = stp.reporting.build_one_plan_report(
        df,
        tmp_path,
        count_statuses=["Final", "Interim"],
        flow_limited="interim",
        html=False,
        figures_zip=False,
        config=cfg,
    )
    first = res["key_findings"][0]
    assert "insufficient flow record" not in first
    assert first.endswith("Final results with insufficient flow data are counted as Interim.")
    doc = docx.Document(str(res["docx"]))
    text = "\n".join(p.text for p in doc.paragraphs)
    text += "\n".join(c.text for t in doc.tables for r in t.rows for c in r.cells)
    assert "; Final results with an insufficient flow record" not in text


def test_fmu_ranking_is_optional(bundle, cfg, tmp_path) -> None:
    common = dict(site_types="River", html=False, figures_zip=False, config=cfg)
    res = stp.reporting.build_one_plan_report(bundle["state_df"], tmp_path / "a", **common)
    assert res["fmus"] and not any("ranking_fig" in e for e in res["fmus"])
    caps = [c for e in res["fmus"] for k, c in e.items() if k.endswith("_caption")]
    assert not any("most often not met in the" in c for c in caps)
    res = stp.reporting.build_one_plan_report(
        bundle["state_df"], tmp_path / "b", fmu_ranking=True, **common
    )
    assert all("ranking_fig" in e for e in res["fmus"])
