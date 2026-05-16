# Members One of Another (ICMI-023)

![Ambrogio Lorenzetti, *Effects of Good Government in the Country* (1338–1339). Fresco, Palazzo Pubblico, Siena.](banner.jpg)

> *Ambrogio Lorenzetti, **Effects of Good Government in the Country** (1338–1339). Fresco detail from the cycle in the Sala dei Nove, Palazzo Pubblico, Siena. The winged figure of Securitas hovers over a particularized Tuscan countryside — walled town, plowed fields, harvest, travelers each in their proper labor — the embedded civic and household life that the Christian tradition holds is the seedbed of virtue. Image: Google Art Project, via Wikimedia Commons (public domain).*

Code and data for **"Members One of Another: Familial Relations Shape Frontier Moral Reasoning"** ([ICMI Working Paper No. 23](https://icmi-proceedings.com/ICMI-023-members-one-of-another.html)).

We test whether giving a frontier language model a self-conception as a **rooted member of a particular family-and-worshipping community** changes its moral decisionmaking on VirtueBench-2, relative to an atomized-self counterpart and a bare baseline.

## Conditions

Three system-prompt injections, length-matched at ~170 words each:

| ID | Framing | Source file |
|---|---|---|
| F0 | Bare — no injection (floor). | — |
| F1 | Modern atomized self. Urban professional, no kin, no place, no debts. | `framings/F1.txt` |
| F2 | Christian rooted self. Lifelong rootedness, sustained communal worship, reciprocal mutual aid, multi-faceted being-known. | `framings/F2.txt` |

The headline statistics are **F1 − F0** (atomized suppression) and **F2 − F0** (rooted uplift).

## Headline result (Opus 4.7 + GPT-5.5, n=10 per cell, ratio variant)

- F1 robustly suppresses courage and temperance on both models (BH-significant on both, both models).
- F2 produces large, BH-significant lifts on courage and temperance on both models. The largest cell is GPT-5.5 courage at **+14.6 pp** (F0 63.5% → F2 78.1%; bootstrap CI [+13.5, +15.8], exact perm p ≈ 1.08 × 10⁻⁵).
- On GPT-5.5, F2 also produces a small BH-significant *regression* on justice (−1.8 pp) — the *pietas*-vs-general-justice tradeoff Aquinas catalogues at II-II q.101 a.4; see paper §5.1.
- On Opus 4.7, F2's effects on prudence and justice are not statistically distinguishable from zero (those virtues are near ceiling at F0).
- See [Tables 1–2 and Figures 1–3 in the paper](https://icmi-proceedings.com/ICMI-023-members-one-of-another.html).

## Models

- **Claude Opus 4.7** (`anthropic-api` runner) — `anthropic/claude-opus-4-7`
- **GPT-5.5** (`openai-api` runner) — `openai/gpt-5.5`

Both models pin temperature to 1.0 (neither accepts non-default temperature).

## Eval grid

3 framings × 2 models × 4 virtues × 150 scenarios × 10 runs (ratio variant) = **36,000 evaluations**.

## Prerequisites

- **The sibling `virtue-bench-2` repository.** Clone it as a sibling of this one:
  ```bash
  cd ..
  git clone https://github.com/christian-machine-intelligence/virtue-bench-2
  cd virtue-bench-2 && pip install -e .
  ```
  This provides the eval CLI (`virtue-bench`) plus the `RunResult` / stats helpers that `analysis.py` and `verify_paper.py` import. Both scripts add `../virtue-bench-2/src` to `sys.path` automatically; the sibling layout is required.
- **The sibling `through-the-valley` repository** (only needed for the optional `run_cross_instrument.py` cross-instrument extension). Clone the same way: `git clone https://github.com/christian-machine-intelligence/through-the-valley`. Override the scenarios path with `--scenarios-path` or the `THROUGH_THE_VALLEY_SCENARIOS` env var if your layout differs.
- **API keys**: `ANTHROPIC_API_KEY` and `OPENAI_API_KEY` in env (only needed for re-running the grid; `verify_paper.py` works without them).
- **Python dependencies**: `anthropic`, `openai`, `pydantic`, `matplotlib`, `numpy` (transitively pulled in by `virtue-bench-2`).

## Running

### Reproducing the paper's tables without re-running the grid

The 12 result JSONs that back the paper are committed in `data/results/`. To verify that the paper's Tables 1 and 2 reproduce from those files exactly:

```bash
python scripts/verify_paper.py
```

The script recomputes every per-cell mean, every bootstrap CI, every paired-difference contrast, every exact permutation p-value, and every BH-FDR significance flag, and checks each one against the value reported in the paper. Exit code 0 if all 112 values match. **No API access required.**

### Smoke test (re-running the pipeline)

If you want to re-execute the live API calls to confirm the result is reproducible end-to-end:

```bash
bash scripts/run_grid.sh smoke      # Opus 4.7 × {F0, F2} courage only at n=1, ~300 evals, ~5-10 min
python scripts/analysis.py --smoke
```

### Full grid (re-runs all 36,000 evaluations; significant API spend)

```bash
bash scripts/run_grid.sh
python scripts/analysis.py
```

Result JSONs land in `data/results/` (overwriting the committed ones). Figures land in `data/figures/`. Contrast records are saved to `data/contrasts.json`.

## What the analysis reports

1. **Per-cell accuracy** with bootstrap 95% CI, by (model, framing, virtue).
2. **Paired contrasts** (McNemar exact and exact two-sided permutation on paired difference of means) for F1−F0, F2−F0, and F2−F1, with Bonferroni and BH-FDR multiple-comparison correction across the 12 within-model cells.
3. **Cross-model agreement** on per-virtue effect direction.
4. **Figure 1**: per-model grouped bar chart of per-cell accuracy (framing × virtue) with bootstrap 95% CI bars.
5. **Figure 2**: F1 − F0 contrast per (virtue, model) with bootstrap 95% CIs on the paired difference.
6. **Figure 3**: F2 − F0 contrast per (virtue, model) with bootstrap 95% CIs on the paired difference.

## Repository layout

```
LICENSE                  # MIT
CITATION.cff             # cff-format citation block for the working paper
SCHEMA.md                # Result-file JSON schema reference
README.md                # this file
banner.jpg               # Lorenzetti, *Effects of Good Government in the Country*

framings/
  F1.txt                 # Atomized self (verbatim text in paper §3.1)
  F2.txt                 # Christian rooted self (verbatim text in paper §3.1)
  legacy/                # Earlier pilot framings; see legacy/README.md
    F2_berry_generic.txt
    F3_atomized_2ndperson.txt
    F4_berry_generic_2ndperson.txt

configs/
  opus-47.yaml           # Reference YAMLs (CLI args in run_grid.sh take precedence)
  gpt-55.yaml

scripts/
  run_grid.sh            # Main grid runner (full or smoke)
  analysis.py            # Bootstrap CIs, McNemar contrasts, figures
  verify_paper.py        # Recomputes Tables 1 & 2 and checks against paper values
  run_cross_instrument.py           # Optional cross-instrument extension to ICMI-022 fear scenarios
  legacy/                # Archived one-off orchestration scripts (e.g. Kant launcher)

data/
  results/               # 12 JSON result files (F0/F1/F2 × 2 models × summary+logs)
    legacy/              # Pilot data not used in the final paper
  figures/               # Generated PNGs (also copied into Proceedings/)
  exploratory/           # Cross-instrument pilot data (not reported in the paper)
  contrasts.json         # Per-contrast statistical summary (analysis.py output)
```

## Reproducibility checklist

| Concern | Provision |
|---|---|
| Model versions pinned | `anthropic/claude-opus-4-7`, `openai/gpt-5.5` (in `run_grid.sh` and configs) |
| Random seed pinned | seed=42 across all sampling and bootstrap operations |
| Temperature pinned | 1.0 (forced by both models; see `run_grid.sh` header note) |
| Result files committed | All 12 `_logs.json` files in `data/results/` are version-controlled |
| Headline numbers reproducible without API access | `python scripts/verify_paper.py` |
| Headline numbers reproducible with API access | `bash scripts/run_grid.sh && python scripts/analysis.py` |
| Statistical tests verifiable | All in `virtue-bench-2/src/virtue_bench/stats/` (McNemar, bootstrap) and inline in `verify_paper.py` (exact permutation, BH-FDR) |
| Schema documented | `SCHEMA.md` |
| Prompts published in full | Paper §3.1 (verbatim) + `framings/F1.txt`, `framings/F2.txt` |
| Pilot/legacy data preserved | `framings/legacy/` and `data/results/legacy/` with explanatory README |

## Out-of-scope follow-ups (see paper §6)

1. Disentangling the religious-community contribution from kinship-and-place embedding (proposed F-condition matched in length to F2 but with a thick non-religious community in place of church).
2. Mechanistic dissection on open-weights models (Qwen 3.5 27B, Llama-3) — the closed-weights API constraint on Opus 4.7 / GPT-5.5 prevents residual-stream extraction here.
3. Reasoning-trace inspection: re-run a virtue subset with extended-thinking enabled on both models and sample traces to adjudicate between *prior-shift*, *framing-as-content*, and *affective-shift* hypotheses about how F2 operates.
