"""Experiments requested in the first-round review of the RoboTeach manuscript.

Each experiment writes its own JSON file under benchmark/results/revision/ and can be resumed:
finished (experiment, arm, task, repetition) cells are skipped on the next run.

  python benchmark/revision_experiments.py --exp reps        # E1  main comparison, 3 independent repetitions
  python benchmark/revision_experiments.py --exp w2          # E2  Table 3 vs Table 4 gap, one factor at a time
  python benchmark/revision_experiments.py --exp fair        # E3  four cameras + written success conditions
  python benchmark/revision_experiments.py --exp nollm       # E4  rule-based planner without an LLM (no API cost)
  python benchmark/revision_experiments.py --exp verbal_emb  # E5  verbal correction with embedding retrieval
  python benchmark/revision_experiments.py --exp calib2      # E6  redesigned calibration (parameter search, gpt-6-luna judge)
  python benchmark/revision_experiments.py --exp sensitivity # E7  realistic friction 0.3-0.6, poses for stricter thresholds
  python benchmark/revision_experiments.py --exp judge_audit # E8  judges with/without positions, failure-type confusion
  python benchmark/revision_experiments.py --exp sensitivity_rule  # E7b same as E7 for the LLM-free planner (no API)
  python benchmark/revision_experiments.py --exp all         # everything above except E7b, in this order

Every evaluation trial also records:
  * wall contact in the Obstacle task (robot or any cube touching the 11 cm wall at any physics step),
  * the number of LLM plans, empty/IMPOSSIBLE plans, AST rejections and runtime errors,
  * the wall-clock time of the trial and the LLM latency.
"""
import argparse
import json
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

from simulation.env import RoboTeachEnv  # noqa: E402
from simulation.camera import SimCamera  # noqa: E402
from perception.vision_locator import VisionLocator  # noqa: E402
from skills.primitives import RobotSkills  # noqa: E402
from calibration.ontology import CanonicalTaskOntology  # noqa: E402
from calibration.memory import DEFAULT_KINEMATIC_PRIORS  # noqa: E402
from evaluation.oracle import GroundTruthOracle  # noqa: E402
from evaluation.stats import wilson_ci  # noqa: E402
from planner.progprompt import ProgPrompt  # noqa: E402
from planner.cap import CaP  # noqa: E402
from benchmark.ablation_suite import BENCHMARK_TASKS, SingleViewLocatorAdapter, collect_scene  # noqa: E402

OUT_DIR = os.getenv("REVISION_OUT") or os.path.join(ROOT, "benchmark", "results", "revision")
MAIN_RESULTS = os.path.join(ROOT, "benchmark", "results", "live_ablation_benchmark.json")

# Written success conditions given to the "four cameras + conditions" baseline (E3).
# The same text is given for every command, so no task parsing is needed to use it.
SUCCESS_CONDITIONS = """- Stacking: each cube rests on the cube below it in the stated order, offset at most 0.032 m horizontally and tilted at most 0.35 rad.
- Row: all named cubes lie on the table in one straight line in the stated order, neighbouring centres 0.046-0.095 m apart.
- Diagonal: each moved cube lies on the table offset by 0.035-0.115 m from its reference cube along BOTH x and y.
- Box: every named cube rests inside the brown_box cavity (inner half-width 0.056 m); cubes must not be dropped on the same spot.
- Swap / obstacle: the named cube rests on top of the other named cube; an obstacle wall 0.11 m high may stand between them.
- Any cube falling off the table is a failure."""


# ---------------------------------------------------------------------------
# Rule-based planner without an LLM (E4). It writes the same five-command programs
# that the placement instructions in planner/progprompt.py describe.
# ---------------------------------------------------------------------------
def _f(x: float) -> str:
    return f"{x:.3f}"


def deterministic_plan(spec, checkpoint_idx: int, priors: dict) -> str | None:
    fam = spec.canonical_type
    rel = float(priors["release_margin_z"])
    lines: list[str] = []
    if fam == "UNSTACK_SWAP" and spec.initial_stacks:
        top, _bottom = spec.initial_stacks[0]
        if checkpoint_idx == 0:
            lines += [f'grasp("{top}")', "move_to([0.140, -0.290, 0.475])", "release()"]
        else:
            base, mover = spec.ordered_objects[0], spec.ordered_objects[1]
            lines += [f'bp = get_object_position("{base}")', f'grasp("{mover}")',
                      "move_to([bp[0], bp[1], bp[2] + 0.052])", "release()"]
    elif fam in ("STACK_ORDERED", "OBSTACLE_CLEARANCE") and len(spec.ordered_objects) >= 2:
        base, uppers = spec.ordered_objects[0], spec.ordered_objects[1:]
        lines.append(f'bp = get_object_position("{base}")')
        for k, u in enumerate(uppers, start=1):
            lines += [f'grasp("{u}")', f"move_to([bp[0], bp[1], bp[2] + {_f(k * rel)}])", "release()"]
    elif fam == "ALIGN_ROW" and len(spec.ordered_objects) >= 2:
        sp = float(priors["row_spacing"])
        for k, o in enumerate(spec.ordered_objects):
            lines += [f'grasp("{o}")', f"move_to([0.290, {_f(-0.22 + k * sp)}, 0.455])", "release()"]
    elif fam == "DIAGONAL_PAIR" and spec.relational_pairs:
        d = float(priors["diagonal_delta"])
        for i, (mov, ref) in enumerate(spec.relational_pairs):
            lines += [f'r{i} = get_object_position("{ref}")', f'grasp("{mov}")',
                      f"move_to([r{i}[0] + {_f(d)}, r{i}[1] - {_f(d)}, 0.455])", "release()"]
    elif fam == "PLACE_INSIDE" and spec.ordered_objects:
        c = spec.target_container or "brown_box"
        slots = [(-0.032, -0.032), (0.032, -0.032), (0.0, 0.032)]
        lines.append(f'bp = get_object_position("{c}")')
        for (dx, dy), o in zip(slots, spec.ordered_objects):
            lines += [f'grasp("{o}")', f"move_to([bp[0] + {_f(dx)}, bp[1] + {_f(dy)}, bp[2] + {_f(rel)}])", "release()"]
    else:
        return None
    lines.append("home()")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Wall-contact monitor (W4a): wraps pybullet.stepSimulation inside the worker process.
# ---------------------------------------------------------------------------
_ACTIVE_MONITOR = None


class WallContactMonitor:
    def __init__(self, env: RoboTeachEnv):
        self.env = env
        self.robot_hits = 0
        self.cube_hits = 0
        self._orig = getattr(p.stepSimulation, '__wrapped_orig__', p.stepSimulation)
        self._n = 0

    def install(self):
        global _ACTIVE_MONITOR
        _ACTIVE_MONITOR = self
        if getattr(p.stepSimulation, "_rev_wrapped", False):
            return
        orig = self._orig

        def wrapped(*args, **kwargs):
            out = orig(*args, **kwargs)
            mon = _ACTIVE_MONITOR
            if mon is not None:
                mon._n += 1
                if mon._n % 2 == 0:
                    mon._check()
            return out

        wrapped._rev_wrapped = True
        wrapped.__wrapped_orig__ = orig
        p.stepSimulation = wrapped

    def reset(self):
        self.robot_hits = 0
        self.cube_hits = 0

    def _check(self):
        wall = self.env.objects.get("obstacle_wall")
        if wall is None:
            return
        cid = self.env.client
        if p.getContactPoints(bodyA=wall, bodyB=self.env.robot_id, physicsClientId=cid):
            self.robot_hits += 1
        for name, oid in self.env.objects.items():
            if name.endswith("_cube") and p.getContactPoints(bodyA=wall, bodyB=oid, physicsClientId=cid):
                self.cube_hits += 1
                break


def _final_poses(env: RoboTeachEnv) -> dict:
    """Position and orientation of every object at the end of a trial (for re-scoring with other thresholds)."""
    out = {}
    for name, oid in env.objects.items():
        pos, orn = p.getBasePositionAndOrientation(oid, physicsClientId=env.client)
        out[name] = [round(v, 5) for v in list(pos) + list(orn)]
    return out


def _apply_friction(env: RoboTeachEnv, spec: dict | None, seed: int) -> dict | None:
    """Optional friction override, e.g. {"low": 0.3, "high": 0.6}: one value per cube and for the table, drawn per seed."""
    if not spec:
        return None
    import random
    rng = random.Random(seed * 7919 + 17)
    lo, hi = float(spec["low"]), float(spec["high"])
    used = {}
    for name, oid in env.objects.items():
        if name.endswith("_cube"):
            f = rng.uniform(lo, hi)
            p.changeDynamics(oid, -1, lateralFriction=f, physicsClientId=env.client)
            used[name] = round(f, 3)
    f = rng.uniform(lo, hi)
    p.changeDynamics(env.table, -1, lateralFriction=f, physicsClientId=env.client)
    used["table"] = round(f, 3)
    return used


# ---------------------------------------------------------------------------
# Evaluation worker (one process per seed slice)
# ---------------------------------------------------------------------------
def rev_worker(cfg: dict) -> dict:
    seeds = cfg["seeds"]
    cmd = cfg["cmd"]
    use_multiview = bool(cfg.get("use_multiview", True))
    use_ontology = bool(cfg.get("use_ontology", True))
    use_checkpoints = bool(cfg.get("use_checkpoints", True))
    planner_kind = cfg.get("planner", "llm")
    priors = dict(cfg.get("priors") or DEFAULT_KINEMATIC_PRIORS)
    priors["auto_safe_lift"] = bool(cfg.get("auto_safe_lift", False))
    rules = cfg.get("rules")
    conditions = cfg.get("success_conditions")
    domain_rand = bool(cfg.get("domain_randomization", False))

    env = RoboTeachEnv(headless=True, seed=500, include_container=True, include_obstacle=False)
    camera = SimCamera(headless=True, physics_client_id=env.client)
    mv_locator = VisionLocator(camera, env.object_dimensions)
    active_loc = mv_locator if use_multiview else SingleViewLocatorAdapter(camera, mv_locator)
    skills = RobotSkills(env.robot_id, env.objects, active_loc, control_mode="pd", realtime=False, physics_client_id=env.client)
    ont = CanonicalTaskOntology(llm_client=None)
    oracle = GroundTruthOracle(env)
    planner = ProgPrompt() if planner_kind == "llm" else None
    cap = CaP(skills, physics_client_id=env.client)
    monitor = WallContactMonitor(env)
    monitor.install()

    spec = ont.parse(cfg["canonical_cmd"])
    eval_spec = ont.parse(cmd)
    if not eval_spec.matched:  # unknown task: no template, the LLM plans from the command alone
        use_ontology = False
    scene_cfg = spec.to_scene_config()
    checkpoints = ont.decompose_checkpoints(eval_spec) if (use_ontology and use_checkpoints) else [cmd]

    records = []
    try:
        for seed in seeds:
            t0 = time.time()
            camera.set_perturbation(enabled=domain_rand, seed=seed, depth_noise_mm=3.0, extrinsics_mm=3.0, extrinsics_deg=1.5)
            env.reset()
            env.randomize(scene_cfg, seed=seed, domain_randomization=domain_rand)
            friction = _apply_friction(env, cfg.get("friction"), seed)
            skills.home()
            skills.configure_params(priors)
            monitor.reset()

            counts = {"plans": 0, "empty_plans": 0, "ast_rejected": 0, "runtime_errors": 0}
            ok_all, fail_code = True, "None"
            for cp_idx, cp in enumerate(checkpoints):
                active_loc.clear_cache()
                objs, desc, _ = collect_scene(active_loc)
                counts["plans"] += 1
                if planner is None:
                    plan = deterministic_plan(eval_spec, cp_idx, priors)
                else:
                    plan = planner.plan(
                        task=cp,
                        scene_description=desc,
                        objects=objs,
                        extra_instructions=rules,
                        kinematic_priors=priors,
                        canonical_type=eval_spec.canonical_type if use_ontology else None,
                        task_spec=(eval_spec if (use_ontology and len(checkpoints) == 1) else None),
                        success_conditions=conditions,
                    )
                if not plan:
                    counts["empty_plans"] += 1
                    ok_all, fail_code = False, "F_EXEC_SYNTAX"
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

            gt = oracle.evaluate(spec)
            success = bool(ok_all and gt["success"])
            if not success and fail_code == "None":
                fail_code = gt.get("failure_code", "F_XY_ALIGN")
            records.append({
                "seed": seed,
                "success": success,
                "score": float(gt["score"]),
                "failure_code": fail_code,
                "wall_contact_robot_steps": monitor.robot_hits,
                "wall_contact_cube_steps": monitor.cube_hits,
                "trial_time_s": round(time.time() - t0, 2),
                "final_poses": _final_poses(env),
                "friction": friction,
                **counts,
            })
    finally:
        env.close()

    stats = {"call_count": 0, "prompt_tokens": 0, "completion_tokens": 0, "latencies_ms": []}
    if planner is not None and hasattr(planner.client, "get_stats"):
        stats = planner.client.get_stats()
    return {"records": records, "llm_stats": stats, "model": planner.model if planner else "none"}


def run_cell(cmd: str, canonical_cmd: str, seeds: list[int], workers: int, **opts) -> dict:
    if workers <= 1:
        results = [rev_worker({"seeds": seeds, "cmd": cmd, "canonical_cmd": canonical_cmd, **opts})]
    else:
        chunks = [seeds[i::workers] for i in range(workers) if seeds[i::workers]]
        ctx = multiprocessing.get_context("spawn")
        with ProcessPoolExecutor(max_workers=len(chunks), mp_context=ctx) as pool:
            results = list(pool.map(rev_worker, [{"seeds": ch, "cmd": cmd, "canonical_cmd": canonical_cmd, **opts} for ch in chunks]))
    by_seed = {r["seed"]: r for res in results for r in res["records"]}
    recs = [by_seed[s] for s in seeds]
    succ = sum(r["success"] for r in recs)
    lo, hi = wilson_ci(succ, len(recs))
    lat = [x for res in results for x in res["llm_stats"].get("latencies_ms", [])]
    return {
        "success": succ,
        "trials": len(recs),
        "ci95_pct": [lo, hi],
        "records": recs,
        "model": next((r["model"] for r in results if r.get("model")), ""),
        "llm_calls": sum(r["llm_stats"].get("call_count", 0) for r in results),
        "prompt_tokens": sum(r["llm_stats"].get("prompt_tokens", 0) for r in results),
        "completion_tokens": sum(r["llm_stats"].get("completion_tokens", 0) for r in results),
        "llm_latency_ms_mean": round(sum(lat) / len(lat), 1) if lat else None,
    }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _path(name: str) -> str:
    os.makedirs(OUT_DIR, exist_ok=True)
    return os.path.join(OUT_DIR, f"{name}.json")


def _load(name: str) -> dict:
    path = _path(name)
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    return {}


def _save(name: str, payload: dict):
    tmp = _path(name) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)
    os.replace(tmp, _path(name))


SEED_START = 0


def _seeds(t_idx: int, n: int) -> list[int]:
    return [3000 + t_idx * 100 + tr for tr in range(SEED_START, SEED_START + n)]


def _calibrated_settings() -> dict:
    """Priors and rules learned by the original calibration run (used by the RoboTeach arm)."""
    with open(MAIN_RESULTS, "r", encoding="utf-8") as fh:
        curves = json.load(fh)["calibration_curves"]
    return {tid: {"priors": c.get("final_priors") or dict(DEFAULT_KINEMATIC_PRIORS),
                  "rules": c.get("learned_rules") or None} for tid, c in curves.items()}


def run_arms(exp: str, arms: dict, args, reps: int, protocol: dict):
    """arms: name -> function(item, t_idx) returning (cmd, opts)."""
    payload = _load(exp)
    payload["protocol"] = protocol
    res = payload.setdefault("results", {})
    wanted = {t.strip() for t in args.tasks.split(",") if t.strip()}
    wanted_arms = {a.strip() for a in getattr(args, "arms", "").split(",") if a.strip()}
    if wanted_arms:
        arms = {k: v for k, v in arms.items() if k in wanted_arms}
    for rep in range(1, reps + 1):
        for t_idx, item in enumerate(BENCHMARK_TASKS):
            tid = item["id"]
            if wanted and tid not in wanted:
                continue
            for arm, make in arms.items():
                key = f"rep{rep}"
                if tid in res.get(arm, {}).get(key, {}):
                    continue
                cmd, opts = make(item, t_idx)
                t0 = time.time()
                cell = run_cell(cmd, item["command_tr"], _seeds(t_idx, args.trials), args.workers, **opts)
                cell["elapsed_s"] = round(time.time() - t0, 1)
                if opts.get("planner", "llm") == "llm" and all(r["empty_plans"] for r in cell["records"]):
                    raise SystemExit(f"[{exp}] every plan in {tid}/{arm} came back empty: the LLM API is not reachable "
                                     "(check OPENAI_API_KEY, model name and network). Nothing was saved for this cell.")
                res.setdefault(arm, {}).setdefault(key, {})[tid] = cell
                _save(exp, payload)
                print(f"[{exp}] rep{rep} {tid:<22} {arm:<28} {cell['success']:>2}/{cell['trials']}  ({cell['elapsed_s']:.0f} s)", flush=True)
    return payload


# ---------------------------------------------------------------------------
# E1  main comparison, independent repetitions
# ---------------------------------------------------------------------------
def exp_reps(args):
    cal = _calibrated_settings()
    arms = {
        "single_camera": lambda it, i: (it["command_tr"], dict(use_multiview=False, use_ontology=False, use_checkpoints=False,
                                                               priors=dict(DEFAULT_KINEMATIC_PRIORS), auto_safe_lift=False)),
        "four_cameras": lambda it, i: (it["command_tr"], dict(use_multiview=True, use_ontology=False, use_checkpoints=False,
                                                              priors=dict(DEFAULT_KINEMATIC_PRIORS), auto_safe_lift=False)),
        "roboteach": lambda it, i: (it["synonym_tr"], dict(use_multiview=True, use_ontology=True, use_checkpoints=True,
                                                           priors=cal[it["id"]]["priors"], auto_safe_lift=True,
                                                           rules=cal[it["id"]]["rules"])),
        "roboteach_default": lambda it, i: (it["synonym_tr"], dict(use_multiview=True, use_ontology=True, use_checkpoints=True,
                                                                   priors=dict(DEFAULT_KINEMATIC_PRIORS), auto_safe_lift=True)),
    }
    return run_arms("e1_repetitions", arms, args, args.reps, {
        "purpose": "Independent repetitions of the main comparison on the same 180 scenes (LLM sampling is the only change).",
        "planner_model": os.getenv("OPENAI_MODEL", "gpt-6-luna"),
        "planner_settings": "reasoning_effort=low, max_completion_tokens=1200 (+250 per retry); temperature not accepted by the model",
        "roboteach_default": "RoboTeach without saved calibration (default priors, no rules) for the calibration contribution",
    })


# ---------------------------------------------------------------------------
# E2  W2: from 'four cameras' to 'RoboTeach without task parsing', one factor at a time
# ---------------------------------------------------------------------------
def exp_w2(args):
    cal = _calibrated_settings()
    base = dict(use_multiview=True, use_ontology=False, use_checkpoints=False)
    arms = {
        "a_paraphrase": lambda it, i: (it["synonym_tr"], dict(base, priors=dict(DEFAULT_KINEMATIC_PRIORS), auto_safe_lift=False)),
        "b_paraphrase_lift_priors": lambda it, i: (it["synonym_tr"], dict(base, priors=cal[it["id"]]["priors"], auto_safe_lift=True)),
        "c_plus_learned_rules": lambda it, i: (it["synonym_tr"], dict(base, priors=cal[it["id"]]["priors"], auto_safe_lift=True,
                                                                      rules=cal[it["id"]]["rules"])),
    }
    return run_arms("e2_w2_decomposition", arms, args, 1, {
        "purpose": "Explains the gap between 'four cameras' (Table 3) and 'RoboTeach without task parsing' (Table 4).",
        "steps": "four_cameras (E1) -> a: paraphrased command -> b: + safe lift and calibrated priors -> c: + learned rules (= Table 4 row)",
    })


# ---------------------------------------------------------------------------
# E3  fair baseline: four cameras + written success conditions
# ---------------------------------------------------------------------------
def exp_fair(args):
    arms = {
        "four_cameras_conditions": lambda it, i: (it["command_tr"], dict(use_multiview=True, use_ontology=False, use_checkpoints=False,
                                                                         priors=dict(DEFAULT_KINEMATIC_PRIORS), auto_safe_lift=False,
                                                                         success_conditions=SUCCESS_CONDITIONS)),
        "four_cameras_conditions_lift": lambda it, i: (it["command_tr"], dict(use_multiview=True, use_ontology=False, use_checkpoints=False,
                                                                              priors=dict(DEFAULT_KINEMATIC_PRIORS), auto_safe_lift=True,
                                                                              success_conditions=SUCCESS_CONDITIONS)),
    }
    return run_arms("e3_fair_baseline", arms, args, args.reps, {
        "purpose": "Four cameras with the written success conditions of all six tasks (no task parsing), with and without safe lift.",
        "success_conditions": SUCCESS_CONDITIONS,
    })


# ---------------------------------------------------------------------------
# E4  rule-based planner without an LLM
# ---------------------------------------------------------------------------
def exp_nollm(args):
    base = dict(use_multiview=True, use_ontology=True, use_checkpoints=True, planner="rule",
                priors=dict(DEFAULT_KINEMATIC_PRIORS), auto_safe_lift=True)
    arms = {
        "rule_planner": lambda it, i: (it["synonym_tr"], dict(base)),
        "rule_planner_dr": lambda it, i: (it["synonym_tr"], dict(base, domain_randomization=True)),
        "rule_planner_no_lift": lambda it, i: (it["synonym_tr"], dict(base, auto_safe_lift=False)),
    }
    return run_arms("e4_rule_planner", arms, args, 1, {
        "purpose": "Devil's advocate: the parser output turned into code by fixed templates, no LLM.",
    })


# ---------------------------------------------------------------------------
# E5  verbal correction with embedding retrieval
# ---------------------------------------------------------------------------
def _embed(texts: list[str]) -> list[list[float]]:
    import httpx
    key = os.getenv("OPENAI_API_KEY", "").strip()
    r = httpx.post("https://api.openai.com/v1/embeddings", timeout=60.0,
                   headers={"Authorization": f"Bearer {key}"},
                   json={"model": os.getenv("EMBED_MODEL", "text-embedding-3-small"), "input": texts})
    r.raise_for_status()
    return [d["embedding"] for d in r.json()["data"]]


def _cos(a, b):
    return sum(x * y for x, y in zip(a, b)) / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


def _verbal_calibration(t_idx: int, item: dict, judge_model: str, iters: int) -> dict:
    """Collects free-text correction tips for one task (as in the original verbal arm)."""
    from evaluation.vlm_scorer import VLMScorer
    cmd = item["command_tr"]
    env = RoboTeachEnv(headless=True, seed=500, include_container=True, include_obstacle=False)
    camera = SimCamera(headless=True, physics_client_id=env.client)
    loc = VisionLocator(camera, env.object_dimensions)
    skills = RobotSkills(env.robot_id, env.objects, loc, control_mode="pd", realtime=False, physics_client_id=env.client)
    cap = CaP(skills, physics_client_id=env.client)
    planner = ProgPrompt()
    scorer = VLMScorer(camera, model=judge_model)
    ont = CanonicalTaskOntology(llm_client=None)
    spec = ont.parse(cmd)
    tips: list[str] = []
    try:
        for it in range(1, iters + 1):
            env.reset()
            env.randomize(spec.to_scene_config(), seed=4000 + t_idx * 100 + it)
            skills.home()
            skills.configure_params(dict(DEFAULT_KINEMATIC_PRIORS, auto_safe_lift=False))
            loc.clear_cache()
            objs, desc, _ = collect_scene(loc)
            plan = planner.plan(task=cmd, scene_description=desc, objects=objs,
                                extra_instructions=tips[-3:] or None, kinematic_priors=DEFAULT_KINEMATIC_PRIORS)
            if plan:
                cap.execute(plan, scorer=None, enable_step_integrity=False)
            skills.home()
            loc.clear_cache()
            vlm = scorer.evaluate(cmd, perceived_details=loc.locate_all_detailed(), prefer_multimodal=True, allow_pointcloud_fallback=False)
            if vlm.get("success") and vlm.get("score", 0.0) >= 0.8:
                break
            if vlm.get("instruction"):
                tips.append(vlm["instruction"])
    finally:
        env.close()
    return {"task": cmd, "tips": tips[-3:], "iterations": it}


def exp_verbal_emb(args):
    payload = _load("e5_verbal_embedding")
    memory = payload.setdefault("verbal_memory", {})
    for t_idx, item in enumerate(BENCHMARK_TASKS):
        if item["id"] not in memory:
            print(f"[e5] verbal calibration {item['id']}", flush=True)
            memory[item["id"]] = _verbal_calibration(t_idx, item, args.judge_model, args.calib_iters)
            _save("e5_verbal_embedding", payload)
    keys = list(memory.keys())
    if "embeddings" not in payload:
        stored = _embed([memory[k]["task"] for k in keys])
        queries = _embed([it["synonym_tr"] for it in BENCHMARK_TASKS])
        payload["embeddings"] = {"stored": dict(zip(keys, stored)), "queries": dict(zip([it["id"] for it in BENCHMARK_TASKS], queries))}
    routing = {}
    for it in BENCHMARK_TASKS:
        q = payload["embeddings"]["queries"][it["id"]]
        sims = {k: _cos(q, v) for k, v in payload["embeddings"]["stored"].items()}
        best = max(sims, key=sims.get)
        routing[it["id"]] = {"retrieved": best, "similarity": round(sims[best], 4), "correct": best == it["id"]}
    payload["routing"] = routing
    _save("e5_verbal_embedding", payload)
    print("[e5] retrieval:", {k: (v["retrieved"] == k, v["similarity"]) for k, v in routing.items()}, flush=True)

    def make(it, i):
        tips = memory[routing[it["id"]]["retrieved"]]["tips"] or None
        return it["synonym_tr"], dict(use_multiview=True, use_ontology=False, use_checkpoints=False,
                                      priors=dict(DEFAULT_KINEMATIC_PRIORS), auto_safe_lift=False, rules=tips)

    out = run_arms("e5_verbal_embedding", {"verbal_embedding": make}, args, args.reps, {
        "purpose": "Verbal correction whose saved tips are found by embedding similarity instead of LLM-written task names.",
        "judge_model": args.judge_model,
        "embedding_model": os.getenv("EMBED_MODEL", "text-embedding-3-small"),
    })
    return out


# ---------------------------------------------------------------------------
# E6  redesigned calibration: parameter search judged by gpt-6-luna, several scenes per candidate
# ---------------------------------------------------------------------------
SEARCH_SPACE = {
    "STACK_ORDERED": {"transit_z": [0.56, 0.64, 0.72], "release_margin_z": [0.052, 0.064, 0.075]},
    "OBSTACLE_CLEARANCE": {"transit_z": [0.56, 0.64, 0.72], "release_margin_z": [0.052, 0.064, 0.075]},
    "UNSTACK_SWAP": {"transit_z": [0.56, 0.64, 0.72], "release_margin_z": [0.052, 0.064, 0.075]},
    "ALIGN_ROW": {"transit_z": [0.56, 0.64, 0.72], "row_spacing": [0.055, 0.062, 0.075]},
    "DIAGONAL_PAIR": {"transit_z": [0.56, 0.64, 0.72], "diagonal_delta": [0.050, 0.062, 0.080]},
    "PLACE_INSIDE": {"transit_z": [0.56, 0.64, 0.72], "release_margin_z": [0.052, 0.064, 0.075]},
}


def _calib2_task(t_idx: int, item: dict, judge_model: str, scenes_per_candidate: int) -> dict:
    """Grid search over two motion settings; each candidate is judged on several scenes; no text rules."""
    import itertools
    from evaluation.vlm_scorer import VLMScorer
    env = RoboTeachEnv(headless=True, seed=500, include_container=True, include_obstacle=False)
    camera = SimCamera(headless=True, physics_client_id=env.client)
    loc = VisionLocator(camera, env.object_dimensions)
    skills = RobotSkills(env.robot_id, env.objects, loc, control_mode="pd", realtime=False, physics_client_id=env.client)
    cap = CaP(skills, physics_client_id=env.client)
    planner = ProgPrompt()
    scorer = VLMScorer(camera, model=judge_model)
    ont = CanonicalTaskOntology(llm_client=None)
    spec = ont.parse(item["command_tr"])
    space = SEARCH_SPACE[spec.canonical_type]
    names = list(space.keys())
    candidates = []
    try:
        for values in itertools.product(*[space[n] for n in names]):
            priors = dict(DEFAULT_KINEMATIC_PRIORS)
            priors.update(dict(zip(names, values)))
            priors["auto_safe_lift"] = False
            judged, oracle_ok, errors = 0, 0, 0
            for s in range(scenes_per_candidate):
                env.reset()
                env.randomize(spec.to_scene_config(), seed=6000 + t_idx * 100 + s)
                skills.home()
                skills.configure_params(priors)
                for cp in ont.decompose_checkpoints(spec):
                    loc.clear_cache()
                    objs, desc, _ = collect_scene(loc)
                    plan = planner.plan(task=cp, scene_description=desc, objects=objs, kinematic_priors=priors,
                                        canonical_type=spec.canonical_type,
                                        task_spec=spec if len(ont.decompose_checkpoints(spec)) == 1 else None)
                    if not plan or not cap.execute(plan, scorer=None, enable_step_integrity=False):
                        skills.home()
                        break
                    skills.home()
                loc.clear_cache()
                vlm = scorer.evaluate(item["command_tr"], perceived_details=loc.locate_all_detailed(),
                                      prefer_multimodal=True, allow_pointcloud_fallback=False)
                gt = GroundTruthOracle(env).evaluate(spec)
                if vlm.get("evaluation_error"):
                    errors += 1
                elif vlm.get("success"):
                    judged += 1
                oracle_ok += int(bool(gt["success"]))
            candidates.append({"settings": dict(zip(names, values)), "judged_success": judged,
                               "oracle_success": oracle_ok, "judge_errors": errors})
            print(f"  [e6] {item['id']} {dict(zip(names, values))} judge {judged}/{scenes_per_candidate} oracle {oracle_ok}", flush=True)
    finally:
        env.close()

    def dist(c):
        return sum(abs(c["settings"][n] - DEFAULT_KINEMATIC_PRIORS[n]) for n in names)

    best = max(candidates, key=lambda c: (c["judged_success"], -dist(c)))
    best_oracle = max(candidates, key=lambda c: (c["oracle_success"], -dist(c)))
    final = dict(DEFAULT_KINEMATIC_PRIORS)
    final.update(best["settings"])
    return {"family": spec.canonical_type, "candidates": candidates, "chosen": best["settings"],
            "chosen_by_oracle": best_oracle["settings"], "final_priors": final}


def exp_calib2(args):
    payload = _load("e6_calibration_v2")
    calib = payload.setdefault("calibration", {})
    for t_idx, item in enumerate(BENCHMARK_TASKS):
        if item["id"] not in calib:
            print(f"[e6] parameter search {item['id']}", flush=True)
            calib[item["id"]] = _calib2_task(t_idx, item, args.judge_model, args.scenes_per_candidate)
            _save("e6_calibration_v2", payload)
    base = dict(use_multiview=True, use_ontology=True, use_checkpoints=True, auto_safe_lift=False)
    arms = {
        "default_no_lift": lambda it, i: (it["synonym_tr"], dict(base, priors=dict(DEFAULT_KINEMATIC_PRIORS))),
        "searched_no_lift": lambda it, i: (it["synonym_tr"], dict(base, priors=calib[it["id"]]["final_priors"])),
        "oracle_searched_no_lift": lambda it, i: (it["synonym_tr"], dict(base, priors=dict(DEFAULT_KINEMATIC_PRIORS,
                                                                                            **calib[it["id"]]["chosen_by_oracle"]))),
    }
    out = run_arms("e6_calibration_v2", arms, args, args.reps, {
        "purpose": "Redesigned calibration: 3x3 grid over two motion settings per task family, each candidate judged on "
                   "several scenes by the stronger judge; no free-text rules; evaluated with safe lift disabled.",
        "judge_model": args.judge_model,
        "scenes_per_candidate": args.scenes_per_candidate,
        "search_space": SEARCH_SPACE,
        "calibration_seeds": "6000 + 100 * t_idx + s (disjoint from evaluation seeds 3000 + ...)",
        "oracle_searched_no_lift": "upper bound: the candidate chosen by the simulator ground truth instead of the judge",
        "default_no_lift": "also the 'four cameras + the same task instructions' baseline asked for by reviewer 2 (M1)",
    })
    return out


# ---------------------------------------------------------------------------
# E7  sensitivity: realistic friction (0.3-0.6); final poses allow re-scoring with stricter thresholds
# ---------------------------------------------------------------------------
REALISTIC_FRICTION = {"low": 0.3, "high": 0.6}


def exp_sensitivity(args):
    cal = _calibrated_settings()
    arms = {
        "four_cameras_lowfric": lambda it, i: (it["command_tr"], dict(use_multiview=True, use_ontology=False, use_checkpoints=False,
                                                                      priors=dict(DEFAULT_KINEMATIC_PRIORS), auto_safe_lift=False,
                                                                      friction=REALISTIC_FRICTION)),
        "roboteach_lowfric": lambda it, i: (it["synonym_tr"], dict(use_multiview=True, use_ontology=True, use_checkpoints=True,
                                                                   priors=cal[it["id"]]["priors"], auto_safe_lift=True,
                                                                   rules=cal[it["id"]]["rules"], friction=REALISTIC_FRICTION)),
    }
    return run_arms("e7_sensitivity", arms, args, 1, {
        "purpose": "Reviewer 2 M5: cube and table friction drawn from 0.3-0.6 per seed; final poses stored for stricter thresholds.",
        "friction": REALISTIC_FRICTION,
    })


def exp_sensitivity_rule(args):
    base = dict(use_multiview=True, use_ontology=True, use_checkpoints=True, planner="rule",
                priors=dict(DEFAULT_KINEMATIC_PRIORS), auto_safe_lift=True)
    arms = {"rule_planner_lowfric": lambda it, i: (it["synonym_tr"], dict(base, friction=REALISTIC_FRICTION)),
            "rule_planner_nominal": lambda it, i: (it["synonym_tr"], dict(base))}
    return run_arms("e7b_sensitivity_rule", arms, args, 1, {"purpose": "Same as E7 for the LLM-free planner (no API).",
                                                             "friction": REALISTIC_FRICTION})


# ---------------------------------------------------------------------------
# E8  judge audit: two judges, with and without detected positions, failure-type confusion matrix
# ---------------------------------------------------------------------------
def _judge_worker(cfg: dict) -> list[dict]:
    from evaluation.vlm_scorer import VLMScorer
    item, t_idx, arm = cfg["item"], cfg["t_idx"], cfg["arm"]
    cal = cfg["cal"]
    env = RoboTeachEnv(headless=True, seed=500, include_container=True, include_obstacle=False)
    camera = SimCamera(headless=True, physics_client_id=env.client)
    loc = VisionLocator(camera, env.object_dimensions)
    skills = RobotSkills(env.robot_id, env.objects, loc, control_mode="pd", realtime=False, physics_client_id=env.client)
    cap = CaP(skills, physics_client_id=env.client)
    planner = ProgPrompt()
    ont = CanonicalTaskOntology(llm_client=None)
    oracle = GroundTruthOracle(env)
    judges = {m: VLMScorer(camera, model=m) for m in cfg["judges"]}
    spec = ont.parse(item["command_tr"])
    use_ont = arm == "roboteach"
    cmd = item["synonym_tr"] if use_ont else item["command_tr"]
    eval_spec = ont.parse(cmd)
    priors = dict(cal["priors"]) if use_ont else dict(DEFAULT_KINEMATIC_PRIORS)
    priors["auto_safe_lift"] = use_ont
    checkpoints = ont.decompose_checkpoints(eval_spec) if use_ont else [cmd]
    out = []
    try:
        for seed in cfg["seeds"]:
            env.reset()
            env.randomize(spec.to_scene_config(), seed=seed)
            skills.home()
            skills.configure_params(priors)
            for cp in checkpoints:
                loc.clear_cache()
                objs, desc, _ = collect_scene(loc)
                plan = planner.plan(task=cp, scene_description=desc, objects=objs, kinematic_priors=priors,
                                    extra_instructions=cal["rules"] if use_ont else None,
                                    canonical_type=eval_spec.canonical_type if use_ont else None,
                                    task_spec=eval_spec if (use_ont and len(checkpoints) == 1) else None)
                if not plan or not cap.execute(plan, scorer=None, enable_step_integrity=False):
                    skills.home()
                    break
                skills.home()
            gt = oracle.evaluate(spec)
            loc.clear_cache()
            det = loc.locate_all_detailed()
            rec = {"task": item["id"], "arm": arm, "seed": seed, "oracle_success": bool(gt["success"]),
                   "oracle_code": gt.get("failure_code"), "judges": {}}
            for m, sc in judges.items():
                for mode, d in (("with_positions", det), ("image_only", None)):
                    t0 = time.time()
                    v = sc.evaluate(item["command_tr"], perceived_details=d, prefer_multimodal=True, allow_pointcloud_fallback=False)
                    rec["judges"][f"{m}|{mode}"] = {"success": bool(v.get("success")), "code": v.get("failure_code"),
                                                    "error": bool(v.get("evaluation_error")), "latency_s": round(time.time() - t0, 2)}
            out.append(rec)
    finally:
        env.close()
    return out


def exp_judge_audit(args):
    payload = _load("e8_judge_audit")
    done = {(r["task"], r["arm"]) for r in payload.get("records", [])}
    cal = _calibrated_settings()
    judges = ["gpt-4.1", "gpt-6-luna"]
    cfgs = []
    for t_idx, item in enumerate(BENCHMARK_TASKS):
        for arm in ("four_cameras", "roboteach"):
            if (item["id"], arm) in done:
                continue
            seeds = [7000 + t_idx * 100 + k + (0 if arm == "four_cameras" else 50) for k in range(args.audit_per_cell)]
            cfgs.append({"item": item, "t_idx": t_idx, "arm": arm, "seeds": seeds, "cal": cal[item["id"]], "judges": judges})
    payload["protocol"] = {"purpose": "Reviewer 1 4.6 / Reviewer 2 M7: both judges with and without detected positions, "
                                      "failure-type agreement with the simulator; new scenes (7000 + ...).",
                           "judges": judges, "per_cell": args.audit_per_cell}
    ctx = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(max_workers=max(1, args.workers), mp_context=ctx) as pool:
        for cfg, recs in zip(cfgs, pool.map(_judge_worker, cfgs)):
            payload.setdefault("records", []).extend(recs)
            _save("e8_judge_audit", payload)
            print(f"[e8] {cfg['item']['id']:<22} {cfg['arm']:<13} {sum(r['oracle_success'] for r in recs)}/{len(recs)} oracle successes", flush=True)
    return payload


EXPERIMENTS = {
    "reps": exp_reps,
    "w2": exp_w2,
    "fair": exp_fair,
    "nollm": exp_nollm,
    "verbal_emb": exp_verbal_emb,
    "calib2": exp_calib2,
    "sensitivity": exp_sensitivity,
    "sensitivity_rule": exp_sensitivity_rule,
    "judge_audit": exp_judge_audit,
}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--exp", required=True, choices=list(EXPERIMENTS) + ["all"])
    ap.add_argument("--trials", type=int, default=30)
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--tasks", type=str, default="", help="comma-separated task ids (default: all six)")
    ap.add_argument("--arms", type=str, default="", help="comma-separated arm names (default: all arms of the experiment)")
    ap.add_argument("--judge-model", type=str, default="gpt-6-luna")
    ap.add_argument("--calib-iters", type=int, default=5)
    ap.add_argument("--scenes-per-candidate", type=int, default=3)
    ap.add_argument("--seed-start", type=int, default=0, help="evaluate seeds start..start+trials-1 (for splitting a cell)")
    ap.add_argument("--audit-per-cell", type=int, default=10, help="judge audit: scenes per task and arm (2 arms x 6 tasks)")
    args = ap.parse_args()
    global SEED_START
    SEED_START = args.seed_start

    needs_api = args.exp not in ("nollm", "sensitivity_rule")
    if needs_api and not (os.getenv("OPENAI_API_KEY") or "").strip():
        raise SystemExit("OPENAI_API_KEY missing in .env")
    order = [e for e in EXPERIMENTS if e != "sensitivity_rule"] if args.exp == "all" else [args.exp]
    for name in order:
        print(f"===== {name} =====", flush=True)
        EXPERIMENTS[name](args)


if __name__ == "__main__":
    main()
