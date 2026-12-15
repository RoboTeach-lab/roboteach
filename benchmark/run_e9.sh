#!/usr/bin/env bash
# E9: task types the parser does not know (LLM flexibility). About 20-30 minutes.
#   bash benchmark/run_e9.sh
#   tail -f benchmark/results/revision/run_e9.log
set -u
cd "$(dirname "$0")/.."
WORKERS="${WORKERS:-$(( $(nproc) > 8 ? 8 : $(nproc) ))}"
LOG=benchmark/results/revision/run_e9.log
mkdir -p benchmark/results/revision

if [ "${1:-}" != "--foreground" ]; then
  nohup bash "$0" --foreground >> "$LOG" 2>&1 &
  echo "Started in the background (PID $!, $WORKERS workers). Progress: tail -f $LOG"
  exit 0
fi

PY="${PYTHON:-python3}"
[ -x .venv/bin/python ] && PY=.venv/bin/python
[ -x venv/bin/python ] && PY=venv/bin/python

echo "=== $(date '+%F %T') e9 generalization ==="
"$PY" benchmark/generalization_experiment.py --trials 30 --workers "$WORKERS" || { echo "!!! e9 stopped"; exit 1; }
echo "=== $(date '+%F %T') e9 finished ==="
