"""Tests for stplot.plots.annotations (Matplotlib and Plotly)."""

from __future__ import annotations

from dataclasses import replace

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pytest

import stplot as stp
from stplot.plots import (
    add_callout,
    add_reference_band,
    add_reference_line,
    add_source_note,
    relabel,
)


@pytest.fixture
def cfg():
    return stp.load_config("npsfm_lawa")


def _mpl():
    fig, ax = plt.subplots()
    ax.bar(["A", "B", "C"], [10, 40, 25], label="Sites")
    ax.legend(title="Old")
    return fig, ax


def test_mpl_annotations_and_save(cfg, tmp_path):
    fig, ax = _mpl()
    add_reference_line(ax, 30, label="Target", config=cfg)
    add_reference_line(ax, 1, axis="x", label="Mid", config=cfg)
    add_reference_band(ax, 20, 5, label="Band C", config=cfg)
    add_callout(ax, "Highest", xy=(1, 40), offset=(-20, 10), config=cfg)
    relabel(
        ax,
        title="New title",
        xlabel="FMU",
        ylabel="%",
        legend_title="Key",
        legend_labels={"Sites": "All sites"},
    )
    add_source_note(fig, "Source: test", config=cfg)
    add_source_note(fig, "Source: replaced", config=cfg)  # replaces, not duplicates
    notes = [t.get_text() for t in fig.texts]
    assert notes == ["Source: replaced"]
    assert ax.get_title() == "New title" and ax.get_xlabel() == "FMU"
    assert ax.get_legend().get_title().get_text() == "Key"
    assert [t.get_text() for t in ax.get_legend().get_texts()] == ["All sites"]
    assert any(t.get_text() == " Target" for t in ax.texts)
    assert any(t.get_text() == "Highest" for t in ax.texts)
    out = stp.save_figure(fig, tmp_path / "annotated.png", config=cfg)
    assert out.exists()
    plt.close(fig)


def test_source_note_default_from_config(cfg):
    fig, _ax = _mpl()
    add_source_note(fig, config=cfg)  # default preset has no note
    assert fig.texts == []
    c = replace(cfg, theme=replace(cfg.theme, source_note="Data: Council"))
    add_source_note(fig, config=c)
    assert [t.get_text() for t in fig.texts] == ["Data: Council"]
    plt.close(fig)
    assert stp.load_config("horizons_one_plan").theme.source_note.startswith("Source:")


def test_bad_inputs(cfg):
    fig, ax = _mpl()
    with pytest.raises(ValueError, match="axis"):
        add_reference_line(ax, 1, axis="z", config=cfg)
    with pytest.raises(TypeError):
        add_callout("not a plot", "x", xy=(0, 0), config=cfg)
    plt.close(fig)


def test_plotly_annotations(cfg, tmp_path):
    go = pytest.importorskip("plotly.graph_objects")
    fig = go.Figure(go.Bar(x=["A", "B"], y=[1, 3], name="Sites"))
    add_reference_line(fig, 2, label="Target", config=cfg)
    add_reference_band(fig, 0.5, 1.5, axis="y", label="Band", config=cfg)
    add_callout(fig, "Peak", xy=("B", 3), config=cfg)
    relabel(
        fig,
        title="T",
        xlabel="X",
        ylabel="Y",
        legend_title="L",
        legend_labels={"Sites": "All sites"},
    )
    add_source_note(fig, "Source: a", config=cfg)
    add_source_note(fig, "Source: b", config=cfg)
    texts = [a.text for a in fig.layout.annotations]
    assert "Source: b" in texts and "Source: a" not in texts and "Peak" in texts
    assert fig.data[0].name == "All sites"
    assert fig.layout.xaxis.title.text == "X"
    assert fig.layout.margin.b >= 80
    out = stp.save_figure(fig, tmp_path / "annotated.html", config=cfg)
    assert out.exists()
