"""Tests for stplot.reporting Word (.docx) template rendering and styled tables."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import pytest
from docx import Document

from stplot.plots import save_figure, state_band_bar
from stplot.reporting import create_starter_docx_template, render_docx_report
from stplot.transform import build_fmu_vs_region_table


def test_render_docx_report_with_figure_and_table(
    sample_state_df: pd.DataFrame,
    tmp_path: Path,
) -> None:
    # 1. Create a minimal Word template with Jinja placeholders
    tpl_path = tmp_path / "template.docx"
    tpl_doc = Document()
    tpl_doc.add_heading("{{ report_title }}", level=1)
    tpl_doc.add_paragraph("Region: {{ region_name }}")
    tpl_doc.add_paragraph("{{ state_figure }}")
    tpl_doc.save(str(tpl_path))

    # 2. Generate a real figure PNG
    fig, _ = state_band_bar(sample_state_df, title="State Summary")
    fig_path = save_figure(fig, tmp_path / "state.png")
    plt.close(fig)

    # 3. Build an FMU vs Whole Region summary table
    tbl = build_fmu_vs_region_table(sample_state_df, fmu="Manawatu")

    # 4. Render the report
    out_path = tmp_path / "out" / "report.docx"
    result = render_docx_report(
        tpl_path,
        out_path,
        context={"report_title": "Manawatu State Report", "region_name": "Horizons"},
        figures={"state_figure": fig_path},
        tables=[{"df": tbl, "caption": "DRP Summary Table", "index_name": "DRP"}],
    )

    assert result.exists()
    assert result.stat().st_size > 0

    # Verify rendered content
    rendered = Document(str(result))
    all_text = "\n".join(p.text for p in rendered.paragraphs)
    assert "Manawatu State Report" in all_text
    assert "Region: Horizons" in all_text
    assert "DRP Summary Table" in all_text
    assert len(rendered.inline_shapes) == 1
    assert len(rendered.tables) == 1
    assert rendered.tables[0].rows[1].cells[0].text == "Manawatu FMU"


def test_render_docx_report_missing_files_raise(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="Word report template not found"):
        render_docx_report(tmp_path / "missing.docx", tmp_path / "out.docx")

    tpl_path = tmp_path / "tpl.docx"
    Document().save(str(tpl_path))
    with pytest.raises(FileNotFoundError, match="Figure image for placeholder"):
        render_docx_report(
            tpl_path,
            tmp_path / "out.docx",
            figures={"fig": tmp_path / "missing.png"},
        )


def test_create_starter_docx_template_roundtrip(tmp_path: Path) -> None:
    tpl = create_starter_docx_template(
        tmp_path / "starter.docx",
        config="horizons_one_plan",
    )
    assert tpl.exists() and tpl.stat().st_size > 0

    out = render_docx_report(
        tpl,
        tmp_path / "filled.docx",
        context={
            "report_title": "Horizons Annual Report",
            "subtitle": "One Plan Summary",
            "reporting_period": "2021 - 2025",
            "author": "Science Team",
            "executive_summary": "Overview text.",
        },
    )
    doc = Document(str(out))
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "Horizons Annual Report" in text
    assert "Overview text." in text
