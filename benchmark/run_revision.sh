#!/usr/bin/env bash
# Runs every API-based revision experiment in priority order, in the background, with a log.
# Usage (from anywhere):  bash benchmark/run_revision.sh            # starts in the background
#                         tail -f benchmark/results/revision/run.log # follow progress
# Safe to start again after an interruption: finished cells are skipped.
set -u
cd "$(dirname "$0")/.."
WORKERS="${WORKERS:-$(( $(nproc) > 8 ? 8 : $(nproc) ))}"
LOG=benchmark/results/revision/run.log
mkdir -p benchmark/results/revision

if [ "${1:-}" != "--foreground" ]; then
  nohup bash "$0" --foreground >> "$LOG" 2>&1 &
  echo "Started in the background (PID $!, $WORKERS workers). Progress: tail -f $LOG"
  exit 0
fi

PY="${PYTHON:-python3}"
[ -x .venv/bin/python ] && PY=.venv/bin/python
[ -x venv/bin/python ] && PY=venv/bin/python

run() { echo "=== $(date '+%F %T') $* ==="; "$PY" benchmark/revision_experiments.py "$@" --workers "$WORKERS" || { echo "!!! stopped at: $*"; exit 1; }; }

run --exp reps --reps 3
run --exp w2
run --exp calib2 --reps 3
run --exp fair --reps 1
run --exp verbal_emb --reps 1
"$PY" benchmark/revision_analysis.py
echo "=== $(date '+%F %T') all revision experiments finished ==="
