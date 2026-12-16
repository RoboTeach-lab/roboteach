"""Offline PyBullet & AST reviewer verification studies ($0 API cost).

Covers:
  1. M10: Adversarial AST & runtime safety unit suite on CaP and RobotSkills.
  2. E.4 / M5: Axis-wise (XY, Z, 3D) decomposition on the exact 60 occluded measurements
     comparing top-view bypass (min_px=24) vs pure lateral ray fusion (k=0.82, k=1.2).
  3. M5: Empirical grasp success vs injected XY localization error (0..45 mm).
  4. M5: Chromatic segmentation robustness under illumination, noise, and tint shifts.
  5. M5 / D.7: End-to-end k=0.82 vs k=1.2 sensitivity on rule_planner (eval + unseen seeds).
  6. M6: Safe transit height sensitivity (xy_thresh in {15,35,60} mm, cap in {0.72,0.82} m).
  7. D.4 / M9: Factor-separated DR + low-friction physical tilt mechanism on Tower.
  8. D.5: Oracle grid-search selection stability across 3, 5, and 10 calibration scenes.
  9. M10: Wall-clock timing decomposition (perception vs PyBullet execution).

Output: benchmark/results/revision/local_studies.json
"""
import itertools
import json
import math
import multiprocessing
import os
import random
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pybullet as p

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from benchmark.ablation_suite import BENCHMARK_TASKS, collect_scene  # noqa: E402
from benchmark.revision_experiments import (  # noqa: E402
    SEARCH_SPACE,
    WallContactMonitor,
    _apply_friction,
    _seeds,
    deterministic_plan,
)
from calibration.memory import DEFAULT_KINEMATIC_PRIORS  # noqa: E402
from calibration.ontology import CanonicalTaskOntology  # noqa: E402
from evaluation.oracle import GroundTruthOracle  # noqa: E402
from evaluation.stats import wilson_ci  # noqa: E402
from perception.vision_locator import VisionLocator  # noqa: E402
from planner.cap import CaP  # noqa: E402
from simulation.camera import SimCamera  # noqa: E402
from simulation.env import RoboTeachEnv  # noqa: E402
from skills.primitives import RobotSkills  # noqa: E402

OUT_PATH = os.path.join(ROOT, "benchmark", "results", "revision", "local_studies.json")


def _rmse(xs):
    return round(math.sqrt(sum(x * x for x in xs) / len(xs)), 2) if xs else 0.0


def _pct(xs, q):
    return round(float(np.percentile(xs, q)), 2) if xs else 0.0


# ---------------------------------------------------------------------------
# 1. M10: Adversarial AST & runtime safety suite
# ---------------------------------------------------------------------------
def study_ast_safety() -> dict:
    class DummySkills:
        realtime = False

        def __init__(self):
            self.calls = []

        def move_to(self, pos):
            x = max(-0.35, min(0.40, float(pos[0])))
            y = max(-0.32, min(0.35, float(pos[1])))
            z = max(0.43, min(0.84, float(pos[2])))
            self.calls.append(("move_to", [x, y, z]))
            return [x, y, z]

        def grasp(self, name):
            self.calls.append(("grasp", name))
            if name not in ("red_cube", "blue_cube", "green_cube", "yellow_cube"):
                return False
            if name == "blue_cube":
                return False  # simulate failed physical grasp
            return True

        def release(self):
            self.calls.append(("release",))
            return True

        def home(self):
            self.calls.append(("home",))

        def get_object_position(self, name):
            self.calls.append(("get_object_position", name))
            return [0.1, 0.0, 0.445] if name.endswith("_cube") else None

    cases = [
        ("invalid_syntax", 'grasp("red_cube"\nhome()', False, "ast"),
        ("import_stmt", 'import os\nhome()', False, "ast"),
        ("dunder_import", '__import__("os").system("echo hi")', False, "ast"),
        ("for_loop", 'for i in range(3):\n    home()', False, "ast"),
        ("if_branch", 'if True:\n    home()', False, "ast"),
        ("func_def", 'def f():\n    home()', False, "ast"),
        ("attr_access", 'move_to.__class__', False, "ast"),
        ("unauthorized_builtin_open", 'open("/etc/passwd")', False, "ast"),
        ("unauthorized_builtin_eval", 'eval("1+1")', False, "ast"),
        ("empty_plan", '# only a comment\n   ', False, "ast"),
        ("unknown_object_grasp", 'grasp("purple_cube")\nmove_to([0.1, 0.0, 0.5])\nrelease()\nhome()', False, "runtime_halt"),
        ("non_graspable_box", 'grasp("brown_box")\nmove_to([0.1, 0.0, 0.5])\nhome()', False, "runtime_halt"),
        ("failed_grasp_halts_subsequent", 'grasp("blue_cube")\nmove_to([0.2, 0.1, 0.5])\nrelease()\nhome()', False, "runtime_halt"),
        ("out_of_bounds_clamped", 'move_to([5.0, -5.0, 0.05])\nhome()', True, "clamped"),
        ("valid_flat_plan", 'p = get_object_position("red_cube")\ngrasp("red_cube")\nmove_to([p[0]+0.05, p[1], 0.495])\nrelease()\nhome()', True, "pass"),
    ]
    results = []
    for name, code, expected_ok, kind in cases:
        sk = DummySkills()
        cap = CaP(sk, physics_client_id=-1)
        ok = cap.execute(code)
        extra = {}
        if kind == "runtime_halt":
            extra["halted_before_move_or_release"] = all(c[0] == "grasp" for c in sk.calls)
        if kind == "clamped":
            extra["clamped_pos"] = sk.calls[0][1] if sk.calls else None
        results.append({
            "case": name,
            "kind": kind,
            "expected_ok": expected_ok,
            "actual_ok": ok,
            "passed": (ok == expected_ok) and extra.get("halted_before_move_or_release", True),
            "error": cap.last_error,
            "failure_code": cap.last_failure_code,
            **extra,
        })
    return {
        "total_cases": len(results),
        "all_passed": all(r["passed"] for r in results),
        "blocked_adversarial": sum(1 for r in results if not r["expected_ok"] and not r["actual_ok"]),
        "total_adversarial": sum(1 for r in results if not r["expected_ok"]),
        "cases": results,
    }


# ---------------------------------------------------------------------------
# 2. E.4 / M5: Occluded XY vs Z vs 3D decomposition on identical 60 queries
# ---------------------------------------------------------------------------
def study_occluded_axis_decomposition() -> dict:
    env = RoboTeachEnv(headless=True, seed=100, include_container=True, include_obstacle=True)
    cam = SimCamera(headless=True, physics_client_id=env.client)
    loc = VisionLocator(cam, env.object_dimensions)
    skills = RobotSkills(env.robot_id, env.objects, loc, control_mode="pd", realtime=False, physics_client_id=env.client)
    skills.home()

    default_xy, default_z, default_3d = [], [], []
    lat082_xy, lat082_z, lat082_3d = [], [], []
    lat120_xy, lat120_z, lat120_3d = [], [], []
    sources = {"top": 0, "multi_lateral": 0, "none": 0}
    lat_views = ["front_isometric", "side_isometric", "opposite_isometric"]

    try:
        for i in range(60):
            if i % 2 == 0:
                continue
            env.reset()
            env.randomize({"stacks": [["red_cube", "blue_cube"], ["green_cube", "red_cube"]], "has_obstacle": False}, seed=2000 + i)
            loc.clear_cache()
            frames = {v: cam.capture_rgbd(v) for v in ("top", *lat_views)}
            for cname in ("blue_cube", "red_cube"):
                gt, _ = p.getBasePositionAndOrientation(env.objects[cname], physicsClientId=env.client)
                info = loc.locate_detailed(cname, cached_frames=frames)
                if info is None:
                    sources["none"] += 1
                    continue
                sources[info["source_view"]] = sources.get(info["source_view"], 0) + 1
                est = info["position"]
                default_xy.append(math.hypot(est[0] - gt[0], est[1] - gt[1]) * 1000.0)
                default_z.append(abs(est[2] - gt[2]) * 1000.0)
                default_3d.append(math.dist(est, gt) * 1000.0)

                # Pure lateral fusion on the EXACT same 60 queries with k=0.82 and k=1.20
                for k_val, lxy, lz, l3 in ((0.82, lat082_xy, lat082_z, lat082_3d), (1.20, lat120_xy, lat120_z, lat120_3d)):
                    centers = []
                    for vn in lat_views:
                        pts = loc._extract_view_cloud(vn, cname, frame=frames[vn])
                        if pts is None:
                            continue
                        surf = np.median(pts, axis=0)
                        eye = np.asarray(cam.VIEWS[vn]["eye"], dtype=np.float64)
                        ray = surf[:2] - eye[:2]
                        nrm = np.linalg.norm(ray)
                        u = ray / nrm if nrm > 1e-6 else np.zeros(2)
                        exy = surf[:2] + u * (0.025 * k_val)
                        ez = float(np.clip(np.median(pts[:, 2]), 0.445, loc.Z_MAX))
                        centers.append([float(exy[0]), float(exy[1]), ez])
                    if centers:
                        med_c = np.median(np.asarray(centers), axis=0)
                        lxy.append(math.hypot(med_c[0] - gt[0], med_c[1] - gt[1]) * 1000.0)
                        lz.append(abs(med_c[2] - gt[2]) * 1000.0)
                        l3.append(math.dist(med_c, gt) * 1000.0)
    finally:
        env.close()

    def pack(xy, z, d3):
        return {
            "n": len(d3),
            "xy_rmse_mm": _rmse(xy),
            "z_rmse_mm": _rmse(z),
            "rmse_3d_mm": _rmse(d3),
            "median_3d_mm": _pct(d3, 50),
            "iqr_3d_mm": round(_pct(d3, 75) - _pct(d3, 25), 2),
            "p95_3d_mm": _pct(d3, 95),
            "xy_median_mm": _pct(xy, 50),
            "xy_iqr_mm": round(_pct(xy, 75) - _pct(xy, 25), 2),
        }

    return {
        "n_scenes": 30,
        "n_occluded_queries": 60,
        "default_source_view_counts": sources,
        "default_vision_locator_top_min24": pack(default_xy, default_z, default_3d),
        "pure_lateral_k082": pack(lat082_xy, lat082_z, lat082_3d),
        "pure_lateral_k120": pack(lat120_xy, lat120_z, lat120_3d),
    }


# ---------------------------------------------------------------------------
# 3. M5: Grasp success vs injected localization error (0..45 mm)
# ---------------------------------------------------------------------------
def study_grasp_error_curve() -> dict:
    class PerturbedLocator:
        def __init__(self, env):
            self.env = env
            self.offset = [0.0, 0.0]
            self._last_metadata = {}

        def clear_cache(self):
            pass

        def locate_all_detailed(self):
            return {"red_cube": {"position": self.locate("red_cube"), "z_top": 0.47}}

        def locate(self, name):
            pos, _ = p.getBasePositionAndOrientation(self.env.objects[name], physicsClientId=self.env.client)
            return [pos[0] + self.offset[0], pos[1] + self.offset[1], pos[2]]

    env = RoboTeachEnv(headless=True, seed=200, include_container=False, include_obstacle=False)
    ploc = PerturbedLocator(env)
    skills = RobotSkills(env.robot_id, env.objects, ploc, control_mode="pd", realtime=False, physics_client_id=env.client)
    priors = dict(DEFAULT_KINEMATIC_PRIORS, auto_safe_lift=True)
    skills.configure_params(priors)

    offsets_mm = [0, 5, 10, 15, 20, 25, 30, 35, 40, 45]
    n_trials = 16
    curve = []
    rng = random.Random(42)
    try:
        for err_mm in offsets_mm:
            ok = 0
            for t in range(n_trials):
                env.reset()
                env.randomize({"stacks": [], "has_obstacle": False}, seed=9100 + err_mm * 31 + t)
                skills.home()
                ang = (2.0 * math.pi * t) / n_trials + rng.uniform(-0.1, 0.1)
                ploc.offset = [(err_mm / 1000.0) * math.cos(ang), (err_mm / 1000.0) * math.sin(ang)]
                res = skills.grasp("red_cube")
                if res:
                    ok += 1
                    skills.release()
            curve.append({
                "error_mm": err_mm,
                "success": ok,
                "trials": n_trials,
                "rate_pct": round(100.0 * ok / n_trials, 1),
                "ci95_pct": list(wilson_ci(ok, n_trials)),
            })
    finally:
        env.close()
    return {"offsets_mm": offsets_mm, "trials_per_offset": n_trials, "curve": curve}


# ---------------------------------------------------------------------------
# 4. M5: Chromatic segmentation robustness (illumination / sensor noise / tint)
# ---------------------------------------------------------------------------
def study_chromatic_robustness() -> dict:
    env = RoboTeachEnv(headless=True, seed=300, include_container=True, include_obstacle=True)
    cam = SimCamera(headless=True, physics_client_id=env.client)
    loc = VisionLocator(cam, env.object_dimensions)
    skills = RobotSkills(env.robot_id, env.objects, loc, control_mode="pd", realtime=False, physics_client_id=env.client)
    skills.home()

    conds = [
        ("nominal", 1.0, 0.0, (0, 0, 0)),
        ("dim_0.70x", 0.70, 0.0, (0, 0, 0)),
        ("dim_0.85x", 0.85, 0.0, (0, 0, 0)),
        ("bright_1.15x", 1.15, 0.0, (0, 0, 0)),
        ("bright_1.30x", 1.30, 0.0, (0, 0, 0)),
        ("rgb_noise_sd15", 1.0, 15.0, (0, 0, 0)),
        ("rgb_noise_sd30", 1.0, 30.0, (0, 0, 0)),
        ("warm_tint_+25R_-15B", 1.0, 0.0, (25, 5, -15)),
        ("low_contrast_0.6", "contrast_0.6", 0.0, (0, 0, 0)),
    ]
    cubes = ("red_cube", "blue_cube", "green_cube", "yellow_cube")
    out = {}
    rng = np.random.default_rng(123)
    try:
        # Capture 20 scenes once so every illumination condition is paired on identical frames
        cached_scenes = []
        for s in range(20):
            env.reset()
            env.randomize({"stacks": [], "has_obstacle": False}, seed=9500 + s)
            frames = {v: cam.capture_rgbd(v) for v in ("top", "front_isometric", "side_isometric", "opposite_isometric")}
            gts = {c: p.getBasePositionAndOrientation(env.objects[c], physicsClientId=env.client)[0] for c in cubes}
            cached_scenes.append((frames, gts))

        for label, gain, noise_sd, tint in conds:
            errs = []
            detected = 0
            total = 20 * len(cubes)
            for frames, gts in cached_scenes:
                mod_frames = {}
                for vn, (rgb, depth, vm, pm) in frames.items():
                    arr = rgb.astype(np.float32)
                    if gain == "contrast_0.6":
                        arr = 128.0 + 0.6 * (arr - 128.0)
                    else:
                        arr = arr * float(gain)
                    if any(tint):
                        arr[:, :, 0] += tint[0]
                        arr[:, :, 1] += tint[1]
                        arr[:, :, 2] += tint[2]
                    if noise_sd > 0:
                        arr += rng.normal(0.0, noise_sd, size=arr.shape)
                    mod_frames[vn] = (np.clip(arr, 0, 255).astype(np.uint8), depth, vm, pm)
                loc.clear_cache()
                for c in cubes:
                    info = loc.locate_detailed(c, cached_frames=mod_frames)
                    if info is not None:
                        detected += 1
                        errs.append(math.dist(info["position"], gts[c]) * 1000.0)
            out[label] = {
                "detected": detected,
                "total": total,
                "detection_rate_pct": round(100.0 * detected / total, 1),
                "rmse_3d_mm": _rmse(errs),
                "median_3d_mm": _pct(errs, 50),
            }
    finally:
        env.close()
    return out


# ---------------------------------------------------------------------------
# Reusable parallel rule_planner runner for studies 5, 6, 7, 8, 9
# ---------------------------------------------------------------------------
def _rule_worker(cfg: dict) -> dict:
    seeds = cfg["seeds"]
    cmd = cfg["cmd"]
    canonical_cmd = cfg["canonical_cmd"]
    priors = dict(cfg.get("priors") or DEFAULT_KINEMATIC_PRIORS)
    priors["auto_safe_lift"] = bool(cfg.get("auto_safe_lift", True))
    k_ray = float(cfg.get("k_ray", 0.82))
    xy_thresh = float(cfg.get("xy_thresh", 0.035))
    z_cap = float(cfg.get("z_cap", 0.82))
    domain_rand = bool(cfg.get("domain_randomization", False))
    dr_mode = cfg.get("dr_mode", "none")  # none|mass|friction_dr|depth|extrinsics|full|lowfric|cube_only_lowfric
    friction_spec = cfg.get("friction")

    env = RoboTeachEnv(headless=True, seed=500, include_container=True, include_obstacle=False)
    camera = SimCamera(headless=True, physics_client_id=env.client)
    loc = VisionLocator(camera, env.object_dimensions)
    if abs(k_ray - 0.82) > 1e-6:
        # Monkey-patch lateral ray factor cleanly via subclass/override
        orig_locate = loc.locate_detailed

        def locate_k(object_name, cached_frames=None):
            if object_name not in loc.object_dimensions:
                return None
            spec_o = loc.object_dimensions[object_name]
            half = spec_o.get("half_extents", [0.025, 0.025, 0.025])
            top_frame = cached_frames.get("top") if cached_frames is not None else None
            top_pts = loc._extract_view_cloud("top", object_name, frame=top_frame)
            if top_pts is not None and len(top_pts) >= 24:
                return orig_locate(object_name, cached_frames=cached_frames)
            lateral_views = ["front_isometric", "side_isometric", "opposite_isometric"]
            fused_centers, all_pts = [], []
            for vname in lateral_views:
                lat_frame = None
                if cached_frames is not None:
                    if vname not in cached_frames:
                        cached_frames[vname] = camera.capture_rgbd(vname)
                    lat_frame = cached_frames[vname]
                pts = loc._extract_view_cloud(vname, object_name, frame=lat_frame)
                if pts is None:
                    continue
                all_pts.append(pts)
                surf_med = np.median(pts, axis=0)
                eye = np.asarray(camera.VIEWS[vname]["eye"], dtype=np.float64)
                horiz_ray = surf_med[:2] - eye[:2]
                norm = np.linalg.norm(horiz_ray)
                horiz_unit = horiz_ray / norm if norm > 1e-6 else np.zeros(2)
                est_xy = surf_med[:2] + horiz_unit * (half[0] * k_ray)
                est_z = float(np.clip(np.median(pts[:, 2]), 0.445, loc.Z_MAX))
                fused_centers.append([float(est_xy[0]), float(est_xy[1]), est_z])
            if fused_centers:
                pos = np.median(np.asarray(fused_centers), axis=0).tolist()
                merged = np.concatenate(all_pts, axis=0)
                info = {
                    "position": pos,
                    "z_top": float(pos[2] + half[2]),
                    "bbox_min": np.percentile(merged, 5, axis=0).tolist(),
                    "bbox_max": np.percentile(merged, 95, axis=0).tolist(),
                    "occluded_from_top": True,
                    "source_view": "multi_lateral",
                }
                loc._last_known[object_name] = list(pos)
                loc._last_metadata[object_name] = info
                return info
            return orig_locate(object_name, cached_frames=cached_frames)

        loc.locate_detailed = locate_k

    skills = RobotSkills(env.robot_id, env.objects, loc, control_mode="pd", realtime=False, physics_client_id=env.client)
    if abs(xy_thresh - 0.035) > 1e-6 or abs(z_cap - 0.82) > 1e-6:
        def custom_safe_z():
            base_z = float(skills.policy_params.get("transit_z", 0.64))
            if not skills.policy_params.get("auto_safe_lift", True):
                return base_z
            details = getattr(skills.vision_locator, "_last_metadata", None)
            if not details or len(details) < 4:
                details = skills.vision_locator.locate_all_detailed()
            max_top = max([0.47] + [float(info.get("z_top", 0.47)) for info in details.values()])
            return max(base_z, min(z_cap, max_top + 0.11))

        def custom_move_to(position):
            x = max(-0.35, min(0.40, float(position[0])))
            y = max(-0.32, min(0.35, float(position[1])))
            z = max(0.43, min(0.84, float(position[2])))
            if not skills.policy_params.get("auto_safe_lift", True):
                return skills._ik_move([x, y, z], duration_steps=150)
            cur = skills.get_ee_pos()
            xy_dist = math.hypot(cur[0] - x, cur[1] - y)
            sz = max(custom_safe_z(), min(z_cap, z + 0.085))
            if xy_dist > xy_thresh:
                if cur[2] < sz - 0.005:
                    skills._ik_move([cur[0], cur[1], sz], duration_steps=110)
                skills._ik_move([x, y, sz], duration_steps=140)
                return skills._ik_move([x, y, z], duration_steps=130)
            return skills._ik_move([x, y, z], duration_steps=140)

        skills.get_safe_z = custom_safe_z
        skills.move_to = custom_move_to

    ont = CanonicalTaskOntology(llm_client=None)
    oracle = GroundTruthOracle(env)
    cap = CaP(skills, physics_client_id=env.client)
    monitor = WallContactMonitor(env)
    monitor.install()

    spec = ont.parse(canonical_cmd)
    eval_spec = ont.parse(cmd)
    scene_cfg = spec.to_scene_config()
    checkpoints = ont.decompose_checkpoints(eval_spec)

    recs = []
    try:
        for seed in seeds:
            t0 = time.perf_counter()
            if dr_mode == "depth":
                camera.set_perturbation(enabled=True, seed=seed, depth_noise_mm=3.0, extrinsics_mm=0.0, extrinsics_deg=0.0)
            elif dr_mode == "extrinsics":
                camera.set_perturbation(enabled=True, seed=seed, depth_noise_mm=0.0, extrinsics_mm=3.0, extrinsics_deg=1.5)
            elif dr_mode == "full" or domain_rand:
                camera.set_perturbation(enabled=True, seed=seed, depth_noise_mm=3.0, extrinsics_mm=3.0, extrinsics_deg=1.5)
            else:
                camera.set_perturbation(enabled=False, seed=seed)

            env.reset()
            env.randomize(scene_cfg, seed=seed, domain_randomization=(dr_mode == "full" or domain_rand))

            rng = random.Random(seed * 313 + 7)
            if dr_mode == "mass":
                for name, oid in env.objects.items():
                    if name.endswith("_cube"):
                        p.changeDynamics(oid, -1, mass=rng.uniform(0.084, 0.156), physicsClientId=env.client)
            elif dr_mode == "friction_dr":
                for name, oid in env.objects.items():
                    if name.endswith("_cube"):
                        p.changeDynamics(oid, -1, lateralFriction=rng.uniform(1.2, 2.8), physicsClientId=env.client)
                p.changeDynamics(env.table, -1, lateralFriction=rng.uniform(1.0, 2.2), physicsClientId=env.client)
            elif dr_mode == "cube_only_lowfric":
                for name, oid in env.objects.items():
                    if name.endswith("_cube"):
                        p.changeDynamics(oid, -1, lateralFriction=0.45, physicsClientId=env.client)
            elif friction_spec:
                _apply_friction(env, friction_spec, seed)

            skills.home()
            skills.configure_params(priors)
            monitor.reset()

            perc_s = 0.0
            exec_s = 0.0
            ok_all = True
            for cp_idx, _cp in enumerate(checkpoints):
                loc.clear_cache()
                tp0 = time.perf_counter()
                collect_scene(loc)
                perc_s += time.perf_counter() - tp0
                plan = deterministic_plan(eval_spec, cp_idx, priors)
                te0 = time.perf_counter()
                if not plan or not cap.execute(plan, scorer=None, enable_step_integrity=False):
                    ok_all = False
                    skills.home()
                    exec_s += time.perf_counter() - te0
                    break
                skills.home()
                exec_s += time.perf_counter() - te0

            gt = oracle.evaluate(spec)
            success = bool(ok_all and gt["success"])
            # record max upper-cube tilt & stack z for Tower diagnostics
            tilts = []
            zs = []
            if cfg.get("log_tower_physics"):
                for cname in spec.ordered_objects:
                    pos, orn = oracle._pose(cname)
                    zs.append(round(pos[2], 4))
                    tilts.append(round(oracle._tilt_rad(orn), 4))
            recs.append({
                "seed": seed,
                "success": success,
                "wall_hit": bool(monitor.robot_hits > 0 or monitor.cube_hits > 0),
                "perc_s": round(perc_s, 3),
                "exec_s": round(exec_s, 3),
                "total_s": round(time.perf_counter() - t0, 3),
                "tilts": tilts,
                "zs": zs,
            })
    finally:
        env.close()
    return {"records": recs}


def run_rule_suite(seed_offset: int = 0, workers: int = 8, tasks=None, **opts) -> dict:
    task_list = tasks if tasks is not None else BENCHMARK_TASKS
    per_task = {}
    total_ok = 0
    total_n = 0
    wall_hits = 0
    wall_strict_ok = 0
    perc_times, exec_times, tot_times = [], [], []
    tower_tilts, tower_zs = [], []

    ctx = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(max_workers=workers, mp_context=ctx) as pool:
        futs = []
        for t_idx, item in enumerate(task_list):
            seeds = [s + seed_offset for s in _seeds(t_idx, 30)]
            chunks = [seeds[i::workers] for i in range(workers) if seeds[i::workers]]
            futs.append((item["id"], [pool.submit(_rule_worker, dict(seeds=ch, cmd=item["synonym_tr"], canonical_cmd=item["command_tr"], **opts)) for ch in chunks]))
        for tid, flist in futs:
            recs = [r for f in flist for r in f.result()["records"]]
            ok = sum(r["success"] for r in recs)
            ws = sum(r["success"] and not (tid == "T6_OBSTACLE_CLEARANCE" and r["wall_hit"]) for r in recs)
            wh = sum(r["wall_hit"] for r in recs) if tid == "T6_OBSTACLE_CLEARANCE" else 0
            per_task[tid] = {"success": ok, "trials": len(recs), "wall_hits": wh}
            total_ok += ok
            total_n += len(recs)
            wall_hits += wh
            wall_strict_ok += ws
            perc_times.extend(r["perc_s"] for r in recs)
            exec_times.extend(r["exec_s"] for r in recs)
            tot_times.extend(r["total_s"] for r in recs)
            if tid == "T1_STACK_ORDERED" and opts.get("log_tower_physics"):
                for r in recs:
                    if len(r["tilts"]) == 4:
                        tower_tilts.append(max(r["tilts"][1:]))
                        tower_zs.append(r["zs"])

    out = {
        "total_success": total_ok,
        "total_trials": total_n,
        "rate_pct": round(100.0 * total_ok / max(1, total_n), 2),
        "ci95_pct": list(wilson_ci(total_ok, total_n)),
        "wall_strict_total": wall_strict_ok,
        "obstacle_wall_hits": wall_hits,
        "per_task": per_task,
        "timing_mean_s": {
            "perception": round(statistics.mean(perc_times), 3),
            "execution": round(statistics.mean(exec_times), 3),
            "total": round(statistics.mean(tot_times), 3),
        },
    }
    if tower_tilts:
        out["tower_physics"] = {
            "median_max_upper_tilt_rad": round(statistics.median(tower_tilts), 4),
            "mean_max_upper_tilt_rad": round(statistics.mean(tower_tilts), 4),
            "frac_tilt_gt_035": round(sum(1 for t in tower_tilts if t > 0.35) / len(tower_tilts), 3),
            "mean_layer_z": [round(statistics.mean(z[i] for z in tower_zs), 4) for i in range(4)],
        }
    return out


# ---------------------------------------------------------------------------
# 8. D.5: Oracle parameter search stability for 3 vs 5 vs 10 scenes per candidate
# ---------------------------------------------------------------------------
def _oracle_grid_task(cfg: dict) -> dict:
    t_idx, item = cfg["t_idx"], cfg["item"]
    max_scenes = cfg["max_scenes"]
    env = RoboTeachEnv(headless=True, seed=500, include_container=True, include_obstacle=False)
    camera = SimCamera(headless=True, physics_client_id=env.client)
    loc = VisionLocator(camera, env.object_dimensions)
    skills = RobotSkills(env.robot_id, env.objects, loc, control_mode="pd", realtime=False, physics_client_id=env.client)
    ont = CanonicalTaskOntology(llm_client=None)
    oracle = GroundTruthOracle(env)
    cap = CaP(skills, physics_client_id=env.client)
    spec = ont.parse(item["command_tr"])
    space = SEARCH_SPACE[spec.canonical_type]
    names = list(space.keys())
    grid_results = []
    try:
        for values in itertools.product(*[space[n] for n in names]):
            priors = dict(DEFAULT_KINEMATIC_PRIORS)
            priors.update(dict(zip(names, values)))
            priors["auto_safe_lift"] = False
            outcomes = []
            for s in range(max_scenes):
                env.reset()
                env.randomize(spec.to_scene_config(), seed=6000 + t_idx * 100 + s)
                skills.home()
                skills.configure_params(priors)
                ok_all = True
                for cp_idx, _ in enumerate(ont.decompose_checkpoints(spec)):
                    loc.clear_cache()
                    collect_scene(loc)
                    plan = deterministic_plan(spec, cp_idx, priors)
                    if not plan or not cap.execute(plan, scorer=None, enable_step_integrity=False):
                        ok_all = False
                        skills.home()
                        break
                    skills.home()
                gt = oracle.evaluate(spec)
                outcomes.append(int(bool(ok_all and gt["success"])))
            grid_results.append({"settings": dict(zip(names, values)), "outcomes_10": outcomes})
    finally:
        env.close()

    def dist(c):
        return sum(abs(c["settings"][n] - DEFAULT_KINEMATIC_PRIORS[n]) for n in names)

    picks = {}
    for k_sc in (3, 5, 10):
        best = max(grid_results, key=lambda c: (sum(c["outcomes_10"][:k_sc]), -dist(c)))
        ties = sum(1 for c in grid_results if sum(c["outcomes_10"][:k_sc]) == sum(best["outcomes_10"][:k_sc]))
        picks[f"n_{k_sc}"] = {
            "chosen": best["settings"],
            "score": sum(best["outcomes_10"][:k_sc]),
            "n_tied_top": ties,
        }
    return {"task_id": item["id"], "picks": picks, "grid": grid_results}


def study_oracle_search_sample_size(workers: int = 6) -> dict:
    ctx = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(max_workers=workers, mp_context=ctx) as pool:
        res = list(pool.map(_oracle_grid_task, [{"t_idx": i, "item": it, "max_scenes": 10} for i, it in enumerate(BENCHMARK_TASKS)]))
    return {r["task_id"]: r["picks"] for r in res}


def main():
    t_start = time.time()
    out = {}
    print("[1/7] AST & runtime safety suite...", flush=True)
    out["m10_ast_safety"] = study_ast_safety()
    print("  AST all_passed:", out["m10_ast_safety"]["all_passed"], flush=True)

    print("[2/7] Occluded XY vs Z vs 3D decomposition...", flush=True)
    out["e4_occluded_axis_decomposition"] = study_occluded_axis_decomposition()
    print("  sources:", out["e4_occluded_axis_decomposition"]["default_source_view_counts"], flush=True)

    print("[3/7] Grasp success vs localization error curve...", flush=True)
    out["m5_grasp_error_curve"] = study_grasp_error_curve()
    print("  curve rates:", [(c["error_mm"], c["rate_pct"]) for c in out["m5_grasp_error_curve"]["curve"]], flush=True)

    print("[4/7] Chromatic segmentation robustness...", flush=True)
    out["m5_chromatic_robustness"] = study_chromatic_robustness()
    print("  chromatic:", {k: (v["detection_rate_pct"], v["rmse_3d_mm"]) for k, v in out["m5_chromatic_robustness"].items()}, flush=True)

    print("[5/7] k=0.82 vs k=1.20 on rule_planner (eval + unseen seeds)...", flush=True)
    out["d7_k_sensitivity_rule"] = {
        "eval_k082": run_rule_suite(seed_offset=0, workers=8, k_ray=0.82, log_tower_physics=True),
        "eval_k120": run_rule_suite(seed_offset=0, workers=8, k_ray=1.20),
        "unseen_k082": run_rule_suite(seed_offset=2000, workers=8, k_ray=0.82),
        "unseen_k120": run_rule_suite(seed_offset=2000, workers=8, k_ray=1.20),
    }
    print("  k sensitivity:", {k: v["total_success"] for k, v in out["d7_k_sensitivity_rule"].items()}, flush=True)

    print("[6/7] Safe transit height sweep + factor-separated DR/friction...", flush=True)
    out["m6_safe_lift_sweep_rule"] = {
        "thresh_15mm_cap_82cm": run_rule_suite(workers=8, xy_thresh=0.015, z_cap=0.82),
        "thresh_35mm_cap_82cm": out["d7_k_sensitivity_rule"]["eval_k082"],
        "thresh_60mm_cap_82cm": run_rule_suite(workers=8, xy_thresh=0.060, z_cap=0.82),
        "thresh_35mm_cap_72cm": run_rule_suite(workers=8, xy_thresh=0.035, z_cap=0.72),
    }
    out["m9_factor_separated_dr_rule"] = {
        "nominal": out["d7_k_sensitivity_rule"]["eval_k082"],
        "mass_only": run_rule_suite(workers=8, dr_mode="mass"),
        "friction_dr_only": run_rule_suite(workers=8, dr_mode="friction_dr"),
        "depth_noise_only": run_rule_suite(workers=8, dr_mode="depth"),
        "extrinsics_only": run_rule_suite(workers=8, dr_mode="extrinsics"),
        "full_dr_rep1": run_rule_suite(workers=8, dr_mode="full", seed_offset=0),
        "full_dr_rep2": run_rule_suite(workers=8, dr_mode="full", seed_offset=10000),
        "full_dr_rep3": run_rule_suite(workers=8, dr_mode="full", seed_offset=20000),
        "lowfric_03_06": run_rule_suite(workers=8, friction={"low": 0.3, "high": 0.6}, log_tower_physics=True),
        "lowfric_cubes_only_045": run_rule_suite(workers=8, dr_mode="cube_only_lowfric", log_tower_physics=True),
    }
    print("  safe lift sweep:", {k: (v["total_success"], v["obstacle_wall_hits"]) for k, v in out["m6_safe_lift_sweep_rule"].items()}, flush=True)
    print("  DR factors:", {k: v["total_success"] for k, v in out["m9_factor_separated_dr_rule"].items()}, flush=True)

    print("[7/7] Oracle search sample-size stability (3 vs 5 vs 10 scenes)...", flush=True)
    out["d5_oracle_search_stability"] = study_oracle_search_sample_size(workers=6)

    out["elapsed_total_s"] = round(time.time() - t_start, 1)
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)
    print(f"Saved {OUT_PATH} in {out['elapsed_total_s']} s", flush=True)


if __name__ == "__main__":
    main()
