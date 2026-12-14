"""Pairing sites above and below discharges from a pairing table (not from site names)."""

from __future__ import annotations

import sys
import warnings
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import pandas as pd  # noqa: E402
import pytest  # noqa: E402

import stplot as stp  # noqa: E402

WEBAPP = Path(__file__).resolve().parents[1] / "webapp"
if str(WEBAPP) not in sys.path:
    sys.path.insert(0, str(WEBAPP))
import sample_data  # noqa: E402

# Like an STP pairing spreadsheet: one pair named the usual way, one named differently,
# one with a site that has no results.
TABLE = pd.DataFrame(
    {
        "upstream": [
            "Manawatu at u/s Manawatu STP",
            "Whanganui at Site 1",
            "Horowhenua at u/s Ghost STP",
        ],
        "downstream": [
            "Manawatu at d/s Manawatu STP",
            "Whanganui at Site 2",
            "Horowhenua at Site 4",
        ],
        "STP name": ["Manawatu STP", "Whanganui STP", "Ghost STP"],
        "STP sitename": ["Manawatu STP at oxpond waste", "", "Ghost STP at outfall"],
    }
)


def test_read_discharge_pairs_finds_columns(tmp_path) -> None:
    pairs = stp.transform.read_discharge_pairs(TABLE)
    assert list(pairs.columns) == [
        "Discharge",
        "River",
        "UpstreamSite",
        "DownstreamSite",
        "ConsentSite",
    ]
    assert pairs["Discharge"].tolist() == ["Manawatu STP", "Whanganui STP", "Ghost STP"]
    assert pairs["River"].tolist() == ["Manawatu", "Whanganui", "Horowhenua"]  # before " at "
    # From a file, with other column spellings and no discharge name.
    path = tmp_path / "pairs.csv"
    pd.DataFrame(
        {"Upstream Site": [" Oroua at U/S Feilding STP "], "D/S": ["Oroua at d/s Feilding STP"]}
    ).to_csv(path, index=False)
    got = stp.transform.read_discharge_pairs(path)
    assert got.loc[0, "UpstreamSite"] == "Oroua at U/S Feilding STP"  # spaces trimmed
    assert got.loc[0, "Discharge"] == "Feilding STP"  # from the d/s site name
    assert "ConsentSite" not in got.columns


def test_read_discharge_pairs_needs_both_sites() -> None:
    with pytest.raises(ValueError, match="DownstreamSite"):
        stp.transform.read_discharge_pairs(pd.DataFrame({"upstream": ["A"], "other": ["B"]}))


def test_report_uses_the_pairing_table(tmp_path) -> None:
    import docx

    cfg = stp.load_config("horizons_one_plan")
    bundle = sample_data.make_one_plan_example()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        res = stp.reporting.build_one_plan_report(
            bundle["state_df"],
            tmp_path,
            discharge_pairs=TABLE,
            appendix_results="none",
            appendix_pairs="none",
            appendix_discharge="none",
            html=False,
            figures_zip=False,
            config=cfg,
        )
    sites = res["tables"]["stp_sites"]
    # The table decides: a differently named pair is used, a name pair not in it is not.
    assert set(sites["Discharge"]) == {"Manawatu STP", "Whanganui STP"}
    assert sites["Consent site"].tolist() == ["Manawatu STP at oxpond waste", ""]
    assert any("Ghost STP" in str(w.message) for w in caught)  # left out, with a warning
    text = "\n".join(p.text for p in docx.Document(str(res["docx"])).paragraphs)
    assert "taken from the pairing table supplied (3 pairs)" in text
    assert "Ghost STP (Horowhenua at u/s Ghost STP)" in text
    assert "not in the pairing table, so they are not used: Rangitikei STP" in text
    assert "Sites above and below each discharge are taken from the pairing table" in text
