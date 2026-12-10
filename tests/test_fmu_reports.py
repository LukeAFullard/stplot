"""Tests for compliance change between periods, the FMU card's comparison basis, the
per-FMU figure export and the One Plan Word template's FMU figure slots."""

from __future__ import annotations

import sys
import zipfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

import stplot as stp  # noqa: E402
from stplot.transform import summarise_compliance_change  # noqa: E402

WEBAPP = Path(__file__).resolve().parents[1] / "webapp"
if str(WEBAPP) not in sys.path:
    sys.path.insert(0, str(WEBAPP))
import sample_data  # noqa: E402

FMU = "Freshwater.Management.Unit.FMU"


@pytest.fixture(scope="module")
def cfg() -> stp.Config:
    return stp.load_config("horizons_one_plan")


@pytest.fixture(scope="module")
def op() -> pd.DataFrame:
    return sample_data.make_one_plan_example()["state_df"]


def _network_change() -> pd.DataFrame:
    """S1 fails in both periods; S2 (new, passing) joins in P2."""
    rows = [
        ("S1", "DRP", "P1", False),
        ("S1", "DRP", "P2", False),
        ("S1", "SIN", "P1", True),
        ("S1", "SIN", "P2", True),
        ("S2", "DRP", "P2", True),
        ("S2", "SIN", "P2", True),
    ]
    df = pd.DataFrame(rows, columns=["Site.Name", "CriteriaName", "Period", "SitePasses"])
    df[FMU] = "North"
    df["nOK"] = "Final"
    return df


def test_change_same_sites_vs_all(cfg) -> None:
    df = _network_change()
    same = summarise_compliance_change(df, period="P2", previous_period="P1", config=cfg)
    row = same.iloc[0]
    assert (row["pct_met_previous"], row["pct_met"], row["change_pts"]) == (50.0, 50.0, 0.0)
    assert (row["n_sites"], row["n_results"], row["basis"]) == (1, 2, "same sites")
    allr = summarise_compliance_change(
        df, period="P2", previous_period="P1", consistent=False, config=cfg
    ).iloc[0]
    assert allr["change_pts"] == 25.0 and allr["basis"] == "all results"
    region = summarise_compliance_change(
        df, period="P2", previous_period="P1", group_col="", config=cfg
    )
    assert list(region["Group"]) == ["All"]
    # Interim / Insufficient results never count
    df2 = df.copy()
    df2.loc[df2.index[0], "nOK"] = "Interim"
    assert (
        summarise_compliance_change(df2, period="P2", previous_period="P1", config=cfg).iloc[0][
            "n_results"
        ]
        == 1
    )
    with pytest.raises(ValueError, match="P9"):
        summarise_compliance_change(df, period="P9", previous_period="P1", config=cfg)


def test_card_states_comparison_basis(cfg) -> None:
    df = _network_change().assign(**{"NZTM.X": 1.0, "NZTM.Y": 2.0})
    fig, ax = stp.plots.one_plan_fmu_card(df, "North", config=cfg)
    texts = " ".join(t.get_text() for t in ax.texts)
    assert "no change" in texts and "same 1 site," in texts
    plt.close(fig)
    fig, ax = stp.plots.one_plan_fmu_card(df, "North", consistent_sites=False, config=cfg)
    texts = " ".join(t.get_text() for t in ax.texts)
    assert "+25 pts" in texts and "all results" in texts
    plt.close(fig)


def test_zoomed_map(op, cfg) -> None:
    fmu = op[FMU].iloc[0]
    sites = op.loc[op[FMU] == fmu, "Site.Name"].unique().tolist()
    fig, ax = stp.plots.site_compliance_map(
        op, highlight_sites=sites, zoom_to_highlight=True, config=cfg
    )
    full, _ = stp.plots.site_compliance_map(op, config=cfg)
    zx = ax.get_xlim()[1] - ax.get_xlim()[0]
    fx = full.axes[0].get_xlim()[1] - full.axes[0].get_xlim()[0]
    assert zx < fx
    plt.close(fig)
    plt.close(full)


def test_export_fmu_figures_zip_and_word(op, cfg, tmp_path) -> None:
    pytest.importorskip("docxtpl")
    entries = stp.plots.export_one_plan_fmu_figures(
        op, tmp_path / "figs", zip_path=tmp_path / "pack.zip", config=cfg
    )
    assert {e["name"] for e in entries} == set(op[FMU].dropna().astype(str))
    first = entries[0]
    for key in ("card", "ranking", "map"):
        assert Path(first[f"{key}_fig"]).exists() and first[f"{key}_caption"]
    assert "Final One Plan results met" in first["summary"]
    assert "same" in first["summary"]
    assert first["subzones"] and {"subzone", "pct_pass", "status"} <= set(first["subzones"][0])
    with zipfile.ZipFile(tmp_path / "pack.zip") as zf:
        assert len(zf.namelist()) == 3 * len(entries)

    only = stp.plots.export_one_plan_fmu_figures(
        op, tmp_path / "f2", fmus=[first["name"]], figures=["card"], config=cfg
    )
    assert len(only) == 1 and "map_fig" not in only[0]
    with pytest.raises(ValueError, match="unknown figures"):
        stp.plots.export_one_plan_fmu_figures(op, tmp_path, figures=["pie"], config=cfg)

    tpl = stp.reporting.create_one_plan_report_template(tmp_path / "tpl.docx", config=cfg)
    out = stp.reporting.render_docx_report(
        tpl,
        tmp_path / "report.docx",
        context={"fmus": entries, "report_title": "T", "key_findings": []},
        config=cfg,
    )
    import docx

    d = docx.Document(str(out))
    assert len(d.inline_shapes) == 3 * len(entries)
    text = "\n".join(p.text for p in d.paragraphs)
    assert first["summary"] in text


def test_map_zooms_to_named_area(cfg) -> None:
    gpd = pytest.importorskip("geopandas")
    from shapely.geometry import box

    boundary = gpd.GeoDataFrame(
        {"Name": ["Big Ōtaki", "Other"]},
        geometry=[box(0, 0, 100_000, 80_000), box(100_000, 0, 200_000, 80_000)],
        crs="EPSG:2193",
    )
    df = pd.DataFrame(
        {
            "Site.Name": ["a", "b"],
            "CriteriaName": ["DRP", "DRP"],
            "SitePasses": [True, False],
            "nOK": ["Final", "Final"],
            "NZTM.X": [50_000.0, 50_500.0],
            "NZTM.Y": [40_000.0, 40_200.0],
        }
    )
    fig, ax = stp.plots.site_compliance_map(
        df,
        boundary=boundary,
        background="none",
        highlight_sites=["a", "b"],
        zoom_to_highlight=True,
        zoom_to_area="big otaki",
        config=cfg,
    )
    x0, x1 = ax.get_xlim()
    assert x0 < 0 and x1 > 100_000 and x1 < 150_000  # whole polygon, not its neighbour
    plt.close(fig)
    with pytest.warns(UserWarning, match="no boundary polygon"):
        fig, ax = stp.plots.site_compliance_map(
            df,
            boundary=boundary,
            background="none",
            highlight_sites=["a", "b"],
            zoom_to_highlight=True,
            zoom_to_area="Nowhere",
            config=cfg,
        )
    assert ax.get_xlim()[1] - ax.get_xlim()[0] < 20_000  # fell back to the sites
    plt.close(fig)
