"""Tests enforcing full stplot API coverage and sync for the stlite web app."""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt

import stplot as stp

matplotlib.use("Agg")

REPO_ROOT = Path(__file__).resolve().parents[1]
WEBAPP_DIR = REPO_ROOT / "webapp"
if str(WEBAPP_DIR) not in sys.path:
    sys.path.insert(0, str(WEBAPP_DIR))

import build as webapp_build  # noqa: E402
import registry  # noqa: E402
import sample_data  # noqa: E402


def test_io_api_fully_covered() -> None:
    expected = set(stp.io.__all__)
    covered = set(registry.IO_REGISTRY) | set(registry.NOT_APPLICABLE.get("io", {}))
    missing = expected - covered
    assert not missing, f"Unregistered stplot.io symbols in webapp/registry.py: {sorted(missing)}"


def test_transform_api_fully_covered() -> None:
    expected = set(stp.transform.__all__)
    covered = set(registry.TRANSFORM_REGISTRY) | set(registry.NOT_APPLICABLE.get("transform", {}))
    missing = expected - covered
    assert not missing, (
        f"Unregistered stplot.transform symbols in webapp/registry.py: {sorted(missing)}"
    )


def test_plots_api_fully_covered() -> None:
    expected = set(stp.plots.__all__)
    covered = (
        set(registry.PLOT_SPECS)
        | set(registry.PLOT_HELPERS_REGISTRY)
        | set(registry.NOT_APPLICABLE.get("plots", {}))
    )
    missing = expected - covered
    assert not missing, (
        f"Unregistered stplot.plots symbols in webapp/registry.py: {sorted(missing)}"
    )


def test_reporting_api_fully_covered() -> None:
    expected = set(stp.reporting.__all__)
    covered = set(registry.REPORTING_REGISTRY) | set(registry.NOT_APPLICABLE.get("reporting", {}))
    missing = expected - covered
    assert not missing, (
        f"Unregistered stplot.reporting symbols in webapp/registry.py: {sorted(missing)}"
    )


def test_registered_plot_functions_exist() -> None:
    for name in registry.PLOT_SPECS:
        assert hasattr(stp.plots, name), f"Registered plot {name!r} does not exist in stplot.plots"


def test_webapp_index_html_in_sync() -> None:
    index_path = WEBAPP_DIR / "index.html"
    assert index_path.exists(), "webapp/index.html is missing; run `python webapp/build.py`"
    assert index_path.read_text(encoding="utf-8") == webapp_build.build_html(), (
        "webapp/index.html is out of sync with webapp/app.py / registry.py / sample_data.py; "
        "run `python webapp/build.py`"
    )


def test_sample_data_and_headless_plot_smoke(tmp_path: Path) -> None:
    npsfm = sample_data.make_npsfm_example()
    cfg = stp.load_config("npsfm_lawa")
    df = npsfm["state_df"]
    latest = df[(df["npID"] == "DRP") & (df["Period"] == "2020-2025")]

    fig, _ax = stp.plots.state_band_bar(latest, config=cfg)
    out_png = tmp_path / "state_band_bar.png"
    stp.plots.save_figure(fig, out_png, config=cfg)
    plt.close(fig)
    assert out_png.exists() and out_png.stat().st_size > 0

    pfig = stp.plots.state_lollipop(latest, config=cfg)
    assert pfig is not None

    one_plan = sample_data.make_one_plan_example()
    op_cfg = stp.load_config("horizons_one_plan")
    op_df = stp.transform.derive_pass_fail(one_plan["state_df"], config=op_cfg)
    fig2, _ax2 = stp.plots.pass_fail_bar(op_df, config=op_cfg)
    plt.close(fig2)

    tpl = stp.reporting.create_starter_docx_template(tmp_path / "tpl.docx")
    out_docx = tmp_path / "out.docx"
    stp.reporting.render_docx_report(
        tpl, out_docx, context={"report_title": "Test", "summary_text": "OK"}
    )
    assert out_docx.exists() and out_docx.stat().st_size > 0


def test_webapp_stplot_calls_and_registry_params_valid() -> None:
    """Verify every stp.* call in webapp/app.py and every PlotSpec param matches real signatures."""
    import ast
    import inspect

    for name, spec in registry.PLOT_SPECS.items():
        fn = getattr(stp.plots, name)
        sig = inspect.signature(fn)
        valid = set(sig.parameters.keys())
        has_var_kw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values())
        if not has_var_kw:
            for cp in spec.col_params:
                assert cp.param in valid, f"PlotSpec {name}: unknown col_param {cp.param!r}"
            for ek in spec.extra_params:
                assert ek in valid, f"PlotSpec {name}: unknown extra_param {ek!r}"

    tree = ast.parse((WEBAPP_DIR / "app.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        src = ast.unparse(node.func)
        if not src.startswith("stp."):
            continue
        obj = stp
        for part in src.split(".")[1:]:
            assert hasattr(obj, part), f"webapp/app.py:{node.lineno}: missing attribute {src}"
            obj = getattr(obj, part)
        if callable(obj):
            sig = inspect.signature(obj)
            valid = set(sig.parameters.keys())
            has_var_kw = any(
                p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()
            )
            if not has_var_kw:
                for kw in node.keywords:
                    if kw.arg is not None:
                        assert kw.arg in valid, (
                            f"webapp/app.py:{node.lineno}: invalid kwarg {kw.arg!r} for {src}"
                        )


def test_default_plot_title_follows_slice() -> None:
    spec = registry.PLOT_SPECS["state_band_bar"]
    assert registry.default_plot_title(spec) == spec.label
    assert registry.default_plot_title(spec, indicator="(All)", period="(All)") == spec.label
    title = registry.default_plot_title(
        spec, indicator="DRP", period="2020-2025", labels={"DRP": "Dissolved Reactive P"}
    )
    assert title == f"Dissolved Reactive P — {spec.label}, 2020-2025"


def test_gallery_lists_every_template() -> None:
    """docs/gallery.md has a heading and a picture for every chart in the app."""
    gallery = REPO_ROOT / "docs" / "gallery.md"
    assert gallery.exists(), "docs/gallery.md is missing; run `python webapp/make_gallery.py`"
    text = gallery.read_text(encoding="utf-8")
    missing = [name for name in registry.PLOT_SPECS if f"### `{name}`" not in text]
    assert not missing, (
        f"Not in docs/gallery.md: {missing}; run `python webapp/make_gallery.py`"
    )
    for line in text.splitlines():
        if line.startswith("![") and "](gallery/" in line:
            img = line.split("](", 1)[1].rstrip(")")
            assert (gallery.parent / img).exists(), f"Missing gallery picture {img}"
