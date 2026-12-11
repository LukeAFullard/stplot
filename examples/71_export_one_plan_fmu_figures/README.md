# 71 — Export every FMU's figures at once (`stplot.plots.export_one_plan_fmu_figures`)

Each entry has `name`, `<figure>_fig` and `<figure>_caption` for the figures in
`figures=` (default card, ranking, map) and a `summary` paragraph; the generated
summaries are in [summaries.md](summaries.md). `zip_path=` also writes a ZIP and
`fmus=` picks FMUs (default all). With `boundary=`, each FMU map frames the whole FMU.
`build_one_plan_report` calls this for its FMU chapters.

Uses the synthetic One Plan demo data (`webapp/sample_data.py`).

## Run

```bash
python examples/71_export_one_plan_fmu_figures/example.py
```

## Script

See [example.py](example.py).

## Output

### Manawatu card

![Manawatu card](figures/Manawatu_card.png)

### Manawatu ranking

![Manawatu ranking](figures/Manawatu_ranking.png)

### Manawatu map (whole FMU in view)

![Manawatu map (whole FMU in view)](figures/Manawatu_map.png)
