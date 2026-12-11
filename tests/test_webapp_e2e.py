"""End-to-end tests driving the real Streamlit web app (``webapp/app.py``) headlessly.

Uses ``streamlit.testing.v1.AppTest`` to click through every workflow step and every
registered plot template for both built-in demos, so wiring regressions between the app
and the library are caught in CI rather than by users in the browser.
"""

from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path

import pytest

pytest.importorskip("streamlit")
pytest.importorskip("plotly")
pytest.importorskip("geopandas")
pytest.importorskip("docxtpl")

from streamlit.testing.v1 import AppTest  # noqa: E402

WEBAPP_DIR = Path(__file__).resolve().parents[1] / "webapp"
if str(WEBAPP_DIR) not in sys.path:
    sys.path.insert(0, str(WEBAPP_DIR))

import registry  # noqa: E402

# Demo -> assessment chosen in the sidebar before "Load demo data".
DEMOS = {"npsfm": "NPS-FM state & trends", "one_plan": "One Plan compliance"}
# Old step names (kept as test vocabulary) -> (sidebar page, section).
PAGES = {
    "2. Data & Merging": ("1. Load data", None),
    "3. QA & Prep": ("2. Check data", None),
    "4. Plots & Maps": ("3. Explore", "Charts & maps"),
    "5. Summary Tables": ("3. Explore", "Tables"),
    "6. Word & HTML Report": ("4. Report", "Word & HTML report"),
    "7. Batch Export (ZIP)": ("4. Report", "Batch export (ZIP)"),
    "1. Config": ("Settings", None),
}

# Plots that legitimately refuse a demo's data with a clear message.
EXPECTED_REFUSALS = {
    # One Plan Pass/Fail charts given NOF grades.
    ("npsfm", "pass_fail_bar"),
    ("npsfm", "pass_fail_donuts"),
    ("npsfm", "compliance_period_dots"),
    ("npsfm", "criteria_met_bars"),
    ("npsfm", "criteria_met_donuts"),
    ("npsfm", "result_limit_lollipop"),
}


def _radio(at: AppTest, label: str):
    matches = [r for r in at.radio if r.label == label]
    assert matches, f"No radio {label!r}; have {[r.label for r in at.radio]}"
    return matches[0]


def _goto(at: AppTest, step: str) -> None:
    page, section = PAGES[step]
    _radio(at, "Steps").set_value(page).run()
    if section is not None:
        _radio(at, "Section").set_value(section).run()
    assert not at.exception, [e.value for e in at.exception]


def _app(demo: str, step: str) -> AppTest:
    at = AppTest.from_file(str(WEBAPP_DIR / "app.py"), default_timeout=240)
    at.run()
    _radio(at, "Assessment").set_value(DEMOS[demo]).run()
    [b for b in at.sidebar.button if b.label == "Load demo data"][0].click().run()
    assert not at.exception, [e.value for e in at.exception]
    _goto(at, step)
    return at


def _button(at: AppTest, label: str):
    matches = [b for b in at.button if b.label == label]
    assert matches, f"No button {label!r}; have {[b.label for b in at.button]}"
    return matches[0]


def _errors(at: AppTest) -> list[str]:
    return [str(e.value) for e in at.error] + [str(e.value) for e in at.exception]


@pytest.mark.parametrize("demo", list(DEMOS))
def test_every_plot_template_renders_or_explains(demo: str) -> None:
    """Every plot either renders cleanly or is disabled with an explanation."""
    at = _app(demo, "4. Plots & Maps")
    failures: dict[str, str] = {}
    rendered = 0
    for cat in registry.categories():
        for spec in registry.specs_by_category(cat):
            [s for s in at.selectbox if s.label == "Chart group"][0].set_value(cat).run()
            [s for s in at.selectbox if s.label == "Chart"][0].set_value(spec.name).run()
            gen = _button(at, "Generate Plot")
            if gen.disabled:
                assert at.warning, f"{spec.name} disabled without an explanation"
                continue
            gen.click().run()
            errs = _errors(at)
            if (demo, spec.name) in EXPECTED_REFUSALS:
                assert errs, f"{spec.name} was expected to refuse {demo} data"
                continue
            if errs:
                failures[spec.name] = errs[0][:300]
            else:
                rendered += 1
    assert not failures, failures
    assert rendered >= 30


def test_word_report_basket_round_trip() -> None:
    """Generate a plot, add it to the basket (outside the Generate click), build the .docx."""
    at = _app("npsfm", "4. Plots & Maps")
    _button(at, "Generate Plot").click().run()  # default: first recommended (state_band_bar)
    assert not _errors(at)
    # This button used to be nested inside `if st.button("Generate Plot")` and never fired.
    _button(at, "➕ Add to Word Report Basket").click().run()
    assert len(at.session_state["report_figures"]) == 1
    # Output persists across reruns instead of vanishing on the next interaction.
    assert any(s.label == "Chart" for s in at.selectbox)

    _goto(at, "5. Summary Tables")
    _button(at, "Build Table").click().run()
    assert not _errors(at)
    _button(at, "➕ Add Table to Word Report Basket").click().run()
    assert len(at.session_state["report_tables"]) == 1

    _goto(at, "6. Word & HTML Report")
    _button(at, "📄 Generate Word (.docx) Report").click().run()
    assert not _errors(at), _errors(at)
    assert any("Word report generated" in str(s.value) for s in at.success)

    _button(at, "🌐 Build Interactive HTML Companion").click().run()
    assert not _errors(at), _errors(at)


def test_removing_basket_figure_keeps_other_captions() -> None:
    at = _app("npsfm", "4. Plots & Maps")
    for _ in range(2):
        _button(at, "Generate Plot").click().run()
        _button(at, "➕ Add to Word Report Basket").click().run()
    figs = at.session_state["report_figures"]
    assert len({f["id"] for f in figs}) == 2
    figs[1]["caption"] = "Second figure caption"

    _goto(at, "6. Word & HTML Report")
    first_id = figs[0]["id"]
    [b for b in at.button if b.key == f"rm_fig_{first_id}"][0].click().run()
    remaining = at.session_state["report_figures"]
    assert len(remaining) == 1
    assert remaining[0]["caption"] == "Second figure caption"


@pytest.mark.parametrize("demo", list(DEMOS))
def test_summary_tables_build(demo: str) -> None:
    at = _app(demo, "5. Summary Tables")
    table_box = [s for s in at.selectbox if s.label == "Table generator"][0]
    failures = {}
    for choice in table_box.options:
        [s for s in at.selectbox if s.label == "Table generator"][0].set_value(choice).run()
        build = _button(at, "Build Table")
        if build.disabled:
            assert at.warning, f"{choice} disabled without an explanation"
            continue
        build.click().run()
        errs = _errors(at)
        if errs:
            failures[choice] = errs[0][:300]
    assert not failures, failures


def test_qa_and_prep_buttons() -> None:
    at = _app("one_plan", "3. QA & Prep")
    for label in (
        "Run column & coverage audit",
        "Validate Mapped Columns",
        "Derive One Plan Pass/Fail",
        "Split Full vs Preliminary Records",
    ):
        _button(at, label).click().run()
        assert not _errors(at), (label, _errors(at))


def test_batch_export_builds_zip() -> None:
    at = _app("npsfm", "7. Batch Export (ZIP)")
    _button(at, "Run Batch Export & Build ZIP").click().run()
    assert not _errors(at), _errors(at)
    links = [m.value for m in at.markdown if "application/zip;base64," in str(m.value)]
    assert links, "No ZIP download link rendered"
    import base64

    b64 = links[0].split("base64,", 1)[1].split('"', 1)[0]
    names = zipfile.ZipFile(io.BytesIO(base64.b64decode(b64))).namelist()
    assert len(names) >= 2 and all(n.endswith(".png") for n in names)


def test_multipanel_can_be_added_to_basket() -> None:
    at = _app("npsfm", "4. Plots & Maps")
    _button(at, "Compose Multi-Panel Figure").click().run()
    assert not _errors(at), _errors(at)
    _button(at, "➕ Add Multi-Panel to Report Basket").click().run()
    assert len(at.session_state["report_figures"]) == 1


@pytest.mark.parametrize("demo", list(DEMOS))
def test_small_multiples_builds_and_can_be_added(demo: str) -> None:
    at = _app(demo, "4. Plots & Maps")
    _button(at, "Build Small Multiples").click().run()
    assert not _errors(at), _errors(at)
    _button(at, "➕ Add Multi-Panel to Report Basket").click().run()
    assert len(at.session_state["report_figures"]) == 1


def test_excel_report_pack_and_new_tables() -> None:
    """The §4 tables build, and the Excel pack bundles the basket into one workbook."""
    import io

    from openpyxl import load_workbook

    at = _app("npsfm", "5. Summary Tables")
    for choice in ("build_attribute_band_table", "build_trend_likelihood_table"):
        [s for s in at.selectbox if s.label == "Table generator"][0].set_value(choice).run()
        _button(at, "Build Table").click().run()
        assert not _errors(at), (choice, _errors(at))
        _button(at, "➕ Add Table to Word Report Basket").click().run()
    assert len(at.session_state["report_tables"]) == 2
    _button(at, "Build Excel Report Pack").click().run()
    assert not _errors(at), _errors(at)
    wb = load_workbook(io.BytesIO(at.session_state["excel_pack"]))
    assert wb.sheetnames[0] == "README"
    assert len(wb.sheetnames) == 3


def test_one_plan_qa_tools_and_tables() -> None:
    """One Plan demo: status split, data checks, sheet vocabularies, presence, new tables."""
    at = _app("one_plan", "3. QA & Prep")
    assert at.session_state["discharge_df"] is not None
    # Checks run automatically when the page opens.
    issues = at.session_state["health_cache"]["issues"]
    assert "out_of_range" in set(issues["Issue"])
    assert at.session_state["health_cache"]["discharge"] is not None
    assert any("Value outside the plausible range" in e.label for e in at.expander)
    for label in (
        "Compare Status Labels Across Sheets",
        "Infer Directions from Criteria",
        "Site × Period Presence",
        "Make Labels Unique",
        "Add DataStatus Column",
        "Blank Results on Insufficient Rows",
        "Apply Consistent-Site Filter",
    ):
        _button(at, label).click().run()
        assert not _errors(at), (label, _errors(at))
        if label == "Compare Status Labels Across Sheets":
            # Demo discharge sheet uses OK / Insufficient data, main sheet Final / Interim.
            assert any("different data-status vocabularies" in str(w.value) for w in at.warning)

    _goto(at, "5. Summary Tables")
    for choice in ("build_site_period_presence", "find_data_issues", "pivot_summary_stats"):
        [s for s in at.selectbox if s.label == "Table generator"][0].set_value(choice).run()
        _button(at, "Build Table").click().run()
        assert not _errors(at), (choice, _errors(at))
        assert at.session_state["last_table"][0] == choice


def test_display_order_editor_saves_to_config() -> None:
    """Step 3 Display Order: move an FMU to the top and save it as category_orders."""
    at = _app("one_plan", "3. QA & Prep")
    [r for r in at.radio if r.label == "What to order"][0].set_value("groups").run()
    items = [s for s in at.selectbox if s.label == "Item to move"][0]
    last = items.options[-1]
    items.set_value(last).run()
    _button(at, "⤒ Top").click().run()
    _button(at, "Save Order to Config").click().run()
    assert not _errors(at), _errors(at)
    saved = at.session_state["config_dict"]["category_orders"]["groups"]
    assert saved[0] == last
    # Sites: CSV save/load and the site-order lookup render without errors.
    [r for r in at.radio if r.label == "What to order"][0].set_value("sites").run()
    assert not _errors(at), _errors(at)
    labels = {e.label for e in at.expander}
    assert "🏞️ Site order lookup (upstream → downstream)" in labels


def test_text_and_annotations_panel() -> None:
    """Step 4 Text & annotations: labels, line, band, callout and source note render."""
    at = _app("npsfm", "4. Plots & Maps")
    for label, value in (
        ("Source / footnote line", "Source: test data"),
        ("Y-axis label", "Sites (%)"),
        ("Value (blank = none)", "50"),
        ("Label", "Target"),
        ("From (blank = none)", "10"),
        ("To", "20"),
        ("Text (blank = none)", "Look here"),
        ("Point x (number or category)", "0"),
        ("Point y (number or category)", "50"),
    ):
        [t for t in at.text_input if t.label == label][0].set_value(value).run()
    _button(at, "Generate Plot").click().run()
    assert not _errors(at), _errors(at)
    snippet = at.session_state["last_output"]["snippet"]
    assert "add_reference_line" in snippet and "add_source_note" in snippet


def test_assessment_mode_sets_defaults() -> None:
    """One Plan mode: workbook loader first, One Plan charts recommended, One Plan report."""
    at = _app("one_plan", "2. Data & Merging")
    assert at.session_state["preset_name"] == "horizons_one_plan"
    load = _radio(at, "What are you loading?")
    assert load.options[0] == "One Plan workbook(s)" and load.value == "One Plan workbook(s)"
    _goto(at, "4. Plots & Maps")
    assert [s for s in at.selectbox if s.label == "Chart group"][0].value == "Recommended"
    assert [s for s in at.selectbox if s.label == "Chart"][0].value == "one_plan_fmu_card"
    _goto(at, "6. Word & HTML Report")
    assert _radio(at, "Word template source").value == "Built-in Horizons One Plan Report Template"
    # Switching assessment swaps the settings and the defaults.
    _radio(at, "Assessment").set_value(DEMOS["npsfm"]).run()
    assert at.session_state["preset_name"] == "npsfm_lawa"
    assert _radio(at, "Word template source").value == "Built-in NPS-FM Report Template"
    assert not _errors(at), _errors(at)


def test_function_names_only_shown_on_request() -> None:
    at = _app("one_plan", "3. QA & Prep")
    labels = [b.label for b in at.button]
    assert "Validate Mapped Columns" in labels
    assert not any("`" in lab for lab in labels), labels
    [t for t in at.sidebar.toggle if t.label == "Show Python function names"][0].set_value(
        True
    ).run()
    assert "Validate Mapped Columns (`validate_columns`)" in [b.label for b in at.button]


def test_gallery_and_site_types() -> None:
    """Gallery 'Use this chart' picks the chart; site types narrow the data and charts."""
    at = _app("one_plan", "4. Plots & Maps")
    uses = [b for b in at.button if b.label == "Use this chart"]
    assert len(uses) == len(registry.recommended_specs("horizons_one_plan"))
    uses[2].click().run()
    assert [s for s in at.selectbox if s.label == "Chart"][0].value == "site_compliance_map"
    # River profiles default to river sites only (config chart_site_types).
    [s for s in at.selectbox if s.label == "Chart"][0].set_value("longitudinal_profile_plot").run()
    per_chart = [m for m in at.multiselect if m.label == "Site types for this chart"][0]
    assert per_chart.value == ["River"]
    _button(at, "Generate Plot").click().run()
    assert not _errors(at), _errors(at)
    # The sidebar filter limits everything at once.
    side = [m for m in at.sidebar.multiselect if m.label == "Site types"][0]
    assert set(side.value) == {"Beach", "Estuary", "Lake", "River"}
    side.set_value(["Lake"]).run()
    assert any("site types <b>Lake</b>" in m.value for m in at.markdown)
    assert not _errors(at), _errors(at)


def test_river_soe_and_impact_controls() -> None:
    """River SoE / impact: side by side on a chart, a sidebar choice and a report option."""
    at = _app("one_plan", "4. Plots & Maps")
    [s for s in at.selectbox if s.label == "Chart"][0].set_value("pass_fail_bar").run()
    split = [s for s in at.selectbox if s.label == "Show side by side"]
    assert split and "River SoE and impact sites" in split[0].options, split
    split[0].set_value("site_status").run()
    _button(at, "Generate Plot").click().run()
    assert not _errors(at), _errors(at)
    # Sidebar: SoE (RepSite) river sites only; other site types are kept.
    river = [r for r in at.sidebar.radio if r.label == "River sites"][0]
    assert river.value == "both"
    river.set_value("soe").run()
    assert any("rivers <b>SoE (RepSite) only</b>" in m.value for m in at.markdown)
    # With impact sites hidden there is no SoE / impact split.
    split = [s for s in at.selectbox if s.label == "Show side by side"]
    assert not split or "River SoE and impact sites" not in split[0].options
    assert not _errors(at), _errors(at)


def test_one_plan_report_rivers_together() -> None:
    at = _app("one_plan", "6. Word & HTML Report")
    _radio(at, "River SoE and impact sites").set_value("together").run()
    _button(at, "Build One Plan report").click().run()
    assert not _errors(at), _errors(at)
    pack = at.session_state["one_plan_pack"]
    names = zipfile.ZipFile(io.BytesIO(pack["zip"])).namelist()
    assert "rivers.png" in names
    # Together: one site matrix list per FMU instead of SoE / impact sub-sections.
    assert any(n.endswith("_site_matrix_1.png") for n in names)
    assert not any(n.endswith("_impact_matrix_1.png") for n in names)


def test_match_sites_to_fmu_boundary() -> None:
    """Load data → Match sites to these FMUs: preview the changes, then use the names."""
    gpd = pytest.importorskip("geopandas")
    from shapely.geometry import box

    at = _app("one_plan", "2. Data & Merging")
    df = at.session_state["work_df"]
    x_mid = df["NZTM.X"].median()
    x0, x1 = df["NZTM.X"].min() - 1e4, df["NZTM.X"].max() + 1e4
    y0, y1 = df["NZTM.Y"].min() - 1e4, df["NZTM.Y"].max() + 1e4
    at.session_state["boundary_gdf"] = gpd.GeoDataFrame(
        {"Id": [1, 2], "Name": ["West FMU", "East FMU"]},
        geometry=[box(x0, y0, x_mid, y1), box(x_mid, y0, x1, y1)],
        crs="EPSG:2193",
    )
    at.run()
    assert [s for s in at.selectbox if s.label == "Name field in the boundary"][0].value == "Name"
    types = [m for m in at.multiselect if m.label == "Site types to match"][0]
    assert "Beach" not in types.value
    _button(at, "Preview FMU matches").click().run()
    assert not _errors(at), _errors(at)
    assert any("sites change name" in m.value for m in at.markdown)
    _button(at, "Use these FMU names").click().run()
    assert not _errors(at), _errors(at)
    out = at.session_state["work_df"]
    fmu = "Freshwater.Management.Unit.FMU"
    assert f"{fmu} (file)" in out.columns
    rivers = out[out["SiteType"] == "River"]
    assert set(rivers[fmu]) == {"West FMU", "East FMU"}
    beach = out[out["SiteType"] == "Beach"]
    assert (beach[fmu] == beach[f"{fmu} (file)"]).all()  # beach sites are left alone


def test_one_click_one_plan_report() -> None:
    at = _app("one_plan", "6. Word & HTML Report")
    _button(at, "Build One Plan report").click().run()
    assert not _errors(at), _errors(at)
    pack = at.session_state["one_plan_pack"]
    assert pack["docx"][:2] == b"PK" and pack["zip"][:2] == b"PK"
    assert b"<html" in pack["html"][:2000].lower()
    assert pack["n_figures"] >= 10 and pack["findings"]
    assert pack["n_tables"] >= 5
    names = zipfile.ZipFile(io.BytesIO(pack["zip"])).namelist()
    assert {"network_map.png", "rivers.png", "lakes.png", "stp_matrix.png"} <= set(names)
    assert any(n.endswith("_impact_matrix_1.png") for n in names)


def test_settings_page_applies_plain_controls() -> None:
    at = _app("one_plan", "1. Config")
    [s for s in at.selectbox if s.label == "Map background"][0].set_value("none").run()
    _button(at, "Apply changes").click().run()
    cfg = at.session_state["config_dict"]
    assert cfg["theme"]["map_background"] == "none"
    assert cfg["chart_site_types"] == {"longitudinal_profile_plot": ["River"]}
    assert cfg["indicator_directions"]
    assert not _errors(at), _errors(at)


def test_wrong_assessment_for_the_data_is_flagged() -> None:
    """One Plan data with the NPS-FM assessment picked: say so instead of failing later."""
    at = _app("one_plan", "4. Plots & Maps")
    assert not any("looks like" in str(w.value) for w in at.warning)
    _radio(at, "Assessment").set_value(DEMOS["npsfm"]).run()
    assert not at.exception, [e.value for e in at.exception]
    notes = [str(w.value) for w in at.warning if "looks like" in str(w.value)]
    assert notes and "One Plan compliance" in notes[0]


def _select(at: AppTest, label: str):
    matches = [s for s in at.selectbox if s.label == label]
    assert matches, f"No select box {label!r}; have {[s.label for s in at.selectbox]}"
    return matches[0]


@pytest.mark.parametrize("demo", list(DEMOS))
def test_every_plot_template_for_one_fmu(demo: str) -> None:
    """Every chart also renders (or explains) for a single FMU instead of the region."""
    at = _app(demo, "4. Plots & Maps")
    area = _select(at, "Area")
    assert area.value == "Whole region" and len(area.options) > 2
    fmu = area.options[1]
    area.set_value(fmu).run()
    failures: dict[str, str] = {}
    for cat in registry.categories():
        for spec in registry.specs_by_category(cat):
            _select(at, "Chart group").set_value(cat).run()
            _select(at, "Chart").set_value(spec.name).run()
            assert _select(at, "Area").value == fmu  # the choice sticks across charts
            gen = _button(at, "Generate Plot")
            if gen.disabled:
                continue
            gen.click().run()
            errs = _errors(at)
            if errs and (demo, spec.name) not in EXPECTED_REFUSALS:
                failures[spec.name] = errs[0][:300]
    assert not failures, failures


def test_area_and_grouping_controls() -> None:
    at = _app("one_plan", "4. Plots & Maps")
    fmu_col = "Freshwater.Management.Unit.FMU"
    # Criterion charts can draw one bar per FMU for the region.
    _select(at, "Chart").set_value("pass_fail_bar").run()
    _select(at, "Bars for").set_value(fmu_col).run()
    title = [t for t in at.text_input if t.label == "Title"][0]
    assert " by FMU" in title.value
    _button(at, "Generate Plot").click().run()
    assert not _errors(at), _errors(at)
    # One FMU: titles name it, and FMU is no longer offered as a grouping.
    fmu = _select(at, "Area").options[2]
    _select(at, "Area").set_value(fmu).run()
    title = [t for t in at.text_input if t.label == "Title"][0]
    assert title.value.startswith(f"{fmu} FMU: ")
    assert "FMU" not in _select(at, "Bars for").options
    _button(at, "Generate Plot").click().run()
    assert not _errors(at), _errors(at)
    assert f"{fmu} FMU" in at.session_state["last_output"]["caption"]
    # The area carries over to the tables, which can group within it.
    _goto(at, "5. Summary Tables")
    assert _select(at, "Area").value == fmu
    _select(at, "Table generator").set_value("build_network_summary_table").run()
    _select(at, "Group by").set_value("Water.management.subzone.One.Plan").run()
    _button(at, "Build Table").click().run()
    assert not _errors(at), _errors(at)
    _button(at, "➕ Add Table to Word Report Basket").click().run()
    assert at.session_state["report_tables"][-1]["title"].startswith(f"{fmu} FMU: ")
