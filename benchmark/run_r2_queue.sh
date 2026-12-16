#!/usr/bin/env bash
# Runs remaining Round-2 P0 & P1 API experiments in strict priority order (resumable per cell).
set -euo pipefail
cd "$(dirname "$0")/.."
PY="venv/bin/python"
WORKERS="${WORKERS:-8}"

echo "=== $(date '+%F %T') [1/6] P0 factorial (2x2 + parser subcomponents) ==="
"$PY" benchmark/r2_p0_experiments.py --exp factorial --reps 3 --workers "$WORKERS"

echo "=== $(date '+%F %T') [2/6] P0 ablation & 3-rep DR / low-friction ==="
"$PY" benchmark/r2_p0_experiments.py --exp ablation_dr --reps 3 --workers "$WORKERS"

echo "=== $(date '+%F %T') [3/6] P0 oracle-aligned calibration search & 3-rep eval ==="
"$PY" benchmark/r2_p0_experiments.py --exp calib_aligned --reps 3 --workers "$WORKERS"

echo "=== $(date '+%F %T') [4/6] P1 LLM JSON parser + Hybrid router (180 known scenes) ==="
"$PY" benchmark/r2_p1_experiments.py --exp json_hybrid --workers "$WORKERS"

echo "=== $(date '+%F %T') [5/6] P1 expanded generalization v2 (5 tasks x 5 phrasings) ==="
"$PY" benchmark/r2_p1_experiments.py --exp gen_v2 --workers "$WORKERS"

echo "=== $(date '+%F %T') [6/6] P1 k=1.2 LLM + closed-loop VLM + Groq gpt-oss-120b ==="
"$PY" benchmark/r2_p1_experiments.py --exp k12_cl_open --workers "$WORKERS"

echo "=== $(date '+%F %T') Recomputing full round-2 statistics ==="
"$PY" benchmark/r2_full_analysis.py
echo "=== $(date '+%F %T') ALL ROUND-2 EXPERIMENTS COMPLETE ==="
