# 74 — Best-to-worst site order and smaller Word reports (`stplot.transform.order_sites_by_compliance`)

`order_sites_by_compliance` ranks sites by the share of criteria they meet, then by how
far their results sit inside (or outside) their limits (the average of log10(limit /
result)). Sites with no counted result come last. Use the list as `site_order=` or with
`stplot.transform.apply_site_order`; `worst_first=True` reverses it.

`stplot.reporting.fit_figures_to_page` shrinks pictures taller than a set height
(keeping their shape) and `stplot.reporting.compress_docx_images` stores chart images
with fewer colours: they look the same and the file is much smaller (photos and
logos that would change are left alone). `render_docx_report` and
`build_one_plan_report` apply both with `max_figure_height_mm=` / `compress_images=`,
or from `config.document`.

Uses the synthetic One Plan demo data (`webapp/sample_data.py`).

## Run

```bash
python examples/74_site_order_and_word_cleanup/example.py
```

Prints the site order and the size of the Word file before and after the clean-up
(about 220 KB → 80 KB here).

## Script

See [example.py](example.py).

## Output

![Dot matrix, best site first](dot_matrix_best_first.png)
