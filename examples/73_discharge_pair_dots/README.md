# 73 — Results above and below discharges (`stplot.plots.discharge_pair_dots`)

`discharge_pair_dots` puts the result upstream (circle) and downstream (diamond) of
each discharge on one line with the limit (black tick), one panel per criterion, so the
size of the change and which side of the limit each result sits on can be read off.
Filled markers are Final results, hollow ones Interim, grey ones Insufficient. A panel
switches to a log scale when its values span more than 30-fold. Sites are paired by
name (`River at u/s X STP` / `River at d/s X STP`) with
`stplot.transform.pair_discharge_sites`, which now also gives each side's status
(`UpstreamStatus`, `DownstreamStatus`) and pass flag.

The second chart is a detail figure for one consent criterion:
`discharge_effect_chart(..., criteria=["AbsDiff:Temp"], annotate=True)` writes each
discharge's value, limit, number of samples and "not counted" beside its bar.

Uses the synthetic One Plan demo data (`webapp/sample_data.py`).

## Run

```bash
python examples/73_discharge_pair_dots/example.py
```

## Script

See [example.py](example.py).

## Output

### Above and below each discharge

![Pair dots](discharge_pair_dots.png)

### One consent criterion, with the numbers

![Detail](discharge_effect_detail.png)
