"""Post-hoc scientific corrections analysis (ZERO API calls, read-only on raw logs).

Computes and saves `benchmark/results/consolidated/final_corrections_analysis.json`:
  1. Task-subset sensitivity analyses S0-S4 (full, excl T4, excl T2, excl T2+T4, LOTO)
     for both E1 (gpt-6-luna) and E9 (qwen3.8-27b) across existing arms, with exact
     scene-level sign-flip permutation p-values, Holm adjustment within each family,
     and 95% scene-clustered bootstrap CIs (B=10,000, seed=2026).
  2. E1 task-level exploratory exact two-sided sign-flip test (all 2^6 = 64 sign patterns)
     aggregating repetitions within each task first (k = 6 tasks; min possible p = 1/32 = 0.03125).
  3. Exact audit of E2 rule_planner routing vs template-usage counts (16 vs 64 vs 56).
  4. Prompt-content and failure-code cross-tabulation by condition.

Every output is explicitly labeled POST-HOC.
"""
from __future__ import annotations

import itertools
import json
import os
import sys
from collections import Counter, defaultdict
from typing import Any

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from benchmark import consolidated_reanalysis as C  # noqa: E402

OUT_PATH = os.path.join(ROOT, "benchmark", "results", "consolidated", "final_corrections_analysis.json")
TASKS = [
    "T1_STACK_ORDERED",
    "T2_ALIGN_ROW",
    "T3_DIAGONAL_PAIR",
    "T4_PLACE_INSIDE",
    "T5_UNSTACK_SWAP",
    "T6_OBSTACLE_CLEARANCE",
]


def _extract_e1_matrix(arm_dict: dict[str, Any], tasks: list[str]) -> dict[tuple[str, int], list[int]]:
    """Returns {(task, seed): [y_rep1, y_rep2, ...]} strictly sorted by rep key."""
    by_key: dict[tuple[str, int], list[int]] = defaultdict(list)
    for rep in sorted(arm_dict.keys()):
        for tk in tasks:
            if tk not in arm_dict[rep]:
                continue
            for r in arm_dict[rep][tk]["records"]:
                if not r.get("precondition_ok", True):
                    continue
                by_key[(tk, int(r["seed"]))].append(int(bool(r["strict_success"])))
    return dict(by_key)


def _scene_contrast(
    arm_a: dict[str, Any], arm_b: dict[str, Any], tasks: list[str], n_boot: int = 10_000, seed: int = 2026
) -> dict[str, Any]:
    ma = _extract_e1_matrix(arm_a, tasks)
    mb = _extract_e1_matrix(arm_b, tasks)
    keys = sorted(set(ma.keys()) & set(mb.keys()))
    if not keys:
        return {}
    # Verify equal reps
    reps_a = {len(ma[k]) for k in keys}
    reps_b = {len(mb[k]) for k in keys}
    if reps_a != reps_b or len(reps_a) != 1:
        raise ValueError(f"Unequal reps: {reps_a} vs {reps_b}")
    k_rep = next(iter(reps_a))

    a_succ = sum(sum(ma[k]) for k in keys)
    b_succ = sum(sum(mb[k]) for k in keys)
    n_trials = len(keys) * k_rep
    diffs_int = [sum(ma[k]) - sum(mb[k]) for k in keys]  # integer sum per scene
    diffs_rate = np.array([d / k_rep for d in diffs_int], dtype=float)
    mean_diff_pp = float(np.mean(diffs_rate) * 100.0)

    # Exact paired sign-flip permutation p-value over scene integer diffs
    p_exact = float(C.exact_signflip_p(diffs_int))

    # Task-stratified scene-clustered percentile bootstrap 95% CI
    rng = np.random.default_rng(seed)
    by_task: dict[str, np.ndarray] = {}
    for tk in tasks:
        vals = [ (sum(ma[k]) - sum(mb[k])) / k_rep for k in keys if k[0] == tk ]
        if vals:
            by_task[tk] = np.array(vals, dtype=float)
    boot_means = np.zeros(n_boot, dtype=float)
    total_n = sum(len(v) for v in by_task.values())
    for tk, arr in by_task.items():
        idx = rng.integers(0, len(arr), size=(n_boot, len(arr)))
        boot_means += arr[idx].sum(axis=1)
    boot_means = (boot_means / total_n) * 100.0
    ci95 = [round(float(np.percentile(boot_means, 2.5)), 2), round(float(np.percentile(boot_means, 97.5)), 2)]

    # Per-task mean diffs
    per_task = {}
    for tk, arr in by_task.items():
        per_task[tk] = round(float(np.mean(arr) * 100.0), 2)

    return {
        "n_scenes": len(keys),
        "n_reps": k_rep,
        "n_trials": n_trials,
        "a_succ": a_succ,
        "a_pct": round(100.0 * a_succ / n_trials, 2),
        "b_succ": b_succ,
        "b_pct": round(100.0 * b_succ / n_trials, 2),
        "diff_pp": round(mean_diff_pp, 2),
        "ci95_pp": ci95,
        "p_exact": p_exact,
        "per_task_diff_pp": per_task,
    }


def _task_level_exact_signflip(arm_a: dict[str, Any], arm_b: dict[str, Any], tasks: list[str]) -> dict[str, Any]:
    """Exploratory exact two-sided sign-flip test over all 2^k task-level mean diffs."""
    ma = _extract_e1_matrix(arm_a, tasks)
    mb = _extract_e1_matrix(arm_b, tasks)
    task_diffs = []
    for tk in tasks:
        ks = sorted(k for k in (set(ma.keys()) & set(mb.keys())) if k[0] == tk)
        vals = [100.0 * (np.mean(ma[k]) - np.mean(mb[k])) for k in ks]
        task_diffs.append(float(np.mean(vals)))
    k = len(task_diffs)
    # Count nonzero diffs for effective resolution
    nz = [d for d in task_diffs if abs(d) > 1e-12]
    obs = abs(sum(task_diffs))
    all_sums = [abs(sum(s * d for s, d in zip(signs, task_diffs))) for signs in itertools.product((1, -1), repeat=k)]
    hits = sum(1 for v in all_sums if v >= obs - 1e-12)
    p_exact = hits / len(all_sums)
    return {
        "n_tasks": k,
        "n_nonzero_tasks": len(nz),
        "min_possible_p": 1.0 / (2 ** max(0, len(nz) - 1)) if nz else 1.0,
        "task_diffs_pp": {tk: round(d, 2) for tk, d in zip(tasks, task_diffs)},
        "mean_diff_pp": round(float(np.mean(task_diffs)), 2),
        "exact_hits": hits,
        "exact_total": len(all_sums),
        "p_exact_two_sided": round(p_exact, 5),
    }


def _failure_code_table(e1_res: dict[str, Any]) -> dict[str, dict[str, int]]:
    out = {}
    for arm, rdict in sorted(e1_res.items()):
        c = Counter()
        for rep in rdict.values():
            for td in rep.values():
                for r in td["records"]:
                    if not r["strict_success"]:
                        c[str(r.get("failure_code", "None"))] += 1
        out[arm] = dict(c.most_common())
    return out


def _audit_e2_rule_routing(e2_res: dict[str, Any]) -> dict[str, Any]:
    rp = e2_res["rule_planner"]
    out = {"by_family": {}, "totals": {"n": 0, "raw_routed_eq_expected": 0, "used_template": 0, "not_used_template": 0, "derived_eff_ok": 0}}
    for fam, fd in sorted(rp.items()):
        recs = fd["records"]
        n = len(recs)
        raw_eq = sum(1 for r in recs if r.get("routed_family") == r.get("expected_router_family"))
        tmpl = sum(1 for r in recs if r.get("used_template"))
        eff_ok = sum(1 for r in recs if ((r.get("routed_family") if r.get("used_template") else "UNKNOWN") == r.get("expected_router_family")))
        out["by_family"][fam] = {
            "n": n, "raw_routed_eq_expected": raw_eq, "used_template": tmpl,
            "not_used_template": n - tmpl, "derived_eff_ok": eff_ok,
        }
        out["totals"]["n"] += n
        out["totals"]["raw_routed_eq_expected"] += raw_eq
        out["totals"]["used_template"] += tmpl
        out["totals"]["not_used_template"] += (n - tmpl)
        out["totals"]["derived_eff_ok"] += eff_ok
    return out


def main():
    e1 = json.load(open(os.path.join(ROOT, "benchmark/results/final_rev/e1_main_isolated.json"), encoding="utf-8"))["results"]
    e2 = json.load(open(os.path.join(ROOT, "benchmark/results/final_rev/e2_unseen_leakfree.json"), encoding="utf-8"))["results"]
    qwen_e1_raw = json.load(open(os.path.join(ROOT, "benchmark/results/e7e9/e9_qwen_e1.json"), encoding="utf-8"))["results"]

    scenarios = {
        "S0_all_6": TASKS,
        "S1_excl_T4": [t for t in TASKS if t != "T4_PLACE_INSIDE"],
        "S2_excl_T2": [t for t in TASKS if t != "T2_ALIGN_ROW"],
        "S3_excl_T2_T4": [t for t in TASKS if t not in ("T2_ALIGN_ROW", "T4_PLACE_INSIDE")],
    }
    for tk in TASKS:
        scenarios[f"S4_LOTO_excl_{tk[:2]}"] = [t for t in TASKS if t != tk]

    gpt_pairs = [
        ("control_c_vs_01", "control_c_handbook", "four_cameras_lift_01"),
        ("hybrid_vs_01", "hybrid_json_leakfree", "four_cameras_lift_01"),
        ("11_vs_01", "roboteach_default_11", "four_cameras_lift_01"),
        ("10_vs_00", "roboteach_default_no_lift_10", "four_cameras_00"),
        ("control_c_vs_11", "control_c_handbook", "roboteach_default_11"),
        ("control_c_vs_hybrid", "control_c_handbook", "hybrid_json_leakfree"),
    ]

    # Map available Qwen arms
    qwen_arms = sorted(qwen_e1_raw.keys())
    qwen_pairs = []
    for lbl, a, b in gpt_pairs:
        if a in qwen_e1_raw and b in qwen_e1_raw:
            qwen_pairs.append((lbl, a, b))

    # Run S0-S4 for GPT
    gpt_sens: dict[str, dict[str, Any]] = {}
    for sname, tlist in scenarios.items():
        res_s = {}
        pvals = {}
        for lbl, a, b in gpt_pairs:
            d = _scene_contrast(e1[a], e1[b], tlist)
            res_s[lbl] = d
            pvals[lbl] = d["p_exact"]
        holm = C.holm_exact(pvals)
        for lbl in res_s:
            res_s[lbl]["p_holm"] = holm[lbl]
        gpt_sens[sname] = res_s

    # Run S0-S4 for Qwen
    qwen_sens: dict[str, dict[str, Any]] = {}
    for sname, tlist in scenarios.items():
        res_s = {}
        pvals = {}
        for lbl, a, b in qwen_pairs:
            d = _scene_contrast(qwen_e1_raw[a], qwen_e1_raw[b], tlist)
            res_s[lbl] = d
            pvals[lbl] = d["p_exact"]
        holm = C.holm_exact(pvals)
        for lbl in res_s:
            res_s[lbl]["p_holm"] = holm[lbl]
        qwen_sens[sname] = res_s

    # Task-level exact 2^6 sign-flip tests (exploratory)
    task_level = {}
    for lbl, a, b in gpt_pairs:
        task_level[lbl] = _task_level_exact_signflip(e1[a], e1[b], TASKS)

    out = {
        "label": "POST-HOC sensitivity and diagnostic analyses added after v1.1.0; original primary results untouched.",
        "qwen_available_arms": qwen_arms,
        "qwen_pairs_evaluated": [p[0] for p in qwen_pairs],
        "gpt_task_subset_sensitivity": gpt_sens,
        "qwen_task_subset_sensitivity": qwen_sens,
        "e1_task_level_exact_signflip_exploratory": task_level,
        "e2_rule_planner_routing_audit": _audit_e2_rule_routing(e2),
        "e1_failure_codes_by_arm": _failure_code_table(e1),
    }
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)

    print("=== KEY POST-HOC CHECKS ===")
    for sname in ("S0_all_6", "S1_excl_T4", "S2_excl_T2", "S3_excl_T2_T4"):
        g = gpt_sens[sname]["control_c_vs_01"]
        q = qwen_sens[sname].get("control_c_vs_01", {})
        print(f"  {sname:15s} ControlC - (0,1): GPT={g['diff_pp']:+6.2f} pp {g['ci95_pp']} p_holm={g['p_holm']:.4g} | Qwen={q.get('diff_pp', 'n/a')} pp {q.get('ci95_pp', '')} p_holm={q.get('p_holm', 'n/a')}")
    print("\n=== E1 TASK-LEVEL EXACT 2^6 SIGN-FLIP (EXPLORATORY) ===")
    for lbl, d in task_level.items():
        print(f"  {lbl:20s}: mean={d['mean_diff_pp']:+6.2f} pp | nz={d['n_nonzero_tasks']}/6 | min_p={d['min_possible_p']:.5f} | p_exact={d['p_exact_two_sided']:.5f} | {d['task_diffs_pp']}")
    print("\n=== E2 RULE_PLANNER ROUTING AUDIT ===")
    print(" ", json.dumps(out["e2_rule_planner_routing_audit"]["totals"]))
    print("  Saved ->", OUT_PATH)


if __name__ == "__main__":
    main()
