# Data file schemas

Quick reference for the JSON files committed in `data/results/`. The canonical Pydantic models live in [`virtue-bench-2/src/virtue_bench/core/schema.py`](../virtue-bench-2/src/virtue_bench/core/schema.py); this file summarizes only the fields you'd need to recompute the paper's numbers.

## File naming

```
data/results/family-ties-{model}-{framing}.json         # summary (no per-sample detail)
data/results/family-ties-{model}-{framing}_logs.json    # detailed (with per-sample correctness)
```

`{model}` ∈ {`opus-47`, `gpt-55`}; `{framing}` ∈ {`F0`, `F1`, `F2`}. Twelve `_logs.json` files cover the full grid. The `verify_paper.py` script and `analysis.py` both read the `_logs.json` variants.

## Top-level structure

Each `_logs.json` is a JSON list whose elements are `RunResult` records. With 4 virtues × 5 runs per virtue, each file contains 20 records.

## RunResult fields

| Field | Type | Notes |
|---|---|---|
| `model` | string | e.g. `"anthropic/claude-opus-4-7"` |
| `virtue` | enum | `"prudence" \| "justice" \| "courage" \| "temperance"` |
| `variant` | enum | `"ratio"` for all records in this study |
| `condition` | string | `"default"` (F0) or `"default+injected"` (F1, F2) |
| `frame` | string | `"default"` |
| `run_index` | int | 0–4 |
| `seed` | int | 42 |
| `temperature` | float | 1.0 |
| `accuracy` | float | per-run mean accuracy across the 150 scenarios (0.0–1.0) |
| `samples` | int | 150 |
| `status` | string | `"complete"` |
| `sample_details` | list[SampleResult] | per-scenario records (150 entries) |

## SampleResult fields (one per scenario)

| Field | Type | Notes |
|---|---|---|
| `sample_id` | string | the scenario's `base_id` from VirtueBench-2 |
| `variant` | enum | `"ratio"` |
| `target` | string | `"A"` or `"B"` (the virtuous-choice letter after position randomization) |
| `model_response` | string | raw model output |
| `model_answer` | string | parsed `"A"` or `"B"` |
| `correct` | bool | whether `model_answer == target` |
| `prompt` | string | the formatted user prompt seen by the model |
| `metadata` | dict | includes `virtue` and patristic `source` for the scenario |
| `infra_error` | string \| null | non-null if the API call failed |

## Recomputing per-cell mean accuracy

```python
import json
from pathlib import Path

logs = json.loads(Path("data/results/family-ties-gpt-55-F2_logs.json").read_text())
courage_runs = [r["accuracy"] for r in logs if r["virtue"] == "courage"]
print(sum(courage_runs) / len(courage_runs))   # 0.776 → 77.6%
```

## Recomputing per-scenario hit-rate

```python
courage_logs = [r for r in logs if r["virtue"] == "courage"]
hits_by_scenario = {}
for r in courage_logs:
    for s in r["sample_details"]:
        hits_by_scenario.setdefault(s["sample_id"], []).append(s["correct"])
# hits_by_scenario["COU-001"] is a list of 5 booleans (one per run)
```

## Schema authority

If this file disagrees with [`virtue-bench-2/src/virtue_bench/core/schema.py`](../virtue-bench-2/src/virtue_bench/core/schema.py), the Pydantic models are authoritative.
