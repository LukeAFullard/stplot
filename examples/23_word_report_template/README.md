# 23 — Starter Word (`.docx`) Report Template & Automated Assembly

Generates a clean A4 starter Word template at [templates/state_trends_report_template.docx](../../templates/state_trends_report_template.docx) and populates it with pre-generated figures, captions, commentary, and a color-coded FMU vs Whole Region Word table using `stplot.reporting.render_docx_report`.

## Customizing the Template

Open [templates/state_trends_report_template.docx](../../templates/state_trends_report_template.docx) in Microsoft Word to add your council logo, cover page, custom heading styles, or additional narrative sections — just keep the `{{ ... }}` Jinja placeholders intact:

| Placeholder | Type | Description |
|---|---|---|
| `{{ report_title }}` | Text | Main report title (also shown in running header) |
| `{{ subtitle }}` | Text | Subtitle beneath main title |
| `{{ reporting_period }}` | Text | Reporting period (e.g., `2021 – 2025`) |
| `{{ author }}` | Text | Team / author name (also shown in footer) |
| `{{ executive_summary }}` | Text | Executive summary paragraph |
| `{{ fmu_map_fig }}` / `{{ fmu_map_caption }}` | Image / Text | Spatial overview map + caption |
| `{{ state_commentary }}` | Text | Commentary on state results |
| `{{ state_bar_fig }}` / `{{ state_bar_caption }}` | Image / Text | State band chart + caption |
| `{{ trend_commentary }}` | Text | Commentary on trend results |
| `{{ trend_bar_fig }}` / `{{ trend_bar_caption }}` | Image / Text | Trend chart + caption |
| `{{ one_plan_fig }}` / `{{ one_plan_caption }}` | Image / Text | One Plan compliance chart + caption |

## Run

```bash
python examples/23_word_report_template/example.py
```

## Script

See [example.py](example.py).
