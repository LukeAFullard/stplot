"""Document styles, report tables, brand palette contrast and non-colour cues."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

import stplot as stp  # noqa: E402
from stplot.theme.colors import contrast_ratio  # noqa: E402
from stplot.theme.mpl import build_mpl_rcparams, font_stack  # noqa: E402

LOGO_URL = "https://www.horizons.govt.nz/images/logo-horizons.svg"


@pytest.fixture(scope="module")
def hz() -> stp.Config:
    return stp.load_config("horizons_one_plan")


@pytest.fixture(scope="module")
def hz_logo(hz) -> stp.Config:
    """The One Plan preset with a council logo link set (no logo by default)."""
    import dataclasses

    return dataclasses.replace(hz, document=dataclasses.replace(hz.document, logo_path=LOGO_URL))


# --- config -------------------------------------------------------------------------------
def test_document_defaults_and_preset(hz) -> None:
    d = stp.load_config("default").document
    assert d.font_family == "Calibri" and d.body_size == 10.5 and not d.table_title_row
    assert hz.document.body_size == 12 and hz.document.heading1_size == 24
    assert hz.document.table_header_fill.upper() == "#CCCCCC" and hz.document.table_title_row
    assert hz.theme.pattern_cues and hz.theme.color_cycle[0] == "#243746"


def test_document_override_merges(tmp_path) -> None:
    p = tmp_path / "c.yaml"
    p.write_text("document:\n  body_size: 11\n  logo_path: logo.png\n", encoding="utf-8")
    d = stp.load_config(p).document
    assert d.body_size == 11 and d.logo_path == "logo.png"
    assert d.caption_size == 9  # others keep the defaults


def test_text_colours_meet_wcag_aa(hz) -> None:
    d, t = hz.document, hz.theme
    white = "#ffffff"
    assert contrast_ratio(d.text_color, white) >= 4.5
    assert contrast_ratio(d.heading_color, white) >= 4.5
    assert contrast_ratio(d.caption_color, white) >= 4.5
    assert contrast_ratio(t.text_color, white) >= 4.5
    assert contrast_ratio(d.table_title_text, d.table_title_fill) >= 4.5
    assert contrast_ratio(d.table_header_text, d.table_header_fill) >= 4.5
    assert contrast_ratio(d.text_color, d.table_band_fill) >= 4.5
    # Met / not met marks are large graphics (3:1) on white.
    for key in ("Pass", "Fail"):
        assert contrast_ratio(hz.palettes["one_plan_report"][key], white) >= 3.0


# --- matplotlib / plotly --------------------------------------------------------------------
def test_font_stack_keeps_installed_fonts() -> None:
    assert font_stack("No Such Font, DejaVu Sans") == ["DejaVu Sans"]
    assert font_stack("No Such Font") == ["DejaVu Sans"]
    assert font_stack("DejaVu Sans, sans-serif") == ["DejaVu Sans", "sans-serif"]


def test_colour_cycle_applied(hz) -> None:
    rc = build_mpl_rcparams(hz)
    assert rc["axes.prop_cycle"].by_key()["color"][:2] == ["#243746", "#007DA5"]
    assert "axes.prop_cycle" not in build_mpl_rcparams("default")
    tpl = stp.theme.build_plotly_template(hz)
    assert tpl["layout"]["colorway"][0] == "#243746"


# --- Word -----------------------------------------------------------------------------------
def test_apply_document_styles(hz) -> None:
    docx = pytest.importorskip("docx")
    doc = docx.Document()
    stp.reporting.apply_document_styles(doc, hz)
    h1 = doc.styles["Heading 1"]
    assert h1.font.size.pt == 24 and h1.font.name == "Calibri"
    assert "asciiTheme" not in h1.element.xml  # theme font would win over Calibri
    assert str(h1.font.color.rgb) == "243746" and h1.paragraph_format.keep_with_next
    assert doc.styles["Normal"].font.size.pt == 12
    assert doc.styles["Caption"].font.size.pt == 9


def test_report_table_brand_spec(hz, tmp_path) -> None:
    docx = pytest.importorskip("docx")
    doc = docx.Document()
    df = pd.DataFrame({"Site": ["A", "B", "C"], "Value": [1.5, 2.0, None]})
    table = stp.reporting.add_report_table(doc, df, caption="Table 1: Values.", config=hz)
    rows = table.rows
    assert rows[0].cells[0].text == "Table 1: Values." and len(rows) == 5
    assert not doc.paragraphs or doc.paragraphs[0].text != "Table 1: Values."
    xml = table._tbl.xml
    assert xml.count("w:tblHeader") == 2  # title + header rows repeat on each page
    assert 'w:fill="444444"' in xml and 'w:fill="CCCCCC"' in xml and 'w:fill="EEEEEE"' in xml
    assert 'w:sz="2"' in xml  # 0.25 pt borders
    header_run = rows[1].cells[0].paragraphs[0].runs[0]
    assert header_run.bold and header_run.font.size.pt == 12
    assert rows[2].cells[0].paragraphs[0].runs[0].font.size.pt == 10
    # Numbers right-aligned, text left.
    assert rows[2].cells[1].paragraphs[0].alignment == 2  # WD_ALIGN_PARAGRAPH.RIGHT
    assert rows[2].cells[0].paragraphs[0].alignment is None
    doc.save(str(tmp_path / "t.docx"))


def test_report_table_overrides_and_default(tmp_path) -> None:
    docx = pytest.importorskip("docx")
    doc = docx.Document()
    df = pd.DataFrame({"Site": ["A"]})
    t1 = stp.reporting.add_report_table(doc, df, caption="Cap", config="default")
    assert doc.paragraphs[0].text == "Cap" and t1.rows[0].cells[0].text == "Site"
    t2 = stp.reporting.add_report_table(
        doc, df, header_hex="#ffffff", font_size=7, title_row=True, caption="T", config="default"
    )
    assert t2.rows[0].cells[0].text == "T"
    run = t2.rows[1].cells[0].paragraphs[0].runs[0]
    assert run.font.size.pt == 7 and 'w:fill="FFFFFF"' in t2._tbl.xml


def test_render_default_width_from_config(hz, tmp_path) -> None:
    docx = pytest.importorskip("docx")
    pytest.importorskip("docxtpl")
    fig, ax = plt.subplots(figsize=(3, 2))
    fig.savefig(tmp_path / "f.png", dpi=50)
    plt.close(fig)
    tpl = docx.Document()
    tpl.add_paragraph("{{ a_fig }}")
    tpl.add_paragraph("Figure 1: Alt text from caption.")
    tpl.save(str(tmp_path / "tpl.docx"))
    out = stp.reporting.render_docx_report(
        tmp_path / "tpl.docx", tmp_path / "o.docx", context={"a_fig": tmp_path / "f.png"}, config=hz
    )
    doc = docx.Document(str(out))
    assert round(doc.inline_shapes[0].width.mm) == 160
    assert 'descr="Figure 1: Alt text from caption."' in doc.element.body.xml


def test_one_plan_template_cover_and_logo(hz, hz_logo, tmp_path) -> None:
    docx = pytest.importorskip("docx")
    # No logo by default in the public preset, so no empty band on the cover.
    assert hz.document.logo_path == ""
    bare = docx.Document(
        str(stp.reporting.create_one_plan_report_template(tmp_path / "bare.docx", config=hz))
    )
    assert not any('w:fill="243746"' in t._tbl.xml for t in bare.tables)
    path = stp.reporting.create_one_plan_report_template(tmp_path / "t.docx", config=hz_logo)
    doc = docx.Document(str(path))
    band = doc.tables[0].rows[0].cells[0]  # logo on a Slate band (logo for dark backgrounds)
    assert "{{ cover_logo_fig }}" in band.text and 'w:fill="243746"' in band._tc.xml
    title = next(p for p in doc.paragraphs if p.text == "{{ report_title }}")
    assert title.style.name == "Title" and doc.styles["Title"].font.size.pt == 42
    assert "PAGE" in doc.sections[0].footer._element.xml
    # The neutral preset keeps the banner cover, logo (if any) straight on the page.
    path2 = stp.reporting.create_one_plan_report_template(tmp_path / "t2.docx", config="default")
    doc2 = docx.Document(str(path2))
    assert len(doc2.tables) == 2 and "{{ cover_logo_fig }}" in [p.text for p in doc2.paragraphs]


def test_resolve_asset_path(tmp_path) -> None:
    from stplot.config import loader, resolve_asset_path

    fetched = resolve_asset_path(LOGO_URL)  # offline stand-in (conftest)
    assert fetched is not None and fetched.suffix == ".svg"
    own = tmp_path / "logo.png"
    own.write_bytes(b"x")
    assert resolve_asset_path(own) == own and resolve_asset_path(str(own)) == own
    assert resolve_asset_path("") is None and resolve_asset_path("no/such.png") is None
    assert not (Path(loader.__file__).parent / "presets" / "assets").exists()


def test_download_asset_caches(monkeypatch, tmp_path) -> None:
    import urllib.request

    from stplot.config import loader

    calls = []

    class _Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return b"<svg/>"

    def fake_open(req, timeout):
        calls.append(req.full_url)
        return _Resp()

    monkeypatch.undo()  # use the real downloader (conftest replaces it)
    monkeypatch.setattr(urllib.request, "urlopen", fake_open)
    monkeypatch.setattr(loader, "_ASSET_CACHE", {})
    url = "https://example.org/a/logo.svg"
    first = loader.resolve_asset_path(url)
    assert first is not None and first.read_bytes() == b"<svg/>" and first.suffix == ".svg"
    assert loader.resolve_asset_path(url) == first and len(calls) == 1


def test_logo_in_report_and_html(hz_logo, tmp_path) -> None:
    hz = hz_logo
    docx = pytest.importorskip("docx")
    pytest.importorskip("docxtpl")
    fig, ax = plt.subplots(figsize=(3, 2))
    fig.savefig(tmp_path / "f.png", dpi=50)
    plt.close(fig)
    tpl = stp.reporting.create_one_plan_report_template(tmp_path / "t.docx", config=hz)
    out = stp.reporting.render_docx_report(
        tpl,
        tmp_path / "o.docx",
        context={"cover_logo_fig": stp.config.resolve_asset_path(hz.document.logo_path)},
        figure_widths_mm={"cover_logo_fig": hz.document.logo_width_mm},
        config=hz,
    )
    doc = docx.Document(str(out))
    assert round(doc.inline_shapes[0].width.mm) == 70
    band = doc.tables[0].rows[0].cells[0]._tc.xml
    assert band.count("<pic:pic") == 1 and "svgBlip" in band  # Word shows the SVG itself
    names = {p.partname for p in doc.part.package.iter_parts()}
    assert any(str(n).endswith(".svg") for n in names)
    page = stp.reporting.build_html_companion(
        tmp_path / "c.html",
        title="T",
        sections=[{"title": "S", "items": [{"type": "image", "path": tmp_path / "f.png"}]}],
        config=hz,
    ).read_text(encoding="utf-8")
    assert 'class="hero-logo"' in page and "Calibri" in page
    plain = stp.reporting.build_html_companion(
        tmp_path / "d.html",
        title="T",
        sections=[{"title": "S", "items": [{"type": "image", "path": tmp_path / "f.png"}]}],
        config="default",
    ).read_text(encoding="utf-8")
    assert 'class="hero-logo"' not in plain


# --- non-colour cues ------------------------------------------------------------------------
def test_dot_matrix_cues(hz) -> None:
    df = pd.DataFrame(
        {
            "SiteID": ["S1", "S1", "S2"],
            "Indicator": ["N", "P", "N"],
            "Band": ["Pass", "Fail", "Fail"],
        }
    )
    kw = dict(site_col="SiteID", indicator_col="Indicator", result_col="Band", config=hz)
    fig, ax = stp.plots.compliance_dot_matrix(df, **kw)
    with_cues = len(ax.collections)
    plt.close(fig)
    fig, ax = stp.plots.compliance_dot_matrix(df, pattern_cues=False, **kw)
    assert with_cues - len(ax.collections) == 2  # one cross per Fail dot
    plt.close(fig)


def test_ring_map_and_pair_matrix_cues(hz, tmp_path) -> None:
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "webapp"))
    import sample_data

    raw = sample_data.make_one_plan_example()["state_df"]
    latest = stp.transform.disambiguate_labels(raw, config=hz)
    latest = latest[latest["Period"] == "2020-2025"]
    fig, ax = stp.plots.site_compliance_map(latest, config=hz)
    hatches = {p.get_hatch() for p in ax.patches}
    assert "////" in hatches
    stp.plots.save_figure(fig, tmp_path / "ring.png", config=hz)
    plt.close(fig)
    fig, ax = stp.plots.site_compliance_map(latest, pattern_cues=False, config=hz)
    assert "////" not in {p.get_hatch() for p in ax.patches}
    plt.close(fig)

    fig, ax = stp.plots.discharge_pair_matrix(latest, config=hz)
    n_cues = len(ax.collections)
    plt.close(fig)
    fig, ax = stp.plots.discharge_pair_matrix(latest, pattern_cues=False, config=hz)
    assert n_cues > len(ax.collections)
    plt.close(fig)
