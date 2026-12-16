# Round-2 Full Statistical Analysis Summary

## Arm Summary (Scene-Clustered 95% Bootstrap CI)
| Arm | Reps | Mean ± SD (/180) | Pooled % [Clustered CI] | Strict Mean | Wall Hits/Rep | Prompt/Comp Tok/Trial | s/Trial |
|---|---|---|---|---|---|---|---|
| e1_repetitions/four_cameras | 3 | 93.33 ± 6.66 | 51.85% [46.11–57.59] | 91.33 | [2, 2, 4] | 736.4/503.9 | 11.22 |
| e1_repetitions/roboteach | 3 | 152.33 ± 1.53 | 84.63% [80.19–88.89] | 152.33 | [0, 0, 0] | 976.1/358.2 | 14.28 |
| e1_repetitions/roboteach_default | 3 | 151.33 ± 3.06 | 84.07% [79.44–88.33] | 151.33 | [1, 0, 0] | 953.9/358.7 | 13.72 |
| e1_repetitions/single_camera | 3 | 68.67 ± 4.04 | 38.15% [32.96–43.7] | 67.67 | [3, 2, 1] | 734.8/501.2 | 9.82 |
| e2_w2_decomposition/a_paraphrase | 1 | 102 ± 0.0 | 56.67% [49.44–63.89] | 101 | [1] | 735.9/498.3 | 13.58 |
| e2_w2_decomposition/b_paraphrase_lift_priors | 1 | 101 ± 0.0 | 56.11% [48.89–63.33] | 100 | [1] | 735.9/512.2 | 17.68 |
| e2_w2_decomposition/c_plus_learned_rules | 1 | 81 ± 0.0 | 45.0% [37.78–52.78] | 81 | [1] | 747.0/481.6 | 16.16 |
| e3_fair_baseline/four_cameras_conditions | 1 | 116 ± 0.0 | 64.44% [57.22–71.67] | 115 | [3] | 918.4/469.7 | 9.85 |
| e3_fair_baseline/four_cameras_conditions_lift | 1 | 117 ± 0.0 | 65.0% [57.78–72.22] | 116 | [1] | 918.4/496.9 | 13.14 |
| e4_rule_planner/rule_planner | 1 | 161 ± 0.0 | 89.44% [85.0–93.89] | 161 | [0] | 0.0/0.0 | 4.82 |
| e4_rule_planner/rule_planner_dr | 1 | 154 ± 0.0 | 85.56% [80.0–90.56] | 154 | [0] | 0.0/0.0 | 4.78 |
| e4_rule_planner/rule_planner_no_lift | 1 | 128 ± 0.0 | 71.11% [64.44–77.78] | 110 | [30] | 0.0/0.0 | 3.14 |
| e5_verbal_embedding/verbal_embedding | 1 | 93 ± 0.0 | 51.67% [44.44–58.89] | 93 | [2] | 759.6/509.9 | 9.85 |
| e6_calibration_v2/default_no_lift | 3 | 140.67 ± 1.15 | 78.15% [72.59–83.52] | 124 | [29, 26, 30] | 953.9/350.4 | 9.87 |
| e6_calibration_v2/oracle_searched_no_lift | 3 | 155.33 ± 1.15 | 86.3% [81.85–90.56] | 154 | [1, 2, 1] | 953.9/347.7 | 9.71 |
| e6_calibration_v2/searched_no_lift | 3 | 143 ± 3.0 | 79.44% [74.07–84.63] | 126 | [30, 29, 29] | 952.3/350.9 | 9.82 |
| e7_sensitivity/four_cameras_lowfric | 3 | 98.67 ± 8.14 | 54.81% [48.89–60.37] | 97.67 | [2, 1, 0] | 736.4/511.3 | 9.95 |
| e7_sensitivity/roboteach_lowfric | 3 | 162.67 ± 2.08 | 90.37% [86.48–93.89] | 162.67 | [0, 0, 0] | 976.1/356.7 | 11.91 |
| e7b_sensitivity_rule/rule_planner_lowfric | 1 | 169 ± 0.0 | 93.89% [90.0–97.22] | 169 | [0] | 0.0/0.0 | 8.49 |
| e7b_sensitivity_rule/rule_planner_nominal | 1 | 157 ± 0.0 | 87.22% [81.67–91.67] | 157 | [0] | 0.0/0.0 | 11.53 |
| r2_ablation_and_dr/four_cameras_dr | 3 | 95.67 ± 3.21 | 53.15% [47.59–58.89] | 95 | [4, 3, 2] | 736.3/521.8 | 10.74 |
| r2_ablation_and_dr/no_side_cameras | 3 | 106.33 ± 1.15 | 59.07% [52.41–65.74] | 106.33 | [0, 0, 0] | 957.8/355.5 | 8.67 |
| r2_ablation_and_dr/roboteach_dr | 3 | 147 ± 4.0 | 81.67% [76.67–86.48] | 147 | [0, 0, 0] | 979.3/351.2 | 11.51 |
| r2_calib_aligned/aligned_vlm_no_lift | 3 | 138 ± 1.73 | 76.67% [71.29–81.85] | 122.67 | [27, 28, 30] | 957.3/357.4 | 7.75 |
| r2_calib_aligned/perceived_geom_no_lift | 3 | 140 ± 3.61 | 77.78% [72.41–82.59] | 124.33 | [24, 30, 28] | 952.3/348.5 | 7.68 |
| r2_factorial_2x2/four_cameras_lift | 3 | 97.33 ± 6.66 | 54.07% [48.52–59.81] | 96.67 | [1, 1, 0] | 736.4/522.5 | 32.26 |
| r2_json_and_hybrid/hybrid_router | 1 | 151 ± 0.0 | 83.89% [78.33–88.89] | 151 | [0] | 334.2/102.9 | 8.38 |
| r2_json_and_hybrid/llm_json_rt | 1 | 143 ± 0.0 | 79.44% [73.33–85.01] | 143 | [0] | 1286.4/448.6 | 12.22 |
| r2_k12_cl_open/4cam_k12 | 1 | 79 ± 0.0 | 43.89% [36.67–51.67] | 78 | [3] | 0.0/0.0 | 10.75 |
| r2_k12_cl_open/closed_loop_vlm | 1 | 110 ± 0.0 | 61.11% [53.89–67.78] | 108 | [2] | 0.0/0.0 | 34.89 |
| r2_k12_cl_open/four_cameras_oss120b | 1 | 16 ± 0.0 | 53.33% [36.58–70.0] | 15 | [3] | 0.0/0.0 | 11.8 |
| r2_k12_cl_open/roboteach_oss120b | 1 | 24 ± 0.0 | 80.0% [63.33–93.33] | 24 | [1] | 0.0/0.0 | 15.23 |
| r2_k12_cl_open/rt_k12 | 1 | 152 ± 0.0 | 84.44% [78.89–89.44] | 152 | [1] | 0.0/0.0 | 11.45 |
| r2_parser_subcomponents/geom_no_swap | 1 | 145 ± 0.0 | 80.56% [75.0–86.11] | 145 | [0] | 833.1/357.8 | 11.42 |
| r2_parser_subcomponents/label_only | 1 | 103 ± 0.0 | 57.22% [50.0–64.44] | 102 | [1] | 746.3/521.4 | 15.88 |

## 2x2 Factorial & Shapley Decomposition (Parsing x Safe Lift)
```json
{
  "raw": {
    "m00": {
      "est": 51.85,
      "ci95": [
        48.52,
        55.19
      ]
    },
    "m01": {
      "est": 54.07,
      "ci95": [
        50.74,
        57.22
      ]
    },
    "m10": {
      "est": 78.15,
      "ci95": [
        73.15,
        83.15
      ]
    },
    "m11": {
      "est": 84.07,
      "ci95": [
        80.0,
        88.33
      ]
    },
    "total_gain_pp": {
      "est": 32.22,
      "ci95": [
        27.22,
        37.22
      ]
    },
    "parse_without_lift_pp": {
      "est": 26.3,
      "ci95": [
        20.74,
        32.04
      ]
    },
    "parse_with_lift_pp": {
      "est": 30.0,
      "ci95": [
        25.37,
        35.0
      ]
    },
    "lift_without_parse_pp": {
      "est": 2.22,
      "ci95": [
        -2.22,
        6.67
      ]
    },
    "lift_with_parse_pp": {
      "est": 5.93,
      "ci95": [
        0.93,
        10.74
      ]
    },
    "interaction_pp": {
      "est": 3.7,
      "ci95": [
        -2.78,
        9.81
      ]
    },
    "shapley_parse_pp": {
      "est": 28.15,
      "ci95": [
        23.8,
        32.69
      ]
    },
    "shapley_lift_pp": {
      "est": 4.07,
      "ci95": [
        0.65,
        7.31
      ]
    },
    "shapley_parse_share_pct": {
      "est": 87.36,
      "ci95": [
        78.21,
        97.8
      ]
    },
    "shapley_lift_share_pct": {
      "est": 12.64,
      "ci95": [
        2.11,
        21.73
      ]
    }
  },
  "collision_free": {
    "m00": {
      "est": 50.74,
      "ci95": [
        47.22,
        54.26
      ]
    },
    "m01": {
      "est": 53.7,
      "ci95": [
        50.37,
        56.85
      ]
    },
    "m10": {
      "est": 68.89,
      "ci95": [
        64.44,
        73.33
      ]
    },
    "m11": {
      "est": 84.07,
      "ci95": [
        80.0,
        88.33
      ]
    },
    "total_gain_pp": {
      "est": 33.33,
      "ci95": [
        28.15,
        38.33
      ]
    },
    "parse_without_lift_pp": {
      "est": 18.15,
      "ci95": [
        12.78,
        23.33
      ]
    },
    "parse_with_lift_pp": {
      "est": 30.37,
      "ci95": [
        25.56,
        35.37
      ]
    },
    "lift_without_parse_pp": {
      "est": 2.96,
      "ci95": [
        -1.48,
        7.41
      ]
    },
    "lift_with_parse_pp": {
      "est": 15.19,
      "ci95": [
        10.74,
        19.26
      ]
    },
    "interaction_pp": {
      "est": 12.22,
      "ci95": [
        6.11,
        18.33
      ]
    },
    "shapley_parse_pp": {
      "est": 24.26,
      "ci95": [
        19.91,
        28.52
      ]
    },
    "shapley_lift_pp": {
      "est": 9.07,
      "ci95": [
        5.83,
        12.22
      ]
    },
    "shapley_parse_share_pct": {
      "est": 72.78,
      "ci95": [
        64.71,
        80.99
      ]
    },
    "shapley_lift_share_pct": {
      "est": 27.22,
      "ci95": [
        18.98,
        35.25
      ]
    }
  }
}
```

## Paired Scene-Clustered Risk Differences
| Comparison | Rate A | Rate B | Diff (pp) [95% Clustered CI] | p_boot |
|---|---|---|---|---|
| e1_repetitions/roboteach vs e1_repetitions/single_camera | 84.63% | 38.15% | +46.48 [+41.11, +51.67] | 0.0 |
| e1_repetitions/roboteach vs e1_repetitions/four_cameras | 84.63% | 51.85% | +32.78 [+27.41, +37.96] | 0.0 |
| e1_repetitions/roboteach vs e3_fair_baseline/four_cameras_conditions | 84.63% | 64.44% | +20.19 [+13.89, +26.67] | 0.0 |
| e1_repetitions/roboteach vs e3_fair_baseline/four_cameras_conditions_lift | 84.63% | 65.0% | +19.63 [+13.15, +26.48] | 0.0 |
| e1_repetitions/roboteach vs e6_calibration_v2/default_no_lift | 84.63% | 78.15% | +6.48 [+1.30, +11.48] | 0.013 |
| e1_repetitions/roboteach vs e1_repetitions/roboteach_default | 84.63% | 84.07% | +0.56 [-2.22, +3.15] | 0.712 |
| e1_repetitions/roboteach vs e4_rule_planner/rule_planner | 84.63% | 89.44% | -4.81 [-8.89, -0.93] | 0.023 |
| e1_repetitions/roboteach vs r2_ablation_and_dr/no_side_cameras | 84.63% | 59.07% | +25.56 [+19.81, +31.67] | 0.0 |
| e1_repetitions/roboteach vs r2_factorial_2x2/four_cameras_lift | 84.63% | 54.07% | +30.56 [+25.74, +35.74] | 0.0 |
| e1_repetitions/roboteach_default vs e6_calibration_v2/default_no_lift | 84.07% | 78.15% | +5.93 [+0.93, +10.74] | 0.024 |
| e6_calibration_v2/default_no_lift vs e1_repetitions/four_cameras | 78.15% | 51.85% | +26.30 [+20.74, +32.04] | 0.0 |
| r2_factorial_2x2/four_cameras_lift vs e1_repetitions/four_cameras | 54.07% | 51.85% | +2.22 [-2.22, +6.67] | 0.327 |
| e6_calibration_v2/searched_no_lift vs e6_calibration_v2/default_no_lift | 79.44% | 78.15% | +1.30 [-3.33, +6.30] | 0.6 |
| e6_calibration_v2/oracle_searched_no_lift vs e6_calibration_v2/default_no_lift | 86.3% | 78.15% | +8.15 [+4.26, +11.85] | 0.0 |
| r2_calib_aligned/aligned_vlm_no_lift vs e6_calibration_v2/default_no_lift | 76.67% | 78.15% | -1.48 [-6.11, +3.15] | 0.554 |
| r2_calib_aligned/perceived_geom_no_lift vs e6_calibration_v2/default_no_lift | 77.78% | 78.15% | -0.37 [-4.81, +4.26] | 0.879 |
| r2_ablation_and_dr/roboteach_dr vs r2_ablation_and_dr/four_cameras_dr | 81.67% | 53.15% | +28.52 [+22.96, +34.26] | 0.0 |
| e7_sensitivity/roboteach_lowfric vs e7_sensitivity/four_cameras_lowfric | 90.37% | 54.81% | +35.56 [+30.56, +40.56] | 0.0 |
| r2_k12_cl_open/rt_k12 vs e1_repetitions/roboteach | 84.44% | 84.63% | -0.19 [-4.07, +3.52] | 0.893 |
| r2_k12_cl_open/4cam_k12 vs e1_repetitions/four_cameras | 43.89% | 51.85% | -7.96 [-14.26, -1.67] | 0.015 |
| r2_k12_cl_open/closed_loop_vlm vs e1_repetitions/four_cameras | 61.11% | 51.85% | +9.26 [+3.15, +15.37] | 0.001 |
| r2_k12_cl_open/closed_loop_vlm vs e1_repetitions/roboteach | 61.11% | 84.63% | -23.52 [-30.37, -16.85] | 0.0 |
| r2_k12_cl_open/roboteach_oss120b vs r2_k12_cl_open/four_cameras_oss120b | 80.0% | 53.33% | +26.67 [+3.33, +46.67] | 0.026 |
| r2_json_and_hybrid/llm_json_rt vs e1_repetitions/roboteach | 79.44% | 84.63% | -5.19 [-10.37, +0.19] | 0.055 |
| r2_json_and_hybrid/hybrid_router vs e1_repetitions/roboteach | 83.89% | 84.63% | -0.74 [-4.81, +2.78] | 0.691 |
| r2_json_and_hybrid/hybrid_router vs e4_rule_planner/rule_planner | 83.89% | 89.44% | -5.56 [-10.00, -1.67] | 0.011 |
