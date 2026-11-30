# 44 — Combined State + Trend Publication Map

A single static GeoPandas map encoding both Current State (`NOF_Grade` fill colour) and Trend Direction (`▲` Improving, `●` Indeterminate, `▼` Degrading) simultaneously, with optional marker sizing by `|Percent.annual.change|`.

## Run

```bash
python examples/44_state_trend_map/example.py
```

## Script

See [example.py](example.py).

## Output

![Combined State + Trend Map](state_trend_map.png)
