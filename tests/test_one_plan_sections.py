"""Pieces behind the One Plan report sections: water bodies, the network map, sites
above / below discharges and tables placed inside Word templates."""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

import stplot as stp  # noqa: E402

WEBAPP = Path(__file__).resolve().parents[1] / "webapp"
if str(WEBAPP) not in sys.path:
    sys.path.insert(0, str(WEBAPP))
import sample_data  # noqa: E402


@pytest.fixture(scope="module")
def cfg() -> stp.Config:
    return stp.load_config("horizons_one_plan")


@pytest.fixture(scope="module")
def df(cfg) -> pd.DataFrame:
    raw = sample_data.make_one_plan_example()["state_df"]
    return stp.transform.disambiguate_labels(raw, config=cfg)


@pytest.fixture(scope="module")
def latest(df) -> pd.DataFrame:
    return df[df["Period"] == "2020-2025"]


# --- water bodies -----------------------------------------------------------------------
def test_assign_water_body_default(df, cfg) -> None:
    out = stp.transform.assign_water_body(df, config=cfg)
    assert "Water body" not in df.columns  # caller's frame untouched
    assert set(out["Water body"]) == set(stp.transform.WATER_BODIES)
    rivers = out[out["SiteType"] == "River"]
    assert set(rivers.loc[rivers["Status"] == "Impact", "Water body"]) == {"River impact"}
    assert set(rivers.loc[rivers["Status"] == "RepSite", "Water body"]) == {"River SoE"}
    assert set(out.loc[out["SiteType"] == "Beach", "Water body"]) == {"Coastal"}


def test_assign_water_body_overrides_and_edges(cfg) -> None:
    raw = pd.DataFrame(
        {"Kind": ["river", "River", "Wetland", None], "Role": ["Below", "SoE", "", ""]}
    )
    out = stp.transform.assign_water_body(
        raw,
        site_type_col="Kind",
        site_status_col="Role",
        impact_values=["below"],
        out_col="Body",
        config=cfg,
    )
    assert out["Body"].tolist() == ["River impact", "River SoE", "Wetland", "Unknown"]
    # No site-type column: every row is a river site.
    plain = stp.transform.assign_water_body(pd.DataFrame({"x": [1]}), config="default")
    assert plain["Water body"].tolist() == ["River SoE"]
    with pytest.raises(ValueError, match="site_type_col"):
        stp.transform.assign_water_body(raw, site_type_col="Nope", config=cfg)


# --- network map ------------------------------------------------------------------------
def test_site_network_map(latest, cfg, tmp_path) -> None:
    fig, ax = stp.plots.site_network_map(latest, config=cfg)
    labels = [t.get_text() for t in ax.get_legend().get_texts()]
    assert labels[0].startswith("River SoE (")  # configured water-body order
    assert any(lab.startswith("Coastal (") for lab in labels)
    # A shape per water body, so the map reads without colour.
    shapes = {
        t.get_text().split(" (")[0]: h.get_marker()
        for t, h in zip(ax.get_legend().get_texts(), ax.get_legend().legend_handles, strict=True)
    }
    assert shapes["River SoE"] == "o" and shapes["River impact"] == "^" and shapes["Lake"] == "s"
    stp.plots.save_figure(fig, tmp_path / "network.png", config=cfg)
    assert (tmp_path / "network.png").exists()
    plt.close(fig)


def test_site_network_map_custom_column_and_errors(latest, cfg) -> None:
    fig, ax = stp.plots.site_network_map(
        latest, category_col="SiteType", palette={"River": "#ff0000"}, title="Sites", config=cfg
    )
    handles = {
        t.get_text(): h
        for t, h in zip(ax.get_legend().get_texts(), ax.get_legend().legend_handles, strict=True)
    }
    river = next(h for k, h in handles.items() if k.startswith("River ("))
    assert matplotlib.colors.to_hex(river.get_color()) == "#ff0000"
    assert "Lake (" in " ".join(handles)
    assert {h.get_marker() for h in handles.values()} == {"o"}  # circles for other columns
    plt.close(fig)
    fig, ax = stp.plots.site_network_map(
        latest, category_col="SiteType", markers={"Lake": "*"}, config=cfg
    )
    marks = {
        t.get_text().split(" (")[0]: h.get_marker()
        for t, h in zip(ax.get_legend().get_texts(), ax.get_legend().legend_handles, strict=True)
    }
    assert marks["Lake"] == "*" and marks["River"] == "o"
    plt.close(fig)
    with pytest.raises(KeyError):
        stp.plots.site_network_map(latest.drop(columns="NZTM.X"), config=cfg)
    with pytest.raises(ValueError, match="no sites with coordinates"):
        stp.plots.site_network_map(latest.assign(**{"NZTM.X": None}), config=cfg)


# --- above / below discharges -----------------------------------------------------------
def test_find_discharge_site_pairs() -> None:
    pairs = stp.transform.find_discharge_site_pairs(
        [
            "Oroua at U/S Feilding STP",
            "Oroua at d/s Feilding STP",
            "Manawatu at us Fonterra Longburn",
            "Manawatu at ds Fonterra Longburn",
            "Makino at Upstream Only",
            "Lake Horowhenua at Hokio",
        ]
    )
    assert list(pairs.columns) == ["Discharge", "River", "UpstreamSite", "DownstreamSite"]
    assert set(pairs["Discharge"]) == {"Feilding STP", "Fonterra Longburn"}
    row = pairs.set_index("Discharge").loc["Feilding STP"]
    assert row["UpstreamSite"] == "Oroua at U/S Feilding STP"
    assert row["DownstreamSite"] == "Oroua at d/s Feilding STP"
    assert stp.transform.find_discharge_site_pairs(["A at Bridge"]).empty


def test_pair_discharge_sites(latest, cfg) -> None:
    out = stp.transform.pair_discharge_sites(latest, config=cfg)
    assert set(out["Discharge"]) == {"Manawatu STP", "Rangitikei STP"}
    assert set(out["Effect"]) <= set(stp.transform.PAIR_EFFECTS)
    met = out[out["Effect"] == "Met above and below"]
    assert (met["Upstream"] == "Met").all() and (met["Downstream"] == "Met").all()
    below = out[out["Effect"] == "Not met below only"]
    assert (below["Upstream"] == "Met").all() and (below["Downstream"] == "Not met").all()
    # Counting Interim results too can only add comparisons.
    both = stp.transform.pair_discharge_sites(
        latest, count_statuses=["Final", "Interim"], config=cfg
    )
    assert (both["Effect"] != "Not compared").sum() >= (out["Effect"] != "Not compared").sum()


def test_pair_discharge_sites_errors(df, cfg) -> None:
    with pytest.raises(ValueError, match="period"):
        stp.transform.pair_discharge_sites(df, config=cfg)
    with pytest.raises((KeyError, ValueError)):
        stp.transform.pair_discharge_sites(df.drop(columns="Site.Name"), config=cfg)


def test_discharge_pair_matrix(latest, cfg, tmp_path) -> None:
    fig, ax = stp.plots.discharge_pair_matrix(latest, max_criteria=5, config=cfg)
    rows = [t.get_text() for t in ax.get_yticklabels()]
    assert any("Manawatu STP" in r for r in rows)
    assert len(ax.get_xticklabels()) <= 5
    stp.plots.save_figure(fig, tmp_path / "pairs.png", config=cfg)
    plt.close(fig)
    no_pairs = latest[~latest["Site.Name"].str.contains("STP")]
    with pytest.raises(ValueError):
        stp.plots.discharge_pair_matrix(no_pairs, config=cfg)


# --- tables inside Word templates ---------------------------------------------------------
def test_add_report_table(tmp_path) -> None:
    docx = pytest.importorskip("docx")
    doc = docx.Document()
    table = stp.reporting.add_report_table(
        doc,
        pd.DataFrame({"Site": ["A", "B"], "Value": [0.12345, None]}),
        caption="Table 1: Values.",
    )
    assert [c.text for c in table.rows[0].cells] == ["Site", "Value"]
    assert [c.text for c in table.rows[1].cells] == ["A", "0.123"]
    assert table.rows[2].cells[1].text == ""
    assert doc.paragraphs[0].text == "Table 1: Values."
    doc.save(str(tmp_path / "t.docx"))


def test_render_places_tables_in_template(tmp_path) -> None:
    docx = pytest.importorskip("docx")
    pytest.importorskip("docxtpl")
    tpl = docx.Document()
    tpl.add_paragraph("Before")
    tpl.add_paragraph("{{ sites_table }}")
    tpl.add_paragraph("After")
    tpl.add_paragraph("{%p if missing_table %}")
    tpl.add_paragraph("{{ missing_table }}")
    tpl.add_paragraph("{%p endif %}")
    tpl.save(str(tmp_path / "tpl.docx"))
    out = stp.reporting.render_docx_report(
        tmp_path / "tpl.docx",
        tmp_path / "out.docx",
        context={"sites_table": {"df": pd.DataFrame({"Site": ["A"]}), "caption": "Sites"}},
    )
    doc = docx.Document(str(out))
    body = [el.tag.split("}")[1] for el in doc.element.body.iterchildren()]
    texts = [p.text for p in doc.paragraphs]
    assert "stplot-table" not in " ".join(texts)
    assert texts[:3] == ["Before", "Sites", "After"]
    assert body[:4] == ["p", "p", "tbl", "p"]  # the table sits where its marker was
    assert len(doc.tables) == 1 and doc.tables[0].rows[1].cells[0].text == "A"
