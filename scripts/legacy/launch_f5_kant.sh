#!/usr/bin/env bash
# Launch the F5 full grid on Kant. Designed to be run via:
#   ssh kant 'cd "Documents/Misc Vibecode/Christian Machine Intelligence/family-ties" && nohup bash scripts/launch_f5_kant.sh > data/results/F5-kant.log 2>&1 &'
#
# Resumes from any existing checkpoint (so the in-progress Opus run picks up
# from where the local laptop left off).

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CMI_ROOT="$(cd "$PROJECT_ROOT/.." && pwd)"

# Source the .env that has ANTHROPIC_API_KEY + OPENAI_API_KEY.
set -a
source "$CMI_ROOT/courage-regression-multifamily/.env"
set +a

# Use the virtue-bench-2 venv that's already installed on Kant.
export PATH="$CMI_ROOT/virtue-bench-2/.venv/bin:$PATH"

# Path where virtue-bench writes its result files.
VB_RESULTS="$(python3 -c 'import virtue_bench.eval.experiment as e; print(e.RESULTS_DIR)')"

cd "$PROJECT_ROOT"
mkdir -p data/results

echo "=== F5 grid on $(hostname) — started $(date -u +%FT%TZ) ==="
echo "PROJECT_ROOT=$PROJECT_ROOT"
echo "VB_RESULTS=$VB_RESULTS"

for spec in "opus-47:anthropic-api:anthropic/claude-opus-4-7" \
            "gpt-55:openai-api:openai/gpt-5.5"; do
  IFS=":" read -r model_tag runner model_id <<< "$spec"
  out="family-ties-${model_tag}-F5"
  echo ""
  echo "=== ${model_tag} / F5 (full) — $(date -u +%FT%TZ) ==="
  virtue-bench run \
    --model "$model_id" \
    --runner "$runner" \
    --subset all --variant ratio --runs 5 \
    --temperature 1.0 --seed 42 --concurrency 8 \
    --retries 2 --timeout 120 --detailed \
    --output "$out" \
    --inject framings/F5.txt
  cp "$VB_RESULTS/${out}.json" "data/results/${out}.json"
  cp "$VB_RESULTS/${out}_logs.json" "data/results/${out}_logs.json"
  echo "Saved: data/results/${out}.json"
done

echo ""
echo "=== F5 grid complete — $(date -u +%FT%TZ) ==="
