# Running the revision experiments

All commands run from the repository root with the project's Python environment; the API key is read from `.env`.
Results go to `benchmark/results/revision/`. Every command can be interrupted and started again:
finished cells (arm × task × repetition) are skipped.

E4 (rule-based planner without an LLM) is already done (`e4_rule_planner.json`).

## Order of priority

| # | Command | What it answers | Approx. size |
|---|---|---|---|
| 1 | `python benchmark/revision_experiments.py --exp reps --reps 3` | W3: three independent repetitions of the main comparison (mean ± SD), wall contact in Obstacle, AST rejections, trial time; saved vs. default calibration | 4 arms × 6 tasks × 3 reps = 2,160 trials |
| 2 | `python benchmark/revision_experiments.py --exp w2` | W2: why "RoboTeach without task parsing" (71) is below "four cameras" (106) | 3 arms × 180 = 540 trials |
| 3 | `python benchmark/revision_experiments.py --exp calib2 --reps 3` | W1: redesigned calibration (3×3 parameter search, `gpt-6-luna` judge, 3 scenes per candidate, no text rules), safe lift off | 162 search trials + 2 arms × 180 × 3 |
| 4 | `python benchmark/revision_experiments.py --exp fair --reps 1` | W4b: four cameras given the written success conditions of all tasks | 2 arms × 180 |
| 5 | `python benchmark/revision_experiments.py --exp verbal_emb --reps 1` | W4c: verbal correction with embedding retrieval instead of LLM-written task names | 6 short calibrations + 180 trials |

Useful options: `--workers 4` (parallel PyBullet processes; raise it if the machine has more cores),
`--tasks T1_STACK_ORDERED,...` and `--arms name1,name2` to run a part, `--judge-model gpt-6-luna`.

After the runs:

```bash
python benchmark/revision_analysis.py      # writes benchmark/results/revision/summary.md and summary.json
```

## What each trial records

`success`, `failure_code`, `wall_contact_robot_steps`, `wall_contact_cube_steps` (Obstacle wall touched at any physics step),
`plans`, `empty_plans`, `ast_rejected`, `runtime_errors`, `trial_time_s`; per cell also LLM calls, tokens and mean LLM latency.
