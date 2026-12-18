"""Post-hoc comparison of four trial-isolation policies. Zero API calls.

fresh            new client and new Python objects for every trial (policy of the reported runs)
manual           one client, env.reset(), Python objects persist (policy of the earlier runs)
manual_rebuilt   one client, env.reset(), locator/skills/executor rebuilt for every trial
restore_rebuilt  one client, p.restoreState() before env.reset(), Python objects rebuilt

Each task is one sequential chain in its own process, so order effects stay visible. With --timing
the per-trial isolation overhead alone is measured in a single process.
"""
from __future__ import annotations

import json
import math
import multiprocessing
import os
import random
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pybullet as p  # noqa: E402

from benchmark import revision_experiments as R  # noqa: E402
from benchmark.ablation_suite import BENCHMARK_TASKS  # noqa: E402
from benchmark.t0_pybullet_isolation import _compare_regimes, _run_one_trial_on_env  # noqa: E402
from calibration.memory import DEFAULT_KINEMATIC_PRIORS  # noqa: E402
from calibration.ontology import CanonicalTaskOntology  # noqa: E402
from evaluation.oracle import GroundTruthOracle  # noqa: E402
from perception.vision_locator import VisionLocator  # noqa: E402
from planner.cap import CaP  # noqa: E402
from simulation.camera import SimCamera  # noqa: E402
from simulation.env import RoboTeachEnv  # noqa: E402
from skills.primitives import RobotSkills  # noqa: E402

OUT = os.path.join(ROOT, "benchmark", "results", "consolidated", "reset_validation.json")
TIMING_OUT = os.path.join(ROOT, "benchmark", "results", "consolidated", "reset_timing.json")
REGIMES = {
    "fresh_fwd": ("fresh", False), "manual_fwd": ("manual", False), "manual_rev": ("manual", True),
    "manual_rebuilt_fwd": ("manual_rebuilt", False), "manual_rebuilt_rev": ("manual_rebuilt", True),
    "restore_rebuilt_fwd": ("restore_rebuilt", False), "restore_rebuilt_rev": ("restore_rebuilt", True),
}


def make_env() -> RoboTeachEnv:
    return RoboTeachEnv(headless=True, seed=500, include_container=True, include_obstacle=False)


def python_side(env: RoboTeachEnv) -> tuple:
    loc = VisionLocator(SimCamera(headless=True, physics_client_id=env.client), env.object_dimensions)
    skills = RobotSkills(env.robot_id, env.objects, loc, control_mode="pd", realtime=False, physics_client_id=env.client)
    monitor = R.WallContactMonitor(env)
    monitor.install()
    return loc, skills, GroundTruthOracle(env), CaP(skills, physics_client_id=env.client), monitor


def restore(env: RoboTeachEnv, state_id: int) -> None:
    env.set_obstacle_enabled(False)  # the snapshot predates the obstacle body
    p.restoreState(stateId=state_id, physicsClientId=env.client)


def spawn_overlap(env: RoboTeachEnv, scene_cfg: dict, seed: int) -> float:
    """Smallest table-level cube gap at spawn in mm; negative values mean interpenetrating cubes."""
    stacked = {pair[0] for pair in scene_cfg.get("stacks", [])}
    step = p.stepSimulation
    p.stepSimulation = lambda *a, **k: None
    try:
        env.randomize(scene_cfg, seed=seed, domain_randomization=False)
    finally:
        p.stepSimulation = step
    xy = [p.getBasePositionAndOrientation(env.objects[c], physicsClientId=env.client)[0][:2]
          for c in ("red_cube", "blue_cube", "green_cube", "yellow_cube") if c not in stacked]
    side = 2 * env.CUBE_HALF
    return round(min(max(abs(a[0] - b[0]), abs(a[1] - b[1])) - side for i, a in enumerate(xy) for b in xy[i + 1:]) * 1e3, 3)


def chain(cfg: tuple[int, str, bool, int]) -> list[dict]:
    task_idx, policy, reverse, n = cfg
    ont = CanonicalTaskOntology(llm_client=None)
    spec = ont.parse(BENCHMARK_TASKS[task_idx]["command_tr"])
    scene_cfg, checkpoints = spec.to_scene_config(), ont.decompose_checkpoints(spec)
    priors = dict(DEFAULT_KINEMATIC_PRIORS, auto_safe_lift=True)
    seeds = R._seeds(task_idx, n)
    records = []
    env = make_env()
    state_id = p.saveState(physicsClientId=env.client)
    side = python_side(env)
    try:
        for i, seed in enumerate(reversed(seeds) if reverse else seeds):
            if i and policy == "fresh":
                env.close()
                env = make_env()
            if policy == "restore_rebuilt":
                restore(env, state_id)
            if i and policy != "manual":
                side = python_side(env)
            loc, skills, oracle, cap, monitor = side
            records.append(_run_one_trial_on_env(env, loc, skills, oracle, cap, monitor, spec, scene_cfg, checkpoints,
                                                 priors, seed, do_reset=True))
    finally:
        env.close()
    if policy == "fresh":
        probe = make_env()
        try:
            for rec in records:
                rec["spawn_gap_mm"] = spawn_overlap(probe, scene_cfg, rec["seed"])
        finally:
            probe.close()
    return records


def validate(n: int) -> None:
    jobs = [(t, policy, rev, n) for policy, rev in REGIMES.values() for t in range(len(BENCHMARK_TASKS))]
    with ProcessPoolExecutor(max_workers=6, mp_context=multiprocessing.get_context("spawn")) as pool:
        parts = iter(list(pool.map(chain, jobs)))
    runs = {name: {item["id"]: sorted(next(parts), key=lambda r: r["seed"]) for item in BENCHMARK_TASKS} for name in REGIMES}
    ref = runs["fresh_fwd"]
    comparisons = {f"fresh_fwd_vs_{name}": _compare_regimes(ref, run) for name, run in runs.items() if name != "fresh_fwd"}
    for pol in ("manual", "manual_rebuilt", "restore_rebuilt"):
        comparisons[f"{pol}_fwd_vs_rev"] = _compare_regimes(runs[f"{pol}_fwd"], runs[f"{pol}_rev"])
    overlap = [{"task": t, "seed": r["seed"], "spawn_gap_mm": r["spawn_gap_mm"],
                "max_init_diff_mm": {name: round(max(
                    math.dist(r["initial_poses"][k][:3], run[t][i]["initial_poses"][k][:3]) for k in r["initial_poses"]) * 1e3, 4)
                    for name, run in runs.items() if name != "fresh_fwd"}}
               for t, recs in ref.items() for i, r in enumerate(recs)]
    payload = {"label": "POST-HOC reset validation, zero API", "n_per_task": n,
               "strict_success": {name: {t: sum(r["strict_success"] for r in recs) for t, recs in run.items()} for name, run in runs.items()},
               "comparisons": comparisons, "spawn": overlap, "runs": runs}
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=1)
    for name, cmp in comparisons.items():
        print(name, {k: v for k, v in cmp.items() if k != "per_task"})
    print({k: sum(v.values()) for k, v in payload["strict_success"].items()})
    print("overlapping spawns:", [(o["task"], o["seed"], o["spawn_gap_mm"]) for o in overlap if o["spawn_gap_mm"] < 0])


def timing(reps: int = 60) -> None:
    """Interleaved isolation overhead (setup only, no task execution), in seconds per trial."""
    env = make_env()
    state_id = p.saveState(physicsClientId=env.client)

    def fresh() -> None:
        e = make_env()
        e.reset()
        e.close()

    def manual() -> None:
        env.reset()

    def restored() -> None:
        restore(env, state_id)
        env.reset()

    samples: dict[str, list[float]] = {"fresh": [], "manual": [], "restore": []}
    order = random.Random(0)
    for _ in range(reps):
        for name, fn in order.sample([("fresh", fresh), ("manual", manual), ("restore", restored)], 3):
            t0 = time.perf_counter()
            fn()
            samples[name].append(time.perf_counter() - t0)
    env.close()
    out = {k: {"n": reps, "median_s": round(statistics.median(v), 4), "mean_s": round(statistics.mean(v), 4),
               "stdev_s": round(statistics.stdev(v), 4)} for k, v in samples.items()}
    with open(TIMING_OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print(out)


if __name__ == "__main__":
    timing() if "--timing" in sys.argv else validate(int(sys.argv[1]) if len(sys.argv) > 1 else 30)
