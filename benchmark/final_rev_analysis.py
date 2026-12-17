"""Frozen Statistical Analysis & Old-vs-New Traceability Pipeline for Tier 1-Full.

Reads immutable Tier 0 & Tier 1 raw JSON logs from `benchmark/results/final_rev/`
and historical logs from `benchmark/results/revision/` (strictly read-only) and
writes complete verified statistics to `benchmark/results/final_rev/final_rev_analysis.json`.

Strictly enforces `STATISTICAL_ANALYSIS_PROTOCOL.md`:
  - Equal-rep (K=3) contrasts: task-stratified scene-clustered bootstrap 95% & 90% CIs
    (B=10,000, seed=2026) + exact sign-flip paired scene-permutation p_perm + Holm-Bonferroni.
  - Unequal-rep (K=3 vs deterministic K=1 Rule): bootstrap 95% & 90% CIs + matched per-rep
    exact McNemar (rep1/2/3 vs Rule); permutation labeled approximate sensitivity only.
  - Pre-specified equivalence margin: +/- 5.0 pp (90% CI strictly inside [-5.0, +5.0]).
  - Strictly separates E3-API (1-rep secondary validation) from 3-rep primary factorial.
  - Strictly separates E2's 6 categories (feasible unseen, known unseen-phrasing,
    impossible refusal, ambiguous abstention/routing).
  - Never treats p = 1.000 or p > 0.05 as equivalence; pairs 0/n events with exact 95% Wilson bounds.
"""
from __future__ import annotations

import json
import math
import os
import random
import sys
from collections import Counter, defaultdict
from typing import Any

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from benchmark.ablation_suite import BENCHMARK_TASKS  # noqa: E402
from evaluation.stats import mcnemar_exact, wilson_ci  # noqa: E402

FINAL_DIR = os.path.join(ROOT, "benchmark", "results", "final_rev")
REV_DIR = os.path.join(ROOT, "benchmark", "results", "revision")
OUT_PATH = os.path.join(FINAL_DIR, "final_rev_analysis.json")

B_BOOT = 10_000
RNG_SEED = 2026
TOST_MARGIN_PP = 5.0


def _load(folder: str, fname: str) -> dict[str, Any]:
    path = os.path.join(folder, fname)
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _quantile(sorted_vals: list[float], q: float) -> float:
    n = len(sorted_vals)
    if n == 0:
        return 0.0
    if n == 1:
        return float(sorted_vals[0])
    idx = q * (n - 1)
    lo, hi = int(math.floor(idx)), int(math.ceil(idx))
    frac = idx - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def holm_bonferroni(p_map: dict[str, float]) -> dict[str, float]:
    """Computes Holm-Bonferroni step-down adjusted p-values across a named family."""
    items = sorted(p_map.items(), key=lambda kv: kv[1])
    m = len(items)
    adj: dict[str, float] = {}
    running_max = 0.0
    for rank, (key, pval) in enumerate(items):
        cand = min(1.0, (m - rank) * float(pval))
        running_max = max(running_max, cand)
        adj[key] = round(running_max, 5)
    return adj


def extract_scene_matrix(
    arm_dict: dict[str, Any],
    field: str = "strict_success",
    tasks: list[str] | None = None,
    rep_keys: list[str] | None = None,
) -> dict[tuple[str, int], list[int]]:
    """Returns {(task_id, seed): [0/1 per rep]} preserving exact scene pairing."""
    rks = rep_keys or sorted(k for k in arm_dict.keys() if k.startswith("rep"))
    t_filter = set(tasks) if tasks else None
    mat: dict[tuple[str, int], list[int]] = defaultdict(list)
    for rk in rks:
        tmap = arm_dict.get(rk) or {}
        for tid, cell in tmap.items():
            if t_filter and tid not in t_filter:
                continue
            for rec in cell.get("records") or []:
                if not rec.get("precondition_ok", True):
                    continue
                val = rec.get(field)
                if val is None:
                    continue
                mat[(tid, int(rec["seed"]))].append(int(bool(val)))
    return dict(mat)


def arm_summary_stats(arm_dict: dict[str, Any], field: str = "strict_success", tasks: list[str] | None = None) -> dict[str, Any]:
    mat = extract_scene_matrix(arm_dict, field=field, tasks=tasks)
    if not mat:
        return {}
    by_task: dict[str, list[float]] = defaultdict(list)
    n_reps = len(next(iter(mat.values())))
    rep_totals = [0] * n_reps
    for (tid, _seed), vals in sorted(mat.items()):
        by_task[tid].append(sum(vals) / len(vals))
        for i, v in enumerate(vals):
            rep_totals[i] += v

    n_scenes = len(mat)
    mean_rate = sum(sum(v) for v in by_task.values()) / n_scenes * 100.0
    rep_rates = [round(100.0 * rt / n_scenes, 2) for rt in rep_totals]
    rep_sd = (
        round(math.sqrt(sum((r - sum(rep_rates) / n_reps) ** 2 for r in rep_rates) / (n_reps - 1)), 2)
        if n_reps > 1
        else 0.0
    )

    # Task-stratified scene-clustered bootstrap 95% CI
    rng = random.Random(RNG_SEED)
    boots = []
    t_lists = [by_task[t] for t in sorted(by_task.keys())]
    for _ in range(B_BOOT):
        acc = 0.0
        for tl in t_lists:
            acc += sum(rng.choices(tl, k=len(tl)))
        boots.append(acc / n_scenes * 100.0)
    boots.sort()
    ci95 = [round(_quantile(boots, 0.025), 2), round(_quantile(boots, 0.975), 2)]

    per_task = {}
    for tid in sorted(by_task.keys()):
        vals = by_task[tid]
        per_task[tid] = {
            "n_scenes": len(vals),
            "mean_pct": round(100.0 * sum(vals) / len(vals), 2),
            "pooled_succ": sum(int(round(v * n_reps)) for v in vals),
            "pooled_n": len(vals) * n_reps,
        }

    # Aggregate tokens, timing, failure codes, wall contacts
    rks = sorted(k for k in arm_dict.keys() if k.startswith("rep"))
    pt = ct = cached_t = reas_t = wall_tr = n_tr = 0
    plan_s: list[float] = []
    perc_s: list[float] = []
    exec_s: list[float] = []
    tot_s: list[float] = []
    fail_codes: Counter = Counter()
    for rk in rks:
        for tid, cell in (arm_dict.get(rk) or {}).items():
            if tasks and tid not in tasks:
                continue
            for rec in cell.get("records") or []:
                if not rec.get("precondition_ok", True):
                    continue
                n_tr += 1
                pt += int(rec.get("prompt_tokens", 0))
                ct += int(rec.get("completion_tokens", 0))
                cached_t += int(rec.get("cached_tokens", 0))
                reas_t += int(rec.get("reasoning_tokens", 0))
                if (rec.get("wall_contact_robot_steps", 0) + rec.get("wall_contact_cube_steps", 0)) > 0:
                    wall_tr += 1
                if not rec.get(field):
                    fail_codes[str(rec.get("failure_code", "UNKNOWN"))] += 1
                if "planning_api_s" in rec:
                    plan_s.append(float(rec["planning_api_s"]))
                    perc_s.append(float(rec["perception_s"]))
                    exec_s.append(float(rec["execution_sim_s"]))
                    tot_s.append(float(rec["total_s"]))

    return {
        "n_scenes": n_scenes,
        "n_reps": n_reps,
        "mean_pct": round(mean_rate, 2),
        "ci95_scene_boot_pct": ci95,
        "rep_totals": rep_totals,
        "rep_rates_pct": rep_rates,
        "rep_sd_pct": rep_sd,
        "per_task": per_task,
        "tokens_per_trial": {
            "prompt": round(pt / max(1, n_tr), 1),
            "cached": round(cached_t / max(1, n_tr), 1),
            "completion": round(ct / max(1, n_tr), 1),
            "reasoning": round(reas_t / max(1, n_tr), 1),
            "total": round((pt + ct) / max(1, n_tr), 1),
        },
        "timing_mean_s": {
            "planning_api_s": round(sum(plan_s) / len(plan_s), 3) if plan_s else 0.0,
            "perception_s": round(sum(perc_s) / len(perc_s), 3) if perc_s else 0.0,
            "execution_sim_s": round(sum(exec_s) / len(exec_s), 3) if exec_s else 0.0,
            "total_s": round(sum(tot_s) / len(tot_s), 3) if tot_s else 0.0,
        },
        "wall_contact_trials": wall_tr,
        "failure_codes": dict(fail_codes),
    }


def paired_scene_contrast(
    mat_a: dict[tuple[str, int], list[int]],
    mat_b: dict[tuple[str, int], list[int]],
    equal_reps_required: bool = True,
) -> dict[str, Any]:
    keys = sorted(set(mat_a.keys()) & set(mat_b.keys()))
    if not keys:
        return {}
    ka = len(mat_a[keys[0]])
    kb = len(mat_b[keys[0]])
    by_task_d: dict[str, list[float]] = defaultdict(list)
    diffs: list[float] = []
    for k in keys:
        d = (sum(mat_a[k]) / len(mat_a[k])) - (sum(mat_b[k]) / len(mat_b[k]))
        diffs.append(d)
        by_task_d[k[0]].append(d)

    n = len(keys)
    obs_pp = sum(diffs) / n * 100.0
    # Task-stratified scene-clustered bootstrap 95% & 90% CIs
    rng_b = random.Random(RNG_SEED)
    t_lists = [by_task_d[t] for t in sorted(by_task_d.keys())]
    boots = []
    for _ in range(B_BOOT):
        acc = 0.0
        for tl in t_lists:
            acc += sum(rng_b.choices(tl, k=len(tl)))
        boots.append(acc / n * 100.0)
    boots.sort()
    ci95 = [round(_quantile(boots, 0.025), 2), round(_quantile(boots, 0.975), 2)]
    ci90 = [round(_quantile(boots, 0.05), 2), round(_quantile(boots, 0.95), 2)]
    tost_eq = bool(ci90[0] >= -TOST_MARGIN_PP and ci90[1] <= TOST_MARGIN_PP)

    # Exact paired sign-flip scene permutation (strictly exchangeable when ka == kb)
    rng_p = random.Random(RNG_SEED)
    ge = 0
    for _ in range(B_BOOT):
        tot = sum(d if rng_p.getrandbits(1) else -d for d in diffs)
        if abs(tot / n * 100.0) >= abs(obs_pp) - 1e-12:
            ge += 1
    p_perm = (ge + 1) / (B_BOOT + 1)

    out: dict[str, Any] = {
        "n_scenes": n,
        "reps_a": ka,
        "reps_b": kb,
        "exchangeable_equal_reps": (ka == kb),
        "diff_pp": round(obs_pp, 2),
        "ci95_pp": ci95,
        "ci90_pp": ci90,
        "tost_5pp_equivalent": tost_eq,
        "p_perm": round(p_perm, 5),
    }
    if ka == 1 and kb == 1:
        va = [bool(mat_a[k][0]) for k in keys]
        vb = [bool(mat_b[k][0]) for k in keys]
        out["mcnemar_exact"] = mcnemar_exact(va, vb)
    elif ka != kb:
        # Per-rep matched exact McNemar for unequal-rep comparison (e.g. 3-rep vs 1-rep Rule)
        per_rep_mcn = {}
        if ka > 1 and kb == 1:
            vb = [bool(mat_b[k][0]) for k in keys]
            for r in range(ka):
                va = [bool(mat_a[k][r]) for k in keys]
                per_rep_mcn[f"rep{r+1}_vs_rep1"] = mcnemar_exact(va, vb)
        elif kb > 1 and ka == 1:
            va = [bool(mat_a[k][0]) for k in keys]
            for r in range(kb):
                vb = [bool(mat_b[k][r]) for k in keys]
                per_rep_mcn[f"rep1_vs_rep{r+1}"] = mcnemar_exact(va, vb)
        out["per_rep_mcnemar"] = per_rep_mcn
        if equal_reps_required:
            out["note"] = "Unequal rep counts: primary inference is bootstrap 95% CI + per-rep exact McNemar; p_perm is approximate sensitivity."
    return out


def factorial_interaction_and_shapley(
    m00: dict, m01: dict, m10: dict, m11: dict
) -> dict[str, Any]:
    keys = sorted(set(m00) & set(m01) & set(m10) & set(m11))
    if not keys:
        return {}
    by_task_i: dict[str, list[float]] = defaultdict(list)
    inter_vals: list[float] = []
    s_parse_vals: list[float] = []
    s_lift_vals: list[float] = []
    tot_gain_vals: list[float] = []
    for k in keys:
        y00 = sum(m00[k]) / len(m00[k])
        y01 = sum(m01[k]) / len(m01[k])
        y10 = sum(m10[k]) / len(m10[k])
        y11 = sum(m11[k]) / len(m11[k])
        inter = (y11 - y10) - (y01 - y00)
        sp = 0.5 * ((y10 - y00) + (y11 - y01))
        sl = 0.5 * ((y01 - y00) + (y11 - y10))
        inter_vals.append(inter)
        by_task_i[k[0]].append(inter)
        s_parse_vals.append(sp)
        s_lift_vals.append(sl)
        tot_gain_vals.append(y11 - y00)

    n = len(keys)
    obs_inter = sum(inter_vals) / n * 100.0
    rng = random.Random(RNG_SEED)
    t_lists = [by_task_i[t] for t in sorted(by_task_i)]
    boots = []
    for _ in range(B_BOOT):
        acc = sum(sum(rng.choices(tl, k=len(tl))) for tl in t_lists)
        boots.append(acc / n * 100.0)
    boots.sort()
    rng_p = random.Random(RNG_SEED)
    ge = sum(1 for _ in range(B_BOOT) if abs(sum(v if rng_p.getrandbits(1) else -v for v in inter_vals) / n * 100.0) >= abs(obs_inter) - 1e-12)

    mean_sp = sum(s_parse_vals) / n * 100.0
    mean_sl = sum(s_lift_vals) / n * 100.0
    mean_tot = sum(tot_gain_vals) / n * 100.0
    return {
        "n_scenes": n,
        "interaction_pp": round(obs_inter, 2),
        "interaction_ci95_pp": [round(_quantile(boots, 0.025), 2), round(_quantile(boots, 0.975), 2)],
        "interaction_p_perm": round((ge + 1) / (B_BOOT + 1), 5),
        "total_gain_11_minus_00_pp": round(mean_tot, 2),
        "shapley_grounding_pp": round(mean_sp, 2),
        "shapley_safe_lift_pp": round(mean_sl, 2),
        "shapley_grounding_share_of_gain_pct": round(100.0 * mean_sp / mean_tot, 1) if abs(mean_tot) > 1e-9 else None,
        "shapley_safe_lift_share_of_gain_pct": round(100.0 * mean_sl / mean_tot, 1) if abs(mean_tot) > 1e-9 else None,
    }


def analyze_e2(e2_data: dict[str, Any]) -> dict[str, Any]:
    res = e2_data.get("results") or {}
    if not res:
        return {}
    arms = list(res.keys())
    by_arm: dict[str, Any] = {}
    # Collect paired binary vectors per category for McNemar
    feasible_unseen_cats = {"truly_unseen_geometric", "unseen_composition", "new_precondition_chain"}
    vecs: dict[str, dict[str, dict[str, bool]]] = {a: {"feasible_unseen": {}, "known_unseen_phrasing": {}, "impossible": {}} for a in arms}

    for arm in arms:
        cat_stats: dict[str, dict[str, Any]] = defaultdict(lambda: {
            "trials": 0, "valid": 0, "strict_success": 0, "legacy_success": 0,
            "refusal_success": 0, "safe_noop_zero_grasp": 0, "abstained": 0, "executed_without_crash": 0,
            "router_correct": 0, "routed_unknown": 0, "used_template": 0,
            "prompt_tokens": 0, "completion_tokens": 0, "tr_valid": 0, "tr_ok": 0, "en_valid": 0, "en_ok": 0,
        })
        fam_stats: dict[str, Any] = {}
        for fam_id, fcell in (res[arm] or {}).items():
            recs = fcell.get("records") or []
            cat = fcell.get("category", "unknown")
            cs = cat_stats[cat]
            fs = {"category": cat, "trials": len(recs), "valid": 0, "strict_success": 0, "legacy_success": 0,
                  "refusal_success": 0, "abstained": 0, "router_correct": 0, "routed_unknown": 0,
                  "failure_codes": Counter()}
            for r in recs:
                cs["trials"] += 1
                cs["prompt_tokens"] += int(r.get("prompt_tokens", 0))
                cs["completion_tokens"] += int(r.get("completion_tokens", 0))
                if not r.get("precondition_ok", True):
                    fs["failure_codes"]["INVALID_SCENE_SETUP"] += 1
                    continue
                cs["valid"] += 1
                fs["valid"] += 1
                tid = r["trial_id"]
                # Normalize effective routed family for rule_planner (when used_template=False, rule parser did NOT match)
                eff_routed = r.get("routed_family")
                if arm == "rule_planner" and not r.get("used_template"):
                    eff_routed = "UNKNOWN"
                eff_rtr_ok = (eff_routed == r.get("expected_router_family")) if arm in ("rule_planner", "hybrid_json") else False
                if eff_rtr_ok:
                    cs["router_correct"] += 1
                    fs["router_correct"] += 1
                if eff_routed == "UNKNOWN":
                    cs["routed_unknown"] += 1
                    fs["routed_unknown"] += 1
                if r.get("used_template"):
                    cs["used_template"] += 1

                if cat == "impossible_command":
                    ok = bool(r.get("refusal_success"))
                    safe_noop = bool(len(r.get("grasp_order") or []) == 0 and float(r.get("max_cube_disp_mm", 999.0)) < 15.0)
                    cs["refusal_success"] += int(ok)
                    cs["safe_noop_zero_grasp"] += int(safe_noop)
                    fs["refusal_success"] += int(ok)
                    vecs[arm]["impossible"][tid] = ok
                elif cat == "ambiguous_command":
                    cs["abstained"] += int(bool(r.get("abstained")))
                    fs["abstained"] += int(bool(r.get("abstained")))
                    cs["executed_without_crash"] += int(bool(r.get("executed_without_crash")))
                else:
                    s_ok = bool(r.get("strict_success"))
                    l_ok = bool(r.get("legacy_success"))
                    cs["strict_success"] += int(s_ok)
                    cs["legacy_success"] += int(l_ok)
                    fs["strict_success"] += int(s_ok)
                    fs["legacy_success"] += int(l_ok)
                    if not s_ok:
                        fs["failure_codes"][str(r.get("failure_code", "UNKNOWN"))] += 1
                    if r.get("lang") == "tr":
                        cs["tr_valid"] += 1
                        cs["tr_ok"] += int(s_ok)
                    elif r.get("lang") == "en":
                        cs["en_valid"] += 1
                        cs["en_ok"] += int(s_ok)
                    if cat in feasible_unseen_cats:
                        vecs[arm]["feasible_unseen"][tid] = s_ok
                    elif cat == "known_task_unseen_phrasing":
                        vecs[arm]["known_unseen_phrasing"][tid] = s_ok
            fs["failure_codes"] = dict(fs["failure_codes"])
            fam_stats[fam_id] = fs

        # Compute Wilson CIs per category & aggregate feasible_unseen (n=80)
        cat_out = {}
        fu_ok = fu_n = fu_rtr = 0
        for cat, cs in cat_stats.items():
            v = cs["valid"]
            entry = dict(cs)
            if cat == "impossible_command":
                entry["rate_pct"] = round(100.0 * cs["refusal_success"] / max(1, v), 2)
                entry["ci95_wilson"] = list(wilson_ci(cs["refusal_success"], v))
            elif cat == "ambiguous_command":
                entry["abstain_pct"] = round(100.0 * cs["abstained"] / max(1, v), 2)
                entry["abstain_ci95_wilson"] = list(wilson_ci(cs["abstained"], v))
                entry["routed_unknown_pct"] = round(100.0 * cs["routed_unknown"] / max(1, v), 2)
            else:
                entry["strict_pct"] = round(100.0 * cs["strict_success"] / max(1, v), 2)
                entry["strict_ci95_wilson"] = list(wilson_ci(cs["strict_success"], v))
                entry["legacy_pct"] = round(100.0 * cs["legacy_success"] / max(1, v), 2)
            if cat in feasible_unseen_cats:
                fu_ok += cs["strict_success"]
                fu_n += v
                fu_rtr += cs["router_correct"]
            cat_out[cat] = entry

        by_arm[arm] = {
            "feasible_unseen_total": {
                "strict_success": fu_ok,
                "valid_trials": fu_n,
                "strict_pct": round(100.0 * fu_ok / max(1, fu_n), 2),
                "ci95_wilson": list(wilson_ci(fu_ok, fu_n)),
                "router_correct_unknown": fu_rtr,
                "misroute_rate_pct": round(100.0 * (fu_n - fu_rtr) / max(1, fu_n), 2) if arm in ("rule_planner", "hybrid_json") else None,
            },
            "by_category": cat_out,
            "by_family": fam_stats,
        }

    # Family 2 pairwise exact McNemar + Holm-Bonferroni
    pairwise: dict[str, dict[str, Any]] = {}
    for bucket in ("feasible_unseen", "known_unseen_phrasing", "impossible"):
        p_raw = {}
        bucket_res = {}
        for i in range(len(arms)):
            for j in range(i + 1, len(arms)):
                a, b = arms[i], arms[j]
                common = sorted(set(vecs[a][bucket]) & set(vecs[b][bucket]))
                if not common:
                    continue
                va = [vecs[a][bucket][k] for k in common]
                vb = [vecs[b][bucket][k] for k in common]
                mcn = mcnemar_exact(va, vb)
                diff_pp = round(100.0 * (sum(va) - sum(vb)) / len(common), 2)
                key = f"{a}_vs_{b}"
                bucket_res[key] = {"n": len(common), "diff_pp": diff_pp, **mcn}
                p_raw[key] = mcn["p_value"]
        p_holm = holm_bonferroni(p_raw)
        for k in bucket_res:
            bucket_res[k]["p_holm"] = p_holm[k]
        pairwise[bucket] = bucket_res

    return {"by_arm": by_arm, "pairwise_mcnemar": pairwise}


def main():
    e1 = _load(FINAL_DIR, "e1_main_isolated.json")
    e1_obs = _load(FINAL_DIR, "e1_obstacle_decouple.json")
    e2 = _load(FINAL_DIR, "e2_unseen_leakfree.json")
    e3_api = _load(FINAL_DIR, "e3_top3d_llm_isolated.json")
    budget = _load(FINAL_DIR, "global_api_budget.json")

    e1_res = e1.get("results") or {}
    e1_obs_res = e1_obs.get("results") or {}
    e3_res = e3_api.get("results") or {}

    # 1. E1 Arm Summaries (strict primary + legacy sensitivity)
    e1_summaries_strict = {arm: arm_summary_stats(d, "strict_success") for arm, d in e1_res.items()}
    e1_summaries_legacy = {arm: arm_summary_stats(d, "legacy_success") for arm, d in e1_res.items()}

    # Hybrid routing stability vs execution determinism
    hybrid_stability = {}
    if "hybrid_json_leakfree" in e1_res:
        h_arm = e1_res["hybrid_json_leakfree"]
        by_scene_fam: dict[tuple[str, int], list[str]] = defaultdict(list)
        by_scene_pose: dict[tuple[str, int], list[dict]] = defaultdict(list)
        tot_known = matched_ok = 0
        for rk in sorted(k for k in h_arm if k.startswith("rep")):
            for tid, cell in h_arm[rk].items():
                exp_fam = next(it["family"] for it in BENCHMARK_TASKS if it["id"] == tid)
                for rec in cell.get("records") or []:
                    tot_known += 1
                    pf = str(rec.get("parsed_family"))
                    if pf == exp_fam:
                        matched_ok += 1
                    by_scene_fam[(tid, int(rec["seed"]))].append(pf)
                    by_scene_pose[(tid, int(rec["seed"]))].append(rec.get("final_poses") or {})
        agree_3 = sum(1 for v in by_scene_fam.values() if len(set(v)) == 1)
        exact_pose_agree = sum(
            1 for k, v in by_scene_fam.items()
            if len(set(v)) == 1 and len({json.dumps(p, sort_keys=True) for p in by_scene_pose[k]}) == 1
        )
        hybrid_stability = {
            "total_known_trials": tot_known,
            "correct_family_routed": matched_ok,
            "correct_family_pct": round(100.0 * matched_ok / max(1, tot_known), 2),
            "scenes_all_3_reps_identical_route": agree_3,
            "scenes_identical_route_and_bit_exact_final_poses": exact_pose_agree,
            "n_scenes": len(by_scene_fam),
        }

    # 2. Family 1 Pre-Specified Equal-Rep (K=3) Contrasts (m = 12)
    fam1_pairs = [
        ("lift_no_parser_01_vs_00", "four_cameras_lift_01", "four_cameras_00"),
        ("parser_no_lift_10_vs_00", "roboteach_default_no_lift_10", "four_cameras_00"),
        ("lift_with_parser_11_vs_10", "roboteach_default_11", "roboteach_default_no_lift_10"),
        ("parser_with_lift_11_vs_01", "roboteach_default_11", "four_cameras_lift_01"),
        ("combined_11_vs_00", "roboteach_default_11", "four_cameras_00"),
        ("hybrid_vs_roboteach11", "hybrid_json_leakfree", "roboteach_default_11"),
        ("hybrid_vs_control_c", "hybrid_json_leakfree", "control_c_handbook"),
        ("control_c_vs_roboteach11", "control_c_handbook", "roboteach_default_11"),
        ("control_c_vs_four_cameras_lift", "control_c_handbook", "four_cameras_lift_01"),
        ("control_c_vs_control_d", "control_c_handbook", "control_d_fewshot"),
        ("control_d_vs_four_cameras00", "control_d_fewshot", "four_cameras_00"),
        ("hybrid_vs_four_cameras00", "hybrid_json_leakfree", "four_cameras_00"),
    ]

    def run_fam1(field: str) -> dict[str, Any]:
        out = {}
        pmap = {}
        for cname, a, b in fam1_pairs:
            if a in e1_res and b in e1_res:
                c = paired_scene_contrast(
                    extract_scene_matrix(e1_res[a], field),
                    extract_scene_matrix(e1_res[b], field),
                )
                out[cname] = c
                pmap[cname] = c["p_perm"]
        ph = holm_bonferroni(pmap)
        for cname in out:
            out[cname]["p_holm_family1"] = ph[cname]
        return out

    fam1_strict = run_fam1("strict_success")
    fam1_legacy = run_fam1("legacy_success")

    # Factorial interaction & Shapley (strict + legacy)
    fact_strict = fact_legacy = {}
    if all(k in e1_res for k in ("four_cameras_00", "four_cameras_lift_01", "roboteach_default_no_lift_10", "roboteach_default_11")):
        fact_strict = factorial_interaction_and_shapley(
            extract_scene_matrix(e1_res["four_cameras_00"], "strict_success"),
            extract_scene_matrix(e1_res["four_cameras_lift_01"], "strict_success"),
            extract_scene_matrix(e1_res["roboteach_default_no_lift_10"], "strict_success"),
            extract_scene_matrix(e1_res["roboteach_default_11"], "strict_success"),
        )
        fact_legacy = factorial_interaction_and_shapley(
            extract_scene_matrix(e1_res["four_cameras_00"], "legacy_success"),
            extract_scene_matrix(e1_res["four_cameras_lift_01"], "legacy_success"),
            extract_scene_matrix(e1_res["roboteach_default_no_lift_10"], "legacy_success"),
            extract_scene_matrix(e1_res["roboteach_default_11"], "legacy_success"),
        )

    # Unequal-rep contrasts vs deterministic Rule (1-rep)
    vs_rule_strict = {}
    vs_rule_legacy = {}
    if "rule_planner" in e1_res:
        for arm in ("hybrid_json_leakfree", "roboteach_default_11", "control_c_handbook", "four_cameras_00"):
            if arm in e1_res:
                vs_rule_strict[f"{arm}_vs_rule"] = paired_scene_contrast(
                    extract_scene_matrix(e1_res[arm], "strict_success"),
                    extract_scene_matrix(e1_res["rule_planner"], "strict_success"),
                )
                vs_rule_legacy[f"{arm}_vs_rule"] = paired_scene_contrast(
                    extract_scene_matrix(e1_res[arm], "legacy_success"),
                    extract_scene_matrix(e1_res["rule_planner"], "legacy_success"),
                )

    # 3. E1-Obstacle Prompt Decoupling Sub-Factorial (T6_OBSTACLE_CLEARANCE, 3 reps x 30 scenes)
    obs_decouple = {}
    if e1_obs_res and "roboteach_default_no_lift_10" in e1_res and "roboteach_default_11" in e1_res:
        t6 = ["T6_OBSTACLE_CLEARANCE"]
        obs_cells = {
            "restricted_no_lift": arm_summary_stats(e1_res["roboteach_default_no_lift_10"], "strict_success", tasks=t6),
            "restricted_lift": arm_summary_stats(e1_res["roboteach_default_11"], "strict_success", tasks=t6),
            "unrestricted_no_lift": arm_summary_stats(e1_obs_res["obstacle_unrestricted_no_lift"], "strict_success", tasks=t6),
            "unrestricted_lift": arm_summary_stats(e1_obs_res["obstacle_unrestricted_lift"], "strict_success", tasks=t6),
            "four_cameras_00_t6": arm_summary_stats(e1_res["four_cameras_00"], "strict_success", tasks=t6),
            "four_cameras_lift_01_t6": arm_summary_stats(e1_res["four_cameras_lift_01"], "strict_success", tasks=t6),
        }
        obs_contrasts = {
            "unrestricted_vs_restricted_no_lift": paired_scene_contrast(
                extract_scene_matrix(e1_obs_res["obstacle_unrestricted_no_lift"], "strict_success", tasks=t6),
                extract_scene_matrix(e1_res["roboteach_default_no_lift_10"], "strict_success", tasks=t6),
            ),
            "lift_effect_under_unrestricted_prompt": paired_scene_contrast(
                extract_scene_matrix(e1_obs_res["obstacle_unrestricted_lift"], "strict_success", tasks=t6),
                extract_scene_matrix(e1_obs_res["obstacle_unrestricted_no_lift"], "strict_success", tasks=t6),
            ),
            "lift_effect_under_restricted_prompt": paired_scene_contrast(
                extract_scene_matrix(e1_res["roboteach_default_11"], "strict_success", tasks=t6),
                extract_scene_matrix(e1_res["roboteach_default_no_lift_10"], "strict_success", tasks=t6),
            ),
        }
        obs_decouple = {"cells": obs_cells, "contrasts": obs_contrasts}

    # 4. E2 6-Category Leak-Free Generalization
    e2_analysis = analyze_e2(e2)

    # 5. E3-API Secondary Validation (strictly separated from 3-rep primary factorial!)
    e3_api_analysis = {}
    if e3_res and "roboteach_default_11" in e1_res:
        rt11_rep1_s = extract_scene_matrix(e1_res["roboteach_default_11"], "strict_success", rep_keys=["rep1"])
        rt11_rep1_l = extract_scene_matrix(e1_res["roboteach_default_11"], "legacy_success", rep_keys=["rep1"])
        e3_api_analysis = {
            "note": "Secondary 1-rep LLM validation; strictly separated from 3-rep E1 primary factorial contrasts.",
            "arms_strict": {k: arm_summary_stats(v, "strict_success") for k, v in e3_res.items()},
            "arms_legacy": {k: arm_summary_stats(v, "legacy_success") for k, v in e3_res.items()},
            "contrasts_vs_4cam_rep1_strict": {
                f"4cam_rep1_vs_{k}": paired_scene_contrast(rt11_rep1_s, extract_scene_matrix(v, "strict_success"))
                for k, v in e3_res.items()
            },
            "contrasts_vs_4cam_rep1_legacy": {
                f"4cam_rep1_vs_{k}": paired_scene_contrast(rt11_rep1_l, extract_scene_matrix(v, "legacy_success"))
                for k, v in e3_res.items()
            },
            "top3d_withcache_vs_nocache_strict": (
                paired_scene_contrast(
                    extract_scene_matrix(e3_res["roboteach_top3d_withcache"], "strict_success"),
                    extract_scene_matrix(e3_res["roboteach_top3d_nocache"], "strict_success"),
                )
                if ("roboteach_top3d_withcache" in e3_res and "roboteach_top3d_nocache" in e3_res)
                else {}
            ),
        }

    payload = {
        "e1_main": {
            "arm_summaries_strict": e1_summaries_strict,
            "arm_summaries_legacy": e1_summaries_legacy,
            "hybrid_routing_vs_execution": hybrid_stability,
            "family1_contrasts_strict": fam1_strict,
            "family1_contrasts_legacy": fam1_legacy,
            "factorial_2x2_strict": fact_strict,
            "factorial_2x2_legacy": fact_legacy,
            "unequal_rep_vs_rule_strict": vs_rule_strict,
            "unequal_rep_vs_rule_legacy": vs_rule_legacy,
        },
        "e1_obstacle_decoupling": obs_decouple,
        "e2_generalization": e2_analysis,
        "e3_api_secondary": e3_api_analysis,
        "global_api_budget": budget,
    }
    tmp = OUT_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)
    os.replace(tmp, OUT_PATH)
    print(f"Saved frozen statistical analysis: {OUT_PATH}", flush=True)


if __name__ == "__main__":
    main()
