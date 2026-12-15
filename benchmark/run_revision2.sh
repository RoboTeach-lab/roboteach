#!/usr/bin/env bash
# Second batch of revision experiments (reviewer 2). Start it after run_revision.sh has finished:
#   bash benchmark/run_revision2.sh
#   tail -f benchmark/results/revision/run2.log
set -u
cd "$(dirname "$0")/.."
WORKERS="${WORKERS:-$(( $(nproc) > 8 ? 8 : $(nproc) ))}"
LOG=benchmark/results/revision/run2.log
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

run --exp sensitivity
run --exp judge_audit
"$PY" benchmark/revision_analysis.py
echo "=== $(date '+%F %T') second batch finished ==="
