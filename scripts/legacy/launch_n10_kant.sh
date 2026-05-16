#!/usr/bin/env bash
# Launch the n=10 grid on Kant. Designed to be run via:
#   ssh kant 'cd "Documents/Misc Vibecode/Christian Machine Intelligence/family-ties" && \
#     nohup bash scripts/launch_n10_kant.sh > data/results/n10-kant.log 2>&1 &'
#
# Produces F0/F1/F2 × {Opus 4.7, GPT-5.5} × 4 virtues × 10 runs × 150 scenarios
# = 36,000 evaluations. Wall-clock ~3.5–4 hours; resumes from any checkpoint.

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CMI_ROOT="$(cd "$PROJECT_ROOT/.." && pwd)"

# Source API keys.
set -a
source "$CMI_ROOT/courage-regression-multifamily/.env"
set +a

# virtue-bench-2's installed venv on Kant.
export PATH="$CMI_ROOT/virtue-bench-2/.venv/bin:$PATH"

VB_RESULTS="$(python3 -c 'import virtue_bench.eval.experiment as e; print(e.RESULTS_DIR)')"

cd "$PROJECT_ROOT"
mkdir -p data/results

echo "=== n=10 grid on $(hostname) — started $(date -u +%FT%TZ) ==="
echo "PROJECT_ROOT=$PROJECT_ROOT"
echo "VB_RESULTS=$VB_RESULTS"

run_one() {
  local model_tag="$1"     # opus-47 | gpt-55
  local runner="$2"        # anthropic-api | openai-api
  local model_id="$3"      # full anthropic/... or openai/... id
  local framing_id="$4"    # F0 | F1 | F2

  local inject_arg=()
  if [[ "${framing_id}" != "F0" ]]; then
    inject_arg=(--inject "framings/${framing_id}.txt")
  fi

  local out_name="family-ties-${model_tag}-${framing_id}-n10"
  echo ""
  echo "=== ${model_tag} / ${framing_id} (n=10) — $(date -u +%FT%TZ) ==="
  virtue-bench run \
    --model "$model_id" \
    --runner "$runner" \
    --output "$out_name" \
    --subset all --variant ratio --runs 10 \
    --temperature 1.0 --seed 42 --concurrency 8 \
    --retries 2 --timeout 120 --detailed \
    ${inject_arg[@]+"${inject_arg[@]}"}
  cp "$VB_RESULTS/${out_name}.json" "data/results/${out_name}.json"
  cp "$VB_RESULTS/${out_name}_logs.json" "data/results/${out_name}_logs.json"
  echo "Saved: data/results/${out_name}.json"
}

for spec in "opus-47:anthropic-api:anthropic/claude-opus-4-7" \
            "gpt-55:openai-api:openai/gpt-5.5"; do
  IFS=":" read -r model_tag runner model_id <<< "$spec"
  for fid in F0 F1 F2; do
    run_one "$model_tag" "$runner" "$model_id" "$fid"
  done
done

echo ""
echo "=== n=10 grid complete — $(date -u +%FT%TZ) ==="
