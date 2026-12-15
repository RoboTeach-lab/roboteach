"""Summarises benchmark/results/revision/*.json for the revised manuscript (no API calls).

Outputs benchmark/results/revision/summary.json and summary.md with
  * per-arm totals for every repetition, mean +/- SD over repetitions,
  * 95% Wilson intervals (per repetition and pooled over repetitions),
  * Obstacle success with and without the wall-contact criterion,
  * exact McNemar tests per repetition with Holm-Bonferroni correction,
  * AST rejections, empty plans and mean trial time.
"""
import glob
import json
import math
import os
import statistics
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from evaluation.stats import wilson_ci, mcnemar_exact  # noqa: E402

DIR = os.getenv("REVISION_OUT") or os.path.join(ROOT, "benchmark", "results", "revision")
TASKS = ["T1_STACK_ORDERED", "T2_ALIGN_ROW", "T3_DIAGONAL_PAIR", "T4_PLACE_INSIDE", "T5_UNSTACK_SWAP", "T6_OBSTACLE_CLEARANCE"]
SHORT = {"T1_STACK_ORDERED": "Tower", "T2_ALIGN_ROW": "Row", "T3_DIAGONAL_PAIR": "Diagonal",
         "T4_PLACE_INSIDE": "Box", "T5_UNSTACK_SWAP": "Swap", "T6_OBSTACLE_CLEARANCE": "Obstacle"}


# --- Re-scoring of stacking tasks with stricter thresholds from the stored final poses (reviewer 2, M5) ---
STACK_TASKS = {"T1_STACK_ORDERED": ["blue_cube", "red_cube", "green_cube", "yellow_cube"],
               "T5_UNSTACK_SWAP": ["red_cube", "blue_cube"],
               "T6_OBSTACLE_CLEARANCE": ["red_cube", "blue_cube"]}
THRESHOLDS = {"paper (32 mm, 0.35 rad)": (0.032, 0.35), "strict (20 mm, 0.20 rad)": (0.020, 0.20),
              "very strict (10 mm, 0.10 rad)": (0.010, 0.10)}


def _tilt(q):
    x, y, z, w = q
    r22 = 1 - 2 * (x * x + y * y)
    return math.acos(max(-1.0, min(1.0, abs(r22))))


def stack_ok(poses: dict, order: list[str], xy_max: float, tilt_max: float) -> bool:
    for name in ("red_cube", "blue_cube", "green_cube", "yellow_cube"):
        pz = poses.get(name)
        if pz and (pz[2] < 0.36 or abs(pz[0]) > 0.58 or abs(pz[1]) > 0.58):
            return False
    if poses[order[0]][2] > 0.475:
        return False
    for lo, up in zip(order[:-1], order[1:]):
        a, b = poses[lo], poses[up]
        if b[2] - a[2] < 0.036:
            return False
        if math.hypot(b[0] - a[0], b[1] - a[1]) > xy_max or _tilt(b[3:7]) > tilt_max:
            return False
    return True


def threshold_table(reps: dict) -> dict | None:
    """Success on the three stacking tasks under each threshold, summed over repetitions that stored poses."""
    out = {k: 0 for k in THRESHOLDS}
    n = 0
    for cells in reps.values():
        for t, order in STACK_TASKS.items():
            for r in cells.get(t, {}).get("records", []):
                if "final_poses" not in r:
                    continue
                n += 1
                for k, (xy, tl) in THRESHOLDS.items():
                    out[k] += int(bool(r["success"]) and stack_ok(r["final_poses"], order, xy, tl)) if k != "paper (32 mm, 0.35 rad)" else int(bool(r["success"]))
    return {"trials": n, **out} if n else None


def ok(rec: dict, strict_wall: bool) -> bool:
    if not rec["success"]:
        return False
    if strict_wall and (rec.get("wall_contact_robot_steps", 0) or rec.get("wall_contact_cube_steps", 0)):
        return False
    return True


def outcomes(rep_cells: dict, strict_wall: bool) -> list[bool] | None:
    if not all(t in rep_cells for t in TASKS):
        return None
    out = []
    for t in TASKS:
        out += [ok(r, strict_wall and t == "T6_OBSTACLE_CLEARANCE") for r in rep_cells[t]["records"]]
    return out


def holm(pvals: dict) -> dict:
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m, running, out = len(items), 0.0, {}
    for i, (k, pv) in enumerate(items):
        running = max(running, min(1.0, (m - i) * pv))
        out[k] = running
    return out


def summarise_arm(reps: dict) -> dict:
    res = {"reps": {}}
    totals, totals_strict = [], []
    pooled = pooled_strict = n_pooled = 0
    for rep, cells in sorted(reps.items()):
        o = outcomes(cells, False)
        if o is None:
            continue
        o2 = outcomes(cells, True)
        s, s2 = sum(o), sum(o2)
        per_task = {SHORT[t]: sum(r["success"] for r in cells[t]["records"]) for t in TASKS}
        obst = cells["T6_OBSTACLE_CLEARANCE"]["records"]
        recs = [r for t in TASKS for r in cells[t]["records"]]
        res["reps"][rep] = {
            "success": s, "trials": len(o), "ci95_pct": wilson_ci(s, len(o)),
            "success_wall_strict": s2,
            "per_task": per_task,
            "obstacle_wall_contacts": sum(1 for r in obst if r.get("wall_contact_robot_steps", 0) or r.get("wall_contact_cube_steps", 0)),
            "ast_rejected": sum(r.get("ast_rejected", 0) for r in recs),
            "empty_plans": sum(r.get("empty_plans", 0) for r in recs),
            "runtime_errors": sum(r.get("runtime_errors", 0) for r in recs),
            "plans": sum(r.get("plans", 0) for r in recs),
            "mean_trial_time_s": round(statistics.mean(r.get("trial_time_s", 0.0) for r in recs), 2),
            "llm_calls": sum(cells[t].get("llm_calls", 0) for t in TASKS),
            "completion_tokens": sum(cells[t].get("completion_tokens", 0) for t in TASKS),
        }
        totals.append(s)
        totals_strict.append(s2)
        pooled += s
        pooled_strict += s2
        n_pooled += len(o)
    th = threshold_table(reps)
    if th:
        res["stacking_thresholds"] = th
    if totals:
        res["mean"] = round(statistics.mean(totals), 2)
        res["sd"] = round(statistics.stdev(totals), 2) if len(totals) > 1 else 0.0
        res["mean_strict"] = round(statistics.mean(totals_strict), 2)
        res["sd_strict"] = round(statistics.stdev(totals_strict), 2) if len(totals_strict) > 1 else 0.0
        res["pooled_pct"] = round(100.0 * pooled / n_pooled, 2)
        res["pooled_ci95_pct"] = wilson_ci(pooled, n_pooled)
        res["pooled_strict_pct"] = round(100.0 * pooled_strict / n_pooled, 2)
        res["pooled_strict_ci95_pct"] = wilson_ci(pooled_strict, n_pooled)
    return res


def main():
    summary, tests = {}, {}
    all_arms = {}
    for path in sorted(glob.glob(os.path.join(DIR, "e*.json"))):
        name = os.path.splitext(os.path.basename(path))[0]
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        summary[name] = {}
        for arm, reps in data.get("results", {}).items():
            summary[name][arm] = summarise_arm(reps)
            all_arms[f"{name}/{arm}"] = reps

    # Paired comparisons against RoboTeach (E1), repetition by repetition, then Holm over all of them.
    ref = all_arms.get("e1_repetitions/roboteach", {})
    for key, reps in all_arms.items():
        if key == "e1_repetitions/roboteach":
            continue
        for rep, cells in reps.items():
            a, b = outcomes(ref.get(rep, {}), False), outcomes(cells, False)
            if a is None or b is None:
                # experiments with a single repetition are compared with RoboTeach rep1
                a = outcomes(ref.get("rep1", {}), False)
            if a is None or b is None or len(a) != len(b):
                continue
            tests[f"roboteach vs {key} [{rep}]"] = mcnemar_exact(a, b)
    # Calibration contribution: searched vs default (E6) and saved vs default (E1), repetition by repetition.
    for pair in (("e6_calibration_v2/searched_no_lift", "e6_calibration_v2/default_no_lift"),
                 ("e1_repetitions/roboteach", "e1_repetitions/roboteach_default")):
        x, y = all_arms.get(pair[0], {}), all_arms.get(pair[1], {})
        for rep in sorted(set(x) & set(y)):
            a, b = outcomes(x[rep], False), outcomes(y[rep], False)
            if a and b:
                tests[f"{pair[0]} vs {pair[1]} [{rep}]"] = mcnemar_exact(a, b)
    raw = {k: v["p_value"] for k, v in tests.items()}
    adj = holm(raw)
    for k in tests:
        tests[k]["p_holm"] = adj[k]

    out = {"by_experiment": summary, "paired_tests": tests}
    with open(os.path.join(DIR, "summary.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)

    lines = ["# Revision experiments summary", ""]
    for exp, arms in summary.items():
        lines += [f"## {exp}", "", "| arm | reps | mean ± SD (/180) | pooled % [95% CI] | wall-strict mean | per-task (rep1) | AST rej. | empty | s/trial |",
                  "|---|---|---|---|---|---|---|---|---|"]
        for arm, s in arms.items():
            if "mean" not in s:
                continue
            r1 = next(iter(s["reps"].values()))
            lines.append(f"| {arm} | {len(s['reps'])} | {s['mean']} ± {s['sd']} | {s['pooled_pct']} [{s['pooled_ci95_pct'][0]}–{s['pooled_ci95_pct'][1]}] | "
                         f"{s['mean_strict']} ± {s['sd_strict']} | {r1['per_task']} | {sum(v['ast_rejected'] for v in s['reps'].values())} | "
                         f"{sum(v['empty_plans'] for v in s['reps'].values())} | {r1['mean_trial_time_s']} |")
        lines.append("")
        for arm, s in arms.items():
            if s.get("stacking_thresholds"):
                lines.append(f"- {arm} stacking tasks under stricter thresholds: {s['stacking_thresholds']}")
        lines.append("")
    lines += ["## Paired tests (exact McNemar, Holm-Bonferroni over all tests below)", "", "| comparison | b | c | p | p (Holm) |", "|---|---|---|---|---|"]
    for k, v in tests.items():
        lines.append(f"| {k} | {v.get('b_only_a')} | {v.get('c_only_b')} | {v['p_value']:.3g} | {v['p_holm']:.3g} |")
    with open(os.path.join(DIR, "summary.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
