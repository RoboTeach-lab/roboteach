"""E9 — task types the parser does not know (revision, 'LLM brings flexibility').

Three new tasks that have no placement template in planner/progprompt.py:
  T7_BETWEEN     put the green cube midway between the red and blue cubes
  T8_DISTANCE    move the blue cube to 15 cm from the red cube
  T9_TWO_STACKS  build two separate towers (blue on red, yellow on green)
T7 and T8 contain no task-type keyword, so the parser reports an unknown task
(TaskSpec.matched == False). T9 contains "üstüne", so the parser (wrongly) maps it
to a four-cube tower; it measures what happens when the structure is confidently wrong.

Arms (four cameras, safe lift on, default motion settings, no calibration records):
  roboteach      parser + templates; an unknown task falls back to the LLM without a template
  llm_no_parser  the LLM writes the program from the command alone
  rule_planner   deterministic template program; nothing for an unknown task

Usage: python benchmark/generalization_experiment.py [--trials 30] [--workers 8] [--arms a,b] [--tasks T7_BETWEEN,...]
Output: benchmark/results/revision/e9_generalization.json
"""
import argparse
import math
import multiprocessing
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from benchmark import revision_experiments as R  # noqa: E402

NEW_TASKS = [
    {"id": "T7_BETWEEN", "command_tr": "yeşil küpü kırmızı ile mavi küplerin tam ortasına koy"},
    {"id": "T8_DISTANCE", "command_tr": "mavi küpü kırmızı küpten 15 santimetre uzağa yerleştir"},
    {"id": "T9_TWO_STACKS", "command_tr": "mavi küpü kırmızının üstüne, sarı küpü yeşilin üstüne koyarak iki ayrı kule yap"},
]
ON_TABLE_Z, Z_TOL = 0.445, 0.025


def _on_table(pos):
    return abs(pos[2] - ON_TABLE_Z) < Z_TOL


def evaluate_new(oracle, task_id: str) -> dict:
    fallen, name = oracle._any_fallen_off_table()
    if fallen:
        return {"success": False, "failure_code": "F_COLLISION", "reason": f"{name} fell off the table"}
    P = {c: oracle._pose(c)[0] for c in ("red_cube", "blue_cube", "green_cube", "yellow_cube")}
    if task_id == "T7_BETWEEN":
        r, b, g = P["red_cube"], P["blue_cube"], P["green_cube"]
        mid = ((r[0] + b[0]) / 2, (r[1] + b[1]) / 2)
        err = math.hypot(g[0] - mid[0], g[1] - mid[1])
        gap = math.hypot(r[0] - b[0], r[1] - b[1])
        ok = all(_on_table(x) for x in (r, b, g)) and err <= 0.025 and gap >= 0.09
        return {"success": ok, "failure_code": "None" if ok else "F_XY_ALIGN",
                "reason": f"midpoint error {err*1000:.1f} mm, red-blue gap {gap*1000:.1f} mm"}
    if task_id == "T8_DISTANCE":
        r, b = P["red_cube"], P["blue_cube"]
        dist = math.hypot(r[0] - b[0], r[1] - b[1])
        ok = _on_table(r) and _on_table(b) and abs(dist - 0.15) <= 0.02
        return {"success": ok, "failure_code": "None" if ok else "F_XY_ALIGN", "reason": f"red-blue distance {dist*1000:.1f} mm"}
    if task_id == "T9_TWO_STACKS":
        a = oracle._eval_stack(["red_cube", "blue_cube"])
        b = oracle._eval_stack(["green_cube", "yellow_cube"])
        ok = a["success"] and b["success"]
        return {"success": ok, "failure_code": "None" if ok else (a["failure_code"] if not a["success"] else b["failure_code"]),
                "reason": f"red/blue: {a['reason']}; green/yellow: {b['reason']}"}
    raise ValueError(task_id)


def gen_worker(cfg: dict) -> dict:
    arm, task_id, cmd = cfg["arm"], cfg["task_id"], cfg["cmd"]
    priors = dict(R.DEFAULT_KINEMATIC_PRIORS)
    priors["auto_safe_lift"] = True
    env = R.RoboTeachEnv(headless=True, seed=500, include_container=True, include_obstacle=False)
    camera = R.SimCamera(headless=True, physics_client_id=env.client)
    loc = R.VisionLocator(camera, env.object_dimensions)
    skills = R.RobotSkills(env.robot_id, env.objects, loc, control_mode="pd", realtime=False, physics_client_id=env.client)
    ont = R.CanonicalTaskOntology(llm_client=None)
    oracle = R.GroundTruthOracle(env)
    planner = None if arm == "rule_planner" else R.ProgPrompt()
    cap = R.CaP(skills, physics_client_id=env.client)
    monitor = R.WallContactMonitor(env)
    monitor.install()

    spec = ont.parse(cmd)
    use_template = arm in ("roboteach", "rule_planner") and spec.matched
    checkpoints = ont.decompose_checkpoints(spec) if use_template else [cmd]
    records = []
    try:
        for seed in cfg["seeds"]:
            t0 = time.time()
            env.reset()
            env.randomize({"stacks": [], "inside_box": [], "has_obstacle": False}, seed=seed)
            skills.home()
            skills.configure_params(priors)
            monitor.reset()
            counts = {"plans": 0, "empty_plans": 0, "ast_rejected": 0, "runtime_errors": 0}
            ok_all, fail_code = True, "None"
            for cp_idx, cp in enumerate(checkpoints):
                loc.clear_cache()
                objs, desc, _ = R.collect_scene(loc)
                counts["plans"] += 1
                if planner is None:
                    plan = R.deterministic_plan(spec, cp_idx, priors) if use_template else None
                else:
                    plan = planner.plan(task=cp, scene_description=desc, objects=objs, kinematic_priors=priors,
                                        canonical_type=spec.canonical_type if use_template else None,
                                        task_spec=(spec if (use_template and len(checkpoints) == 1) else None))
                if not plan:
                    counts["empty_plans"] += 1
                    ok_all, fail_code = False, "F_NO_PLAN"
                    skills.home()
                    break
                if not cap.execute(plan, scorer=None, enable_step_integrity=False):
                    err = cap.last_error or ""
                    if err.startswith(("SyntaxError", "Disallowed", "Empty plan")) or "not allowed" in err:
                        counts["ast_rejected"] += 1
                    else:
                        counts["runtime_errors"] += 1
                    ok_all, fail_code = False, cap.last_failure_code or "F_EXEC_SYNTAX"
                    skills.home()
                    break
                skills.home()
            gt = evaluate_new(oracle, task_id)
            success = bool(ok_all and gt["success"])
            if not success and fail_code == "None":
                fail_code = gt["failure_code"]
            records.append({"seed": seed, "success": success, "failure_code": fail_code, "reason": gt["reason"],
                            "parser_matched": spec.matched, "parser_type": spec.canonical_type, "used_template": use_template,
                            "wall_contact_robot_steps": monitor.robot_hits, "trial_time_s": round(time.time() - t0, 2),
                            "final_poses": R._final_poses(env), **counts})
    finally:
        env.close()
    stats = planner.client.get_stats() if (planner is not None and hasattr(planner.client, "get_stats")) else {}
    return {"records": records, "llm_calls": stats.get("call_count", 0)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=30)
    ap.add_argument("--workers", type=int, default=min(os.cpu_count() or 2, 8))
    ap.add_argument("--arms", default="roboteach,llm_no_parser,rule_planner")
    ap.add_argument("--tasks", default="")
    args = ap.parse_args()
    arms = [a.strip() for a in args.arms.split(",") if a.strip()]
    wanted = {t.strip() for t in args.tasks.split(",") if t.strip()}
    payload = R._load("e9_generalization")
    payload["protocol"] = {
        "purpose": "Task types without a template: does the LLM keep the framework usable (flexibility), and what does the rule planner do?",
        "tasks": NEW_TASKS, "arms": arms,
        "success": {"T7_BETWEEN": "green within 25 mm of the red-blue midpoint, red-blue gap >= 90 mm, all on table",
                    "T8_DISTANCE": "red and blue on table, centre distance 150 +/- 20 mm",
                    "T9_TWO_STACKS": "blue on red and yellow on green (32 mm, 0.35 rad), bases on table"},
        "settings": "four cameras, safe lift on, default motion settings, no calibration records, seeds 8000+",
    }
    res = payload.setdefault("results", {})
    ctx = multiprocessing.get_context("spawn")
    for t_idx, task in enumerate(NEW_TASKS):
        if wanted and task["id"] not in wanted:
            continue
        seeds = [8000 + t_idx * 100 + i for i in range(args.trials)]
        for arm in arms:
            if task["id"] in res.get(arm, {}):
                continue
            t0 = time.time()
            chunks = [seeds[i::args.workers] for i in range(args.workers) if seeds[i::args.workers]]
            cfgs = [{"arm": arm, "task_id": task["id"], "cmd": task["command_tr"], "seeds": ch} for ch in chunks]
            with ProcessPoolExecutor(max_workers=len(cfgs), mp_context=ctx) as pool:
                outs = list(pool.map(gen_worker, cfgs))
            by_seed = {r["seed"]: r for o in outs for r in o["records"]}
            recs = [by_seed[s] for s in seeds]
            if arm != "rule_planner" and all(r["empty_plans"] for r in recs):
                raise SystemExit(f"[e9] every plan in {task['id']}/{arm} came back empty: the LLM API is not reachable.")
            succ = sum(r["success"] for r in recs)
            lo, hi = R.wilson_ci(succ, len(recs))
            res.setdefault(arm, {})[task["id"]] = {"success": succ, "trials": len(recs), "ci95_pct": [lo, hi], "records": recs,
                                                   "llm_calls": sum(o["llm_calls"] for o in outs),
                                                   "elapsed_s": round(time.time() - t0, 1)}
            R._save("e9_generalization", payload)
            print(f"[e9] {task['id']:<15} {arm:<14} {succ:>2}/{len(recs)}  ({time.time()-t0:.0f} s)", flush=True)
    print("===== e9 done =====")


if __name__ == "__main__":
    main()
