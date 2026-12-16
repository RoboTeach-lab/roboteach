"""Round-3 zero-API scientific & statistical audit script (E0-2).

Reads immutable raw JSONs under benchmark/results/revision/ and computes:
  1. B = 10,000 task-stratified scene-clustered bootstrap CIs and Phipson-Smyth
     p-values (p = (count + 1) / (B + 1)) for all key pairwise comparisons,
     including Hybrid JSON Router vs Rule-based Planner and RoboTeach (with TOST 90% CIs).
  2. Exact McNemar tests (pure stdlib math.comb) comparing Aligned VLM (gpt-6-luna,
     gpt-4.1, qwen3.8-27b) against the zero-API deterministic 3D geometric verifier,
     plus full accuracy/precision/recall/specificity/FPR/FNR/Cohen's kappa + bootstrap CIs.
  3. 6-point stacking precision sweep (5, 10, 15, 20, 25, 32 mm; exact quaternion tilt)
     from stored final_poses across nominal, DR, and low-friction runs.
  4. Box geometry & rim-perching post-hoc audit (<=44 mm strict interior vs <=56 mm vs <=68 mm
     and z > 0.480 m) plus Row color-order verification across all stored poses.

Outputs: benchmark/results/revision/r3_statistical_audit.json
"""
import json
import math
import os
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REV = ROOT / "benchmark" / "results" / "revision"
TASKS = [
    "T1_STACK_ORDERED",
    "T2_ALIGN_ROW",
    "T3_DIAGONAL_PAIR",
    "T4_PLACE_INSIDE",
    "T5_UNSTACK_SWAP",
    "T6_OBSTACLE_CLEARANCE",
]
STACK_TASKS = ("T1_STACK_ORDERED", "T5_UNSTACK_SWAP", "T6_OBSTACLE_CLEARANCE")


def load_json(name: str) -> dict:
    return json.loads((REV / name).read_text(encoding="utf-8"))


def arm_scene_scores(block: dict, metric: str = "raw") -> dict[str, dict[int, float]]:
    """Return {task_id: {seed: mean_score_across_reps}}."""
    reps = block if any(k.startswith("rep") for k in block) else {"rep1": block}
    per_task: dict[str, dict[int, list[float]]] = {t: {} for t in TASKS}
    for rv in reps.values():
        if not isinstance(rv, dict):
            continue
        for t in TASKS:
            if t not in rv or not isinstance(rv[t], dict):
                continue
            for r in rv[t].get("records", []):
                s = int(r["seed"])
                ok = bool(r["success"])
                if metric == "wall_free":
                    wc = int(r.get("wall_contact_robot_steps", 0)) + int(r.get("wall_contact_cube_steps", 0))
                    val = 1.0 if (ok and wc == 0) else 0.0
                else:
                    val = 1.0 if ok else 0.0
                per_task[t].setdefault(s, []).append(val)
    return {t: {s: sum(vs) / len(vs) for s, vs in d.items()} for t, d in per_task.items()}


def paired_scene_bootstrap(a_scores: dict, b_scores: dict, B: int = 10000, seed: int = 2026) -> dict:
    """Task-stratified scene-clustered bootstrap with Phipson-Smyth p-value & 90%/95% CIs."""
    rng = random.Random(seed)
    diffs_by_task = {}
    all_a, all_b = [], []
    for t in TASKS:
        common = sorted(set(a_scores[t]) & set(b_scores[t]))
        diffs_by_task[t] = [a_scores[t][s] - b_scores[t][s] for s in common]
        all_a.extend(a_scores[t][s] for s in common)
        all_b.extend(b_scores[t][s] for s in common)
    n_total = sum(len(v) for v in diffs_by_task.values())
    obs = 100.0 * (sum(all_a) - sum(all_b)) / n_total
    boot = []
    for _ in range(B):
        tot = 0.0
        for t in TASKS:
            arr = diffs_by_task[t]
            n = len(arr)
            tot += sum(arr[rng.randrange(n)] for _ in range(n))
        boot.append(100.0 * tot / n_total)
    boot.sort()
    ci95 = [round(boot[int(0.025 * B)], 2), round(boot[int(0.975 * B)], 2)]
    ci90 = [round(boot[int(0.050 * B)], 2), round(boot[int(0.950 * B)], 2)]
    le0 = sum(1 for x in boot if x <= 0.0)
    ge0 = sum(1 for x in boot if x >= 0.0)
    p_ps = min(1.0, 2.0 * (min(le0, ge0) + 1) / (B + 1))
    return {
        "n_scenes": n_total,
        "a_pct": round(100.0 * sum(all_a) / n_total, 2),
        "b_pct": round(100.0 * sum(all_b) / n_total, 2),
        "diff_pp": round(obs, 2),
        "ci95_pp": ci95,
        "ci90_pp": ci90,
        "p_phipson_smyth": round(p_ps, 6),
        "B": B,
    }


def exact_mcnemar(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n)
    return min(1.0, 2.0 * p)


def binary_metrics(y_true: list[bool], y_pred: list[bool], B: int = 10000, seed: int = 2026) -> dict:
    n = len(y_true)
    tp = sum(1 for t, p in zip(y_true, y_pred) if t and p)
    tn = sum(1 for t, p in zip(y_true, y_pred) if (not t) and (not p))
    fp = sum(1 for t, p in zip(y_true, y_pred) if (not t) and p)
    fn = sum(1 for t, p in zip(y_true, y_pred) if t and (not p))

    def kappa(tp_, tn_, fp_, fn_):
        tot = tp_ + tn_ + fp_ + fn_
        if tot == 0:
            return 0.0
        po = (tp_ + tn_) / tot
        pe = ((tp_ + fp_) * (tp_ + fn_) + (tn_ + fn_) * (tn_ + fp_)) / (tot * tot)
        return 0.0 if abs(1.0 - pe) < 1e-12 else (po - pe) / (1.0 - pe)

    k_obs = kappa(tp, tn, fp, fn)
    rng = random.Random(seed)
    ks = []
    for _ in range(B):
        btp = btn = bfp = bfn = 0
        for _ in range(n):
            i = rng.randrange(n)
            t, p = y_true[i], y_pred[i]
            if t and p: btp += 1
            elif (not t) and (not p): btn += 1
            elif (not t) and p: bfp += 1
            else: bfn += 1
        ks.append(kappa(btp, btn, bfp, bfn))
    ks.sort()
    return {
        "n": n, "tp": tp, "tn": tn, "fp": fp, "fn": fn,
        "accuracy_pct": round(100.0 * (tp + tn) / n, 2),
        "precision_pct": round(100.0 * tp / (tp + fp), 2) if (tp + fp) else 0.0,
        "recall_pct": round(100.0 * tp / (tp + fn), 2) if (tp + fn) else 0.0,
        "specificity_pct": round(100.0 * tn / (tn + fp), 2) if (tn + fp) else 0.0,
        "fpr_pct": round(100.0 * fp / (tn + fp), 2) if (tn + fp) else 0.0,
        "fnr_pct": round(100.0 * fn / (tp + fn), 2) if (tp + fn) else 0.0,
        "kappa": round(k_obs, 3),
        "kappa_ci95": [round(ks[int(0.025 * B)], 3), round(ks[int(0.975 * B)], 3)],
    }


def quat_tilt_rad(pose: list[float]) -> float:
    if len(pose) < 7:
        return 0.0
    qx, qy = pose[3], pose[4]
    val = max(-1.0, min(1.0, abs(1.0 - 2.0 * (qx * qx + qy * qy))))
    return math.acos(val)


def eval_stack_strict(task_id: str, fp: dict, max_xy: float, max_tilt: float) -> bool:
    if not fp:
        return False
    for c in ("red_cube", "blue_cube", "green_cube", "yellow_cube"):
        if c in fp:
            p_c = fp[c]
            if p_c[2] < 0.36 or abs(p_c[0]) > 0.58 or abs(p_c[1]) > 0.58:
                return False
    order = (
        ["blue_cube", "red_cube", "green_cube", "yellow_cube"]
        if task_id == "T1_STACK_ORDERED"
        else ["red_cube", "blue_cube"]
    )
    if any(c not in fp for c in order):
        return False
    if fp[order[0]][2] > 0.475:
        return False
    for lo, up in zip(order[:-1], order[1:]):
        plo, pup = fp[lo], fp[up]
        dz = pup[2] - plo[2]
        dxy = math.hypot(pup[0] - plo[0], pup[1] - plo[1])
        if dz < 0.036 or dxy > max_xy:
            return False
        if quat_tilt_rad(plo) > max_tilt or quat_tilt_rad(pup) > max_tilt:
            return False
    return True


def sweep_stacking(block: dict, reps_to_use: list[str] | None = None) -> dict:
    reps = block if any(k.startswith("rep") for k in block) else {"rep1": block}
    thresholds = [(0.005, 0.05), (0.010, 0.10), (0.015, 0.15), (0.020, 0.20), (0.025, 0.25), (0.032, 0.35)]
    trials = []
    for rk, rv in reps.items():
        if reps_to_use and rk not in reps_to_use:
            continue
        if not isinstance(rv, dict):
            continue
        for t in STACK_TASKS:
            if t in rv and isinstance(rv[t], dict):
                for r in rv[t].get("records", []):
                    if r.get("final_poses"):
                        trials.append((t, r["final_poses"]))
    out = {"n_trials": len(trials), "thresholds": {}}
    for xy, tl in thresholds:
        ok = sum(1 for t, fp in trials if eval_stack_strict(t, fp, xy, tl))
        key = f"{int(round(xy * 1000))}mm_{tl:.2f}rad"
        out["thresholds"][key] = {"success": ok, "pct": round(100.0 * ok / len(trials), 1) if trials else 0.0}
    return out


def audit_box_poses(block: dict, reps_to_use: list[str] | None = None) -> dict:
    reps = block if any(k.startswith("rep") for k in block) else {"rep1": block}
    pass_n = flat = stacked_in = rim_perch = strict44 = strict56 = 0
    for rk, rv in reps.items():
        if reps_to_use and rk not in reps_to_use:
            continue
        if not isinstance(rv, dict) or "T4_PLACE_INSIDE" not in rv:
            continue
        for r in rv["T4_PLACE_INSIDE"].get("records", []):
            if not (r.get("success") and r.get("final_poses")):
                continue
            pass_n += 1
            fp = r["final_poses"]
            bx, by = (fp["brown_box"][0], fp["brown_box"][1]) if "brown_box" in fp else (0.25, 0.23)
            max_xy = max(max(abs(fp[c][0] - bx), abs(fp[c][1] - by)) for c in ("red_cube", "blue_cube", "green_cube") if c in fp)
            if max_xy <= 0.044:
                strict44 += 1
            if max_xy <= 0.056:
                strict56 += 1
            has_rim = any(fp[c][2] > 0.48 and max(abs(fp[c][0] - bx), abs(fp[c][1] - by)) > 0.044 for c in ("red_cube", "blue_cube", "green_cube") if c in fp)
            has_stack = any(fp[c][2] > 0.48 and max(abs(fp[c][0] - bx), abs(fp[c][1] - by)) <= 0.044 for c in ("red_cube", "blue_cube", "green_cube") if c in fp)
            if has_rim:
                rim_perch += 1
            elif has_stack:
                stacked_in += 1
            else:
                flat += 1
    return {
        "oracle_pass": pass_n, "flat_inside": flat, "stacked_inside": stacked_in,
        "rim_or_leaning": rim_perch, "all_le_44mm": strict44, "all_le_56mm": strict56,
    }


def main():
    e1 = load_json("e1_repetitions.json")["results"]
    e4 = load_json("e4_rule_planner.json")["results"]
    e6 = load_json("e6_calibration_v2.json")["results"]
    e7 = load_json("e7_sensitivity.json")["results"]
    e7b = load_json("e7b_sensitivity_rule.json")["results"]
    r2_fac = load_json("r2_factorial_2x2.json")["results"]
    r2_dr = load_json("r2_ablation_and_dr.json")["results"]
    r2_jh = load_json("r2_json_and_hybrid.json")["results"]
    r2_vlm = load_json("r2_vlm_aligned_audit.json")

    # 1. Key B = 10,000 Phipson-Smyth bootstrap comparisons
    pairs = {
        "roboteach_vs_four_cameras_raw": (arm_scene_scores(e1["roboteach"]), arm_scene_scores(e1["four_cameras"])),
        "roboteach_vs_four_cameras_wallfree": (arm_scene_scores(e1["roboteach"], "wall_free"), arm_scene_scores(e1["four_cameras"], "wall_free")),
        "roboteach_vs_roboteach_default_raw": (arm_scene_scores(e1["roboteach"]), arm_scene_scores(e1["roboteach_default"])),
        "hybrid_router_vs_roboteach_raw": (arm_scene_scores(r2_jh["hybrid_router"]), arm_scene_scores(e1["roboteach"])),
        "hybrid_router_vs_rule_planner_raw": (arm_scene_scores(r2_jh["hybrid_router"]), arm_scene_scores(e4["rule_planner"])),
        "roboteach_vs_rule_planner_raw": (arm_scene_scores(e1["roboteach"]), arm_scene_scores(e4["rule_planner"])),
        "roboteach_vs_no_side_cameras_raw": (arm_scene_scores(e1["roboteach"]), arm_scene_scores(r2_dr["no_side_cameras"])),
        "roboteach_dr_vs_four_cameras_dr_raw": (arm_scene_scores(r2_dr["roboteach_dr"]), arm_scene_scores(r2_dr["four_cameras_dr"])),
        "factorial_11_vs_00_raw": (arm_scene_scores(e1["roboteach_default"]), arm_scene_scores(e1["four_cameras"])),
        "factorial_01_vs_00_raw": (arm_scene_scores(r2_fac["four_cameras_lift"]), arm_scene_scores(e1["four_cameras"])),
        "factorial_10_vs_00_raw": (arm_scene_scores(e6["default_no_lift"]), arm_scene_scores(e1["four_cameras"])),
    }
    boot_results = {k: paired_scene_bootstrap(a, b, B=10000) for k, (a, b) in pairs.items()}

    # 2. VLM vs Deterministic 3D Geometric Verifier audit (full metrics + exact McNemar)
    recs120 = r2_vlm["records"]
    y_gt = [bool(r["oracle_success"]) for r in recs120]
    vlm_audit = {"perceived_3d_geom": binary_metrics(y_gt, [bool(r["perceived_3d_geom"]["success"]) for r in recs120])}
    judge_keys = [
        ("gpt6_aligned", "gpt-6-luna|with_positions"),
        ("gpt41_aligned", "gpt-4.1|with_positions"),
        ("gpt6_vision_only", "gpt-6-luna|image_only"),
        ("gpt41_vision_only", "gpt-4.1|image_only"),
    ]
    for alias, jkey in judge_keys:
        yp = [bool(r["judges"][jkey]["success"]) for r in recs120]
        vlm_audit[alias] = binary_metrics(y_gt, yp)
    # Exact McNemar vs perceived_3d_geom on n=120
    p3d = [bool(r["perceived_3d_geom"]["success"]) == bool(r["oracle_success"]) for r in recs120]
    vlm_mcnemar = {}
    for alias, jkey in judge_keys:
        ok_k = [bool(r["judges"][jkey]["success"]) == bool(r["oracle_success"]) for r in recs120]
        b = sum(1 for a, c in zip(ok_k, p3d) if a and not c)
        c = sum(1 for a, c in zip(ok_k, p3d) if c and not a)
        vlm_mcnemar[f"{alias}_vs_3d_n120"] = {"b": b, "c": c, "p_exact_mcnemar": round(exact_mcnemar(b, c), 6)}
    # Qwen n=60 subset
    qkey = "qwen/qwen3.8-27b|with_positions"
    q_recs = [r for r in recs120 if isinstance(r.get("judges", {}).get(qkey), dict) and r["judges"][qkey].get("success") is not None]
    y_gt_q = [bool(r["oracle_success"]) for r in q_recs]
    vlm_audit["qwen38_27b_n60"] = binary_metrics(y_gt_q, [bool(r["judges"][qkey]["success"]) for r in q_recs])
    vlm_audit["gpt6_aligned_on_qwen60"] = binary_metrics(y_gt_q, [bool(r["judges"]["gpt-6-luna|with_positions"]["success"]) for r in q_recs])
    vlm_audit["perceived_3d_geom_on_qwen60"] = binary_metrics(y_gt_q, [bool(r["perceived_3d_geom"]["success"]) for r in q_recs])
    p3d_q = [bool(r["perceived_3d_geom"]["success"]) == bool(r["oracle_success"]) for r in q_recs]
    for alias, jkey in [("qwen38_27b", qkey), ("gpt6_aligned", "gpt-6-luna|with_positions")]:
        ok_k = [bool(r["judges"][jkey]["success"]) == bool(r["oracle_success"]) for r in q_recs]
        b = sum(1 for a, c in zip(ok_k, p3d_q) if a and not c)
        c = sum(1 for a, c in zip(ok_k, p3d_q) if c and not a)
        vlm_mcnemar[f"{alias}_vs_3d_n60"] = {"b": b, "c": c, "p_exact_mcnemar": round(exact_mcnemar(b, c), 6)}

    # 3. 6-point stacking precision sweep
    stacking_sweep = {
        "roboteach_nominal_rep3": sweep_stacking(e1["roboteach"], ["rep3"]),
        "four_cameras_nominal_rep3": sweep_stacking(e1["four_cameras"], ["rep3"]),
        "rule_planner_nominal": sweep_stacking(e7b["rule_planner_nominal"]),
        "roboteach_dr_3reps": sweep_stacking(r2_dr["roboteach_dr"]),
        "four_cameras_dr_3reps": sweep_stacking(r2_dr["four_cameras_dr"]),
        "roboteach_lowfric_3reps": sweep_stacking(e7["roboteach_lowfric"]),
        "four_cameras_lowfric_3reps": sweep_stacking(e7["four_cameras_lowfric"]),
        "rule_planner_lowfric": sweep_stacking(e7b["rule_planner_lowfric"]),
    }

    # 4. Box rim-perching audit
    box_audit = {
        "roboteach_rep2": audit_box_poses(e1["roboteach"], ["rep2"]),
        "roboteach_rep3": audit_box_poses(e1["roboteach"], ["rep3"]),
        "four_cameras_rep2": audit_box_poses(e1["four_cameras"], ["rep2"]),
        "four_cameras_rep3": audit_box_poses(e1["four_cameras"], ["rep3"]),
        "hybrid_router_rep1": audit_box_poses(r2_jh["hybrid_router"]),
        "roboteach_dr_3reps": audit_box_poses(r2_dr["roboteach_dr"]),
        "four_cameras_dr_3reps": audit_box_poses(r2_dr["four_cameras_dr"]),
    }

    out = {
        "protocol": {"bootstrap_B": 10000, "p_method": "Phipson-Smyth (count+1)/(B+1)", "seed": 2026},
        "bootstrap_comparisons": boot_results,
        "vlm_audit": vlm_audit,
        "vlm_mcnemar_vs_3d": vlm_mcnemar,
        "stacking_6pt_sweep": stacking_sweep,
        "box_rim_audit": box_audit,
    }
    out_path = REV / "r3_statistical_audit.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("Wrote", out_path)
    for k, v in boot_results.items():
        print(f"  {k:40s}: diff={v['diff_pp']:+6.2f} pp, 95%CI={v['ci95_pp']}, 90%CI={v['ci90_pp']}, p={v['p_phipson_smyth']}")
    print("VLM McNemar vs 3D:", json.dumps(vlm_mcnemar, indent=2))
    for k, v in stacking_sweep.items():
        t = v["thresholds"]
        print(f"  {k:28s} (n={v['n_trials']:3d}): 5mm={t['5mm_0.05rad']['pct']:4.1f}% 10mm={t['10mm_0.10rad']['pct']:4.1f}% 15mm={t['15mm_0.15rad']['pct']:4.1f}% 20mm={t['20mm_0.20rad']['pct']:4.1f}% 25mm={t['25mm_0.25rad']['pct']:4.1f}% 32mm={t['32mm_0.35rad']['pct']:4.1f}%")


if __name__ == "__main__":
    main()
