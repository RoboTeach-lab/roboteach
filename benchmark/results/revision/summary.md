# Revision experiments summary

## e4_rule_planner

| arm | reps | mean ± SD (/180) | pooled % [95% CI] | wall-strict mean | per-task (rep1) | AST rej. | empty | s/trial |
|---|---|---|---|---|---|---|---|---|
| rule_planner | 1 | 161 ± 0.0 | 89.44 [84.1–93.14] | 161 ± 0.0 | {'Tower': 18, 'Row': 28, 'Diagonal': 25, 'Box': 30, 'Swap': 30, 'Obstacle': 30} | 0 | 0 | 4.82 |
| rule_planner_dr | 1 | 154 ± 0.0 | 85.56 [79.68–89.95] | 154 ± 0.0 | {'Tower': 14, 'Row': 26, 'Diagonal': 27, 'Box': 29, 'Swap': 30, 'Obstacle': 28} | 0 | 0 | 4.78 |
| rule_planner_no_lift | 1 | 128 ± 0.0 | 71.11 [64.1–77.24] | 110 ± 0.0 | {'Tower': 23, 'Row': 15, 'Diagonal': 19, 'Box': 24, 'Swap': 29, 'Obstacle': 18} | 0 | 0 | 3.14 |

## Paired tests (exact McNemar, Holm-Bonferroni over all tests below)

| comparison | b | c | p | p (Holm) |
|---|---|---|---|---|
