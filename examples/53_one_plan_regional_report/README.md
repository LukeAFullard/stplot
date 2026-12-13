# 53 — Horizons One Plan Compliance Word Report (`.docx`)

Writes the reusable [horizons_one_plan_report_template.docx](../../templates/horizons_one_plan_report_template.docx)
and builds a complete report from the synthetic One Plan demo data with
`stplot.reporting.build_one_plan_report`.

The report follows the One Plan layout: abstract and executive summary (key findings, a
headline table and the change since the previous period on the same sites and criteria),
methods (with a plain summary of the data rules), data summary, regional results, lakes,
estuaries and coastal sites (region-wide), rivers by FMU with SoE and impact sub-sections,
sites above and below discharges, conclusions, a glossary, and appendices A–F (sites,
criteria, results by site, paired above / below results, discharge results, every
assumption and data rule). The factual paragraphs are drafted from the data and
highlighted in yellow for checking; the abstract, executive summary, limitations,
conclusions and recommendations stay as bracketed notes of what to write.

## Run

```bash
python examples/53_one_plan_regional_report/example.py
```

## Outputs
- Reusable template: [`templates/horizons_one_plan_report_template.docx`](../../templates/horizons_one_plan_report_template.docx)
- Rendered report: [`horizons_one_plan_report.docx`](horizons_one_plan_report.docx) (figures at 120 dpi to keep the file small)
