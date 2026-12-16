# Revision experiments summary

## e1_repetitions

| arm | reps | mean ± SD (/180) | pooled % [95% CI] | wall-strict mean | per-task (rep1) | AST rej. | empty | s/trial |
|---|---|---|---|---|---|---|---|---|
| single_camera | 3 | 68.67 ± 4.04 | 38.15 [34.15–42.32] | 67.67 ± 3.21 | {'Tower': 5, 'Row': 8, 'Diagonal': 15, 'Box': 10, 'Swap': 5, 'Obstacle': 28} | 2 | 13 | 8.73 |
| four_cameras | 3 | 93.33 ± 6.66 | 51.85 [47.64–56.04] | 91.33 ± 5.69 | {'Tower': 5, 'Row': 9, 'Diagonal': 22, 'Box': 7, 'Swap': 22, 'Obstacle': 30} | 2 | 1 | 9.54 |
| roboteach | 3 | 152.33 ± 1.53 | 84.63 [81.34–87.43] | 152.33 ± 1.53 | {'Tower': 18, 'Row': 28, 'Diagonal': 26, 'Box': 20, 'Swap': 30, 'Obstacle': 29} | 0 | 0 | 12.06 |
| roboteach_default | 3 | 151.33 ± 3.06 | 84.07 [80.75–86.92] | 151.33 ± 3.06 | {'Tower': 18, 'Row': 28, 'Diagonal': 23, 'Box': 22, 'Swap': 29, 'Obstacle': 28} | 1 | 0 | 11.47 |

- single_camera stacking tasks under stricter thresholds: {'trials': 150, 'paper (32 mm, 0.35 rad)': 76, 'strict (20 mm, 0.20 rad)': 65, 'very strict (10 mm, 0.10 rad)': 52}
- four_cameras stacking tasks under stricter thresholds: {'trials': 150, 'paper (32 mm, 0.35 rad)': 109, 'strict (20 mm, 0.20 rad)': 99, 'very strict (10 mm, 0.10 rad)': 87}
- roboteach stacking tasks under stricter thresholds: {'trials': 150, 'paper (32 mm, 0.35 rad)': 135, 'strict (20 mm, 0.20 rad)': 120, 'very strict (10 mm, 0.10 rad)': 85}
- roboteach_default stacking tasks under stricter thresholds: {'trials': 150, 'paper (32 mm, 0.35 rad)': 134, 'strict (20 mm, 0.20 rad)': 124, 'very strict (10 mm, 0.10 rad)': 80}

## e2_w2_decomposition

| arm | reps | mean ± SD (/180) | pooled % [95% CI] | wall-strict mean | per-task (rep1) | AST rej. | empty | s/trial |
|---|---|---|---|---|---|---|---|---|
| a_paraphrase | 1 | 102 ± 0.0 | 56.67 [49.36–63.69] | 101 ± 0.0 | {'Tower': 3, 'Row': 9, 'Diagonal': 25, 'Box': 8, 'Swap': 27, 'Obstacle': 30} | 2 | 0 | 13.58 |
| b_paraphrase_lift_priors | 1 | 101 ± 0.0 | 56.11 [48.81–63.16] | 100 ± 0.0 | {'Tower': 9, 'Row': 4, 'Diagonal': 25, 'Box': 11, 'Swap': 22, 'Obstacle': 30} | 0 | 0 | 17.68 |
| c_plus_learned_rules | 1 | 81 ± 0.0 | 45.0 [37.91–52.3] | 81 ± 0.0 | {'Tower': 7, 'Row': 7, 'Diagonal': 23, 'Box': 9, 'Swap': 6, 'Obstacle': 29} | 1 | 22 | 16.16 |

- a_paraphrase stacking tasks under stricter thresholds: {'trials': 90, 'paper (32 mm, 0.35 rad)': 60, 'strict (20 mm, 0.20 rad)': 54, 'very strict (10 mm, 0.10 rad)': 44}
- b_paraphrase_lift_priors stacking tasks under stricter thresholds: {'trials': 90, 'paper (32 mm, 0.35 rad)': 61, 'strict (20 mm, 0.20 rad)': 49, 'very strict (10 mm, 0.10 rad)': 34}
- c_plus_learned_rules stacking tasks under stricter thresholds: {'trials': 90, 'paper (32 mm, 0.35 rad)': 42, 'strict (20 mm, 0.20 rad)': 33, 'very strict (10 mm, 0.10 rad)': 22}

## e3_fair_baseline

| arm | reps | mean ± SD (/180) | pooled % [95% CI] | wall-strict mean | per-task (rep1) | AST rej. | empty | s/trial |
|---|---|---|---|---|---|---|---|---|
| four_cameras_conditions | 1 | 116 ± 0.0 | 64.44 [57.22–71.07] | 115 ± 0.0 | {'Tower': 3, 'Row': 11, 'Diagonal': 26, 'Box': 22, 'Swap': 26, 'Obstacle': 28} | 3 | 0 | 9.85 |
| four_cameras_conditions_lift | 1 | 117 ± 0.0 | 65.0 [57.78–71.59] | 116 ± 0.0 | {'Tower': 3, 'Row': 13, 'Diagonal': 24, 'Box': 23, 'Swap': 24, 'Obstacle': 30} | 0 | 0 | 13.14 |

- four_cameras_conditions stacking tasks under stricter thresholds: {'trials': 90, 'paper (32 mm, 0.35 rad)': 57, 'strict (20 mm, 0.20 rad)': 53, 'very strict (10 mm, 0.10 rad)': 44}
- four_cameras_conditions_lift stacking tasks under stricter thresholds: {'trials': 90, 'paper (32 mm, 0.35 rad)': 57, 'strict (20 mm, 0.20 rad)': 52, 'very strict (10 mm, 0.10 rad)': 41}

## e4_rule_planner

| arm | reps | mean ± SD (/180) | pooled % [95% CI] | wall-strict mean | per-task (rep1) | AST rej. | empty | s/trial |
|---|---|---|---|---|---|---|---|---|
| rule_planner | 1 | 161 ± 0.0 | 89.44 [84.1–93.14] | 161 ± 0.0 | {'Tower': 18, 'Row': 28, 'Diagonal': 25, 'Box': 30, 'Swap': 30, 'Obstacle': 30} | 0 | 0 | 4.82 |
| rule_planner_dr | 1 | 154 ± 0.0 | 85.56 [79.68–89.95] | 154 ± 0.0 | {'Tower': 14, 'Row': 26, 'Diagonal': 27, 'Box': 29, 'Swap': 30, 'Obstacle': 28} | 0 | 0 | 4.78 |
| rule_planner_no_lift | 1 | 128 ± 0.0 | 71.11 [64.1–77.24] | 110 ± 0.0 | {'Tower': 23, 'Row': 15, 'Diagonal': 19, 'Box': 24, 'Swap': 29, 'Obstacle': 18} | 0 | 0 | 3.14 |


## e5_verbal_embedding

| arm | reps | mean ± SD (/180) | pooled % [95% CI] | wall-strict mean | per-task (rep1) | AST rej. | empty | s/trial |
|---|---|---|---|---|---|---|---|---|
| verbal_embedding | 1 | 93 ± 0.0 | 51.67 [44.41–58.86] | 93 ± 0.0 | {'Tower': 6, 'Row': 11, 'Diagonal': 22, 'Box': 7, 'Swap': 19, 'Obstacle': 28} | 1 | 0 | 9.85 |

- verbal_embedding stacking tasks under stricter thresholds: {'trials': 90, 'paper (32 mm, 0.35 rad)': 53, 'strict (20 mm, 0.20 rad)': 49, 'very strict (10 mm, 0.10 rad)': 38}

## e6_calibration_v2

| arm | reps | mean ± SD (/180) | pooled % [95% CI] | wall-strict mean | per-task (rep1) | AST rej. | empty | s/trial |
|---|---|---|---|---|---|---|---|---|
| default_no_lift | 3 | 140.67 ± 1.15 | 78.15 [74.47–81.43] | 124 ± 0.0 | {'Tower': 19, 'Row': 27, 'Diagonal': 21, 'Box': 26, 'Swap': 30, 'Obstacle': 19} | 0 | 0 | 10.1 |
| searched_no_lift | 3 | 143 ± 3.0 | 79.44 [75.83–82.64] | 126 ± 0.0 | {'Tower': 23, 'Row': 27, 'Diagonal': 22, 'Box': 24, 'Swap': 30, 'Obstacle': 20} | 0 | 0 | 10.04 |
| oracle_searched_no_lift | 3 | 155.33 ± 1.15 | 86.3 [83.14–88.94] | 154 ± 1.0 | {'Tower': 20, 'Row': 27, 'Diagonal': 25, 'Box': 25, 'Swap': 29, 'Obstacle': 30} | 2 | 0 | 9.79 |

- default_no_lift stacking tasks under stricter thresholds: {'trials': 270, 'paper (32 mm, 0.35 rad)': 202, 'strict (20 mm, 0.20 rad)': 137, 'very strict (10 mm, 0.10 rad)': 87}
- searched_no_lift stacking tasks under stricter thresholds: {'trials': 270, 'paper (32 mm, 0.35 rad)': 212, 'strict (20 mm, 0.20 rad)': 141, 'very strict (10 mm, 0.10 rad)': 93}
- oracle_searched_no_lift stacking tasks under stricter thresholds: {'trials': 270, 'paper (32 mm, 0.35 rad)': 238, 'strict (20 mm, 0.20 rad)': 200, 'very strict (10 mm, 0.10 rad)': 155}

## e7_sensitivity

| arm | reps | mean ± SD (/180) | pooled % [95% CI] | wall-strict mean | per-task (rep1) | AST rej. | empty | s/trial |
|---|---|---|---|---|---|---|---|---|
| four_cameras_lowfric | 1 | 93 ± 0.0 | 51.67 [44.41–58.86] | 91 ± 0.0 | {'Tower': 6, 'Row': 4, 'Diagonal': 17, 'Box': 14, 'Swap': 23, 'Obstacle': 29} | 0 | 0 | 10.55 |
| roboteach_lowfric | 1 | 165 ± 0.0 | 91.67 [86.71–94.89] | 165 ± 0.0 | {'Tower': 29, 'Row': 27, 'Diagonal': 23, 'Box': 26, 'Swap': 30, 'Obstacle': 30} | 0 | 0 | 12.65 |

- four_cameras_lowfric stacking tasks under stricter thresholds: {'trials': 90, 'paper (32 mm, 0.35 rad)': 58, 'strict (20 mm, 0.20 rad)': 56, 'very strict (10 mm, 0.10 rad)': 51}
- roboteach_lowfric stacking tasks under stricter thresholds: {'trials': 90, 'paper (32 mm, 0.35 rad)': 89, 'strict (20 mm, 0.20 rad)': 86, 'very strict (10 mm, 0.10 rad)': 69}

## e7b_sensitivity_rule

| arm | reps | mean ± SD (/180) | pooled % [95% CI] | wall-strict mean | per-task (rep1) | AST rej. | empty | s/trial |
|---|---|---|---|---|---|---|---|---|
| rule_planner_lowfric | 1 | 169 ± 0.0 | 93.89 [89.39–96.55] | 169 ± 0.0 | {'Tower': 29, 'Row': 26, 'Diagonal': 24, 'Box': 30, 'Swap': 30, 'Obstacle': 30} | 0 | 0 | 8.49 |
| rule_planner_nominal | 1 | 157 ± 0.0 | 87.22 [81.56–91.33] | 157 ± 0.0 | {'Tower': 18, 'Row': 27, 'Diagonal': 22, 'Box': 30, 'Swap': 30, 'Obstacle': 30} | 0 | 0 | 11.53 |

- rule_planner_lowfric stacking tasks under stricter thresholds: {'trials': 90, 'paper (32 mm, 0.35 rad)': 89, 'strict (20 mm, 0.20 rad)': 89, 'very strict (10 mm, 0.10 rad)': 79}
- rule_planner_nominal stacking tasks under stricter thresholds: {'trials': 90, 'paper (32 mm, 0.35 rad)': 78, 'strict (20 mm, 0.20 rad)': 70, 'very strict (10 mm, 0.10 rad)': 45}

## e8_judge_audit

| arm | reps | mean ± SD (/180) | pooled % [95% CI] | wall-strict mean | per-task (rep1) | AST rej. | empty | s/trial |
|---|---|---|---|---|---|---|---|---|


## Paired tests (exact McNemar, Holm-Bonferroni over all tests below)

| comparison | b | c | p | p (Holm) |
|---|---|---|---|---|
| roboteach vs e1_repetitions/single_camera [rep1] | 89 | 9 | 1.1e-17 | 3.86e-16 |
| roboteach vs e1_repetitions/single_camera [rep2] | 90 | 7 | 1.75e-19 | 6.32e-18 |
| roboteach vs e1_repetitions/single_camera [rep3] | 96 | 8 | 2.77e-20 | 1.02e-18 |
| roboteach vs e1_repetitions/four_cameras [rep1] | 63 | 7 | 2.28e-12 | 6.83e-11 |
| roboteach vs e1_repetitions/four_cameras [rep2] | 75 | 7 | 1.73e-15 | 5.88e-14 |
| roboteach vs e1_repetitions/four_cameras [rep3] | 62 | 9 | 7.34e-11 | 2.13e-09 |
| roboteach vs e1_repetitions/roboteach_default [rep1] | 12 | 9 | 0.664 | 1 |
| roboteach vs e1_repetitions/roboteach_default [rep2] | 7 | 7 | 1 | 1 |
| roboteach vs e1_repetitions/roboteach_default [rep3] | 11 | 11 | 1 | 1 |
| roboteach vs e2_w2_decomposition/a_paraphrase [rep1] | 57 | 8 | 3.16e-10 | 8.86e-09 |
| roboteach vs e2_w2_decomposition/b_paraphrase_lift_priors [rep1] | 62 | 12 | 2.86e-09 | 7.71e-08 |
| roboteach vs e2_w2_decomposition/c_plus_learned_rules [rep1] | 80 | 10 | 1.05e-14 | 3.47e-13 |
| roboteach vs e3_fair_baseline/four_cameras_conditions [rep1] | 46 | 11 | 3.31e-06 | 8.61e-05 |
| roboteach vs e3_fair_baseline/four_cameras_conditions_lift [rep1] | 46 | 12 | 8.22e-06 | 0.000205 |
| roboteach vs e4_rule_planner/rule_planner [rep1] | 6 | 16 | 0.0525 | 0.997 |
| roboteach vs e4_rule_planner/rule_planner_dr [rep1] | 18 | 21 | 0.749 | 1 |
| roboteach vs e4_rule_planner/rule_planner_no_lift [rep1] | 43 | 20 | 0.00515 | 0.119 |
| roboteach vs e5_verbal_embedding/verbal_embedding [rep1] | 65 | 7 | 6.96e-13 | 2.23e-11 |
| roboteach vs e6_calibration_v2/default_no_lift [rep1] | 26 | 17 | 0.222 | 1 |
| roboteach vs e6_calibration_v2/default_no_lift [rep2] | 26 | 12 | 0.0336 | 0.705 |
| roboteach vs e6_calibration_v2/default_no_lift [rep3] | 24 | 12 | 0.0652 | 1 |
| roboteach vs e6_calibration_v2/searched_no_lift [rep1] | 24 | 19 | 0.542 | 1 |
| roboteach vs e6_calibration_v2/searched_no_lift [rep2] | 27 | 13 | 0.0385 | 0.77 |
| roboteach vs e6_calibration_v2/searched_no_lift [rep3] | 22 | 13 | 0.175 | 1 |
| roboteach vs e6_calibration_v2/oracle_searched_no_lift [rep1] | 11 | 16 | 0.442 | 1 |
| roboteach vs e6_calibration_v2/oracle_searched_no_lift [rep2] | 10 | 12 | 0.832 | 1 |
| roboteach vs e6_calibration_v2/oracle_searched_no_lift [rep3] | 11 | 13 | 0.839 | 1 |
| roboteach vs e7_sensitivity/four_cameras_lowfric [rep1] | 66 | 8 | 1.81e-12 | 5.6e-11 |
| roboteach vs e7_sensitivity/roboteach_lowfric [rep1] | 9 | 23 | 0.0201 | 0.441 |
| roboteach vs e7b_sensitivity_rule/rule_planner_lowfric [rep1] | 7 | 25 | 0.0021 | 0.0505 |
| roboteach vs e7b_sensitivity_rule/rule_planner_nominal [rep1] | 9 | 15 | 0.307 | 1 |
| e6_calibration_v2/searched_no_lift vs e6_calibration_v2/default_no_lift [rep1] | 20 | 16 | 0.618 | 1 |
| e6_calibration_v2/searched_no_lift vs e6_calibration_v2/default_no_lift [rep2] | 18 | 18 | 1 | 1 |
| e6_calibration_v2/searched_no_lift vs e6_calibration_v2/default_no_lift [rep3] | 18 | 15 | 0.728 | 1 |
| e1_repetitions/roboteach vs e1_repetitions/roboteach_default [rep1] | 12 | 9 | 0.664 | 1 |
| e1_repetitions/roboteach vs e1_repetitions/roboteach_default [rep2] | 7 | 7 | 1 | 1 |
| e1_repetitions/roboteach vs e1_repetitions/roboteach_default [rep3] | 11 | 11 | 1 | 1 |
