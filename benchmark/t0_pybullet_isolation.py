"""Tier 0 — P0 Controlled PyBullet State Isolation Verification (Zero API Calls).

Systematically tests cross-trial PyBullet state leakage across ALL 6 canonical
benchmark tasks using identical deterministic plans (`deterministic_plan`),
comparing:
  1. Shared client + env.reset(), workers=1, forward order  (10 scenes/task = 60)
  2. Shared client + env.reset(), workers=1, reversed order (10 scenes/task = 60)
  3. Shared client + env.reset(), workers=4, forward order  (10 scenes/task = 60)
  4. Shared client + env.reset(), workers=6, forward order  (30 scenes/task = 180)
  5. Shared client + env.reset(), workers=8, forward order  (30 scenes/task = 180)
  6. Fresh PyBullet client per trial, workers=1, forward    (10 scenes/task = 60)
  7. Fresh PyBullet client per trial, workers=1, reversed   (10 scenes/task = 60)
  8. Fresh PyBullet client per trial, workers=6, forward    (30 scenes/task = 180)
  9. Separate OS process per trial (subprocess.run)         ( 3 scenes/task =  18)

Logs full initial_poses, final_poses, legacy & strict-Box success, and wall
contacts per trial to `benchmark/results/final_rev/t0_pybullet_isolation.json`.
"""
from __future__ import annotations

import argparse
import json
import math
import multiprocessing
import os
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pybullet as p  # noqa: E402

from benchmark.ablation_suite import BENCHMARK_TASKS  # noqa: E402
from benchmark import revision_experiments as R  # noqa: E402
from calibration.memory import DEFAULT_KINEMATIC_PRIORS  # noqa: E402
from calibration.ontology import CanonicalTaskOntology  # noqa: E402
from evaluation.oracle import GroundTruthOracle  # noqa: E402
from evaluation.strict_oracle import assert_scene_preconditions, evaluate_box_poses  # noqa: E402
from perception.vision_locator import VisionLocator  # noqa: E402
from planner.cap import CaP  # noqa: E402
from simulation.camera import SimCamera  # noqa: E402
from simulation.env import RoboTeachEnv  # noqa: E402
from skills.primitives import RobotSkills  # noqa: E402

OUT_PATH = os.path.join(ROOT, "benchmark", "results", "final_rev", "t0_pybullet_isolation.json")


def _full_poses(env: RoboTeachEnv) -> dict[str, list[float]]:
    out = {}
    for name, oid in sorted(env.objects.items()):
        pos, orn = p.getBasePositionAndOrientation(oid, physicsClientId=env.client)
        out[name] = [round(float(v), 6) for v in list(pos) + list(orn)]
    return out


def _run_one_trial_on_env(
    env: RoboTeachEnv,
    loc: VisionLocator,
    skills: RobotSkills,
    oracle: GroundTruthOracle,
    cap: CaP,
    monitor: R.WallContactMonitor,
    spec,
    scene_cfg: dict,
    checkpoints: list[str],
    priors: dict,
    seed: int,
    do_reset: bool,
) -> dict:
    t0 = time.perf_counter()
    if do_reset:
        env.reset()
    env.randomize(scene_cfg, seed=seed, domain_randomization=False)
    skills.home()
    skills.configure_params(priors)
    init_poses = _full_poses(env)
    pre_ok, pre_msg = assert_scene_preconditions(init_poses, scene_cfg)
    monitor.reset()

    ok_all = True
    fail_code = "None"
    if not pre_ok:
        ok_all = False
        fail_code = "INVALID_SCENE_SETUP"
    else:
        for cp_idx, _ in enumerate(checkpoints):
            loc.clear_cache()
            plan = R.deterministic_plan(spec, cp_idx, priors)
            if not plan or not cap.execute(plan, scorer=None, enable_step_integrity=False):
                ok_all = False
                fail_code = cap.last_failure_code or "F_EXEC_SYNTAX"
                skills.home()
                break
            skills.home()

    final_poses = _full_poses(env)
    gt = oracle.evaluate(spec)
    legacy_ok = bool(ok_all and gt["success"])
    strict_ok = legacy_ok
    if spec.canonical_type == "PLACE_INSIDE":
        sb = evaluate_box_poses(final_poses, spec.ordered_objects, spec.target_container or "brown_box")
        strict_ok = bool(ok_all and sb["strict_cavity_primary"])
    if not legacy_ok and fail_code == "None":
        fail_code = gt.get("failure_code", "F_XY_ALIGN")

    return {
        "seed": seed,
        "precondition_ok": pre_ok,
        "precondition_msg": pre_msg,
        "success": legacy_ok,
        "strict_success": strict_ok,
        "score": float(gt["score"]),
        "failure_code": fail_code,
        "wall_contact_robot_steps": int(monitor.robot_hits),
        "wall_contact_cube_steps": int(monitor.cube_hits),
        "initial_poses": init_poses,
        "final_poses": final_poses,
        "elapsed_s": round(time.perf_counter() - t0, 3),
    }


def _worker_slice(cfg: dict) -> list[dict]:
    seeds: list[int] = cfg["seeds"]
    canonical_cmd: str = cfg["canonical_cmd"]
    fresh_client: bool = bool(cfg["fresh_client"])

    ont = CanonicalTaskOntology(llm_client=None)
    spec = ont.parse(canonical_cmd)
    scene_cfg = spec.to_scene_config()
    checkpoints = ont.decompose_checkpoints(spec)
    priors = dict(DEFAULT_KINEMATIC_PRIORS, auto_safe_lift=True)

    records: list[dict] = []
    if not fresh_client:
        env = RoboTeachEnv(headless=True, seed=500, include_container=True, include_obstacle=False)
        camera = SimCamera(headless=True, physics_client_id=env.client)
        loc = VisionLocator(camera, env.object_dimensions)
        skills = RobotSkills(env.robot_id, env.objects, loc, control_mode="pd", realtime=False, physics_client_id=env.client)
        oracle = GroundTruthOracle(env)
        cap = CaP(skills, physics_client_id=env.client)
        monitor = R.WallContactMonitor(env)
        monitor.install()
        try:
            for seed in seeds:
                records.append(
                    _run_one_trial_on_env(
                        env, loc, skills, oracle, cap, monitor,
                        spec, scene_cfg, checkpoints, priors, seed, do_reset=True,
                    )
                )
        finally:
            env.close()
    else:
        for seed in seeds:
            env = RoboTeachEnv(headless=True, seed=500, include_container=True, include_obstacle=False)
            camera = SimCamera(headless=True, physics_client_id=env.client)
            loc = VisionLocator(camera, env.object_dimensions)
            skills = RobotSkills(env.robot_id, env.objects, loc, control_mode="pd", realtime=False, physics_client_id=env.client)
            oracle = GroundTruthOracle(env)
            cap = CaP(skills, physics_client_id=env.client)
            monitor = R.WallContactMonitor(env)
            monitor.install()
            try:
                # Match exact env initialization sequence (reset aligns robot to rest_poses cleanly)
                records.append(
                    _run_one_trial_on_env(
                        env, loc, skills, oracle, cap, monitor,
                        spec, scene_cfg, checkpoints, priors, seed, do_reset=True,
                    )
                )
            finally:
                env.close()
    return records


def _run_regime_task(task_item: dict, seeds: list[int], fresh_client: bool, workers: int, ctx) -> list[dict]:
    if workers <= 1:
        recs = _worker_slice({"seeds": seeds, "canonical_cmd": task_item["command_tr"], "fresh_client": fresh_client})
    else:
        chunks = [seeds[i::workers] for i in range(workers) if seeds[i::workers]]
        with ProcessPoolExecutor(max_workers=len(chunks), mp_context=ctx) as pool:
            parts = list(
                pool.map(
                    _worker_slice,
                    [{"seeds": ch, "canonical_cmd": task_item["command_tr"], "fresh_client": fresh_client} for ch in chunks],
                )
            )
        recs = [r for part in parts for r in part]
    by_seed = {r["seed"]: r for r in recs}
    return [by_seed[s] for s in sorted(seeds)]


def _run_single_subprocess_trial(task_idx: int, seed: int) -> dict:
    cmd = [
        sys.executable,
        os.path.abspath(__file__),
        "--single-trial",
        f"{task_idx}:{seed}",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
    for line in reversed(proc.stdout.splitlines()):
        if line.startswith("SINGLE_TRIAL_JSON:"):
            return json.loads(line[len("SINGLE_TRIAL_JSON:"):])
    raise RuntimeError(f"Missing JSON line from subprocess: {proc.stdout[-300:]}\n{proc.stderr[-300:]}")


def _pose_max_diff_mm(pa: dict[str, list[float]], pb: dict[str, list[float]]) -> float:
    mx = 0.0
    for k in pa:
        if k not in pb:
            continue
        dx = pa[k][0] - pb[k][0]
        dy = pa[k][1] - pb[k][1]
        dz = pa[k][2] - pb[k][2]
        d = math.sqrt(dx * dx + dy * dy + dz * dz) * 1000.0
        if d > mx:
            mx = d
    return mx


def _compare_regimes(ref: dict[str, list[dict]], cand: dict[str, list[dict]]) -> dict:
    total = 0
    init_diff_trials = 0
    final_diff_gt_0_1mm = 0
    final_diff_gt_1mm = 0
    succ_flips = 0
    strict_flips = 0
    max_init_mm = 0.0
    max_final_mm = 0.0
    per_task = {}
    for tid, ref_recs in ref.items():
        cand_map = {r["seed"]: r for r in cand.get(tid, [])}
        t_tot = t_f01 = t_f1 = t_flip = t_sflip = 0
        t_ref_s = t_cand_s = 0
        t_max_mm = 0.0
        for rr in ref_recs:
            s = rr["seed"]
            if s not in cand_map:
                continue
            cr = cand_map[s]
            t_tot += 1
            total += 1
            t_ref_s += int(rr["success"])
            t_cand_s += int(cr["success"])
            idiff = _pose_max_diff_mm(rr["initial_poses"], cr["initial_poses"])
            fdiff = _pose_max_diff_mm(rr["final_poses"], cr["final_poses"])
            max_init_mm = max(max_init_mm, idiff)
            max_final_mm = max(max_final_mm, fdiff)
            t_max_mm = max(t_max_mm, fdiff)
            if idiff > 0.01:
                init_diff_trials += 1
            if fdiff > 0.1:
                final_diff_gt_0_1mm += 1
                t_f01 += 1
            if fdiff > 1.0:
                final_diff_gt_1mm += 1
                t_f1 += 1
            if rr["success"] != cr["success"]:
                succ_flips += 1
                t_flip += 1
            if rr["strict_success"] != cr["strict_success"]:
                strict_flips += 1
                t_sflip += 1
        per_task[tid] = {
            "n": t_tot,
            "ref_succ": t_ref_s,
            "cand_succ": t_cand_s,
            "success_flips": t_flip,
            "strict_flips": t_sflip,
            "final_pose_diff_gt_0_1mm": t_f01,
            "final_pose_diff_gt_1mm": t_f1,
            "max_final_diff_mm": round(t_max_mm, 3),
        }
    return {
        "n_matched": total,
        "init_pose_diff_gt_0_01mm": init_diff_trials,
        "max_init_diff_mm": round(max_init_mm, 4),
        "final_pose_diff_gt_0_1mm": final_diff_gt_0_1mm,
        "final_pose_diff_gt_1mm": final_diff_gt_1mm,
        "max_final_diff_mm": round(max_final_mm, 3),
        "success_flips": succ_flips,
        "strict_success_flips": strict_flips,
        "per_task": per_task,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--single-trial", type=str, default="")
    ap.add_argument("--n-sub", type=int, default=10, help="Scenes/task for order/worker matrix (default 10 => 60 scenes)")
    ap.add_argument("--n-full", type=int, default=30, help="Scenes/task for full 180-scene comparison")
    ap.add_argument("--n-osproc", type=int, default=3, help="Scenes/task for separate OS subprocess check")
    args = ap.parse_args()

    if args.single_trial:
        t_idx_s, seed_s = args.single_trial.split(":")
        t_idx, seed = int(t_idx_s), int(seed_s)
        item = BENCHMARK_TASKS[t_idx]
        rec = _worker_slice({"seeds": [seed], "canonical_cmd": item["command_tr"], "fresh_client": True})[0]
        print("SINGLE_TRIAL_JSON:" + json.dumps(rec, ensure_ascii=False))
        return

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    ctx = multiprocessing.get_context("spawn")
    t_start = time.time()

    regimes: dict[str, dict[str, list[dict]]] = {}

    def run_all_tasks(name: str, n_per_task: int, fresh_client: bool, workers: int, reverse: bool = False):
        t0 = time.time()
        out = {}
        # When workers == 1 per task, we can run the 6 independent tasks in parallel (6 processes),
        # preserving exact sequential workers=1 shared/fresh behavior inside each task!
        if workers == 1:
            cfgs = []
            for t_idx, item in enumerate(BENCHMARK_TASKS):
                seeds = R._seeds(t_idx, n_per_task)
                if reverse:
                    seeds = list(reversed(seeds))
                cfgs.append({"seeds": seeds, "canonical_cmd": item["command_tr"], "fresh_client": fresh_client})
            with ProcessPoolExecutor(max_workers=6, mp_context=ctx) as pool:
                parts = list(pool.map(_worker_slice, cfgs))
            for item, part in zip(BENCHMARK_TASKS, parts):
                by_s = {r["seed"]: r for r in part}
                out[item["id"]] = [by_s[s] for s in sorted(by_s)]
        else:
            for t_idx, item in enumerate(BENCHMARK_TASKS):
                seeds = R._seeds(t_idx, n_per_task)
                if reverse:
                    seeds = list(reversed(seeds))
                out[item["id"]] = _run_regime_task(item, seeds, fresh_client=fresh_client, workers=workers, ctx=ctx)
        tot_s = sum(sum(r["success"] for r in recs) for recs in out.values())
        tot_st = sum(sum(r["strict_success"] for r in recs) for recs in out.values())
        tot_n = sum(len(recs) for recs in out.values())
        print(
            f"[P0-iso] {name:18s}: legacy={tot_s:3d}/{tot_n} ({100*tot_s/tot_n:5.1f}%) "
            f"strict={tot_st:3d}/{tot_n} ({100*tot_st/tot_n:5.1f}%) [{time.time()-t0:.1f}s]",
            flush=True,
        )
        regimes[name] = out

    # 1. Full 180-scene comparisons (fresh_w6 vs shared_w6 vs shared_w8)
    run_all_tasks("fresh_w6_180", args.n_full, fresh_client=True, workers=6, reverse=False)
    run_all_tasks("shared_w6_180", args.n_full, fresh_client=False, workers=6, reverse=False)
    run_all_tasks("shared_w8_180", args.n_full, fresh_client=False, workers=8, reverse=False)

    # 2. 60-scene order & worker-count matrix
    run_all_tasks("shared_w1_fwd_60", args.n_sub, fresh_client=False, workers=1, reverse=False)
    run_all_tasks("shared_w1_rev_60", args.n_sub, fresh_client=False, workers=1, reverse=True)
    run_all_tasks("shared_w4_fwd_60", args.n_sub, fresh_client=False, workers=4, reverse=False)
    run_all_tasks("fresh_w1_fwd_60", args.n_sub, fresh_client=True, workers=1, reverse=False)
    run_all_tasks("fresh_w1_rev_60", args.n_sub, fresh_client=True, workers=1, reverse=True)

    # 3. Separate OS subprocess per trial (18 scenes = 3/task x 6 tasks)
    t0 = time.time()
    os_out: dict[str, list[dict]] = {}
    for t_idx, item in enumerate(BENCHMARK_TASKS):
        seeds = R._seeds(t_idx, args.n_osproc)
        os_out[item["id"]] = [_run_single_subprocess_trial(t_idx, s) for s in seeds]
    tot_os = sum(sum(r["success"] for r in recs) for recs in os_out.values())
    tot_os_n = sum(len(recs) for recs in os_out.values())
    print(f"[P0-iso] {'separate_os_18':18s}: legacy={tot_os:3d}/{tot_os_n} [{time.time()-t0:.1f}s]", flush=True)
    regimes["separate_os_18"] = os_out

    # Pairwise comparisons against the fresh-client gold standard
    comparisons = {
        "fresh_w6_180_vs_shared_w6_180": _compare_regimes(regimes["fresh_w6_180"], regimes["shared_w6_180"]),
        "fresh_w6_180_vs_shared_w8_180": _compare_regimes(regimes["fresh_w6_180"], regimes["shared_w8_180"]),
        "shared_w6_180_vs_shared_w8_180": _compare_regimes(regimes["shared_w6_180"], regimes["shared_w8_180"]),
        "fresh_w1_fwd_60_vs_fresh_w1_rev_60": _compare_regimes(regimes["fresh_w1_fwd_60"], regimes["fresh_w1_rev_60"]),
        "fresh_w1_fwd_60_vs_fresh_w6_180": _compare_regimes(regimes["fresh_w1_fwd_60"], regimes["fresh_w6_180"]),
        "fresh_w1_fwd_60_vs_separate_os_18": _compare_regimes(regimes["separate_os_18"], regimes["fresh_w1_fwd_60"]),
        "shared_w1_fwd_60_vs_shared_w1_rev_60": _compare_regimes(regimes["shared_w1_fwd_60"], regimes["shared_w1_rev_60"]),
        "fresh_w1_fwd_60_vs_shared_w1_fwd_60": _compare_regimes(regimes["fresh_w1_fwd_60"], regimes["shared_w1_fwd_60"]),
        "fresh_w1_fwd_60_vs_shared_w4_fwd_60": _compare_regimes(regimes["fresh_w1_fwd_60"], regimes["shared_w4_fwd_60"]),
    }

    totals = {}
    for rname, rdata in regimes.items():
        per_t = {}
        for tid, recs in rdata.items():
            per_t[tid] = {
                "n": len(recs),
                "legacy_success": sum(r["success"] for r in recs),
                "strict_success": sum(r["strict_success"] for r in recs),
            }
        totals[rname] = {
            "total_n": sum(v["n"] for v in per_t.values()),
            "legacy_success": sum(v["legacy_success"] for v in per_t.values()),
            "strict_success": sum(v["strict_success"] for v in per_t.values()),
            "per_task": per_t,
        }

    payload = {
        "protocol": {
            "purpose": "Tier 0 P0: Multi-task, multi-scene, multi-order, multi-worker, and separate-OS-process PyBullet isolation verification (zero API).",
            "planner": "deterministic_plan (canonical command_tr, auto_safe_lift=True)",
            "elapsed_total_s": round(time.time() - t_start, 1),
        },
        "totals": totals,
        "comparisons": comparisons,
        "regimes": regimes,
    }
    tmp = OUT_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)
    os.replace(tmp, OUT_PATH)

    print("\n=== P0 ISOLATION SUMMARY ===")
    for k, v in comparisons.items():
        print(
            f"  {k:38s}: n={v['n_matched']:3d} init_diff={v['init_pose_diff_gt_0_01mm']} "
            f"final>0.1mm={v['final_pose_diff_gt_0_1mm']:3d} final>1mm={v['final_pose_diff_gt_1mm']:3d} "
            f"max_mm={v['max_final_diff_mm']:6.2f} flips={v['success_flips']} strict_flips={v['strict_success_flips']}"
        )
    print(f"Saved: {OUT_PATH}", flush=True)


if __name__ == "__main__":
    main()
