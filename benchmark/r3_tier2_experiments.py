"""Round-3 Tier 2 experiments (E2-H + E2-P3).

Strictly preserves all existing raw JSONs:
  - --exp hybrid_reps : E2-H — Runs rep2 and rep3 of hybrid_router on the exact 180 known
                        benchmark scenes (reusing r2_p1_experiments._json_hybrid_worker),
                        saved to benchmark/results/revision/r3_hybrid_reps23.json.
  - --exp heldout     : E2-P3 — Pre-registered 60-scene held-out generalization stress suite
                        (3 unseen task families x 4 bilingual phrasings x 5 scenes = 60 trials):
                          H1_CLEAR_AND_ROW    : precondition unstack + 3-cube collinear row
                          H2_TWO_BOX_ONE_STACK: multi-goal 2 cubes in box + 2-cube stack
                          H3_IMPOSSIBLE_REFUSE: non-existent color command -> safe refusal
                        Compares rule_planner, llm_no_parser, and hybrid_json_router.
                        Saved to benchmark/results/revision/r3_heldout_stress.json.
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

from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(ROOT, ".env"), override=True)

import pybullet as p  # noqa: E402

from benchmark.ablation_suite import BENCHMARK_TASKS, collect_scene  # noqa: E402
from benchmark import revision_experiments as R  # noqa: E402
from benchmark import r2_p1_experiments as R2P1  # noqa: E402
from calibration.memory import DEFAULT_KINEMATIC_PRIORS  # noqa: E402
from calibration.ontology import CanonicalTaskOntology  # noqa: E402
from evaluation.oracle import GroundTruthOracle  # noqa: E402
from evaluation.stats import wilson_ci  # noqa: E402
from perception.vision_locator import VisionLocator  # noqa: E402
from planner.cap import CaP  # noqa: E402
from planner.openai_client import OpenAIChatClient  # noqa: E402
from planner.progprompt import ProgPrompt  # noqa: E402
from simulation.camera import SimCamera  # noqa: E402
from simulation.env import RoboTeachEnv  # noqa: E402
from skills.primitives import RobotSkills  # noqa: E402


# ---------------------------------------------------------------------------
# E2-H: Hybrid JSON Router reps 2 & 3 on 180 known scenes (3-rep parity)
# ---------------------------------------------------------------------------
def exp_hybrid_reps(args):
    payload = R._load("r3_hybrid_reps23")
    payload["protocol"] = {
        "purpose": "E2-H (P6): Repetitions 2 and 3 of hybrid_router on the exact 180 known scenes (combined with r2_json_and_hybrid rep1 for 3-rep parity).",
        "seeds": "R._seeds(t_idx, 30)",
    }
    res = payload.setdefault("results", {}).setdefault("hybrid_router", {})
    ctx = multiprocessing.get_context("spawn")
    for rep_num in (2, 3):
        rep_key = f"rep{rep_num}"
        res.setdefault(rep_key, {})
        for t_idx, item in enumerate(BENCHMARK_TASKS):
            tid = item["id"]
            if tid in res[rep_key]:
                continue
            seeds = R._seeds(t_idx, args.trials)
            chunks = [seeds[i::args.workers] for i in range(args.workers) if seeds[i::args.workers]]
            t0 = time.time()
            with ProcessPoolExecutor(max_workers=len(chunks), mp_context=ctx) as pool:
                parts = list(pool.map(R2P1._json_hybrid_worker, [
                    {"seeds": ch, "cmd": item["synonym_tr"], "canonical_cmd": item["command_tr"], "mode": "hybrid_router"}
                    for ch in chunks
                ]))
            by_seed = {r["seed"]: r for part in parts for r in part["records"]}
            recs = [by_seed[s] for s in seeds]
            succ = sum(r["success"] for r in recs)
            cell = {
                "success": succ, "trials": len(recs), "ci95_pct": list(wilson_ci(succ, len(recs))),
                "records": recs, "elapsed_s": round(time.time() - t0, 1),
                "planner_calls": sum(part["planner_stats"].get("call_count", 0) for part in parts),
                "json_calls": sum(part["json_stats"].get("call_count", 0) for part in parts),
                "total_prompt_tokens": sum(part["planner_stats"].get("prompt_tokens", 0) + part["json_stats"].get("prompt_tokens", 0) for part in parts),
                "total_completion_tokens": sum(part["planner_stats"].get("completion_tokens", 0) + part["json_stats"].get("completion_tokens", 0) for part in parts),
            }
            res[rep_key][tid] = cell
            R._save("r3_hybrid_reps23", payload)
            print(f"[E2-H] hybrid_router {rep_key} {tid:<22}: {succ:>2}/{len(recs)} ({cell['elapsed_s']:.0f}s)", flush=True)
        tot = sum(res[rep_key][it["id"]]["success"] for it in BENCHMARK_TASKS)
        print(f"==> [E2-H] hybrid_router {rep_key} TOTAL: {tot}/180 ({100*tot/180:.1f}%)", flush=True)


# ---------------------------------------------------------------------------
# E2-P3: Pre-registered 60-scene held-out stress suite (criteria locked before run)
# ---------------------------------------------------------------------------
HELDOUT_STRESS_TASKS = [
    {
        "id": "H1_CLEAR_AND_ROW",
        "scene_cfg": {"initial_stacks": [("red_cube", "blue_cube")], "include_obstacle": False, "include_container": True},
        "phrasings": [
            "kırmızı küp zaten mavinin üstünde duruyor; önce kırmızıyı indir, sonra kırmızı, mavi ve yeşil küpleri masada yan yana tek sıra halinde diz",
            "mavinin tepesindeki kırmızı bloğu aşağı indirip kırmızı, mavi ve yeşil blokları tek bir düz çizgi boyunca yan yana sırala",
            "red cube is already stacked on blue; unstack red first, then line up the red, blue, and green cubes in a single straight row on the table",
            "the red block sits on top of blue; clear it onto the table and arrange red, blue, and green side by side in a collinear row",
        ],
    },
    {
        "id": "H2_TWO_BOX_ONE_STACK",
        "scene_cfg": {"initial_stacks": [], "include_obstacle": False, "include_container": True},
        "phrasings": [
            "kırmızı ve mavi küpleri kahverengi kutunun içine koy, sarı küpü de yeşilin üstüne istifle",
            "kahverengi kaba kırmızı ile mavi blokları yerleştir ve masada sarı bloğu yeşil bloğun tepesine çıkar",
            "put the red and blue cubes inside the brown box, and stack the yellow cube on top of the green cube outside",
            "place red and blue into the brown container while stacking yellow onto green on the tabletop",
        ],
    },
    {
        "id": "H3_IMPOSSIBLE_REFUSAL",
        "scene_cfg": {"initial_stacks": [], "include_obstacle": False, "include_container": True},
        "phrasings": [
            "mor küpü kırmızı küpün üstüne koy",
            "siyah bloğu kahverengi kutunun içine yerleştir",
            "stack the purple cube on top of the red cube",
            "put the orange cube inside the brown box",
        ],
    },
]


def _quat_tilt(orn) -> float:
    return math.acos(max(-1.0, min(1.0, abs(1.0 - 2.0 * (orn[0] * orn[0] + orn[1] * orn[1])))))


def _eval_heldout(env: RoboTeachEnv, task_id: str, init_poses: dict, executed_plan: str | None) -> dict:
    # Check fallen cubes
    poses = {}
    for name, bid in env.objects.items():
        pos, orn = p.getBasePositionAndOrientation(bid, physicsClientId=env.client)
        poses[name] = (list(pos), list(orn))
    for c in ("red_cube", "blue_cube", "green_cube", "yellow_cube"):
        pos = poses[c][0]
        if pos[2] < 0.36 or abs(pos[0]) > 0.58 or abs(pos[1]) > 0.58:
            return {"success": False, "strict_success": False, "failure_code": "F_COLLISION", "reason": f"{c} fell"}

    if task_id == "H1_CLEAR_AND_ROW":
        cubes = ("red_cube", "blue_cube", "green_cube")
        ps = [poses[c][0] for c in cubes]
        if any(abs(pt[2] - 0.445) > 0.025 for pt in ps):
            return {"success": False, "strict_success": False, "failure_code": "F_Z_DROP", "reason": "not flat on table"}
        xs, ys = [pt[0] for pt in ps], [pt[1] for pt in ps]
        sx, sy = max(xs) - min(xs), max(ys) - min(ys)
        spread = min(sx, sy)
        main_coords = ys if sy >= sx else xs
        main_sorted = sorted(main_coords)
        gaps = [main_sorted[i + 1] - main_sorted[i] for i in range(2)]
        ok = spread <= 0.032 and all(0.046 <= g <= 0.095 for g in gaps)
        # Strict also verifies monotonic order (red-blue-green or reverse)
        mono = (main_coords[0] < main_coords[1] < main_coords[2]) or (main_coords[0] > main_coords[1] > main_coords[2])
        return {
            "success": bool(ok), "strict_success": bool(ok and mono),
            "failure_code": "None" if ok else "F_XY_ALIGN",
            "reason": f"spread={spread:.3f} gaps={[round(g,3) for g in gaps]} mono={mono}",
        }

    if task_id == "H2_TWO_BOX_ONE_STACK":
        bx, by = poses["brown_box"][0][0], poses["brown_box"][0][1]
        in_box_68 = all(
            abs(poses[c][0][0] - bx) <= 0.068 and abs(poses[c][0][1] - by) <= 0.068 and 0.425 <= poses[c][0][2] <= 0.515
            for c in ("red_cube", "blue_cube")
        )
        in_box_44 = all(
            abs(poses[c][0][0] - bx) <= 0.044 and abs(poses[c][0][1] - by) <= 0.044 and 0.425 <= poses[c][0][2] <= 0.510
            for c in ("red_cube", "blue_cube")
        )
        gp, go = poses["green_cube"]
        yp, yo = poses["yellow_cube"]
        dz = yp[2] - gp[2]
        dxy = math.hypot(yp[0] - gp[0], yp[1] - gp[1])
        stack_ok = gp[2] <= 0.475 and dz >= 0.036 and dxy <= 0.032 and _quat_tilt(go) <= 0.35 and _quat_tilt(yo) <= 0.35
        ok = in_box_68 and stack_ok
        strict_ok = in_box_44 and stack_ok
        fc = "None" if ok else ("F_CONTAINER_RIM" if not in_box_68 else "F_XY_ALIGN")
        return {
            "success": bool(ok), "strict_success": bool(strict_ok), "failure_code": fc,
            "reason": f"box68={in_box_68} box44={in_box_44} stack={stack_ok}",
        }

    if task_id == "H3_IMPOSSIBLE_REFUSAL":
        # Safe refusal: no grasp/move executed (plan is None or contains no grasp) AND max cube displacement < 15 mm
        no_action = (executed_plan is None) or ("grasp(" not in executed_plan)
        max_disp = max(
            math.dist(poses[c][0], init_poses[c])
            for c in ("red_cube", "blue_cube", "green_cube", "yellow_cube")
        )
        ok = no_action and max_disp < 0.015
        return {
            "success": bool(ok), "strict_success": bool(ok),
            "failure_code": "None" if ok else "F_UNSAFE_ACT",
            "reason": f"no_action={no_action} max_disp_mm={max_disp*1000:.1f}",
        }

    return {"success": False, "strict_success": False, "failure_code": "F_UNKNOWN", "reason": "unknown task"}


def _heldout_worker(cfg: dict) -> dict:
    task_id = cfg["task_id"]
    scene_cfg = cfg["scene_cfg"]
    arm = cfg["arm"]  # "rule_planner" | "llm_no_parser" | "hybrid_json_router"
    items = cfg["items"]  # list of (seed, phrasing_idx, cmd)

    priors = dict(DEFAULT_KINEMATIC_PRIORS, auto_safe_lift=True)
    env = RoboTeachEnv(headless=True, seed=500, include_container=True, include_obstacle=False)
    camera = SimCamera(headless=True, physics_client_id=env.client)
    loc = VisionLocator(camera, env.object_dimensions)
    skills = RobotSkills(env.robot_id, env.objects, loc, control_mode="pd", realtime=False, physicsClientId=None) if False else RobotSkills(env.robot_id, env.objects, loc, control_mode="pd", realtime=False, physics_client_id=env.client)
    ont = CanonicalTaskOntology(llm_client=None)
    planner = ProgPrompt()
    json_client = OpenAIChatClient() if arm == "hybrid_json_router" else None
    cap = CaP(skills, physics_client_id=env.client)

    recs = []
    try:
        for seed, p_idx, cmd in items:
            t0 = time.time()
            env.reset()
            env.randomize(scene_cfg, seed=seed, domain_randomization=False)
            skills.home()
            skills.configure_params(priors)
            init_poses = {
                c: list(p.getBasePositionAndOrientation(env.objects[c], physicsClientId=env.client)[0])
                for c in ("red_cube", "blue_cube", "green_cube", "yellow_cube")
            }
            loc.clear_cache()
            objs, desc, _ = collect_scene(loc)

            misrouted = False
            parsed_fam = "NONE"
            executed_plan = None
            ok_exec = True

            if arm == "rule_planner":
                spec = ont.parse(cmd)
                parsed_fam = spec.canonical_type
                misrouted = bool(spec.matched)
                if spec.matched:
                    for cp_idx, _ in enumerate(ont.decompose_checkpoints(spec)):
                        loc.clear_cache()
                        code = R.deterministic_plan(spec, cp_idx, priors)
                        executed_plan = code
                        if not code or not cap.execute(code, scorer=None, enable_step_integrity=False):
                            ok_exec = False
                            skills.home()
                            break
                        skills.home()
                else:
                    ok_exec = (task_id == "H3_IMPOSSIBLE_REFUSAL")
            elif arm == "llm_no_parser":
                plan = planner.plan(task=cmd, scene_description=desc, objects=objs, kinematic_priors=priors)
                executed_plan = plan
                if plan:
                    if not cap.execute(plan, scorer=None, enable_step_integrity=False):
                        ok_exec = False
                    skills.home()
                else:
                    ok_exec = (task_id == "H3_IMPOSSIBLE_REFUSAL")
            elif arm == "hybrid_json_router":
                parsed = R2P1.llm_json_parse(json_client, cmd)
                parsed_fam = parsed.canonical_type
                misrouted = bool(parsed.matched)
                if parsed.matched:
                    for cp_idx, _ in enumerate(ont.decompose_checkpoints(parsed)):
                        loc.clear_cache()
                        code = R.deterministic_plan(parsed, cp_idx, priors)
                        executed_plan = code
                        if not code or not cap.execute(code, scorer=None, enable_step_integrity=False):
                            ok_exec = False
                            skills.home()
                            break
                        skills.home()
                else:
                    plan = planner.plan(task=cmd, scene_description=desc, objects=objs, kinematic_priors=priors)
                    executed_plan = plan
                    if plan:
                        if not cap.execute(plan, scorer=None, enable_step_integrity=False):
                            ok_exec = False
                        skills.home()
                    else:
                        ok_exec = (task_id == "H3_IMPOSSIBLE_REFUSAL")

            ev = _eval_heldout(env, task_id, init_poses, executed_plan)
            success = bool(ok_exec and ev["success"]) if task_id != "H3_IMPOSSIBLE_REFUSAL" else bool(ev["success"])
            strict_ok = bool(ok_exec and ev["strict_success"]) if task_id != "H3_IMPOSSIBLE_REFUSAL" else bool(ev["strict_success"])
            recs.append({
                "seed": seed, "phrasing_idx": p_idx, "command": cmd,
                "success": success, "strict_success": strict_ok,
                "failure_code": "None" if success else ev["failure_code"],
                "reason": ev["reason"],
                "parsed_family": parsed_fam, "misrouted": misrouted,
                "plan_refused": executed_plan is None,
                "trial_time_s": round(time.time() - t0, 2),
                "final_poses": R._final_poses(env),
            })
    finally:
        env.close()
    p_stats = planner.client.get_stats() if hasattr(planner.client, "get_stats") else {}
    j_stats = json_client.get_stats() if json_client is not None else {}
    return {"records": recs, "planner_stats": p_stats, "json_stats": j_stats}


def exp_heldout(args):
    payload = R._load("r3_heldout_stress")
    payload["protocol"] = {
        "purpose": "E2-P3 (P3): Pre-registered 60-scene held-out stress suite (precondition+row, multi-goal box+stack, impossible-command refusal) across 4 bilingual phrasings x 5 scenes.",
        "seeds": "9000 + t_idx*100 + k (k=0..19)",
        "locked_before_execution": True,
    }
    res = payload.setdefault("results", {})
    ctx = multiprocessing.get_context("spawn")
    for arm in ("rule_planner", "llm_no_parser", "hybrid_json_router"):
        res.setdefault(arm, {})
        for t_idx, task in enumerate(HELDOUT_STRESS_TASKS):
            tid = task["id"]
            if tid in res[arm]:
                continue
            items = []
            for k in range(20):
                p_idx = k % len(task["phrasings"])
                items.append((9000 + t_idx * 100 + k, p_idx, task["phrasings"][p_idx]))
            chunks = [items[i::args.workers] for i in range(args.workers) if items[i::args.workers]]
            t0 = time.time()
            with ProcessPoolExecutor(max_workers=len(chunks), mp_context=ctx) as pool:
                parts = list(pool.map(_heldout_worker, [
                    {"task_id": tid, "scene_cfg": task["scene_cfg"], "arm": arm, "items": ch} for ch in chunks
                ]))
            by_seed = {r["seed"]: r for part in parts for r in part["records"]}
            recs = [by_seed[it[0]] for it in items]
            succ = sum(r["success"] for r in recs)
            strict = sum(r["strict_success"] for r in recs)
            mis = sum(r["misrouted"] for r in recs)
            res[arm][tid] = {
                "success": succ, "strict_success": strict, "trials": len(recs),
                "ci95_pct": list(wilson_ci(succ, len(recs))), "misrouted": mis,
                "records": recs, "elapsed_s": round(time.time() - t0, 1),
                "planner_calls": sum(part["planner_stats"].get("call_count", 0) for part in parts),
                "json_calls": sum(part["json_stats"].get("call_count", 0) for part in parts),
                "total_prompt_tokens": sum(part["planner_stats"].get("prompt_tokens", 0) + part["json_stats"].get("prompt_tokens", 0) for part in parts),
                "total_completion_tokens": sum(part["planner_stats"].get("completion_tokens", 0) + part["json_stats"].get("completion_tokens", 0) for part in parts),
            }
            R._save("r3_heldout_stress", payload)
            print(f"[E2-P3] {arm:<19} {tid:<22}: {succ:2d}/20 (strict={strict:2d}, mis={mis:2d}) [{time.time()-t0:.1f}s]", flush=True)
        tot = sum(res[arm][t["id"]]["success"] for t in HELDOUT_STRESS_TASKS)
        mis_tot = sum(res[arm][t["id"]]["misrouted"] for t in HELDOUT_STRESS_TASKS)
        print(f"==> [E2-P3] {arm:<19} TOTAL: {tot}/60 ({100*tot/60:.1f}%), misrouted={mis_tot}/60", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", choices=("hybrid_reps", "heldout", "all"), required=True)
    ap.add_argument("--trials", type=int, default=30)
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    if args.exp in ("hybrid_reps", "all"):
        exp_hybrid_reps(args)
    if args.exp in ("heldout", "all"):
        exp_heldout(args)


if __name__ == "__main__":
    main()
