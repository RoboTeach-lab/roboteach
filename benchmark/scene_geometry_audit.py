"""Start-geometry audit of every E1 and E2 scene. Zero API calls, outcome-blind.

For each scene the commanded spawn poses (before any physics step) and the settled start poses (what the
method sees) are measured with two independent tools: PyBullet's getClosestPoints on the real collision
shapes, and a separating-axis test on the oriented boxes. No success label is read.

Validity rule, fixed before E7-E9: a scene is INVALID when two bodies among the four cubes, the container
and the wall interpenetrate at spawn. The depth of every pair is stored, so other tolerances can be applied.
"""
from __future__ import annotations

import itertools
import json
import os
import sys
from typing import Any

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pybullet as p  # noqa: E402

from benchmark import revision_experiments as R  # noqa: E402
from benchmark.ablation_suite import BENCHMARK_TASKS  # noqa: E402
from benchmark.final_rev_runner import _full_poses  # noqa: E402
from benchmark.final_rev_tasks import build_e2_trials  # noqa: E402
from calibration.memory import DEFAULT_KINEMATIC_PRIORS  # noqa: E402
from calibration.ontology import CanonicalTaskOntology  # noqa: E402
from evaluation.strict_oracle import cube_face_tilt_rad, quat_to_rot_matrix  # noqa: E402
from perception.vision_locator import VisionLocator  # noqa: E402
from simulation.camera import SimCamera  # noqa: E402
from simulation.env import RoboTeachEnv  # noqa: E402
from skills.primitives import RobotSkills  # noqa: E402

FINAL_DIR = os.path.join(ROOT, "benchmark", "results", "final_rev")
OUT = os.path.join(ROOT, "benchmark", "results", "consolidated", "scene_geometry_audit.json")
CUBES = ("red_cube", "blue_cube", "green_cube", "yellow_cube")
NUMERIC_TOL_MM = 0.01
Poses = dict[str, list[float]]


def sat_gap_mm(pose_a: list[float], pose_b: list[float], half: float = RoboTeachEnv.CUBE_HALF) -> float:
    """Largest separating-axis gap of two oriented cubes in mm; a negative value is the penetration depth."""
    ra, rb = (np.array(quat_to_rot_matrix(q[3:])) for q in (pose_a, pose_b))
    axes = [*ra.T, *rb.T, *(np.cross(a, b) for a in ra.T for b in rb.T)]
    delta = np.subtract(pose_b[:3], pose_a[:3])
    gaps = []
    for axis in axes:
        norm = np.linalg.norm(axis)
        if norm < 1e-8:
            continue
        u = axis / norm
        gaps.append(abs(delta @ u) - half * (np.abs(ra.T @ u).sum() + np.abs(rb.T @ u).sum()))
    return round(float(max(gaps)) * 1e3, 3)


def pair_gaps(env: RoboTeachEnv, poses: Poses) -> dict[str, dict[str, float]]:
    out = {}
    for a, b in itertools.combinations([n for n in (*CUBES, "brown_box", "obstacle_wall") if n in env.objects], 2):
        if a not in CUBES:
            continue
        pts = p.getClosestPoints(env.objects[a], env.objects[b], 0.02, physicsClientId=env.client)
        row = {"bullet_mm": round(min(q[8] for q in pts) * 1e3, 3)} if pts else {}
        if b in CUBES:
            row["sat_mm"] = sat_gap_mm(poses[a], poses[b])
        if row.get("bullet_mm", 99.0) < 2.0 or row.get("sat_mm", 99.0) < 2.0:
            out[f"{a}+{b}"] = row
    return out


def overlapping(gaps: dict[str, dict[str, float]]) -> dict[str, float]:
    """Pairs that interpenetrate, with their depth (the smaller of the two measurements, mm)."""
    low = {k: min(v.values()) for k, v in gaps.items()}
    return {k: v for k, v in low.items() if v < -NUMERIC_TOL_MM}


def audit_scene(scene_cfg: dict[str, Any], seed: int) -> dict[str, Any]:
    env = RoboTeachEnv(headless=True, seed=500, include_container=True, include_obstacle=False)
    try:
        loc = VisionLocator(SimCamera(headless=True, physics_client_id=env.client), env.object_dimensions)
        skills = RobotSkills(env.robot_id, env.objects, loc, control_mode="pd", realtime=False, physics_client_id=env.client)
        env.reset()
        spawn: dict[str, Any] = {}
        step = p.stepSimulation

        def capture_then_step(*args, **kwargs):
            if not spawn:  # first physics step after placement: poses are still the commanded ones
                spawn["poses"] = _full_poses(env)
                spawn["gaps"] = pair_gaps(env, spawn["poses"])
            return step(*args, **kwargs)

        p.stepSimulation = capture_then_step
        try:
            env.randomize(scene_cfg, seed=seed, domain_randomization=False)
        finally:
            p.stepSimulation = step
        skills.home()
        skills.configure_params(dict(DEFAULT_KINEMATIC_PRIORS, auto_safe_lift=True))
        settled = _full_poses(env)
        bad = overlapping(spawn["gaps"])
        return {
            "spawn_overlaps_mm": bad, "settled_overlaps_mm": overlapping(pair_gaps(env, settled)),
            "valid": not bad, "spawn_poses": spawn["poses"], "settled_poses": settled,
            "shift_mm": {c: round(1e3 * float(np.linalg.norm(np.subtract(settled[c][:3], spawn["poses"][c][:3]))), 2) for c in CUBES},
            "tilt_deg": {c: round(float(np.degrees(cube_face_tilt_rad(settled[c][3:]))), 2) for c in CUBES},
        }
    finally:
        env.close()


def archived_initial_poses() -> dict[str, Poses]:
    """Only seeds and initial poses are read from the archive."""
    def read(name: str) -> dict[str, Any]:
        with open(os.path.join(FINAL_DIR, name), encoding="utf-8") as fh:
            return json.load(fh)["results"]

    e1 = {f"{t}:{r['seed']}": r["initial_poses"] for t, c in read("e1_main_isolated.json")["four_cameras_00"]["rep1"].items() for r in c["records"]}
    e2 = {r["trial_id"]: r["initial_poses"] for c in read("e2_unseen_leakfree.json")["direct_llm"].values() for r in c["records"]}
    return {**e1, **e2}


def main() -> None:
    ont = CanonicalTaskOntology(llm_client=None)
    jobs = [("E1", item["id"], f"{item['id']}:{s}", ont.parse(item["command_tr"]).to_scene_config(), s)
            for i, item in enumerate(BENCHMARK_TASKS) for s in R._seeds(i, 30)]
    jobs += [("E2", t["family_id"], t["trial_id"], t["scene_cfg"], t["seed"]) for t in build_e2_trials()]
    archive = archived_initial_poses()
    scenes = []
    for exp, stratum, key, cfg, seed in jobs:
        row = audit_scene(cfg, seed)
        scenes.append({"experiment": exp, "stratum": stratum, "scene": key, "seed": seed,
                       "settled_equals_archive": row["settled_poses"] == archive[key], **row})
    summary = {}
    for exp in ("E1", "E2"):
        sub = [s for s in scenes if s["experiment"] == exp]
        strata = sorted({s["stratum"] for s in sub})
        summary[exp] = {
            "scenes": len(sub), "settled_equals_archive": sum(s["settled_equals_archive"] for s in sub),
            "invalid": sum(not s["valid"] for s in sub), "still_overlapping_after_settling": sum(bool(s["settled_overlaps_mm"]) for s in sub),
            "valid_per_stratum": {t: f"{sum(s['valid'] for s in sub if s['stratum'] == t)}/{sum(s['stratum'] == t for s in sub)}" for t in strata},
            "invalid_scenes": [{"scene": s["scene"], "seed": s["seed"], "spawn_overlaps_mm": s["spawn_overlaps_mm"],
                                "settled_overlaps_mm": s["settled_overlaps_mm"], "max_shift_mm": max(s["shift_mm"].values()),
                                "max_tilt_deg": max(s["tilt_deg"].values())} for s in sub if not s["valid"]],
            "max_shift_mm_valid_scenes": max(max(s["shift_mm"].values()) for s in sub if s["valid"]),
        }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump({"label": "Outcome-blind start-geometry audit, zero API", "numeric_tolerance_mm": NUMERIC_TOL_MM,
                   "summary": summary, "scenes": scenes}, fh, indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
