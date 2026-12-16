"""Comprehensive Round-2 statistical & diagnostic analysis (M2/D.1, M3/D.3, M7/D.5, M8/E.2, E.8, M10).

Reads all benchmark/results/revision/*.json files and outputs:
  - benchmark/results/revision/r2_summary.json
  - benchmark/results/revision/r2_summary.md
"""
import collections
import glob
import json
import math
import os
import platform
import random
import statistics
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from benchmark.revision_analysis import SHORT, STACK_TASKS, TASKS, THRESHOLDS, holm, ok, outcomes, stack_ok  # noqa: E402
from evaluation.stats import mcnemar_exact, scene_clustered_bootstrap_ci, wilson_ci  # noqa: E402

DIR = os.path.join(ROOT, "benchmark", "results", "revision")


def _load_if(name: str) -> dict | None:
    p = os.path.join(DIR, f"{name}.json")
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def _scene_vectors(reps: dict, strict_wall: bool = False) -> list[list[float]]:
    """Returns 180 scene clusters; each cluster holds [0/100] outcomes across all available reps for that scene."""
    clusters = []
    rep_keys = sorted(reps.keys())
    for t in TASKS:
        if not all(t in reps[rk] for rk in rep_keys):
            continue
        n_scenes = len(reps[rep_keys[0]][t]["records"])
        for si in range(n_scenes):
            cl = []
            for rk in rep_keys:
                rec = reps[rk][t]["records"][si]
                cl.append(100.0 if ok(rec, strict_wall and t == "T6_OBSTACLE_CLEARANCE") else 0.0)
            clusters.append(cl)
    return clusters


def clustered_paired_diff(reps_a: dict, reps_b: dict, strict_wall: bool = False, n_boot: int = 2000, seed: int = 42) -> dict:
    """Task-stratified scene-clustered bootstrap 95% CI for paired difference (A - B) in pp.
    Resamples the 30 scenes within each of the 6 task strata (180 clusters total), averaging each scene's reps."""
    strata_a, strata_b = [], []
    ra_keys, rb_keys = sorted(reps_a.keys()), sorted(reps_b.keys())
    for t in TASKS:
        na = len(reps_a[ra_keys[0]][t]["records"])
        nb = len(reps_b[rb_keys[0]][t]["records"])
        assert na == nb, f"Scene count mismatch in {t}: {na} vs {nb}"
        sa, sb = [], []
        for si in range(na):
            va = statistics.mean(100.0 if ok(reps_a[rk][t]["records"][si], strict_wall and t == "T6_OBSTACLE_CLEARANCE") else 0.0 for rk in ra_keys)
            vb = statistics.mean(100.0 if ok(reps_b[rk][t]["records"][si], strict_wall and t == "T6_OBSTACLE_CLEARANCE") else 0.0 for rk in rb_keys)
            sa.append(va)
            sb.append(vb)
        strata_a.append(sa)
        strata_b.append(sb)

    flat_a = [v for s in strata_a for v in s]
    flat_b = [v for s in strata_b for v in s]
    obs_a = statistics.mean(flat_a)
    obs_b = statistics.mean(flat_b)
    obs_diff = obs_a - obs_b

    rng = random.Random(seed)
    boots = []
    n_tot = len(flat_a)
    for _ in range(n_boot):
        acc = 0.0
        for sa, sb in zip(strata_a, strata_b):
            k = len(sa)
            idxs = [rng.randrange(k) for _ in range(k)]
            acc += sum(sa[j] - sb[j] for j in idxs)
        boots.append(acc / n_tot)
    boots.sort()
    lo = boots[int(0.025 * (n_boot - 1))]
    hi = boots[int(0.975 * (n_boot - 1))]
    # Two-sided bootstrap p-value (sign-test / percentile inversion)
    p_le0 = sum(1 for x in boots if x <= 0.0) / n_boot
    p_ge0 = sum(1 for x in boots if x >= 0.0) / n_boot
    p_boot = min(1.0, 2.0 * min(p_le0, p_ge0))
    return {
        "rate_a_pct": round(obs_a, 2),
        "rate_b_pct": round(obs_b, 2),
        "diff_pp": round(obs_diff, 2),
        "ci95_pp": [round(lo, 2), round(hi, 2)],
        "p_boot": round(p_boot, 4),
        "n_scenes": n_tot,
        "reps_a": len(ra_keys),
        "reps_b": len(rb_keys),
    }


def factorial_2x2_shapley(r00: dict, r01: dict, r10: dict, r11: dict, strict_wall: bool = False, n_boot: int = 2000, seed: int = 42) -> dict:
    """Exact 2x2 factorial (Parsing x Safe Lift) main effects, interaction, and Shapley values with scene-clustered bootstrap CIs."""
    cells = [r00, r01, r10, r11]
    strata = []
    for t in TASKS:
        n_sc = len(r00[sorted(r00.keys())[0]][t]["records"])
        st = []
        for si in range(n_sc):
            vals = []
            for c in cells:
                rks = sorted(c.keys())
                vals.append(statistics.mean(100.0 if ok(c[rk][t]["records"][si], strict_wall and t == "T6_OBSTACLE_CLEARANCE") else 0.0 for rk in rks))
            st.append(vals)
        strata.append(st)

    def calc(means):
        m00, m01, m10, m11 = means
        tot = m11 - m00
        # Shapley values across the 2 insertion orders (00->10->11 and 00->01->11)
        sh_parse = 0.5 * ((m10 - m00) + (m11 - m01))
        sh_lift = 0.5 * ((m01 - m00) + (m11 - m10))
        inter = (m11 - m10) - (m01 - m00)
        return {
            "m00": m00, "m01": m01, "m10": m10, "m11": m11,
            "total_gain_pp": tot,
            "parse_without_lift_pp": m10 - m00,
            "parse_with_lift_pp": m11 - m01,
            "lift_without_parse_pp": m01 - m00,
            "lift_with_parse_pp": m11 - m10,
            "interaction_pp": inter,
            "shapley_parse_pp": sh_parse,
            "shapley_lift_pp": sh_lift,
            "shapley_parse_share_pct": (100.0 * sh_parse / tot) if abs(tot) > 1e-9 else 0.0,
            "shapley_lift_share_pct": (100.0 * sh_lift / tot) if abs(tot) > 1e-9 else 0.0,
        }

    flat = [v for st in strata for v in st]
    obs_means = [statistics.mean(v[i] for v in flat) for i in range(4)]
    obs = calc(obs_means)
    rng = random.Random(seed)
    boot_dict = collections.defaultdict(list)
    n_tot = len(flat)
    for _ in range(n_boot):
        sums = [0.0, 0.0, 0.0, 0.0]
        for st in strata:
            k = len(st)
            for _ in range(k):
                v = st[rng.randrange(k)]
                for i in range(4):
                    sums[i] += v[i]
        b = calc([s / n_tot for s in sums])
        for key, val in b.items():
            boot_dict[key].append(val)

    out = {}
    for key, val in obs.items():
        bs = sorted(boot_dict[key])
        out[key] = {
            "est": round(val, 2),
            "ci95": [round(bs[int(0.025 * (n_boot - 1))], 2), round(bs[int(0.975 * (n_boot - 1))], 2)],
        }
    return out


def judge_metrics(records: list[dict], judge_key: str, exclude_errors: bool = False) -> dict:
    """Computes TP, TN, FP, FN, Accuracy, Sensitivity, Specificity, Balanced Acc, Kappa, failure-type accuracy with 95% Wilson CIs."""
    sub = [r for r in records if (judge_key == "perceived_3d_geom" and "perceived_3d_geom" in r) or (judge_key in r.get("judges", {}))]
    total_raw = len(sub)
    if exclude_errors and judge_key != "perceived_3d_geom":
        sub = [r for r in sub if not r["judges"][judge_key].get("error")]
    if not sub:
        return {}
    tp = tn = fp = fn = 0
    tn_code_ok = 0
    lats = []
    fp_by_task = collections.Counter()
    fn_by_task = collections.Counter()
    code_conf = collections.defaultdict(collections.Counter)
    errors = 0
    for r in sub:
        o_ok = bool(r["oracle_success"])
        o_code = r.get("oracle_code", "None")
        if judge_key == "perceived_3d_geom":
            j = r["perceived_3d_geom"]
            v_ok = bool(j["success"])
            v_code = j.get("code", "None")
        else:
            j = r["judges"][judge_key]
            v_ok = bool(j["success"])
            v_code = j.get("code", "None")
            if j.get("error"):
                errors += 1
            if "latency_s" in j:
                lats.append(j["latency_s"])
        if o_ok and v_ok:
            tp += 1
        elif (not o_ok) and (not v_ok):
            tn += 1
            if v_code == o_code:
                tn_code_ok += 1
            code_conf[o_code][v_code] += 1
        elif (not o_ok) and v_ok:
            fp += 1
            fp_by_task[SHORT.get(r["task"], r["task"])] += 1
        else:
            fn += 1
            fn_by_task[SHORT.get(r["task"], r["task"])] += 1

    n = len(sub)
    acc = (tp + tn) / n
    sens = tp / (tp + fn) if (tp + fn) else 0.0
    spec = tn / (tn + fp) if (tn + fp) else 0.0
    bacc = 0.5 * (sens + spec)
    p_yes_o = (tp + fn) / n
    p_yes_v = (tp + fp) / n
    p_e = p_yes_o * p_yes_v + (1.0 - p_yes_o) * (1.0 - p_yes_v)
    kappa = (acc - p_e) / (1.0 - p_e) if abs(1.0 - p_e) > 1e-9 else 1.0
    return {
        "n": n, "n_raw": total_raw, "oracle_pos": tp + fn, "oracle_neg": tn + fp,
        "tp": tp, "tn": tn, "fp": fp, "fn": fn, "eval_errors": errors,
        "accuracy_pct": round(100.0 * acc, 1), "accuracy_ci95": list(wilson_ci(tp + tn, n)),
        "sensitivity_pct": round(100.0 * sens, 1), "sensitivity_ci95": list(wilson_ci(tp, tp + fn)),
        "specificity_pct": round(100.0 * spec, 1), "specificity_ci95": list(wilson_ci(tn, tn + fp)),
        "balanced_accuracy_pct": round(100.0 * bacc, 1),
        "kappa": round(kappa, 3),
        "failure_code_ok": tn_code_ok, "failure_code_den": tn,
        "failure_code_pct": round(100.0 * tn_code_ok / tn, 1) if tn else 0.0,
        "failure_code_ci95": list(wilson_ci(tn_code_ok, tn)) if tn else [0.0, 0.0],
        "median_latency_s": round(statistics.median(lats), 2) if lats else 0.0,
        "fp_by_task": dict(fp_by_task),
        "fn_by_task": dict(fn_by_task),
        "tn_code_confusion": {k: dict(v) for k, v in code_conf.items()},
    }


def balanced_stack_thresholds(reps: dict, only_reps: list[str] | None = None) -> dict:
    """Computes stacking threshold table, reporting per-task counts so balance is transparent."""
    out = {k: 0 for k in THRESHOLDS}
    by_task = collections.Counter()
    n = 0
    for rk, cells in sorted(reps.items()):
        if only_reps is not None and rk not in only_reps:
            continue
        for t, order in STACK_TASKS.items():
            for r in cells.get(t, {}).get("records", []):
                if "final_poses" not in r:
                    continue
                n += 1
                by_task[SHORT[t]] += 1
                for k, (xy, tl) in THRESHOLDS.items():
                    out[k] += int(bool(r["success"]) and stack_ok(r["final_poses"], order, xy, tl)) if k != "paper (32 mm, 0.35 rad)" else int(bool(r["success"]))
    return {"trials": n, "composition": dict(by_task), **out}


def main():
    all_arms = {}
    for path in sorted(glob.glob(os.path.join(DIR, "*.json"))):
        name = os.path.splitext(os.path.basename(path))[0]
        if name in ("summary", "r2_summary", "local_studies", "perception_breakdown", "ray_coefficient_study",
                    "e8_judge_audit", "r2_vlm_aligned_audit", "r2_parser_unseen", "e9_generalization", "r2_generalization_v2"):
            continue
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        for arm, reps in data.get("results", {}).items():
            if isinstance(reps, dict) and any(k.startswith("rep") for k in reps):
                all_arms[f"{name}/{arm}"] = reps

    # 1. Per-arm clustered summaries & token/latency stats
    arm_summaries = {}
    for key, reps in sorted(all_arms.items()):
        # Ensure all 6 tasks exist in at least 1 rep
        valid_reps = {rk: cells for rk, cells in sorted(reps.items()) if all(t in cells for t in TASKS)}
        if not valid_reps:
            continue
        cl_raw = _scene_vectors(valid_reps, strict_wall=False)
        cl_str = _scene_vectors(valid_reps, strict_wall=True)
        cb_raw = scene_clustered_bootstrap_ci(cl_raw, metric="mean", n_boot=2000, seed=42)
        cb_str = scene_clustered_bootstrap_ci(cl_str, metric="mean", n_boot=2000, seed=42)
        totals, totals_str = [], []
        per_task_means = {}
        wall_hits_per_rep = []
        ast_rej = empty_p = rt_err = 0
        calls = ptok = ctok = 0
        lats = []
        trial_ts = []
        for rk, cells in valid_reps.items():
            o = outcomes(cells, False)
            o2 = outcomes(cells, True)
            totals.append(sum(o))
            totals_str.append(sum(o2))
            obs_recs = cells["T6_OBSTACLE_CLEARANCE"]["records"]
            wall_hits_per_rep.append(sum(1 for r in obs_recs if r.get("wall_contact_robot_steps", 0) or r.get("wall_contact_cube_steps", 0)))
            for t in TASKS:
                c = cells[t]
                calls += c.get("llm_calls", 0) or (c.get("planner_calls", 0) + c.get("json_calls", 0))
                ptok += c.get("prompt_tokens", 0) or c.get("total_prompt_tokens", 0)
                ctok += c.get("completion_tokens", 0) or c.get("total_completion_tokens", 0)
                if c.get("llm_latency_ms_mean"):
                    lats.append(c["llm_latency_ms_mean"])
                for r in c["records"]:
                    ast_rej += r.get("ast_rejected", 0)
                    empty_p += r.get("empty_plans", 0)
                    rt_err += r.get("runtime_errors", 0)
                    if "trial_time_s" in r:
                        trial_ts.append(r["trial_time_s"])
        for t in TASKS:
            per_task_means[SHORT[t]] = round(statistics.mean(sum(r["success"] for r in valid_reps[rk][t]["records"]) for rk in valid_reps), 1)
        n_trials_tot = sum(len(outcomes(valid_reps[rk], False)) for rk in valid_reps)
        arm_summaries[key] = {
            "n_reps": len(valid_reps),
            "rep_totals": totals,
            "rep_totals_strict": totals_str,
            "obstacle_wall_hits_per_rep": wall_hits_per_rep,
            "mean": round(statistics.mean(totals), 2),
            "sd": round(statistics.stdev(totals), 2) if len(totals) > 1 else 0.0,
            "mean_strict": round(statistics.mean(totals_str), 2),
            "sd_strict": round(statistics.stdev(totals_str), 2) if len(totals_str) > 1 else 0.0,
            "pooled_pct": cb_raw["estimate"],
            "clustered_ci95_pct": cb_raw["ci95"],
            "wilson_ci95_pct": list(wilson_ci(sum(totals), n_trials_tot)),
            "strict_pct": cb_str["estimate"],
            "strict_clustered_ci95_pct": cb_str["ci95"],
            "per_task_mean": per_task_means,
            "ast_rejected": ast_rej, "empty_plans": empty_p, "runtime_errors": rt_err,
            "llm_calls": calls, "prompt_tokens": ptok, "completion_tokens": ctok,
            "prompt_tok_per_trial": round(ptok / n_trials_tot, 1) if ptok else 0.0,
            "comp_tok_per_trial": round(ctok / n_trials_tot, 1) if ctok else 0.0,
            "llm_latency_ms_mean": round(statistics.mean(lats), 1) if lats else 0.0,
            "trial_time_s_mean": round(statistics.mean(trial_ts), 2) if trial_ts else 0.0,
        }

    # 2. Exact 2x2 Factorial & Shapley decomposition (M2 / D.1)
    factorial = {}
    need_2x2 = ("e1_repetitions/four_cameras", "r2_factorial_2x2/four_cameras_lift",
                "e6_calibration_v2/default_no_lift", "e1_repetitions/roboteach_default")
    if all(k in all_arms for k in need_2x2):
        r00, r01, r10, r11 = [all_arms[k] for k in need_2x2]
        factorial["raw"] = factorial_2x2_shapley(r00, r01, r10, r11, strict_wall=False)
        factorial["collision_free"] = factorial_2x2_shapley(r00, r01, r10, r11, strict_wall=True)

    # 3. Key clustered paired comparisons & Holm-Bonferroni family (M3 / D.3)
    pairs = [
        ("e1_repetitions/roboteach", "e1_repetitions/single_camera"),
        ("e1_repetitions/roboteach", "e1_repetitions/four_cameras"),
        ("e1_repetitions/roboteach", "e3_fair_baseline/four_cameras_conditions"),
        ("e1_repetitions/roboteach", "e3_fair_baseline/four_cameras_conditions_lift"),
        ("e1_repetitions/roboteach", "e6_calibration_v2/default_no_lift"),
        ("e1_repetitions/roboteach", "e1_repetitions/roboteach_default"),
        ("e1_repetitions/roboteach", "e4_rule_planner/rule_planner"),
        ("e1_repetitions/roboteach", "r2_ablation_and_dr/no_side_cameras"),
        ("e1_repetitions/roboteach", "r2_factorial_2x2/four_cameras_lift"),
        ("e1_repetitions/roboteach_default", "e6_calibration_v2/default_no_lift"),
        ("e6_calibration_v2/default_no_lift", "e1_repetitions/four_cameras"),
        ("r2_factorial_2x2/four_cameras_lift", "e1_repetitions/four_cameras"),
        ("e6_calibration_v2/searched_no_lift", "e6_calibration_v2/default_no_lift"),
        ("e6_calibration_v2/oracle_searched_no_lift", "e6_calibration_v2/default_no_lift"),
        ("r2_calib_aligned/aligned_vlm_no_lift", "e6_calibration_v2/default_no_lift"),
        ("r2_calib_aligned/perceived_geom_no_lift", "e6_calibration_v2/default_no_lift"),
        ("r2_ablation_and_dr/roboteach_dr", "r2_ablation_and_dr/four_cameras_dr"),
        ("e7_sensitivity/roboteach_lowfric", "e7_sensitivity/four_cameras_lowfric"),
        ("r2_k12_cl_open/rt_k12", "e1_repetitions/roboteach"),
        ("r2_k12_cl_open/4cam_k12", "e1_repetitions/four_cameras"),
        ("r2_k12_cl_open/closed_loop_vlm", "e1_repetitions/four_cameras"),
        ("r2_k12_cl_open/closed_loop_vlm", "e1_repetitions/roboteach"),
        ("r2_k12_cl_open/roboteach_oss120b", "r2_k12_cl_open/four_cameras_oss120b"),
        ("r2_json_and_hybrid/llm_json_rt", "e1_repetitions/roboteach"),
        ("r2_json_and_hybrid/hybrid_router", "e1_repetitions/roboteach"),
        ("r2_json_and_hybrid/hybrid_router", "e4_rule_planner/rule_planner"),
    ]
    paired_clustered = {}
    mcnemar_family = {}
    for a, b in pairs:
        if a not in all_arms or b not in all_arms:
            continue
        ra = {rk: c for rk, c in all_arms[a].items() if all(t in c for t in TASKS)}
        rb = {rk: c for rk, c in all_arms[b].items() if all(t in c for t in TASKS)}
        if not ra or not rb:
            continue
        paired_clustered[f"{a} vs {b}"] = clustered_paired_diff(ra, rb, strict_wall=False)
        common = sorted(set(ra) & set(rb)) or [("rep1", "rep1")]
        for item in common:
            rka, rkb = (item, item) if isinstance(item, str) else item
            if rka in ra and rkb in rb:
                oa, ob = outcomes(ra[rka], False), outcomes(rb[rkb], False)
                mcnemar_family[f"{a} vs {b} [{rka}]"] = mcnemar_exact(oa, ob)
    if mcnemar_family:
        adj = holm({k: v["p_value"] for k, v in mcnemar_family.items()})
        for k in mcnemar_family:
            mcnemar_family[k]["p_holm"] = adj[k]

    # 4. E.2 / M8: Balanced stacking threshold tables
    stacking_tables = {}
    for key in ("e1_repetitions/four_cameras", "e1_repetitions/roboteach", "e1_repetitions/roboteach_default",
                "e6_calibration_v2/default_no_lift", "e6_calibration_v2/oracle_searched_no_lift",
                "e7_sensitivity/four_cameras_lowfric", "e7_sensitivity/roboteach_lowfric",
                "e7b_sensitivity_rule/rule_planner_lowfric", "e7b_sensitivity_rule/rule_planner_nominal"):
        if key in all_arms:
            stacking_tables[key + " (all logged)"] = balanced_stack_thresholds(all_arms[key])
            if key.startswith("e1_repetitions/") and "rep3" in all_arms[key]:
                stacking_tables[key + " (balanced rep3 n=90)"] = balanced_stack_thresholds(all_arms[key], only_reps=["rep3"])

    # 5. E.8: Exact task x failure-code table for RoboTeach (E1, 3 reps = 540 trials)
    rt_fail_matrix = {}
    if "e1_repetitions/roboteach" in all_arms:
        for t in TASKS:
            c = collections.Counter()
            for rk, cells in all_arms["e1_repetitions/roboteach"].items():
                for r in cells[t]["records"]:
                    if not r["success"]:
                        c[r.get("failure_code", "?")] += 1
            rt_fail_matrix[SHORT[t]] = {"total_fail": sum(c.values()), "by_code": dict(c)}

    # 6. M7 / E.5: Original vs Oracle-Aligned Judge Audit tables
    judge_audits = {}
    e8_orig = _load_if("e8_judge_audit")
    if e8_orig:
        judge_audits["original_prompt_120"] = {
            jk: judge_metrics(e8_orig["records"], jk)
            for jk in ("gpt-4.1|with_positions", "gpt-6-luna|with_positions", "gpt-4.1|image_only", "gpt-6-luna|image_only")
        }
    e8_aligned = _load_if("r2_vlm_aligned_audit")
    if e8_aligned:
        jkeys = ("gpt-4.1|with_positions", "gpt-6-luna|with_positions", "gpt-4.1|image_only", "gpt-6-luna|image_only",
                 "qwen/qwen3.8-27b|with_positions", "perceived_3d_geom")
        judge_audits["aligned_prompt"] = {jk: judge_metrics(e8_aligned["records"], jk) for jk in jkeys}
        q_valid = [r for r in e8_aligned["records"] if "qwen/qwen3.8-27b|with_positions" in r.get("judges", {}) and not r["judges"]["qwen/qwen3.8-27b|with_positions"].get("error")]
        if q_valid:
            judge_audits["aligned_prompt_qwen_valid_subset"] = {
                "qwen/qwen3.8-27b|with_positions": judge_metrics(q_valid, "qwen/qwen3.8-27b|with_positions"),
                "gpt-6-luna|with_positions": judge_metrics(q_valid, "gpt-6-luna|with_positions"),
                "perceived_3d_geom": judge_metrics(q_valid, "perceived_3d_geom"),
            }

    # 6b. Expanded Generalization v2 & Unseen Parser summaries
    gen_v2_summary = {}
    gv2 = _load_if("r2_generalization_v2")
    if gv2 and gv2.get("results"):
        t_order = gv2.get("protocol", {}).get("tasks", [])
        for arm, tmap in gv2["results"].items():
            if not all(t in tmap for t in t_order):
                continue
            per_t = {t: {"success": tmap[t]["success"], "trials": tmap[t]["trials"], "ci95_pct": tmap[t]["ci95_pct"]} for t in t_order}
            tot_s = sum(tmap[t]["success"] for t in t_order)
            tot_n = sum(tmap[t]["trials"] for t in t_order)
            gen_v2_summary[arm] = {"total": tot_s, "trials": tot_n, "rate_pct": round(100.0 * tot_s / tot_n, 1),
                                   "ci95_pct": list(wilson_ci(tot_s, tot_n)), "per_task": per_t}
        if "hybrid_json_router" in gen_v2_summary and "roboteach" in gen_v2_summary:
            def _gv2_vec(a):
                return [int(r["success"]) for t in t_order for r in gv2["results"][a][t]["records"]]
            gen_v2_summary["mcnemar"] = {
                "hybrid_vs_roboteach": mcnemar_exact(_gv2_vec("hybrid_json_router"), _gv2_vec("roboteach")),
                "hybrid_vs_llm_no_parser": mcnemar_exact(_gv2_vec("hybrid_json_router"), _gv2_vec("llm_no_parser")),
                "roboteach_vs_llm_no_parser": mcnemar_exact(_gv2_vec("roboteach"), _gv2_vec("llm_no_parser")),
            }

    parser_unseen = _load_if("r2_parser_unseen")
    parser_unseen_summary = parser_unseen.get("summary") if parser_unseen else {}

    # 7. Reproducibility metadata (M10)
    try:
        git_sha = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT).decode().strip()
    except Exception:
        git_sha = "unknown"
    import importlib.metadata as im
    pkg_vers = {}
    for pkg in ("pybullet", "numpy", "httpx", "groq", "python-dotenv", "Pillow"):
        try:
            pkg_vers[pkg] = im.version(pkg)
        except Exception:
            pkg_vers[pkg] = "n/a"

    out = {
        "reproducibility": {"python": platform.python_version(), "os": platform.platform(), "git_head": git_sha, "packages": pkg_vers},
        "arms": arm_summaries,
        "factorial_2x2_shapley": factorial,
        "paired_clustered_bootstrap": paired_clustered,
        "mcnemar_holm_family": mcnemar_family,
        "stacking_thresholds": stacking_tables,
        "roboteach_failure_matrix_e1": rt_fail_matrix,
        "judge_audits": judge_audits,
        "generalization_v2": gen_v2_summary,
        "parser_unseen": parser_unseen_summary,
    }
    with open(os.path.join(DIR, "r2_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)

    # Compact human-readable Markdown summary
    md = ["# Round-2 Full Statistical Analysis Summary", "", "## Arm Summary (Scene-Clustered 95% Bootstrap CI)",
          "| Arm | Reps | Mean ± SD (/180) | Pooled % [Clustered CI] | Strict Mean | Wall Hits/Rep | Prompt/Comp Tok/Trial | s/Trial |",
          "|---|---|---|---|---|---|---|---|"]
    for k, s in arm_summaries.items():
        md.append(f"| {k} | {s['n_reps']} | {s['mean']} ± {s['sd']} | {s['pooled_pct']}% [{s['clustered_ci95_pct'][0]}–{s['clustered_ci95_pct'][1]}] | "
                  f"{s['mean_strict']} | {s['obstacle_wall_hits_per_rep']} | {s['prompt_tok_per_trial']}/{s['comp_tok_per_trial']} | {s['trial_time_s_mean']} |")
    if factorial:
        md += ["", "## 2x2 Factorial & Shapley Decomposition (Parsing x Safe Lift)", "```json", json.dumps(factorial, indent=2), "```"]
    md += ["", "## Paired Scene-Clustered Risk Differences", "| Comparison | Rate A | Rate B | Diff (pp) [95% Clustered CI] | p_boot |", "|---|---|---|---|---|"]
    for k, v in paired_clustered.items():
        md.append(f"| {k} | {v['rate_a_pct']}% | {v['rate_b_pct']}% | {v['diff_pp']:+.2f} [{v['ci95_pp'][0]:+.2f}, {v['ci95_pp'][1]:+.2f}] | {v['p_boot']} |")
    with open(os.path.join(DIR, "r2_summary.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(md) + "\n")
    print(f"Wrote r2_summary.json & r2_summary.md ({len(arm_summaries)} arms, {len(paired_clustered)} clustered pairs, {len(mcnemar_family)} McNemar tests)")


if __name__ == "__main__":
    main()
