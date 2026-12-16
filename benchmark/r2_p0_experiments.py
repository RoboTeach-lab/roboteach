"""Round-2 P0 revision experiments (M2/D.1, D.2, M7/D.5, M9).

Resumable per (experiment, arm, task, rep) cell under benchmark/results/revision/.
Subcommands:
  --exp factorial     : 2x2 missing cell (four_cameras_lift, 3 reps) + parser sub-component isolation
  --exp ablation_dr   : 3-rep no_side_cameras + 3-rep DR (RT & 4cam) + reps 2-3 low-friction (RT & 4cam)
  --exp vlm_aligned   : 120-scene oracle-aligned VLM audit (gpt-4.1, gpt-6-luna, Groq qwen3.8-27b, perceived_3d_geom)
  --exp calib_aligned : 3x3 grid search & 3-rep eval with aligned VLM judge + perceived_3d_geom + oracle
"""
import argparse
import itertools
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

from benchmark.ablation_suite import BENCHMARK_TASKS, collect_scene  # noqa: E402
from benchmark import revision_experiments as R  # noqa: E402
from calibration.memory import DEFAULT_KINEMATIC_PRIORS  # noqa: E402
from calibration.ontology import CanonicalTaskOntology  # noqa: E402
from evaluation.oracle import GroundTruthOracle  # noqa: E402
from evaluation.vlm_scorer import VLMScorer  # noqa: E402
from perception.vision_locator import VisionLocator  # noqa: E402
from planner.cap import CaP  # noqa: E402
from planner.progprompt import ProgPrompt  # noqa: E402
from simulation.camera import SimCamera  # noqa: E402
from simulation.env import RoboTeachEnv  # noqa: E402
from skills.primitives import RobotSkills  # noqa: E402


# ---------------------------------------------------------------------------
# Deterministic geometric verifier using ONLY 4-camera perceived 3D positions
# (never accesses ground-truth simulator poses; answers M7)
# ---------------------------------------------------------------------------
def evaluate_perceived_3d(spec, perceived_details: dict) -> dict:
    """Applies oracle.py geometric thresholds directly to 4-camera perceived centers."""
    def pos(name):
        info = perceived_details.get(name)
        return list(info["position"]) if info and "position" in info else None

    for c in ("red_cube", "blue_cube", "green_cube", "yellow_cube"):
        p_c = pos(c)
        if p_c is not None and (p_c[2] < 0.36 or abs(p_c[0]) > 0.58 or abs(p_c[1]) > 0.58):
            return {"success": False, "code": "F_COLLISION", "reason": f"{c} out of table bounds"}

    fam = spec.canonical_type
    if fam in ("STACK_ORDERED", "UNSTACK_SWAP", "OBSTACLE_CLEARANCE"):
        ordered = spec.ordered_objects
        if len(ordered) < 2:
            return {"success": False, "code": "F_ORDER", "reason": "insufficient order"}
        ps = [pos(c) for c in ordered]
        if any(x is None for x in ps):
            return {"success": False, "code": "F_OCCLUSION_STALE", "reason": "missing perceived cube"}
        if ps[0][2] > 0.475:
            return {"success": False, "code": "F_ORDER", "reason": f"base {ordered[0]} z={ps[0][2]:.3f}"}
        for lo, up in zip(ps[:-1], ps[1:]):
            dz = up[2] - lo[2]
            xy = math.hypot(up[0] - lo[0], up[1] - lo[1])
            if dz < 0.036:
                return {"success": False, "code": "F_Z_DROP" if xy < 0.05 else "F_XY_ALIGN", "reason": f"dz={dz:.3f}"}
            if xy > 0.032:
                return {"success": False, "code": "F_XY_ALIGN", "reason": f"xy={xy:.3f}"}
        return {"success": True, "code": "None", "reason": "perceived stack ok"}

    if fam == "ALIGN_ROW":
        ps = [pos(c) for c in spec.ordered_objects]
        if any(x is None for x in ps):
            return {"success": False, "code": "F_OCCLUSION_STALE", "reason": "missing cube"}
        for c, p_c in zip(spec.ordered_objects, ps):
            if abs(p_c[2] - 0.445) > 0.025:
                return {"success": False, "code": "F_Z_DROP", "reason": f"{c} not flat"}
        xs = [x[0] for x in ps]
        ys = [x[1] for x in ps]
        sx, sy = max(xs) - min(xs), max(ys) - min(ys)
        spread = min(sx, sy)
        main = sorted(ys if sy >= sx else xs)
        gaps = [main[i + 1] - main[i] for i in range(len(main) - 1)]
        if spread <= 0.032 and all(0.046 <= g <= 0.095 for g in gaps):
            return {"success": True, "code": "None", "reason": "perceived row ok"}
        return {"success": False, "code": "F_XY_ALIGN", "reason": f"spread={spread:.3f} gaps={[round(g,3) for g in gaps]}"}

    if fam == "DIAGONAL_PAIR":
        for mov, ref in spec.relational_pairs:
            mp, rp = pos(mov), pos(ref)
            if mp is None or rp is None:
                return {"success": False, "code": "F_OCCLUSION_STALE", "reason": "missing pair cube"}
            dx, dy = abs(mp[0] - rp[0]), abs(mp[1] - rp[1])
            on_t = abs(mp[2] - 0.445) < 0.025 and abs(rp[2] - 0.445) < 0.025
            if not (on_t and 0.035 <= dx <= 0.115 and 0.035 <= dy <= 0.115):
                return {"success": False, "code": "F_XY_ALIGN", "reason": f"dx={dx:.3f},dy={dy:.3f}"}
        return {"success": True, "code": "None", "reason": "perceived diag ok"}

    if fam == "PLACE_INSIDE":
        bp = pos(spec.target_container or "brown_box")
        if bp is None:
            return {"success": False, "code": "F_CONTAINER_RIM", "reason": "box missing"}
        for c in spec.ordered_objects:
            cp = pos(c)
            if cp is None:
                return {"success": False, "code": "F_CONTAINER_RIM", "reason": f"{c} missing"}
            if not (abs(cp[0] - bp[0]) <= 0.068 and abs(cp[1] - bp[1]) <= 0.068 and 0.425 <= cp[2] <= 0.515):
                return {"success": False, "code": "F_CONTAINER_RIM", "reason": f"{c} outside box"}
        return {"success": True, "code": "None", "reason": "perceived box ok"}

    return {"success": False, "code": "F_XY_ALIGN", "reason": "unknown family"}


# ---------------------------------------------------------------------------
# Custom worker supporting parser sub-component isolation (label_only vs geom_no_swap)
# ---------------------------------------------------------------------------
def _subcomp_worker(cfg: dict) -> dict:
    seeds = cfg["seeds"]
    cmd = cfg["cmd"]
    mode = cfg["subcomp_mode"]  # "label_only" | "geom_no_swap"
    priors = dict(DEFAULT_KINEMATIC_PRIORS, auto_safe_lift=True)

    env = RoboTeachEnv(headless=True, seed=500, include_container=True, include_obstacle=False)
    camera = SimCamera(headless=True, physics_client_id=env.client)
    loc = VisionLocator(camera, env.object_dimensions)
    skills = RobotSkills(env.robot_id, env.objects, loc, control_mode="pd", realtime=False, physics_client_id=env.client)
    ont = CanonicalTaskOntology(llm_client=None)
    oracle = GroundTruthOracle(env)
    planner = ProgPrompt()
    cap = CaP(skills, physics_client_id=env.client)
    monitor = R.WallContactMonitor(env)
    monitor.install()

    spec = ont.parse(cfg["canonical_cmd"])
    eval_spec = ont.parse(cmd)
    scene_cfg = spec.to_scene_config()

    records = []
    try:
        for seed in seeds:
            t0 = time.time()
            env.reset()
            env.randomize(scene_cfg, seed=seed, domain_randomization=False)
            skills.home()
            skills.configure_params(priors)
            monitor.reset()
            loc.clear_cache()
            objs, desc, _ = collect_scene(loc)
            counts = {"plans": 1, "empty_plans": 0, "ast_rejected": 0, "runtime_errors": 0}
            ok_all, fail_code = True, "None"

            if mode == "label_only":
                plan = planner.plan(
                    task=cmd, scene_description=desc, objects=objs, kinematic_priors=priors,
                    canonical_type=eval_spec.canonical_type, task_spec=None,
                )
            else:  # geom_no_swap: gives task_spec placement instructions, NO 2-step Swap decomposition
                plan = planner.plan(
                    task=cmd, scene_description=desc, objects=objs, kinematic_priors=priors,
                    canonical_type=eval_spec.canonical_type, task_spec=eval_spec,
                )

            if not plan:
                counts["empty_plans"] += 1
                ok_all, fail_code = False, "F_EXEC_SYNTAX"
                skills.home()
            elif not cap.execute(plan, scorer=None, enable_step_integrity=False):
                err = cap.last_error or ""
                if err.startswith(("SyntaxError", "Disallowed", "Empty plan")) or "not allowed" in err:
                    counts["ast_rejected"] += 1
                else:
                    counts["runtime_errors"] += 1
                ok_all, fail_code = False, cap.last_failure_code or "F_EXEC_SYNTAX"
                skills.home()
            else:
                skills.home()

            gt = oracle.evaluate(spec)
            success = bool(ok_all and gt["success"])
            if not success and fail_code == "None":
                fail_code = gt.get("failure_code", "F_XY_ALIGN")
            records.append({
                "seed": seed, "success": success, "score": float(gt["score"]), "failure_code": fail_code,
                "wall_contact_robot_steps": monitor.robot_hits, "wall_contact_cube_steps": monitor.cube_hits,
                "trial_time_s": round(time.time() - t0, 2), "final_poses": R._final_poses(env), **counts,
            })
    finally:
        env.close()
    stats = planner.client.get_stats() if hasattr(planner.client, "get_stats") else {}
    return {"records": records, "llm_stats": stats, "model": planner.model}


def exp_factorial(args):
    # 1) Missing 2x2 cell: four_cameras_lift (3 reps, exact same commands & default priors, safe lift ON, no parsing)
    arms_2x2 = {
        "four_cameras_lift": lambda it, i: (
            it["command_tr"],
            dict(use_multiview=True, use_ontology=False, use_checkpoints=False,
                 priors=dict(DEFAULT_KINEMATIC_PRIORS), auto_safe_lift=True),
        ),
    }
    R.run_arms("r2_factorial_2x2", arms_2x2, args, args.reps, {
        "purpose": "M2/D.1: Completes exact 2x2 factorial (Parsing OFF/ON x Safe Lift OFF/ON) with default priors and no calibration.",
        "paired_cells": {
            "00": "e1_repetitions/four_cameras",
            "01": "r2_factorial_2x2/four_cameras_lift",
            "10": "e6_calibration_v2/default_no_lift",
            "11": "e1_repetitions/roboteach_default",
        },
    })

    # 2) Parser sub-component isolation: label_only vs geom_no_swap (1 rep each)
    payload = R._load("r2_parser_subcomponents")
    payload["protocol"] = {
        "purpose": "M2: Isolates task label alone vs geometric placement instructions without Swap 2-step split (safe lift ON, default priors).",
    }
    res = payload.setdefault("results", {})
    ctx = multiprocessing.get_context("spawn")
    for mode in ("label_only", "geom_no_swap"):
        for t_idx, item in enumerate(BENCHMARK_TASKS):
            tid = item["id"]
            if tid in res.get(mode, {}).get("rep1", {}):
                continue
            seeds = R._seeds(t_idx, args.trials)
            chunks = [seeds[i::args.workers] for i in range(args.workers) if seeds[i::args.workers]]
            t0 = time.time()
            with ProcessPoolExecutor(max_workers=len(chunks), mp_context=ctx) as pool:
                parts = list(pool.map(_subcomp_worker, [
                    {"seeds": ch, "cmd": item["synonym_tr"], "canonical_cmd": item["command_tr"], "subcomp_mode": mode}
                    for ch in chunks
                ]))
            by_seed = {r["seed"]: r for p_res in parts for r in p_res["records"]}
            recs = [by_seed[s] for s in seeds]
            succ = sum(r["success"] for r in recs)
            from evaluation.stats import wilson_ci
            cell = {
                "success": succ, "trials": len(recs), "ci95_pct": list(wilson_ci(succ, len(recs))),
                "records": recs, "elapsed_s": round(time.time() - t0, 1),
                "llm_calls": sum(p_res["llm_stats"].get("call_count", 0) for p_res in parts),
                "prompt_tokens": sum(p_res["llm_stats"].get("prompt_tokens", 0) for p_res in parts),
                "completion_tokens": sum(p_res["llm_stats"].get("completion_tokens", 0) for p_res in parts),
            }
            res.setdefault(mode, {}).setdefault("rep1", {})[tid] = cell
            R._save("r2_parser_subcomponents", payload)
            print(f"[r2_subcomp] {tid:<22} {mode:<16} {succ:>2}/{len(recs)} ({cell['elapsed_s']:.0f}s)", flush=True)


def exp_ablation_dr(args):
    cal = R._calibrated_settings()
    arms = {
        "no_side_cameras": lambda it, i: (
            it["synonym_tr"],
            dict(use_multiview=False, use_ontology=True, use_checkpoints=True,
                 priors=cal[it["id"]]["priors"], auto_safe_lift=True, rules=cal[it["id"]]["rules"]),
        ),
        "roboteach_dr": lambda it, i: (
            it["synonym_tr"],
            dict(use_multiview=True, use_ontology=True, use_checkpoints=True,
                 priors=cal[it["id"]]["priors"], auto_safe_lift=True, rules=cal[it["id"]]["rules"],
                 domain_randomization=True),
        ),
        "four_cameras_dr": lambda it, i: (
            it["command_tr"],
            dict(use_multiview=True, use_ontology=False, use_checkpoints=False,
                 priors=dict(DEFAULT_KINEMATIC_PRIORS), auto_safe_lift=False,
                 domain_randomization=True),
        ),
    }
    R.run_arms("r2_ablation_and_dr", arms, args, args.reps, {
        "purpose": "D.2/M9: Final-system 3-rep ablation (no_side_cameras) and 3-rep domain randomization (RoboTeach & four_cameras).",
    })

    # Extend e7_sensitivity (low friction 0.3-0.6) from 1 rep to 3 reps (reuses existing rep1!)
    arms_lf = {
        "four_cameras_lowfric": lambda it, i: (
            it["command_tr"],
            dict(use_multiview=True, use_ontology=False, use_checkpoints=False,
                 priors=dict(DEFAULT_KINEMATIC_PRIORS), auto_safe_lift=False,
                 friction=R.REALISTIC_FRICTION),
        ),
        "roboteach_lowfric": lambda it, i: (
            it["synonym_tr"],
            dict(use_multiview=True, use_ontology=True, use_checkpoints=True,
                 priors=cal[it["id"]]["priors"], auto_safe_lift=True, rules=cal[it["id"]]["rules"],
                 friction=R.REALISTIC_FRICTION),
        ),
    }
    R.run_arms("e7_sensitivity", arms_lf, args, args.reps, {
        "purpose": "D.2/M9: 3 independent repetitions of realistic low friction (0.3-0.6) on final RoboTeach & four_cameras.",
        "friction": R.REALISTIC_FRICTION,
    })


# ---------------------------------------------------------------------------
# M7 / D.5: Oracle-aligned VLM evaluator audit + perceived-3D geometric verifier
#           + cross-provider Groq Qwen3.8-27B (stratified 60 scenes)
# ---------------------------------------------------------------------------
def _aligned_judge_worker(cfg: dict) -> list[dict]:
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
    judges = {m: VLMScorer(camera, model=m, min_groq_interval_s=0.0) for m in ("gpt-4.1", "gpt-6-luna")}
    spec = ont.parse(item["command_tr"])
    use_ont = arm == "roboteach"
    cmd = item["synonym_tr"] if use_ont else item["command_tr"]
    eval_spec = ont.parse(cmd)
    priors = dict(cal["priors"]) if use_ont else dict(DEFAULT_KINEMATIC_PRIORS)
    priors["auto_safe_lift"] = use_ont
    checkpoints = ont.decompose_checkpoints(eval_spec) if use_ont else [cmd]

    out = []
    try:
        for idx_s, seed in enumerate(cfg["seeds"]):
            env.reset()
            env.randomize(spec.to_scene_config(), seed=seed)
            skills.home()
            skills.configure_params(priors)
            for cp in checkpoints:
                loc.clear_cache()
                objs, desc, _ = collect_scene(loc)
                plan = planner.plan(
                    task=cp, scene_description=desc, objects=objs, kinematic_priors=priors,
                    extra_instructions=cal["rules"] if use_ont else None,
                    canonical_type=eval_spec.canonical_type if use_ont else None,
                    task_spec=eval_spec if (use_ont and len(checkpoints) == 1) else None,
                )
                if not plan or not cap.execute(plan, scorer=None, enable_step_integrity=False):
                    skills.home()
                    break
                skills.home()
            gt = oracle.evaluate(spec)
            loc.clear_cache()
            det = loc.locate_all_detailed()
            geom = evaluate_perceived_3d(spec, det)
            # Save multiview strip b64 ONLY for the first 5 seeds per cell (60 total) for sequential Groq Qwen evaluation
            strip_b64 = None
            if idx_s < 5:
                strip = camera.capture_multiview_strip_b64(save_dir=None)
                strip_b64 = strip["b64"]

            rec = {
                "task": item["id"], "arm": arm, "seed": seed,
                "oracle_success": bool(gt["success"]), "oracle_code": gt.get("failure_code"),
                "perceived_3d_geom": geom,
                "judges": {},
                "_strip_b64": strip_b64,
                "_perceived_det": {k: {"position": [round(float(x), 4) for x in v["position"]]} for k, v in det.items()} if idx_s < 5 else None,
                "_cmd": item["command_tr"],
            }
            for m, sc in judges.items():
                for mode, d in (("with_positions", det), ("image_only", None)):
                    t0 = time.time()
                    v = sc.evaluate(item["command_tr"], perceived_details=d, prefer_multimodal=True,
                                    allow_pointcloud_fallback=False, aligned_thresholds=True)
                    rec["judges"][f"{m}|{mode}"] = {
                        "success": bool(v.get("success")), "code": v.get("failure_code"),
                        "error": bool(v.get("evaluation_error")), "latency_s": round(time.time() - t0, 2),
                    }
            out.append(rec)
    finally:
        env.close()
    return out


def exp_vlm_aligned(args):
    payload = R._load("r2_vlm_aligned_audit")
    done = {(r["task"], r["arm"]) for r in payload.get("records", [])}
    cal = R._calibrated_settings()
    cfgs = []
    for t_idx, item in enumerate(BENCHMARK_TASKS):
        for arm in ("four_cameras", "roboteach"):
            if (item["id"], arm) in done:
                continue
            seeds = [7000 + t_idx * 100 + k + (0 if arm == "four_cameras" else 50) for k in range(10)]
            cfgs.append({"item": item, "t_idx": t_idx, "arm": arm, "seeds": seeds, "cal": cal[item["id"]]})
    payload["protocol"] = {
        "purpose": "M7/D.5: Oracle-aligned thresholds on 120 scenes (gpt-4.1, gpt-6-luna, perceived_3d_geom) + stratified 60 scenes on cross-provider open-weight Groq qwen/qwen3.8-27b.",
        "seeds": "7000 + 100*t_idx + k (+50 for roboteach)",
    }

    # Temporary in-memory strip cache for Groq Qwen evaluation on the exact same final states
    pending_qwen = []
    if cfgs:
        ctx = multiprocessing.get_context("spawn")
        with ProcessPoolExecutor(max_workers=min(args.workers, len(cfgs)), mp_context=ctx) as pool:
            for cfg, recs in zip(cfgs, pool.map(_aligned_judge_worker, cfgs)):
                for r in recs:
                    if r.get("_strip_b64"):
                        pending_qwen.append((r, r.pop("_strip_b64"), r.pop("_perceived_det"), r.pop("_cmd")))
                    else:
                        r.pop("_strip_b64", None); r.pop("_perceived_det", None); r.pop("_cmd", None)
                payload.setdefault("records", []).extend(recs)
                R._save("r2_vlm_aligned_audit", payload)
                print(f"[r2_vlm_aligned] {cfg['item']['id']:<22} {cfg['arm']:<13} oracle={sum(r['oracle_success'] for r in recs)}/{len(recs)}", flush=True)

    # Now sequentially run Groq qwen/qwen3.8-27b on the 60 stratified scenes (respects 8000 TPM cleanly!)
    if pending_qwen and os.getenv("GROQ_API_KEY", "").strip():
        class StaticStripCamera:
            def __init__(self):
                self.b64 = ""

            def capture_multiview_strip_b64(self, save_dir=None):
                return {"b64": self.b64, "mime": "image/jpeg"}

        scam = StaticStripCamera()
        qwen_sc = VLMScorer(scam, model="qwen/qwen3.8-27b", max_retries=3, min_groq_interval_s=9.5)
        print(f"[r2_vlm_aligned] Running cross-provider Groq qwen/qwen3.8-27b on {len(pending_qwen)} stratified scenes...", flush=True)
        for idx, (rec, b64, det, cmd) in enumerate(pending_qwen, 1):
            scam.b64 = b64
            t0 = time.time()
            v = qwen_sc.evaluate(cmd, perceived_details=det, prefer_multimodal=True,
                                 allow_pointcloud_fallback=False, aligned_thresholds=True)
            rec["judges"]["qwen/qwen3.8-27b|with_positions"] = {
                "success": bool(v.get("success")), "code": v.get("failure_code"),
                "error": bool(v.get("evaluation_error")), "latency_s": round(time.time() - t0, 2),
            }
            if idx % 10 == 0 or idx == len(pending_qwen):
                R._save("r2_vlm_aligned_audit", payload)
                print(f"  [qwen3.8-27b] {idx}/{len(pending_qwen)} done (err={v.get('evaluation_error')})", flush=True)
    return payload


# ---------------------------------------------------------------------------
# M7: Aligned-threshold calibration grid search (same executions judged by
#     aligned gpt-6-luna, perceived_3d_geom, and oracle simultaneously!)
# ---------------------------------------------------------------------------
def _calib_aligned_task(cfg: dict) -> dict:
    t_idx, item, n_scenes = cfg["t_idx"], cfg["item"], cfg["scenes_per_candidate"]
    env = RoboTeachEnv(headless=True, seed=500, include_container=True, include_obstacle=False)
    camera = SimCamera(headless=True, physics_client_id=env.client)
    loc = VisionLocator(camera, env.object_dimensions)
    skills = RobotSkills(env.robot_id, env.objects, loc, control_mode="pd", realtime=False, physics_client_id=env.client)
    cap = CaP(skills, physics_client_id=env.client)
    planner = ProgPrompt()
    scorer = VLMScorer(camera, model="gpt-6-luna", min_groq_interval_s=0.0)
    ont = CanonicalTaskOntology(llm_client=None)
    spec = ont.parse(item["command_tr"])
    space = R.SEARCH_SPACE[spec.canonical_type]
    names = list(space.keys())
    candidates = []
    try:
        for values in itertools.product(*[space[n] for n in names]):
            priors = dict(DEFAULT_KINEMATIC_PRIORS)
            priors.update(dict(zip(names, values)))
            priors["auto_safe_lift"] = False
            vlm_ok = geom_ok = oracle_ok = vlm_err = 0
            for s in range(n_scenes):
                env.reset()
                env.randomize(spec.to_scene_config(), seed=6000 + t_idx * 100 + s)
                skills.home()
                skills.configure_params(priors)
                for cp in ont.decompose_checkpoints(spec):
                    loc.clear_cache()
                    objs, desc, _ = collect_scene(loc)
                    plan = planner.plan(
                        task=cp, scene_description=desc, objects=objs, kinematic_priors=priors,
                        canonical_type=spec.canonical_type,
                        task_spec=spec if len(ont.decompose_checkpoints(spec)) == 1 else None,
                    )
                    if not plan or not cap.execute(plan, scorer=None, enable_step_integrity=False):
                        skills.home()
                        break
                    skills.home()
                loc.clear_cache()
                det = loc.locate_all_detailed()
                vlm = scorer.evaluate(item["command_tr"], perceived_details=det, prefer_multimodal=True,
                                      allow_pointcloud_fallback=False, aligned_thresholds=True)
                geom = evaluate_perceived_3d(spec, det)
                gt = GroundTruthOracle(env).evaluate(spec)
                if vlm.get("evaluation_error"):
                    vlm_err += 1
                elif vlm.get("success"):
                    vlm_ok += 1
                geom_ok += int(bool(geom["success"]))
                oracle_ok += int(bool(gt["success"]))
            candidates.append({
                "settings": dict(zip(names, values)),
                "aligned_vlm_success": vlm_ok, "perceived_geom_success": geom_ok,
                "oracle_success": oracle_ok, "vlm_errors": vlm_err,
            })
            print(f"  [r2_calib] {item['id']} {dict(zip(names, values))} vlm={vlm_ok} geom={geom_ok} oracle={oracle_ok}/{n_scenes}", flush=True)
    finally:
        env.close()

    def dist(c):
        return sum(abs(c["settings"][n] - DEFAULT_KINEMATIC_PRIORS[n]) for n in names)

    best_vlm = max(candidates, key=lambda c: (c["aligned_vlm_success"], -dist(c)))
    best_geom = max(candidates, key=lambda c: (c["perceived_geom_success"], -dist(c)))
    best_oracle = max(candidates, key=lambda c: (c["oracle_success"], -dist(c)))
    return {
        "task_id": item["id"], "family": spec.canonical_type, "candidates": candidates,
        "chosen_aligned_vlm": best_vlm["settings"],
        "chosen_perceived_geom": best_geom["settings"],
        "chosen_oracle": best_oracle["settings"],
    }


def exp_calib_aligned(args):
    payload = R._load("r2_calib_aligned")
    calib = payload.setdefault("calibration", {})
    todo = [{"t_idx": i, "item": it, "scenes_per_candidate": 3} for i, it in enumerate(BENCHMARK_TASKS) if it["id"] not in calib]
    if todo:
        ctx = multiprocessing.get_context("spawn")
        with ProcessPoolExecutor(max_workers=min(6, len(todo)), mp_context=ctx) as pool:
            for r in pool.map(_calib_aligned_task, todo):
                calib[r["task_id"]] = r
                R._save("r2_calib_aligned", payload)

    base = dict(use_multiview=True, use_ontology=True, use_checkpoints=True, auto_safe_lift=False)
    arms = {
        "aligned_vlm_no_lift": lambda it, i: (
            it["synonym_tr"],
            dict(base, priors=dict(DEFAULT_KINEMATIC_PRIORS, **calib[it["id"]]["chosen_aligned_vlm"])),
        ),
        "perceived_geom_no_lift": lambda it, i: (
            it["synonym_tr"],
            dict(base, priors=dict(DEFAULT_KINEMATIC_PRIORS, **calib[it["id"]]["chosen_perceived_geom"])),
        ),
    }
    R.run_arms("r2_calib_aligned", arms, args, args.reps, {
        "purpose": "M7: Same-execution 3x3 calibration search judged simultaneously by oracle-aligned gpt-6-luna, deterministic perceived_3d_geom, and ground-truth oracle.",
        "search_space": R.SEARCH_SPACE,
    })


EXPS = {
    "factorial": exp_factorial,
    "ablation_dr": exp_ablation_dr,
    "vlm_aligned": exp_vlm_aligned,
    "calib_aligned": exp_calib_aligned,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", required=True, choices=list(EXPS) + ["all"])
    ap.add_argument("--trials", type=int, default=30)
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--tasks", type=str, default="")
    ap.add_argument("--arms", type=str, default="")
    args = ap.parse_args()
    order = list(EXPS) if args.exp == "all" else [args.exp]
    for name in order:
        print(f"===== r2_p0: {name} =====", flush=True)
        EXPS[name](args)


if __name__ == "__main__":
    main()
