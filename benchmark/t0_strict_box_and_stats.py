"""Tier 0 — E4 Offline Strict Box, Stacking Precision, Row Order & Statistical Audit (Zero API).

Strictly read-only on benchmark/results/revision/*.json.
Writes verified results to benchmark/results/final_rev/t0_strict_box_and_stats.json:
  1. Exact 8-corner rotated 3D Box cavity re-scoring across ALL historical arms
     that recorded `final_poses` (explicitly listing missing-pose cells; never imputes).
  2. 6-point stacking horizontal tolerance sweep (5, 10, 15, 20, 25, 32 mm) on
     T1_STACK_ORDERED, T5_UNSTACK_SWAP, and T6_OBSTACLE_CLEARANCE.
  3. T2_ALIGN_ROW monotonic color-order verification across all arms with poses.
  4. Statistical exchangeability audit comparing unequal-rep (3-rep vs 1-rep)
     paired permutation vs matched rep-1 exact McNemar vs scene-clustered bootstrap.
"""
from __future__ import annotations

import json
import math
import os
import random
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from evaluation.stats import mcnemar_exact, wilson_ci  # noqa: E402
from evaluation.strict_oracle import (  # noqa: E402
    evaluate_box_poses,
    evaluate_row_poses,
    evaluate_stack_poses,
)

REV_DIR = os.path.join(ROOT, "benchmark", "results", "revision")
OUT_PATH = os.path.join(ROOT, "benchmark", "results", "final_rev", "t0_strict_box_and_stats.json")

STACK_TOLS_MM = (5, 10, 15, 20, 25, 32)
STACK_TASKS = {
    "T1_STACK_ORDERED": ["blue_cube", "red_cube", "green_cube", "yellow_cube"],
    "T5_UNSTACK_SWAP": ["red_cube", "blue_cube"],
    "T6_OBSTACLE_CLEARANCE": ["red_cube", "blue_cube"],
}
ROW_ORDER = ["red_cube", "blue_cube", "green_cube", "yellow_cube"]


def _load_rev(fname: str) -> dict:
    with open(os.path.join(REV_DIR, fname), "r", encoding="utf-8") as fh:
        return json.load(fh)


def _iter_arm_reps(fname: str, arm: str) -> list[tuple[str, dict]]:
    d = _load_rev(fname)
    res = d.get("results", {}).get(arm, {})
    if not res:
        return []
    out = []
    for k in sorted(res.keys()):
        if k.startswith("rep") and isinstance(res[k], dict):
            out.append((k, res[k]))
    if not out and "T4_PLACE_INSIDE" in res:
        out.append(("rep1", res))
    return out


def audit_box_arms() -> dict:
    targets = [
        ("e1_repetitions.json", "single_camera"),
        ("e1_repetitions.json", "four_cameras"),
        ("e1_repetitions.json", "roboteach_default"),
        ("e1_repetitions.json", "roboteach"),
        ("r2_factorial_2x2.json", "four_cameras_lift"),
        ("e6_calibration_v2.json", "default_no_lift"),
        ("e3_fair_baseline.json", "four_cameras_conditions"),
        ("r3_controls_cd.json", "control_c_geom_handbook_lift"),
        ("r3_controls_cd.json", "control_d_cap_fewshot"),
        ("r2_json_and_hybrid.json", "llm_json_rt"),
        ("r2_json_and_hybrid.json", "hybrid_router"),
        ("r3_hybrid_reps23.json", "hybrid_router"),
        ("r2_ablation_and_dr.json", "no_side_cameras"),
        ("r2_ablation_and_dr.json", "four_cameras_dr"),
        ("r2_ablation_and_dr.json", "roboteach_dr"),
        ("e7_sensitivity.json", "four_cameras_lowfric"),
        ("e7_sensitivity.json", "roboteach_lowfric"),
        ("e7b_sensitivity_rule.json", "rule_planner_lowfric"),
        ("r3_torque_limits.json", "pos_240_140"),
        ("r3_torque_limits.json", "pos_87_12"),
        ("r3_torque_limits.json", "torque_87_12_gc"),
        ("e4_rule_planner.json", "rule_planner"),
    ]
    report = {}
    for fname, arm in targets:
        key = f"{fname[:-5]}::{arm}"
        reps = _iter_arm_reps(fname, arm)
        n_total = n_with_poses = n_missing = 0
        legacy_log = legacy_rescore = strict_anyz = strict_primary = 0
        # Track xy_tol=0.000 vs 0.001 sensitivity as well
        strict_primary_zero_tol = 0
        per_rep = {}
        rim_perch_false_passes = 0
        stacked_inside_false_passes = 0
        for rep_k, tasks_map in reps:
            cell = tasks_map.get("T4_PLACE_INSIDE")
            if not cell:
                continue
            recs = cell.get("records") or []
            r_tot = len(recs)
            r_pose = r_leg_log = r_leg_re = r_anyz = r_prim = r_prim0 = 0
            for rec in recs:
                n_total += 1
                fp = rec.get("final_poses")
                if not fp:
                    n_missing += 1
                    continue
                n_with_poses += 1
                r_pose += 1
                l_log = bool(rec.get("success"))
                ev = evaluate_box_poses(fp)
                ev0 = evaluate_box_poses(fp, xy_tol=0.0)
                r_leg_log += int(l_log)
                r_leg_re += int(ev["legacy_68mm"])
                r_anyz += int(ev["strict_corners_anyz"])
                r_prim += int(ev["strict_cavity_primary"])
                r_prim0 += int(ev0["strict_cavity_primary"])
                legacy_log += int(l_log)
                legacy_rescore += int(ev["legacy_68mm"])
                strict_anyz += int(ev["strict_corners_anyz"])
                strict_primary += int(ev["strict_cavity_primary"])
                strict_primary_zero_tol += int(ev0["strict_cavity_primary"])
                if ev["legacy_68mm"] and not ev["strict_cavity_primary"]:
                    if ev["strict_corners_anyz"]:
                        stacked_inside_false_passes += 1
                    else:
                        rim_perch_false_passes += 1
            per_rep[rep_k] = {
                "n_total": r_tot,
                "n_with_poses": r_pose,
                "legacy_logged": r_leg_log,
                "legacy_68mm": r_leg_re,
                "strict_corners_anyz": r_anyz,
                "strict_cavity_primary": r_prim,
                "strict_cavity_zero_tol": r_prim0,
            }
        # Paired exact McNemar legacy_68mm vs strict_cavity_primary on posed trials
        leg_vec, prim_vec = [], []
        for rep_k, tasks_map in reps:
            cell = tasks_map.get("T4_PLACE_INSIDE") or {}
            for rec in cell.get("records") or []:
                fp = rec.get("final_poses")
                if not fp:
                    continue
                ev = evaluate_box_poses(fp)
                leg_vec.append(ev["legacy_68mm"])
                prim_vec.append(ev["strict_cavity_primary"])
        mcn = mcnemar_exact(leg_vec, prim_vec) if leg_vec else None
        report[key] = {
            "n_total_trials": n_total,
            "n_with_poses": n_with_poses,
            "n_missing_poses": n_missing,
            "legacy_logged_on_posed": legacy_log,
            "legacy_68mm": legacy_rescore,
            "strict_corners_anyz": strict_anyz,
            "strict_cavity_primary": strict_primary,
            "strict_cavity_zero_tol": strict_primary_zero_tol,
            "legacy_pct": round(100.0 * legacy_rescore / n_with_poses, 2) if n_with_poses else None,
            "strict_anyz_pct": round(100.0 * strict_anyz / n_with_poses, 2) if n_with_poses else None,
            "strict_primary_pct": round(100.0 * strict_primary / n_with_poses, 2) if n_with_poses else None,
            "strict_primary_ci95_wilson": list(wilson_ci(strict_primary, n_with_poses)) if n_with_poses else None,
            "false_passes_eliminated_total": legacy_rescore - strict_primary,
            "false_passes_rim_or_overhang": rim_perch_false_passes,
            "false_passes_stacked_above_rim": stacked_inside_false_passes,
            "mcnemar_legacy_vs_strict": mcn,
            "per_rep": per_rep,
        }
    return report


def audit_stacking_sweep() -> dict:
    targets = [
        ("e1_repetitions.json", "four_cameras"),
        ("e1_repetitions.json", "roboteach_default"),
        ("e1_repetitions.json", "roboteach"),
        ("r2_factorial_2x2.json", "four_cameras_lift"),
        ("r3_controls_cd.json", "control_c_geom_handbook_lift"),
        ("r3_controls_cd.json", "control_d_cap_fewshot"),
        ("r2_json_and_hybrid.json", "hybrid_router"),
        ("r3_hybrid_reps23.json", "hybrid_router"),
        ("r3_torque_limits.json", "pos_240_140"),
        ("r3_torque_limits.json", "torque_87_12_gc"),
        ("e7_sensitivity.json", "four_cameras_lowfric"),
        ("e7_sensitivity.json", "roboteach_lowfric"),
        ("e7b_sensitivity_rule.json", "rule_planner_lowfric"),
    ]
    out = {}
    for fname, arm in targets:
        key = f"{fname[:-5]}::{arm}"
        reps = _iter_arm_reps(fname, arm)
        n_posed = 0
        counts_by_tol = {mm: 0 for mm in STACK_TOLS_MM}
        per_task = {tid: {"n": 0, **{mm: 0 for mm in STACK_TOLS_MM}} for tid in STACK_TASKS}
        for _, tasks_map in reps:
            for tid, order in STACK_TASKS.items():
                cell = tasks_map.get(tid) or {}
                for rec in cell.get("records") or []:
                    fp = rec.get("final_poses")
                    if not fp:
                        continue
                    n_posed += 1
                    per_task[tid]["n"] += 1
                    for mm in STACK_TOLS_MM:
                        ev = evaluate_stack_poses(fp, order, xy_tol_m=mm / 1000.0)
                        if ev["success"]:
                            counts_by_tol[mm] += 1
                            per_task[tid][mm] += 1
        out[key] = {
            "n_posed_stack_trials": n_posed,
            "by_tol_mm": {
                str(mm): {
                    "success": counts_by_tol[mm],
                    "pct": round(100.0 * counts_by_tol[mm] / n_posed, 2) if n_posed else None,
                }
                for mm in STACK_TOLS_MM
            },
            "per_task": per_task,
        }
    return out


def audit_row_order() -> dict:
    targets = [
        ("e1_repetitions.json", "four_cameras"),
        ("e1_repetitions.json", "roboteach_default"),
        ("e1_repetitions.json", "roboteach"),
        ("r2_factorial_2x2.json", "four_cameras_lift"),
        ("r3_controls_cd.json", "control_c_geom_handbook_lift"),
        ("r3_controls_cd.json", "control_d_cap_fewshot"),
        ("r2_json_and_hybrid.json", "hybrid_router"),
        ("r3_hybrid_reps23.json", "hybrid_router"),
        ("r3_torque_limits.json", "pos_240_140"),
    ]
    out = {}
    for fname, arm in targets:
        key = f"{fname[:-5]}::{arm}"
        reps = _iter_arm_reps(fname, arm)
        n_posed = geom_ok = mono_ok = 0
        for _, tasks_map in reps:
            cell = tasks_map.get("T2_ALIGN_ROW") or {}
            for rec in cell.get("records") or []:
                fp = rec.get("final_poses")
                if not fp:
                    continue
                n_posed += 1
                ev = evaluate_row_poses(fp, ROW_ORDER, check_color_order=True)
                geom_ok += int(ev["success"])
                mono_ok += int(ev["success_with_order"])
        out[key] = {
            "n_posed": n_posed,
            "geom_success": geom_ok,
            "geom_and_color_order_success": mono_ok,
            "color_order_preserved_of_geom_pct": round(100.0 * mono_ok / geom_ok, 2) if geom_ok else None,
        }
    return out


def audit_unequal_rep_exchangeability() -> dict:
    """Checks statistical behavior when comparing 3-rep vs 1-rep arms on matched 180 scenes.

    Demonstrates why sign-flip permutation on d_s = mean_r(y_{A,s,r}) - y_{B,s}
    can violate exact symmetry under unequal repetition counts (since var(mean_3)
    = p(1-p)/3 != p(1-p) = var(y_1), skewing d_s when p != 0.5!), and quantifies
    sensitivity across:
      (a) Full paired sign-flip permutation on scene means (B=10,000),
      (b) Matched single-rep exact McNemar (rep1 vs rep1, rep2 vs rep1, rep3 vs rep1),
      (c) Task-stratified scene-clustered bootstrap 95% CI (valid without symmetry assumption!).
    """
    e1 = _load_rev("e1_repetitions.json")["results"]
    cd = _load_rev("r3_controls_cd.json")["results"]
    e4 = _load_rev("e4_rule_planner.json")["results"]

    def get_scene_matrix(arm_dict: dict, rep_keys: list[str]) -> dict[tuple[str, int], list[int]]:
        mat = defaultdict(list)
        for rk in rep_keys:
            for tid, cell in arm_dict[rk].items():
                for rec in cell["records"]:
                    mat[(tid, rec["seed"])].append(int(bool(rec["success"])))
        return dict(mat)

    rt_3 = get_scene_matrix(e1["roboteach"], ["rep1", "rep2", "rep3"])
    ctrl_c_1 = get_scene_matrix(cd["control_c_geom_handbook_lift"], ["rep1"])
    rule_1 = get_scene_matrix(e4["rule_planner"], ["rep1"])

    def compare_pair(name: str, mat_a: dict, mat_b: dict):
        keys = sorted(set(mat_a.keys()) & set(mat_b.keys()))
        # Scene means
        diffs = [sum(mat_a[k]) / len(mat_a[k]) - sum(mat_b[k]) / len(mat_b[k]) for k in keys]
        obs = sum(diffs) / len(diffs) * 100.0
        # Check skewness of non-zero d_s
        nz = [d for d in diffs if abs(d) > 1e-12]
        n_pos = sum(1 for d in nz if d > 0)
        n_neg = sum(1 for d in nz if d < 0)
        # Sign-flip permutation
        rng = random.Random(2026)
        ge = 0
        n_boot = 10000
        for _ in range(n_boot):
            tot = sum(d if rng.getrandbits(1) else -d for d in diffs)
            if abs(tot / len(diffs) * 100.0) >= abs(obs) - 1e-12:
                ge += 1
        p_perm = (ge + 1) / (n_boot + 1)
        # Task-stratified scene-clustered bootstrap CI (makes NO symmetry/exchangeability assumption on unequal reps)
        by_task = defaultdict(list)
        for k, d in zip(keys, diffs):
            by_task[k[0]].append(d)
        rng_b = random.Random(2026)
        boots = []
        for _ in range(n_boot):
            acc = 0.0
            for td in by_task.values():
                acc += sum(rng_b.choices(td, k=len(td)))
            boots.append(acc / len(keys) * 100.0)
        boots.sort()
        ci95 = [round(boots[int(0.025 * (n_boot - 1))], 2), round(boots[int(0.975 * (n_boot - 1))], 2)]
        # Matched single-rep McNemar for each rep of A vs rep1 of B
        per_rep_mcn = {}
        n_reps_a = len(next(iter(mat_a.values())))
        for r_idx in range(n_reps_a):
            va = [bool(mat_a[k][r_idx]) for k in keys]
            vb = [bool(mat_b[k][0]) for k in keys]
            per_rep_mcn[f"rep{r_idx+1}_vs_rep1"] = mcnemar_exact(va, vb)
        return {
            "n_scenes": len(keys),
            "reps_a": n_reps_a,
            "reps_b": len(next(iter(mat_b.values()))),
            "diff_pp": round(obs, 2),
            "ci95_scene_bootstrap_pp": ci95,
            "p_signflip_perm": round(p_perm, 4),
            "nonzero_scene_diffs": {"total": len(nz), "pos": n_pos, "neg": n_neg},
            "matched_single_rep_mcnemar": per_rep_mcn,
        }

    return {
        "roboteach_3rep_vs_control_c_1rep": compare_pair("rt_vs_ctrlc", rt_3, ctrl_c_1),
        "roboteach_3rep_vs_rule_1rep": compare_pair("rt_vs_rule", rt_3, rule_1),
        "methodological_note": (
            "When K_A != K_B (e.g., 3 reps vs 1 rep) on binary outcomes with p != 0.5, "
            "d_s = mean_3(A) - y_1(B) is NOT strictly symmetric around 0 under H0 because "
            "Var(mean_3) = p(1-p)/3 < p(1-p) = Var(y_1), creating asymmetric fractional "
            "atoms (+1/3, +2/3 vs -1/3, -2/3). Therefore: (1) primary factorial contrasts "
            "MUST use matched equal rep counts (K_A = K_B = 3 in Tier 1-Full), where d_s is "
            "strictly exchangeable under H0; (2) for any unequal-rep contrast (e.g., 3-rep vs "
            "deterministic 1-rep), report task-stratified scene-clustered bootstrap CI as "
            "primary (no symmetry assumption) alongside per-repetition matched exact McNemar "
            "(and note sign-flip permutation as approximate sensitivity check)."
        ),
    }


def main():
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    box = audit_box_arms()
    stack = audit_stacking_sweep()
    row = audit_row_order()
    exch = audit_unequal_rep_exchangeability()

    payload = {
        "protocol": {
            "purpose": "Tier 0 E4: Strict 3D-corner Box re-scoring, 6-point stacking precision sweep, Row color order, and unequal-rep exchangeability audit (zero API).",
            "primary_box_rule": "All 8 rotated corners within [-70, +70] mm cavity XY (69mm + 1mm contact tol), floor-to-rim Z [425, 495] mm, tilt <= 0.35 rad.",
        },
        "box_audit": box,
        "stacking_sweep": stack,
        "row_order_audit": row,
        "exchangeability_audit": exch,
    }
    tmp = OUT_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)
    os.replace(tmp, OUT_PATH)

    print("=== E4 STRICT BOX RE-SCORING SUMMARY ===")
    for k, v in box.items():
        if v["n_with_poses"] == 0:
            print(f"  {k:52s}: NO POSES (missing={v['n_missing_poses']})")
            continue
        print(
            f"  {k:52s}: n={v['n_with_poses']:2d} (miss={v['n_missing_poses']:2d}) | "
            f"leg68={v['legacy_68mm']:2d} ({v['legacy_pct']:5.1f}%) -> "
            f"anyZ={v['strict_corners_anyz']:2d} ({v['strict_anyz_pct']:5.1f}%) -> "
            f"STRICT={v['strict_cavity_primary']:2d} ({v['strict_primary_pct']:5.1f}%) "
            f"[zeroTol={v['strict_cavity_zero_tol']:2d}, -rim={v['false_passes_rim_or_overhang']}, -stk={v['false_passes_stacked_above_rim']}]"
        )
    print("\n=== UNEQUAL-REP EXCHANGEABILITY AUDIT ===")
    for k in ("roboteach_3rep_vs_control_c_1rep", "roboteach_3rep_vs_rule_1rep"):
        v = exch[k]
        print(f"  {k}: diff={v['diff_pp']:+.2f} pp, boot95={v['ci95_scene_bootstrap_pp']}, p_perm={v['p_signflip_perm']}, nz={v['nonzero_scene_diffs']}")
    print(f"Saved: {OUT_PATH}")


if __name__ == "__main__":
    main()
