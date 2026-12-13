"""Templated Word (.docx), HTML companion and Excel report-pack generation helpers."""

from stplot.reporting.captions import CaptionTracker, generate_figure_caption
from stplot.reporting.data_rules import one_plan_data_rules
from stplot.reporting.excel import export_excel_report_pack
from stplot.reporting.glossary import ONE_PLAN_GLOSSARY, one_plan_glossary
from stplot.reporting.html_companion import build_html_companion
from stplot.reporting.one_plan import build_one_plan_report
from stplot.reporting.templates import (
    create_npsfm_report_template,
    create_one_plan_report_template,
)
from stplot.reporting.word import (
    add_report_table,
    add_styled_table,
    apply_document_styles,
    compress_docx_images,
    create_starter_docx_template,
    fit_figures_to_page,
    render_docx_report,
)

__all__ = [
    "build_one_plan_report",
    "compress_docx_images",
    "fit_figures_to_page",
    "CaptionTracker",
    "add_report_table",
    "add_styled_table",
    "apply_document_styles",
    "build_html_companion",
    "create_npsfm_report_template",
    "create_one_plan_report_template",
    "create_starter_docx_template",
    "export_excel_report_pack",
    "generate_figure_caption",
    "one_plan_data_rules",
    "one_plan_glossary",
    "ONE_PLAN_GLOSSARY",
    "render_docx_report",
]
