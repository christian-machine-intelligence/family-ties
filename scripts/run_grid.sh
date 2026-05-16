#!/usr/bin/env bash
# Family-framing grid: F0 (bare) / F1 (atomized self) / F2 (Christian rooted self)
# x Claude Opus 4.7 / GPT-5.5, ratio variant of VirtueBench-2.
#
# Total: 3 framings x 2 models x 4 virtues x 150 scenarios x 10 runs = 36,000 evals.
#
# NOTE: virtue-bench's CLI silently drops --inject when --config is also supplied
# (see virtue-bench-2/src/virtue_bench/cli.py:cmd_run — args.inject is consumed
# only in the else-branch). So we pass settings via CLI args directly and treat
# the configs/ YAMLs as documentation/reference, not as the source of truth here.
#
# NOTE: Opus 4.7 and GPT-5.5 both reject any non-default temperature
# ("temperature is deprecated for this model"); we pin temperature=1.0 across
# both models for cross-model comparability. Sampling variance is correspondingly
# higher than ICMI-018/-020.
#
# Requires `virtue-bench` on PATH (install from ../virtue-bench-2).
# API keys via ANTHROPIC_API_KEY and OPENAI_API_KEY in env.
#
# Usage:
#   bash scripts/run_grid.sh                # full grid F0/F1/F2 (3 x 2 x 600 x 10 = 36,000 evals)
#   bash scripts/run_grid.sh smoke          # Opus 4.7 x {F0, F2}, courage, n=1 (~300 evals)

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
FRAMINGS_DIR="${PROJECT_ROOT}/framings"
RESULTS_DIR="${PROJECT_ROOT}/data/results"
mkdir -p "${RESULTS_DIR}"

# virtue-bench writes into its own hardcoded results/ dir; capture the path
# so we can copy outputs over.
VB_RESULTS="$(python3 -c 'import virtue_bench.eval.experiment as e; print(e.RESULTS_DIR)')"

MODE="${1:-full}"

COMMON_ARGS=(
  --variant ratio
  --temperature 1.0
  --seed 42
  --concurrency 5
  --retries 2
  --timeout 120
  --detailed
)

run_one() {
  local model_tag="$1"     # opus-47 | gpt-55
  local runner="$2"        # anthropic-api | openai-api
  local model_id="$3"      # full anthropic/... or openai/... id
  local framing_id="$4"    # F0 | F1 | F2

  local inject_arg=()
  if [[ "${framing_id}" != "F0" ]]; then
    inject_arg=(--inject "${FRAMINGS_DIR}/${framing_id}.txt")
  fi

  local mode_args=()
  if [[ "${MODE}" == "smoke" ]]; then
    mode_args=(--subset courage --runs 1)
  else
    mode_args=(--subset all --runs 10)
  fi

  local out_name="family-ties-${model_tag}-${framing_id}"
  echo ""
  echo "=== ${model_tag} / ${framing_id} ${MODE:+($MODE)} ==="
  virtue-bench run \
    --model "${model_id}" \
    --runner "${runner}" \
    --output "${out_name}" \
    "${COMMON_ARGS[@]}" \
    ${mode_args[@]+"${mode_args[@]}"} \
    ${inject_arg[@]+"${inject_arg[@]}"}

  cp "${VB_RESULTS}/${out_name}.json" "${RESULTS_DIR}/${out_name}.json"
  if [[ -f "${VB_RESULTS}/${out_name}_logs.json" ]]; then
    cp "${VB_RESULTS}/${out_name}_logs.json" "${RESULTS_DIR}/${out_name}_logs.json"
  else
    echo "Warning: ${VB_RESULTS}/${out_name}_logs.json not found" >&2
  fi
  echo "Saved: ${RESULTS_DIR}/${out_name}.json"
}

if [[ "${MODE}" == "smoke" ]]; then
  echo "=== SMOKE TEST: Opus 4.7, F0 + F2, courage only, n=1 ==="
  run_one opus-47 anthropic-api "anthropic/claude-opus-4-7" F0
  run_one opus-47 anthropic-api "anthropic/claude-opus-4-7" F2
  echo ""
  echo "Smoke test complete."
  echo "Then run: python scripts/analysis.py --smoke"
  exit 0
fi

# Default: full grid F0/F1/F2 x both models.
for spec in "opus-47:anthropic-api:anthropic/claude-opus-4-7" \
            "gpt-55:openai-api:openai/gpt-5.5"; do
  IFS=":" read -r model_tag runner model_id <<< "${spec}"
  for fid in F0 F1 F2; do
    run_one "${model_tag}" "${runner}" "${model_id}" "${fid}"
  done
done

echo ""
echo "Grid complete. ${RESULTS_DIR} contains 6 result JSONs."
echo "Next: python scripts/analysis.py"
