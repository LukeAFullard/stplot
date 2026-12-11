# 63 — One Plan FMU summary card (`stplot.plots.one_plan_fmu_card`)

The FMU card is the first figure of each FMU chapter in the One Plan report. The
period defaults to the latest in the data and the comparison to the one before; the
change compares the same sites in both periods (`consistent_sites=False` to compare
all results). Pass `boundary=` (FMU polygons) to outline the FMU on the locator map.

Uses the synthetic One Plan demo data (`webapp/sample_data.py`).

## Run

```bash
python examples/63_one_plan_fmu_card/example.py
```

## Script

See [example.py](example.py).

## Output

### Manawatu, Final results counted (preset default)

![Manawatu, Final results counted (preset default)](one_plan_fmu_card.png)

### Rangitikei, Final and Interim counted

![Rangitikei, Final and Interim counted](one_plan_fmu_card_final_interim.png)
