"""Post-hoc diagnosis of deterministic T1 (four-cube stack) failures. Zero API calls.

Re-runs the frozen rule_planner plan on the 30 archived T1 scenes with one fresh client per trial,
records cube poses around every grasp/release/retreat, checks that the archived final poses are
reproduced, lets the final scene settle for five more seconds, and sweeps the oracle thresholds.
The controller is observed only; no skill, plan, or threshold is changed.
"""
from __future__ import annotations

import json
import math
import multiprocessing
import os
import sys
from concurrent.futures import ProcessPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pybullet as p  # noqa: E402

from benchmark import revision_experiments as R  # noqa: E402
from benchmark.ablation_suite import BENCHMARK_TASKS  # noqa: E402
from calibration.memory import DEFAULT_KINEMATIC_PRIORS  # noqa: E402
from calibration.ontology import CanonicalTaskOntology  # noqa: E402
from evaluation.strict_oracle import cube_face_tilt_rad, quat_tilt_rad  # noqa: E402
from perception.vision_locator import VisionLocator  # noqa: E402
from planner.cap import CaP  # noqa: E402
from simulation.camera import SimCamera  # noqa: E402
from simulation.env import RoboTeachEnv  # noqa: E402
from skills.primitives import RobotSkills  # noqa: E402

E1 = os.path.join(ROOT, "benchmark", "results", "final_rev", "e1_main_isolated.json")
OUT = os.path.join(ROOT, "benchmark", "results", "consolidated", "t1_failure_diagnosis.json")
STACK = ("blue_cube", "red_cube", "green_cube", "yellow_cube")
SETTLE_STEPS = 1200


def poses(env: RoboTeachEnv) -> dict[str, list[float]]:
    out = {}
    for name in STACK:
        pos, orn = p.getBasePositionAndOrientation(env.objects[name], physicsClientId=env.client)
        out[name] = [round(float(v), 6) for v in (*pos, *orn)]
    return out


def links(ps: dict[str, list[float]]) -> list[dict[str, float]]:
    return [
        {
            "pair": f"{up}/{low}",
            "xy_err_mm": round(math.hypot(ps[up][0] - ps[low][0], ps[up][1] - ps[low][1]) * 1e3, 2),
            "dz_mm": round((ps[up][2] - ps[low][2]) * 1e3, 2),
            "tilt_rad": round(quat_tilt_rad(ps[up][3:]), 4),
            "face_tilt_rad": round(cube_face_tilt_rad(ps[up][3:]), 4),
        }
        for low, up in zip(STACK, STACK[1:])
    ]


def stack_ok(rows: list[dict[str, float]], xy_mm: float = 32.0, tilt: float = 0.35) -> bool:
    return all(r["dz_mm"] >= 36.0 and r["xy_err_mm"] <= xy_mm and r["tilt_rad"] <= tilt for r in rows)


def run_seed(seed: int) -> dict:
    ont = CanonicalTaskOntology(llm_client=None)
    spec = ont.parse(BENCHMARK_TASKS[0]["command_tr"])
    priors = dict(DEFAULT_KINEMATIC_PRIORS, auto_safe_lift=True)
    env = RoboTeachEnv(headless=True, seed=500, include_container=True, include_obstacle=False)
    loc = VisionLocator(SimCamera(headless=True, physics_client_id=env.client), env.object_dimensions)
    skills = RobotSkills(env.robot_id, env.objects, loc, control_mode="pd", realtime=False, physics_client_id=env.client)
    events: list[dict] = []

    def log(label: str, cube: str | None = None) -> None:
        events.append({"event": label, "cube": cube, "ee": [round(v, 5) for v in skills.get_ee_pos()], "poses": poses(env)})

    grasp, open_gripper, release = skills.grasp, skills.open_gripper, skills.release

    def traced_grasp(name: str) -> bool:
        held = grasp(name)
        log("after_grasp_lift", name)
        events[-1]["held"] = bool(held)
        return held

    def traced_open(slow: bool = False) -> None:
        if slow:
            log("before_open")
        open_gripper(slow=slow)
        if slow:
            log("after_open")

    def traced_release() -> bool:
        cube = skills.grasped_name
        done = release()
        log("after_retreat", cube)
        events[-1]["released"] = bool(done)
        return done

    skills.grasp, skills.open_gripper, skills.release = traced_grasp, traced_open, traced_release  # type: ignore[method-assign]
    cap = CaP(skills, physics_client_id=env.client)  # CaP binds the skill methods here, so trace them first
    try:
        env.reset()
        env.randomize(spec.to_scene_config(), seed=seed, domain_randomization=False)
        skills.home()
        skills.configure_params(priors)
        loc.clear_cache()
        true_base = poses(env)["blue_cube"][:3]
        seen_base = loc.locate("blue_cube")
        loc.clear_cache()
        events.clear()
        executed = cap.execute(R.deterministic_plan(spec, 0, priors), scorer=None, enable_step_integrity=False)
        skills.home()
        final = poses(env)
        for _ in range(SETTLE_STEPS):
            env.step()
        settled = poses(env)
        speed = max(
            math.sqrt(sum(v * v for v in p.getBaseVelocity(env.objects[c], physicsClientId=env.client)[0])) for c in STACK
        )
    finally:
        env.close()
    return {
        "seed": seed, "executed": bool(executed), "error": cap.last_error, "base_perception_error_mm": round(
            math.hypot(seen_base[0] - true_base[0], seen_base[1] - true_base[1]) * 1e3, 3) if seen_base else None,
        "events": events, "final_poses": final, "final_links": links(final), "settled_links": links(settled),
        "max_speed_after_settle_mps": round(speed, 6), "success": bool(executed) and stack_ok(links(final)),
    }


def main() -> None:
    with open(E1, encoding="utf-8") as fh:
        archived = json.load(fh)["results"]["rule_planner"]["rep1"]["T1_STACK_ORDERED"]["records"]
    seeds = [r["seed"] for r in archived]
    with ProcessPoolExecutor(max_workers=2, mp_context=multiprocessing.get_context("spawn")) as pool:
        trials = list(pool.map(run_seed, seeds))
    for t, a in zip(trials, archived):
        t["archived_success"] = bool(a["strict_success"])
        t["max_diff_from_archive_mm"] = round(max(
            math.dist(t["final_poses"][c][:3], a["final_poses"][c][:3]) for c in STACK) * 1e3, 4)
    sweep = {
        f"tilt<={tilt}": sum(t["executed"] and stack_ok(t["final_links"], tilt=tilt) for t in trials)
        for tilt in (0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.60)
    }
    payload = {
        "label": "POST-HOC diagnostic re-run; frozen controller, plan and thresholds",
        "reproduced_success": sum(t["success"] for t in trials),
        "archived_success": sum(t["archived_success"] for t in trials),
        "max_diff_from_archive_mm": max(t["max_diff_from_archive_mm"] for t in trials),
        "tilt_threshold_sweep_successes_of_30": sweep, "trials": trials,
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=1)
    print({k: v for k, v in payload.items() if k != "trials"})


if __name__ == "__main__":
    main()
