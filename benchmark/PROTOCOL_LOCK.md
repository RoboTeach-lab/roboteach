# RoboTeach — Pre-Specified Experimental Protocol Lock (`revision/final-methodology`)

This file is committed and pushed to `revision/final-methodology` **before** executing any Tier 1 API call so that all task definitions, natural-language commands, router prompts, strict geometric oracles, statistical tests, and budget limits carry an immutable pre-execution Git timestamp and commit SHA. (This is a time-stamped pre-specified protocol lock, not an external OSF/AsPredicted preregistration.)

## 1. Scientific Scope & Exclusions
- **In scope (`E1`–`E4`):** Controlled simulation-based empirical component attribution (PyBullet headless Panda 7-DOF, PD contact grasping, 4-camera RGB-D perception).
- **Out of scope (`E5`, `E6`):** Independent non-author human participant command collection (`E5`) and physical robot hardware validation (`E6`) are explicitly excluded from this study and documented as external-validity limitations. All commands are researcher-authored bilingual (TR/EN) templates.

## 2. Isolation & Primary Evaluation Policy
- **Simulation isolation (`P0`):** Fresh PyBullet physics client created and destroyed for **every single trial** (`t0_pybullet_isolation.json` verified `0.00 mm` max pose difference and `0` outcome flips across order, worker count, and separate OS processes, vs `+2.2` to `+6.1 pp` drift under shared `env.reset()`).
- **Command parity (`E1`, `E3`):** All compared arms receive identical `command_tr` strings.
- **Primary Box criterion (`E4`):** `evaluation/strict_oracle.py::evaluate_box_poses` (`strict_cavity_primary`: all 8 rotated cube corners within `[-70, +70] mm` cavity XY, `z ∈ [425, 495] mm`, octahedral symmetric `cube_face_tilt_rad <= 0.35 rad`). Legacy `68 mm` center criterion is logged alongside as secondary sensitivity.
- **Precondition gate:** `assert_scene_preconditions` runs before every trial; violated initial setups emit `INVALID_SCENE_SETUP` and are excluded from method pass/fail counts.
- **Leak-free router (`E2`):** `calibration/ontology.py::CanonicalTaskOntology.JSON_PARSER_SYSTEM_PROMPT` contains zero unseen-task examples on its `UNKNOWN` line.

## 3. Approved Tier 1-Full Experiment Matrix (`5,037` trials, global cap `\$2.00 USD`)
1. **Disjoint Pilot (`--pilot`):** Seeds offset by `+70000` (strictly disjoint from evaluation seeds `3000..3529` and `9500..9999`), validating live returned model ID (`gpt-6-luna`), reasoning tokens, cached tokens, retries, and cost projection before launching full cells.
2. **`E1` Main (`e1_main_isolated.json`):** `rule_planner` (1 rep × 180) + `four_cameras_00`, `four_cameras_lift_01`, `roboteach_default_no_lift_10`, `roboteach_default_11`, `hybrid_json_leakfree`, `control_c_handbook`, `control_d_fewshot` (each 3 reps × 180, `command_tr`).
3. **`E1-Obstacle` Prompt Decoupling (`e1_obstacle_decouple.json`):** `obstacle_unrestricted_no_lift`, `obstacle_unrestricted_lift` (3 reps × 30 `T6_OBSTACLE_CLEARANCE` scenes).
4. **`E2` 6-Category True Generalization (`e2_unseen_leakfree.json`):** `126` unique physical scenes (zero scene reuse across phrasings) × 4 arms (`rule_planner`, `direct_llm`, `control_c_handbook`, `hybrid_json`):
   - `truly_unseen_geometric`: `G1_L_CORNER_SHAPE` (16), `G2_NEAR_FAR_BOX_SORT` (16), `G3_T_SHAPE_FOUR` (16) = 48
   - `unseen_composition`: `C1_DIAGONAL_AND_BOX` = 16
   - `new_precondition_chain`: `P1_UNSTACK_CLEAR_AND_BOX` = 16
   - `known_task_unseen_phrasing`: `K1_KNOWN_UNSEEN_PHRASINGS` = 18
   - `impossible_command`: `I1_IMPOSSIBLE_COMMANDS` = 16 (graded strictly separately via safe refusal)
   - `ambiguous_command`: `A1_AMBIGUOUS_COMMANDS` = 12 (graded strictly separately via abstention & UNKNOWN routing)
5. **`E3-API` Secondary LLM Verification (`e3_top3d_llm_isolated.json`):** `roboteach_top3d_nocache` and `roboteach_top3d_withcache` (1 rep × 180 each, reported strictly as secondary validation separate from 3-rep primary factorial contrasts).

## 4. Statistical Protocol & Budget Enforcement
- **Primary equal-rep ($K=3$) inference:** Paired sign-flip scene-permutation test ($B = 10{,}000$, seed `2026`), task-stratified scene-clustered 95% bootstrap CI, pre-specified $\pm 5.0\text{ pp}$ TOST (90% CI), Holm–Bonferroni correction within pre-specified families.
- **Unequal-rep / 1-rep inference:** Task-stratified scene-clustered 95% bootstrap CI + matched per-rep exact two-sided McNemar test ($p = 1.000$ never interpreted as equivalence).
- **Global budget guard:** `GlobalBudgetLedger` (`benchmark/results/final_rev/global_api_budget.json`) enforces `spent_std_usd + reserved_inflight_usd + next_call_max_usd <= $2.00` across all concurrent processes and experiments via POSIX `fcntl.flock`.
