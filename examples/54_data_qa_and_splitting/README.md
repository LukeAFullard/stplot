# 54 — Pre-Flight Data QA Audit & Full vs Preliminary Splitting

Runs [`audit_results_data`](../../src/stplot/transform/qa.py) to flag missing columns, `nOK`/`FilterOK` data-sufficiency counts, duplicate keys, unassigned FMUs, missing coordinates, and unmapped indicator codes, then cleanly splits results via [`split_full_and_preliminary`](../../src/stplot/transform/qa.py) so full results (`nOK == "OK"`) and preliminary results are never silently mixed or dropped.

## Run

```bash
python examples/54_data_qa_and_splitting/example.py
```

## Script

See [example.py](example.py) and generated [qa_summary.csv](qa_summary.csv).
