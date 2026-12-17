"""Tier 0 — E3 Controlled Static + Dynamic Camera, Cache & Arm Self-Occlusion Study (Zero API).

Separates static perception accuracy from closed-loop dynamic manipulation success
under strict fresh-PyBullet-client-per-trial isolation (`P0` verified policy):

Part A — Static Perception (30 unoccluded + 30 stacked-occluded scenes):
  - 1cam_single_pixel   (legacy SingleViewLocatorAdapter)
  - 1cam_top3d          (exact VisionLocator with use_lateral_views=False)
  - 4cam_3d             (exact VisionLocator with use_lateral_views=True)
  Proves whether unoccluded 23.85 -> 2.64 mm RMSE gain is 100% estimator-driven,
  while lateral views specifically recover occluded stacked bottom cubes.

Part B — Dynamic Closed-Loop Execution (180 scenes x 5 matched arms, rule_planner):
  1. 1cam_single_pixel    (naive single-pixel depth baseline)
  2. 1cam_top3d_nocache   (same VisionLocator 3D cloud, lateral OFF, cache OFF)
  3. 4cam_3d_nocache      (same VisionLocator 3D cloud, lateral ON,  cache OFF)
  4. 1cam_top3d_withcache (same VisionLocator 3D cloud, lateral OFF, cache ON)
  5. 4cam_3d_withcache    (same VisionLocator 3D cloud, lateral ON,  cache ON)

Part C — Direct Arm Self-Occlusion Attribution (Diagnostic Instrumentation ONLY):
  During every `locate_detailed` call on `4cam_3d_withcache` and `1cam_top3d_withcache`,
  when overhead `top` view fails (`len(top_pts) < min_top_points`), projects the target
  cube's ground-truth 3D center into the overhead PyBullet segmentation mask (NEVER seen
  by VisionLocator!) to classify the physical occluder (`robot_arm`, `other_cube`,
  `container_or_wall`, `other`) and measure exact localization error (mm) vs ground truth
  and `None` failure counts.

Output: benchmark/results/final_rev/t0_camera_occlusion_study.json
"""
from __future__ import annotations

import argparse
import json
import math
import multiprocessing
import os
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import numpy as np  # noqa: E402
import pybullet as p  # noqa: E402

from benchmark.ablation_suite import BENCHMARK_TASKS, SingleViewLocatorAdapter  # noqa: E402
from benchmark import revision_experiments as R  # noqa: E402
from calibration.memory import DEFAULT_KINEMATIC_PRIORS  # noqa: E402
from calibration.ontology import CanonicalTaskOntology  # noqa: E402
from evaluation.oracle import GroundTruthOracle  # noqa: E402
from evaluation.stats import mcnemar_exact, wilson_ci  # noqa: E402
from evaluation.strict_oracle import assert_scene_preconditions, evaluate_box_poses  # noqa: E402
from perception.vision_locator import VisionLocator  # noqa: E402
from planner.cap import CaP  # noqa: E402
from simulation.camera import SimCamera  # noqa: E402
from simulation.env import RoboTeachEnv  # noqa: E402
from skills.primitives import RobotSkills  # noqa: E402

OUT_PATH = os.path.join(ROOT, "benchmark", "results", "final_rev", "t0_camera_occlusion_study.json")


def _full_poses(env: RoboTeachEnv) -> dict[str, list[float]]:
    out = {}
    for name, oid in sorted(env.objects.items()):
        pos, orn = p.getBasePositionAndOrientation(oid, physicsClientId=env.client)
        out[name] = [round(float(v), 6) for v in list(pos) + list(orn)]
    return out


def _project_world_to_top_pixel(camera: SimCamera, world_pos: list[float]) -> tuple[int, int]:
    view = camera.VIEWS["top"]
    vm = p.computeViewMatrix(view["eye"], view["target"], view["up"])
    pm = p.computeProjectionMatrixFOV(camera.fov, camera.aspect, camera.near, camera.far)
    vm_m = np.asarray(vm, dtype=np.float64).reshape(4, 4).T
    pm_m = np.asarray(pm, dtype=np.float64).reshape(4, 4).T
    pt = np.array([world_pos[0], world_pos[1], world_pos[2], 1.0], dtype=np.float64)
    clip = pm_m @ (vm_m @ pt)
    if abs(clip[3]) < 1e-9:
        return camera.WIDTH // 2, camera.HEIGHT // 2
    ndc_x, ndc_y = clip[0] / clip[3], clip[1] / clip[3]
    px = int(round((ndc_x + 1.0) * 0.5 * camera.WIDTH - 0.5))
    py = int(round((1.0 - ndc_y) * 0.5 * camera.HEIGHT - 0.5))
    return max(0, min(camera.WIDTH - 1, px)), max(0, min(camera.HEIGHT - 1, py))


def _classify_overhead_occluder(env: RoboTeachEnv, camera: SimCamera, object_name: str) -> str:
    """Diagnostic-only check using PyBullet top-view segmentation mask (never accessed by locator)."""
    if object_name not in env.objects:
        return "missing"
    oid = env.objects[object_name]
    gt_pos, _ = p.getBasePositionAndOrientation(oid, physicsClientId=env.client)
    px, py = _project_world_to_top_pixel(camera, list(gt_pos))

    view = camera.VIEWS["top"]
    vm = p.computeViewMatrix(view["eye"], view["target"], view["up"])
    pm = p.computeProjectionMatrixFOV(camera.fov, camera.aspect, camera.near, camera.far)
    _, _, _, _, seg = p.getCameraImage(
        width=camera.WIDTH,
        height=camera.HEIGHT,
        viewMatrix=vm,
        projectionMatrix=pm,
        renderer=camera.renderer,
        physicsClientId=env.client,
    )
    seg_arr = np.asarray(seg, dtype=np.int32).reshape(camera.HEIGHT, camera.WIDTH)
    y0, y1 = max(0, py - 18), min(camera.HEIGHT, py + 19)
    x0, x1 = max(0, px - 18), min(camera.WIDTH, px + 19)
    patch = seg_arr[y0:y1, x0:x1]
    # PyBullet TINY_RENDERER encodes objectUniqueId in lower 24 bits
    body_ids = patch & ((1 << 24) - 1)
    if np.any(body_ids == env.robot_id):
        return "robot_arm"
    cube_ids = {env.objects[c] for c in ("red_cube", "blue_cube", "green_cube", "yellow_cube") if c in env.objects and c != object_name}
    if any(np.any(body_ids == cid) for cid in cube_ids):
        return "other_cube"
    for landmark in ("brown_box", "obstacle_wall"):
        if landmark in env.objects and np.any(body_ids == env.objects[landmark]):
            return "container_or_wall"
    return "partial_or_threshold"


# ---------------------------------------------------------------------------
# Part A: Static perception study (unoccluded + stacked occluded)
# ---------------------------------------------------------------------------
def run_static_perception(n_scenes: int = 30) -> dict:
    errs: dict[str, dict[str, list[float]]] = {
        "unoccluded": {"1cam_single_pixel": [], "1cam_top3d": [], "4cam_3d": []},
        "unoccluded_by_type": {
            "cube_single": [], "cube_top3d": [], "cube_4cam": [],
            "box_single": [], "box_top3d": [], "box_4cam": [],
            "wall_single": [], "wall_top3d": [], "wall_4cam": [],
        },
        "stacked_bottom": {"1cam_single_pixel": [], "1cam_top3d": [], "4cam_3d": []},
    }
    detected = {
        "unoccluded": Counter(),
        "stacked_bottom": Counter(),
    }

    # 1. Unoccluded scenes (30 scenes x 6 objects = 180 queries)
    for i in range(n_scenes):
        seed = 1000 + i
        env = RoboTeachEnv(headless=True, seed=500, include_container=True, include_obstacle=True)
        cam = SimCamera(headless=True, physics_client_id=env.client)
        loc_4 = VisionLocator(cam, env.object_dimensions, use_lateral_views=True, use_cache=False)
        loc_top = VisionLocator(cam, env.object_dimensions, use_lateral_views=False, use_cache=False)
        loc_spx = SingleViewLocatorAdapter(cam, loc_4)
        try:
            env.reset()
            env.randomize({"stacks": [], "inside_box": [], "has_obstacle": True}, seed=seed)
            for name in ("red_cube", "blue_cube", "green_cube", "yellow_cube", "brown_box", "obstacle_wall"):
                gt, _ = p.getBasePositionAndOrientation(env.objects[name], physicsClientId=env.client)
                for key, loc in (("1cam_single_pixel", loc_spx), ("1cam_top3d", loc_top), ("4cam_3d", loc_4)):
                    est = loc.locate(name)
                    if est is not None:
                        detected["unoccluded"][key] += 1
                        e_mm = math.sqrt(sum((a - b) ** 2 for a, b in zip(est, gt))) * 1000.0
                        errs["unoccluded"][key].append(e_mm)
                        tprefix = "cube" if "cube" in name else ("box" if name == "brown_box" else "wall")
                        ksuf = "single" if key == "1cam_single_pixel" else ("top3d" if key == "1cam_top3d" else "4cam")
                        errs["unoccluded_by_type"][f"{tprefix}_{ksuf}"].append(e_mm)
        finally:
            env.close()

    # 2. Stacked-occluded scenes (30 scenes x 2 stacked bottom cubes = 60 occluded queries)
    for i in range(n_scenes):
        seed = 2000 + i
        env = RoboTeachEnv(headless=True, seed=500, include_container=True, include_obstacle=False)
        cam = SimCamera(headless=True, physics_client_id=env.client)
        loc_4 = VisionLocator(cam, env.object_dimensions, use_lateral_views=True, use_cache=False)
        loc_top = VisionLocator(cam, env.object_dimensions, use_lateral_views=False, use_cache=False)
        loc_spx = SingleViewLocatorAdapter(cam, loc_4)
        try:
            env.reset()
            env.randomize(
                {"stacks": [["red_cube", "blue_cube"], ["yellow_cube", "green_cube"]], "inside_box": [], "has_obstacle": False},
                seed=seed,
            )
            for name in ("blue_cube", "green_cube"):
                gt, _ = p.getBasePositionAndOrientation(env.objects[name], physicsClientId=env.client)
                for key, loc in (("1cam_single_pixel", loc_spx), ("1cam_top3d", loc_top), ("4cam_3d", loc_4)):
                    est = loc.locate(name)
                    if est is not None:
                        detected["stacked_bottom"][key] += 1
                        e_mm = math.sqrt(sum((a - b) ** 2 for a, b in zip(est, gt))) * 1000.0
                        errs["stacked_bottom"][key].append(e_mm)
        finally:
            env.close()

    def _summ(vals: list[float], n_queries: int) -> dict:
        if not vals:
            return {"n_detected": 0, "n_queries": n_queries, "detect_pct": 0.0, "rmse_mm": None, "mae_mm": None, "median_mm": None}
        arr = np.asarray(vals, dtype=np.float64)
        return {
            "n_detected": int(len(arr)),
            "n_queries": n_queries,
            "detect_pct": round(100.0 * len(arr) / n_queries, 2),
            "rmse_mm": round(float(np.sqrt(np.mean(arr * arr))), 2),
            "mae_mm": round(float(np.mean(arr)), 2),
            "median_mm": round(float(np.median(arr)), 2),
            "p95_mm": round(float(np.percentile(arr, 95)), 2),
        }

    return {
        "unoccluded_all_180": {k: _summ(v, n_scenes * 6) for k, v in errs["unoccluded"].items()},
        "unoccluded_by_object_type": {
            k: _summ(v, n_scenes * (4 if k.startswith("cube") else 1))
            for k, v in errs["unoccluded_by_type"].items()
        },
        "stacked_bottom_60": {k: _summ(v, n_scenes * 2) for k, v in errs["stacked_bottom"].items()},
    }


# ---------------------------------------------------------------------------
# Part B + C: Dynamic 180-scene closed-loop execution + arm-occlusion audit
# ---------------------------------------------------------------------------
def _dynamic_worker(cfg: dict) -> list[dict]:
    seeds: list[int] = cfg["seeds"]
    canonical_cmd: str = cfg["canonical_cmd"]
    mode: str = cfg["mode"]
    instrument_occlusion: bool = bool(cfg.get("instrument_occlusion", False))

    ont = CanonicalTaskOntology(llm_client=None)
    spec = ont.parse(canonical_cmd)
    scene_cfg = spec.to_scene_config()
    checkpoints = ont.decompose_checkpoints(spec)
    priors = dict(DEFAULT_KINEMATIC_PRIORS, auto_safe_lift=True)

    records = []
    for seed in seeds:
        t0 = time.perf_counter()
        env = RoboTeachEnv(headless=True, seed=500, include_container=True, include_obstacle=False)
        camera = SimCamera(headless=True, physics_client_id=env.client)
        if mode == "1cam_single_pixel":
            base_loc = VisionLocator(camera, env.object_dimensions, use_lateral_views=False, use_cache=False)
            loc = SingleViewLocatorAdapter(camera, base_loc)
        elif mode == "1cam_top3d_nocache":
            loc = VisionLocator(camera, env.object_dimensions, use_lateral_views=False, use_cache=False)
        elif mode == "4cam_3d_nocache":
            loc = VisionLocator(camera, env.object_dimensions, use_lateral_views=True, use_cache=False)
        elif mode == "1cam_top3d_withcache":
            loc = VisionLocator(camera, env.object_dimensions, use_lateral_views=False, use_cache=True)
        elif mode == "4cam_3d_withcache":
            loc = VisionLocator(camera, env.object_dimensions, use_lateral_views=True, use_cache=True)
        else:
            raise ValueError(mode)

        skills = RobotSkills(env.robot_id, env.objects, loc, control_mode="pd", realtime=False, physics_client_id=env.client)
        oracle = GroundTruthOracle(env)
        cap = CaP(skills, physics_client_id=env.client)
        monitor = R.WallContactMonitor(env)
        monitor.install()

        # Diagnostic occlusion tracker (NEVER modifies locator behavior or results!)
        phase = {"name": "init"}
        occ_stats = {
            "total_queries": 0,
            "top_ok": 0,
            "multi_lateral": 0,
            "cache_hit": 0,
            "none_miss": 0,
            "exec_non_top_events": 0,
            "init_non_top_events": 0,
            "occluder_counts": Counter(),
            "non_top_errors_mm": [],
            "lateral_errors_mm": [],
            "cache_errors_mm": [],
        }

        if instrument_occlusion and isinstance(loc, VisionLocator):
            orig_ld = loc.locate_detailed

            def traced_ld(object_name: str, cached_frames=None):
                res = orig_ld(object_name, cached_frames=cached_frames)
                occ_stats["total_queries"] += 1
                src = res.get("source_view", "unknown") if res is not None else "none"
                if src == "top":
                    occ_stats["top_ok"] += 1
                else:
                    if src == "multi_lateral":
                        occ_stats["multi_lateral"] += 1
                    elif src == "cache":
                        occ_stats["cache_hit"] += 1
                    else:
                        occ_stats["none_miss"] += 1
                    if phase["name"] == "exec":
                        occ_stats["exec_non_top_events"] += 1
                    else:
                        occ_stats["init_non_top_events"] += 1
                    occluder = _classify_overhead_occluder(env, camera, object_name)
                    occ_stats["occluder_counts"][f"{phase['name']}:{occluder}"] += 1
                    if res is not None and object_name in env.objects:
                        gt_p, _ = p.getBasePositionAndOrientation(env.objects[object_name], physicsClientId=env.client)
                        e_mm = math.sqrt(sum((a - b) ** 2 for a, b in zip(res["position"], gt_p))) * 1000.0
                        occ_stats["non_top_errors_mm"].append(round(e_mm, 2))
                        if src == "multi_lateral":
                            occ_stats["lateral_errors_mm"].append(round(e_mm, 2))
                        elif src == "cache":
                            occ_stats["cache_errors_mm"].append(round(e_mm, 2))
                return res

            loc.locate_detailed = traced_ld  # type: ignore[method-assign]

        try:
            env.reset()
            env.randomize(scene_cfg, seed=seed, domain_randomization=False)
            skills.home()
            skills.configure_params(priors)
            init_poses = _full_poses(env)
            pre_ok, _ = assert_scene_preconditions(init_poses, scene_cfg)
            monitor.reset()

            ok_all = True
            fail_code = "None"
            if not pre_ok:
                ok_all, fail_code = False, "INVALID_SCENE_SETUP"
            else:
                for cp_idx, _ in enumerate(checkpoints):
                    loc.clear_cache()
                    phase["name"] = "init"
                    loc.locate_all_detailed()  # matches LLM-pipeline initial scene scan at home()
                    phase["name"] = "exec"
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

            records.append(
                {
                    "seed": seed,
                    "success": legacy_ok,
                    "strict_success": strict_ok,
                    "failure_code": fail_code,
                    "elapsed_s": round(time.perf_counter() - t0, 2),
                    "occ_stats": {
                        **{k: v for k, v in occ_stats.items() if k != "occluder_counts"},
                        "occluder_counts": dict(occ_stats["occluder_counts"]),
                    } if instrument_occlusion else None,
                }
            )
        finally:
            env.close()
    return records


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=30)
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()

    os.makedirs(OUT_DIR := os.path.dirname(OUT_PATH), exist_ok=True)
    t_all = time.time()

    print("[E3-Static] Running 30 unoccluded + 30 stacked scenes...", flush=True)
    static_res = run_static_perception(n_scenes=30)
    print(
        f"[E3-Static] Unoccluded RMSE: single_px={static_res['unoccluded_all_180']['1cam_single_pixel']['rmse_mm']}mm, "
        f"top3d={static_res['unoccluded_all_180']['1cam_top3d']['rmse_mm']}mm, "
        f"4cam={static_res['unoccluded_all_180']['4cam_3d']['rmse_mm']}mm | "
        f"Stacked detect: top3d={static_res['stacked_bottom_60']['1cam_top3d']['n_detected']}/60, "
        f"4cam={static_res['stacked_bottom_60']['4cam_3d']['n_detected']}/60 "
        f"(RMSE={static_res['stacked_bottom_60']['4cam_3d']['rmse_mm']}mm)",
        flush=True,
    )

    modes = [
        ("1cam_single_pixel", False),
        ("1cam_top3d_nocache", True),
        ("4cam_3d_nocache", True),
        ("1cam_top3d_withcache", True),
        ("4cam_3d_withcache", True),
    ]
    ctx = multiprocessing.get_context("spawn")
    dynamic_res: dict[str, dict] = {}
    occlusion_summary: dict[str, dict] = {}

    for mode, do_inst in modes:
        t0 = time.time()
        per_task = {}
        agg_occ = Counter()
        agg_occluders = Counter()
        all_lat_err: list[float] = []
        all_cache_err: list[float] = []
        for t_idx, item in enumerate(BENCHMARK_TASKS):
            tid = item["id"]
            seeds = R._seeds(t_idx, args.trials)
            chunks = [seeds[i::args.workers] for i in range(args.workers) if seeds[i::args.workers]]
            with ProcessPoolExecutor(max_workers=len(chunks), mp_context=ctx) as pool:
                parts = list(
                    pool.map(
                        _dynamic_worker,
                        [
                            {"seeds": ch, "canonical_cmd": item["command_tr"], "mode": mode, "instrument_occlusion": do_inst}
                            for ch in chunks
                        ],
                    )
                )
            by_s = {r["seed"]: r for part in parts for r in part}
            recs = [by_s[s] for s in seeds]
            leg_s = sum(r["success"] for r in recs)
            str_s = sum(r["strict_success"] for r in recs)
            per_task[tid] = {
                "trials": len(recs),
                "legacy_success": leg_s,
                "strict_success": str_s,
                "records": [{"seed": r["seed"], "success": r["success"], "strict_success": r["strict_success"], "failure_code": r["failure_code"]} for r in recs],
            }
            if do_inst:
                for r in recs:
                    os_d = r["occ_stats"]
                    for k in ("total_queries", "top_ok", "multi_lateral", "cache_hit", "none_miss", "exec_non_top_events", "init_non_top_events"):
                        agg_occ[k] += int(os_d[k])
                    for ok_k, ok_v in os_d["occluder_counts"].items():
                        agg_occluders[ok_k] += int(ok_v)
                    all_lat_err.extend(os_d["lateral_errors_mm"])
                    all_cache_err.extend(os_d["cache_errors_mm"])

        tot_leg = sum(v["legacy_success"] for v in per_task.values())
        tot_str = sum(v["strict_success"] for v in per_task.values())
        tot_n = sum(v["trials"] for v in per_task.values())
        dynamic_res[mode] = {
            "total_trials": tot_n,
            "legacy_success": tot_leg,
            "legacy_pct": round(100.0 * tot_leg / tot_n, 2),
            "legacy_ci95_wilson": list(wilson_ci(tot_leg, tot_n)),
            "strict_success": tot_str,
            "strict_pct": round(100.0 * tot_str / tot_n, 2),
            "strict_ci95_wilson": list(wilson_ci(tot_str, tot_n)),
            "elapsed_s": round(time.time() - t0, 1),
            "per_task": per_task,
        }
        if do_inst:
            occlusion_summary[mode] = {
                **dict(agg_occ),
                "occluder_counts": dict(agg_occluders),
                "lateral_err_n": len(all_lat_err),
                "lateral_err_rmse_mm": round(float(np.sqrt(np.mean(np.square(all_lat_err)))), 2) if all_lat_err else None,
                "lateral_err_median_mm": round(float(np.median(all_lat_err)), 2) if all_lat_err else None,
                "cache_err_n": len(all_cache_err),
                "cache_err_rmse_mm": round(float(np.sqrt(np.mean(np.square(all_cache_err)))), 2) if all_cache_err else None,
                "cache_err_median_mm": round(float(np.median(all_cache_err)), 2) if all_cache_err else None,
            }
        print(
            f"[E3-Dyn] {mode:22s}: legacy={tot_leg:3d}/{tot_n} ({100*tot_leg/tot_n:5.1f}%) "
            f"strict={tot_str:3d}/{tot_n} ({100*tot_str/tot_n:5.1f}%) [{time.time()-t0:.1f}s]",
            flush=True,
        )

    # Paired exact McNemar contrasts on identical 180 isolated scenes
    def _vec(mode: str, field: str = "strict_success") -> list[bool]:
        return [
            bool(r[field])
            for it in BENCHMARK_TASKS
            for r in dynamic_res[mode]["per_task"][it["id"]]["records"]
        ]

    paired_contrasts = {}
    pairs = [
        ("4cam_nocache_vs_1cam_top3d_nocache", "4cam_3d_nocache", "1cam_top3d_nocache"),
        ("4cam_withcache_vs_1cam_top3d_withcache", "4cam_3d_withcache", "1cam_top3d_withcache"),
        ("1cam_top3d_withcache_vs_1cam_top3d_nocache", "1cam_top3d_withcache", "1cam_top3d_nocache"),
        ("4cam_withcache_vs_4cam_nocache", "4cam_3d_withcache", "4cam_3d_nocache"),
        ("1cam_top3d_nocache_vs_1cam_single_pixel", "1cam_top3d_nocache", "1cam_single_pixel"),
    ]
    for label, a, b in pairs:
        paired_contrasts[label] = {
            "strict": mcnemar_exact(_vec(a, "strict_success"), _vec(b, "strict_success")),
            "legacy": mcnemar_exact(_vec(a, "success"), _vec(b, "success")),
        }

    payload = {
        "protocol": {
            "purpose": "Tier 0 E3: Isolated static perception + dynamic closed-loop camera x cache x robot-arm self-occlusion study under fresh-PyBullet-client isolation (zero API).",
            "isolation_policy": "fresh_pybullet_client_per_trial",
            "elapsed_total_s": round(time.time() - t_all, 1),
        },
        "static_perception": static_res,
        "dynamic_execution": dynamic_res,
        "occlusion_attribution": occlusion_summary,
        "paired_mcnemar_contrasts": paired_contrasts,
    }
    tmp = OUT_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)
    os.replace(tmp, OUT_PATH)

    print("\n=== E3 OCCLUSION ATTRIBUTION SUMMARY ===")
    for mode, info in occlusion_summary.items():
        print(f"  {mode}: queries={info['total_queries']} top={info['top_ok']} lat={info['multi_lateral']} cache={info['cache_hit']} none={info['none_miss']}")
        print(f"    occluders={info['occluder_counts']}")
        print(f"    lat_rmse={info['lateral_err_rmse_mm']}mm (n={info['lateral_err_n']}) | cache_rmse={info['cache_err_rmse_mm']}mm (n={info['cache_err_n']})")
    print(f"Saved: {OUT_PATH}", flush=True)


if __name__ == "__main__":
    main()
