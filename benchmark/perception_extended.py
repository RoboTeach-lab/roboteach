"""Offline PyBullet Perception & Non-Cuboid Geometry Sensitivity Benchmark ($0 API cost)."""
import json
import math
import os
import random
import sys
import numpy as np
import pybullet as p

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from benchmark.ablation_suite import naive_single_view_locate
from evaluation.stats import scene_clustered_bootstrap_ci, wilson_ci
from perception.vision_locator import VisionLocator
from simulation.camera import SimCamera
from simulation.env import RoboTeachEnv
from skills.primitives import RobotSkills

CUBE_NAMES = ("red_cube", "blue_cube", "green_cube", "yellow_cube")
ALL_SIX = ("red_cube", "blue_cube", "green_cube", "yellow_cube", "brown_box", "obstacle_wall")


class MiscalibratedCameraAdapter:
    """Renders RGB-D with perturbed extrinsics/depth noise, returns nominal deprojection view matrix."""

    VIEWS = SimCamera.VIEWS

    def __init__(self, camera: SimCamera):
        self.base = camera
        self._nominal_vms = {
            name: p.computeViewMatrix(v["eye"], v["target"], v["up"]) for name, v in SimCamera.VIEWS.items()
        }

    def capture_rgbd(self, view_name: str = "top"):
        rgb, depth, _perturbed_vm, proj_matrix = self.base.capture_rgbd(view_name)
        return rgb, depth, self._nominal_vms[view_name], proj_matrix

    def pixel_to_world(self, px: float, py: float, depth_val: float, view_matrix):
        return self.base.pixel_to_world(px, py, depth_val, view_matrix)

    def deproject_pixels_to_world(self, xs, ys, depths, view_matrix):
        return self.base.deproject_pixels_to_world(xs, ys, depths, view_matrix)


def _summarize_clusters(clusters: list[list[float]], total_queries: int, n_boot: int = 2000) -> dict:
    det_clusters = [[e for e in sc if e is not None] for sc in clusters]
    det_nonempty = [sc for sc in det_clusters if sc]
    detected = sum(len(sc) for sc in det_nonempty)
    lt20_ind = [[100.0 if (e is not None and e < 20.0) else 0.0 for e in sc] for sc in clusters]
    lt40_ind = [[100.0 if (e is not None and e < 40.0) else 0.0 for e in sc] for sc in clusters]
    all_vals = sorted(e for sc in det_nonempty for e in sc)
    q25 = float(np.percentile(all_vals, 25)) if all_vals else 0.0
    q75 = float(np.percentile(all_vals, 75)) if all_vals else 0.0
    return {
        "n_scenes": len(clusters),
        "n_queries": total_queries,
        "detected": detected,
        "detection_rate_pct": round(100.0 * detected / max(1, total_queries), 2),
        "rmse_mm": scene_clustered_bootstrap_ci(det_nonempty, "rmse", n_boot=n_boot, seed=42),
        "mae_mm": scene_clustered_bootstrap_ci(det_nonempty, "mae", n_boot=n_boot, seed=42),
        "median_mm": scene_clustered_bootstrap_ci(det_nonempty, "median", n_boot=n_boot, seed=42),
        "iqr_mm": scene_clustered_bootstrap_ci(det_nonempty, "iqr", n_boot=n_boot, seed=42),
        "q25_q75_mm": [round(q25, 2), round(q75, 2)],
        "lt_20mm_pct": scene_clustered_bootstrap_ci(lt20_ind, "mean", n_boot=n_boot, seed=42),
        "lt_40mm_pct": scene_clustered_bootstrap_ci(lt40_ind, "mean", n_boot=n_boot, seed=42),
    }


def run_regime(regime: str, num_scenes: int = 60) -> dict:
    """Evaluates nominal, perturbed-matched, or true-extrinsic-miscalibration perception."""
    env = RoboTeachEnv(headless=True, seed=100, include_container=True, include_obstacle=True)
    raw_cam = SimCamera(headless=True, physics_client_id=env.client)
    active_cam = MiscalibratedCameraAdapter(raw_cam) if regime == "true_extrinsic_miscalibration" else raw_cam
    locator = VisionLocator(active_cam, env.object_dimensions)
    skills = RobotSkills(env.robot_id, env.objects, locator, control_mode="pd", realtime=False, physics_client_id=env.client)
    skills.home()
    perturbed = regime != "nominal"

    unocc_naive_4, unocc_prop_4 = [], []
    unocc_naive_6, unocc_prop_6 = [], []
    occ_naive, occ_prop = [], []

    try:
        for i in range(num_scenes):
            raw_cam.set_perturbation(
                enabled=perturbed, seed=9000 + i, depth_noise_mm=3.0, extrinsics_mm=3.0, extrinsics_deg=1.5
            )
            env.reset()
            if i % 2 == 0:
                env.randomize({"stacks": [], "has_obstacle": True}, seed=1000 + i, domain_randomization=perturbed)
                locator.clear_cache()
                top_frame = active_cam.capture_rgbd("top")
                prop_all = locator.locate_all_detailed()
                sn4, sp4, sn6, sp6 = [], [], [], []
                for name in ALL_SIX:
                    gt_pos, _ = p.getBasePositionAndOrientation(env.objects[name], physicsClientId=env.client)
                    est_n = naive_single_view_locate(active_cam, locator, name, frame=top_frame)
                    est_p = prop_all.get(name, {}).get("position")
                    en = math.dist(est_n, gt_pos) * 1000.0 if est_n is not None else None
                    ep = math.dist(est_p, gt_pos) * 1000.0 if est_p is not None else None
                    sn6.append(en)
                    sp6.append(ep)
                    if name in CUBE_NAMES:
                        sn4.append(en)
                        sp4.append(ep)
                unocc_naive_4.append(sn4)
                unocc_prop_4.append(sp4)
                unocc_naive_6.append(sn6)
                unocc_prop_6.append(sp6)
            else:
                env.randomize(
                    {"stacks": [["red_cube", "blue_cube"], ["green_cube", "red_cube"]], "has_obstacle": False},
                    seed=2000 + i,
                )
                locator.clear_cache()
                top_frame = active_cam.capture_rgbd("top")
                prop_all = locator.locate_all_detailed()
                sn_occ, sp_occ = [], []
                for occ_cube in ("blue_cube", "red_cube"):
                    gt_pos, _ = p.getBasePositionAndOrientation(env.objects[occ_cube], physicsClientId=env.client)
                    est_n = naive_single_view_locate(active_cam, locator, occ_cube, frame=top_frame)
                    est_p = prop_all.get(occ_cube, {}).get("position")
                    sn_occ.append(math.dist(est_n, gt_pos) * 1000.0 if est_n is not None else None)
                    sp_occ.append(math.dist(est_p, gt_pos) * 1000.0 if est_p is not None else None)
                occ_naive.append(sn_occ)
                occ_prop.append(sp_occ)
    finally:
        env.close()

    return {
        "regime": regime,
        "unoccluded_4_cubes_n120": {
            "naive_single_view": _summarize_clusters(unocc_naive_4, 120),
            "proposed_4view": _summarize_clusters(unocc_prop_4, 120),
        },
        "unoccluded_all_6_objects_n180": {
            "naive_single_view": _summarize_clusters(unocc_naive_6, 180),
            "proposed_4view": _summarize_clusters(unocc_prop_6, 180),
        },
        "occluded_stacked_n60": {
            "naive_single_view": _summarize_clusters(occ_naive, 60),
            "proposed_4view": _summarize_clusters(occ_prop, 60),
        },
    }


def _create_shape(client: int, shape: str) -> tuple[int, float]:
    rgba = [0.95, 0.08, 0.08, 1.0]
    if shape == "upright_cylinder":
        vis = p.createVisualShape(p.GEOM_CYLINDER, radius=0.024, length=0.056, rgbaColor=rgba, physicsClientId=client)
        col = p.createCollisionShape(p.GEOM_CYLINDER, radius=0.024, height=0.056, physicsClientId=client)
        hz = 0.028
    elif shape == "elongated_block":
        he = [0.048, 0.021, 0.021]
        vis = p.createVisualShape(p.GEOM_BOX, halfExtents=he, rgbaColor=rgba, physicsClientId=client)
        col = p.createCollisionShape(p.GEOM_BOX, halfExtents=he, physicsClientId=client)
        hz = 0.021
    else:
        he = [0.025, 0.025, 0.025]
        vis = p.createVisualShape(p.GEOM_BOX, halfExtents=he, rgbaColor=rgba, physicsClientId=client)
        col = p.createCollisionShape(p.GEOM_BOX, halfExtents=he, physicsClientId=client)
        hz = 0.025
    oid = p.createMultiBody(0.12, col, vis, [0.85, 0.85, 0.45], physicsClientId=client)
    p.changeDynamics(
        oid, -1, lateralFriction=1.6, spinningFriction=0.15, rollingFriction=0.01,
        linearDamping=0.15, angularDamping=0.20, frictionAnchor=1, restitution=0.0, physicsClientId=client,
    )
    return oid, hz


def run_non_cuboid_geometry_check(num_scenes: int = 30) -> dict:
    """30-scene non-cuboid check comparing localization error and PD grasp success vs 50 mm cubes."""
    env = RoboTeachEnv(headless=True, seed=600, include_container=False, include_obstacle=False)
    camera = SimCamera(headless=True, physics_client_id=env.client)
    locator = VisionLocator(camera, env.object_dimensions)
    skills = RobotSkills(env.robot_id, env.objects, locator, control_mode="pd", realtime=False, physics_client_id=env.client)
    orig_red = env.objects["red_cube"]
    shapes = {
        "cube_50mm": _create_shape(env.client, "cube_50mm"),
        "upright_cylinder": _create_shape(env.client, "upright_cylinder"),
        "elongated_block": _create_shape(env.client, "elongated_block"),
    }
    stats = {k: {"errs": [], "grasps": []} for k in shapes}
    park = [0.85, 0.85, 0.45]

    try:
        for i in range(num_scenes):
            rng = random.Random(6000 + i)
            tx, ty = rng.uniform(0.08, 0.22), rng.uniform(-0.18, 0.08)
            yaw = rng.uniform(-math.pi / 2.0, math.pi / 2.0)
            orn = p.getQuaternionFromEuler([0.0, 0.0, yaw])
            for sname, (oid, hz) in shapes.items():
                env.reset()
                for idx_c, cname in enumerate(CUBE_NAMES):
                    p.resetBasePositionAndOrientation(env.objects[cname], [0.85, -0.5 - 0.1 * idx_c, 0.45], [0, 0, 0, 1], physicsClientId=env.client)
                p.resetBasePositionAndOrientation(orig_red, [0.85, -0.9, 0.45], [0, 0, 0, 1], physicsClientId=env.client)
                for other_name, (other_id, _) in shapes.items():
                    if other_name != sname:
                        p.resetBasePositionAndOrientation(other_id, park, [0, 0, 0, 1], physicsClientId=env.client)
                        p.resetBaseVelocity(other_id, [0, 0, 0], [0, 0, 0], physicsClientId=env.client)
                p.resetBasePositionAndOrientation(oid, [tx, ty, 0.42 + hz], orn, physicsClientId=env.client)
                p.resetBaseVelocity(oid, [0, 0, 0], [0, 0, 0], physicsClientId=env.client)
                for _ in range(60):
                    p.stepSimulation(physicsClientId=env.client)
                skills.home()
                env.objects["red_cube"] = oid
                locator.clear_cache()
                gt_pos, _ = p.getBasePositionAndOrientation(oid, physicsClientId=env.client)
                est = locator.locate("red_cube")
                err_mm = math.dist(est, gt_pos) * 1000.0 if est is not None else None
                stats[sname]["errs"].append([err_mm] if err_mm is not None else [])
                grasp_ok = bool(skills.grasp("red_cube"))
                stats[sname]["grasps"].append(grasp_ok)
                if grasp_ok:
                    skills.release()
                skills.home()
                env.objects["red_cube"] = orig_red
    finally:
        env.close()

    out = {"n_scenes": num_scenes, "shapes": {}}
    spec_desc = {
        "cube_50mm": "50x50x50 mm cube, random yaw",
        "upright_cylinder": "48 mm diameter x 56 mm height upright cylinder, random yaw",
        "elongated_block": "96x42x42 mm elongated rectangular block, random yaw",
    }
    for sname, rec in stats.items():
        g_succ = sum(rec["grasps"])
        loc_sum = _summarize_clusters(rec["errs"], num_scenes, n_boot=2000)
        out["shapes"][sname] = {
            "geometry": spec_desc[sname],
            "localization": loc_sum,
            "grasp_success": g_succ,
            "grasp_trials": num_scenes,
            "grasp_sr_pct": round(100.0 * g_succ / num_scenes, 2),
            "grasp_wilson_ci95_pct": list(wilson_ci(g_succ, num_scenes)),
        }
    return out


def main():
    regimes = {
        r: run_regime(r, num_scenes=60)
        for r in ("nominal", "perturbed_render_and_deproj", "true_extrinsic_miscalibration")
    }
    non_cuboid = run_non_cuboid_geometry_check(num_scenes=30)
    payload = {
        "api_cost_usd": 0.0,
        "bootstrap": {"method": "scene_clustered", "n_boot": 2000, "seed": 42},
        "regimes": regimes,
        "non_cuboid_geometry_check": non_cuboid,
    }
    out_path = os.path.join(os.path.dirname(__file__), "results", "perception_clustered_benchmark.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)
    print("WROTE:", out_path)
    for r, d in regimes.items():
        c4 = d["unoccluded_4_cubes_n120"]
        a6 = d["unoccluded_all_6_objects_n180"]
        occ = d["occluded_stacked_n60"]
        print(
            f"[{r}] 4cubes(N/P)={c4['naive_single_view']['rmse_mm']['estimate']}/{c4['proposed_4view']['rmse_mm']['estimate']} mm | "
            f"all6(N/P)={a6['naive_single_view']['rmse_mm']['estimate']}/{a6['proposed_4view']['rmse_mm']['estimate']} mm | "
            f"occ_RMSE(N/P)={occ['naive_single_view']['rmse_mm']['estimate']}/{occ['proposed_4view']['rmse_mm']['estimate']} mm | "
            f"occ<40(N/P)={occ['naive_single_view']['lt_40mm_pct']['estimate']}/{occ['proposed_4view']['lt_40mm_pct']['estimate']}%"
        )
    for sname, sd in non_cuboid["shapes"].items():
        print(f"  [NonCuboid {sname}] RMSE={sd['localization']['rmse_mm']['estimate']} mm grasp={sd['grasp_success']}/{sd['grasp_trials']} ({sd['grasp_sr_pct']}%)")


if __name__ == "__main__":
    main()
