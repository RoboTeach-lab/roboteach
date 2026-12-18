"""Checks whether the saveState/restoreState comparison in reset_validation.py used the API correctly. Zero API calls.

1 readback   are positions, velocities and joint states bit-identical to the snapshot after restoreState?
2 motors     does restoreState bring back motor targets, and does env.reset() overwrite them anyway?
3 repeat     restore + trial A, three times in one client: does the same history give the same trial?
4 carryover  restore + trial A after a different trial B in the same client, against a new client
5 first step at which case 4 departs from the new client, with and without deterministicOverlappingPairs

With --chains, the reuse policies of reset_validation.py are repeated on all 180 scenes with sorted pairs.
"""
from __future__ import annotations

import json
import multiprocessing
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from typing import Any

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pybullet as p  # noqa: E402

from benchmark import reset_validation as V  # noqa: E402
from benchmark import revision_experiments as R  # noqa: E402
from benchmark.ablation_suite import BENCHMARK_TASKS  # noqa: E402
from benchmark.t0_pybullet_isolation import _compare_regimes, _run_one_trial_on_env  # noqa: E402
from calibration.memory import DEFAULT_KINEMATIC_PRIORS  # noqa: E402
from calibration.ontology import CanonicalTaskOntology  # noqa: E402

OUT = os.path.join(ROOT, "benchmark", "results", "consolidated", "restore_state_audit.json")
CHAINS_OUT = os.path.join(ROOT, "benchmark", "results", "consolidated", "reset_validation_sorted_pairs.json")
CHAINS = {"fresh": ("fresh", False), "env_reset_fwd": ("manual_rebuilt", False), "env_reset_rev": ("manual_rebuilt", True),
          "restore_fwd": ("restore_rebuilt", False), "restore_rev": ("restore_rebuilt", True)}
MAKE_ENV = V.make_env
PRIORS = dict(DEFAULT_KINEMATIC_PRIORS, auto_safe_lift=True)


def dump(env) -> list:
    """Everything PyBullet lets us read back, unrounded."""
    c = env.client
    bodies = [(p.getBasePositionAndOrientation(b, physicsClientId=c), p.getBaseVelocity(b, physicsClientId=c)) for _, b in sorted(env.objects.items())]
    joints = [p.getJointState(env.robot_id, j, physicsClientId=c)[:2] for j in range(p.getNumJoints(env.robot_id, physicsClientId=c))]
    return [bodies, joints]


def make(deterministic_pairs: bool):
    env = MAKE_ENV()
    if deterministic_pairs:
        p.setPhysicsEngineParameter(deterministicOverlappingPairs=1, physicsClientId=env.client)
    return env, p.saveState(physicsClientId=env.client)


def trial(env, task_idx: int, seed: int) -> dict[str, Any]:
    ont = CanonicalTaskOntology(llm_client=None)
    spec = ont.parse(BENCHMARK_TASKS[task_idx]["command_tr"])
    loc, skills, oracle, cap, monitor = V.python_side(env)
    rec = _run_one_trial_on_env(env, loc, skills, oracle, cap, monitor, spec, spec.to_scene_config(), ont.decompose_checkpoints(spec), PRIORS, seed, do_reset=True)
    return {k: rec[k] for k in ("initial_poses", "final_poses", "strict_success")}


def readback_and_motors() -> dict[str, Any]:
    env, state = make(False)
    c = env.client
    saved = dump(env)
    trial(env, 0, 3001)
    V.restore(env, state)
    restored = dump(env)

    def after_step(command: float | None) -> list:
        V.restore(env, state)
        if command is not None:
            p.setJointMotorControl2(env.robot_id, 3, p.POSITION_CONTROL, command, force=240.0, physicsClientId=c)
            V.restore(env, state)  # a full restore would cancel the command above
        p.stepSimulation(physicsClientId=c)
        return dump(env)

    def after_reset(command: float) -> list:
        V.restore(env, state)
        p.setJointMotorControl2(env.robot_id, 3, p.POSITION_CONTROL, command, force=240.0, physicsClientId=c)
        env.reset()
        return dump(env)

    out = {"readback_identical": restored == saved, "motor_target_survives_restore": after_step(-0.5) != after_step(-2.5),
           "env_reset_overrides_leftover_motor_target": after_reset(-0.5) == after_reset(-2.5)}
    env.close()
    return out


def trace(env, task_idx: int, seed: int) -> list:
    """State after every physics step of reset + randomize (the code that precedes any planning)."""
    spec = CanonicalTaskOntology(llm_client=None).parse(BENCHMARK_TASKS[task_idx]["command_tr"])
    states, step = [], p.stepSimulation

    def traced(*a, **k):
        out = step(*a, **k)
        states.append(dump(env))
        return out

    p.stepSimulation = traced
    try:
        env.reset()
        env.randomize(spec.to_scene_config(), seed=seed, domain_randomization=False)
    finally:
        p.stepSimulation = step
    return states


def carryover(cfg: tuple[int, int, bool]) -> dict[str, Any]:
    task_idx, seed, deterministic_pairs = cfg
    env, _ = make(deterministic_pairs)
    fresh = trial(env, task_idx, seed)
    env.close()
    env, _ = make(deterministic_pairs)
    fresh_trace = trace(env, task_idx, seed)
    env.close()

    env, state = make(deterministic_pairs)
    repeats = []
    for _ in range(3):
        V.restore(env, state)
        repeats.append(trial(env, task_idx, seed))
    env.close()

    env, state = make(deterministic_pairs)
    trial(env, (task_idx + 1) % 6, 3000 + 100 * ((task_idx + 1) % 6) + 1)
    V.restore(env, state)
    after_other = trial(env, task_idx, seed)
    V.restore(env, state)
    other_trace = trace(env, task_idx, seed)
    env.close()
    first = next((i for i, (a, b) in enumerate(zip(fresh_trace, other_trace)) if a != b), None)
    return {"task": BENCHMARK_TASKS[task_idx]["id"], "seed": seed, "deterministic_pairs": deterministic_pairs,
            "first_use_equals_fresh": repeats[0] == fresh, "second_use_equals_fresh": repeats[1] == fresh, "third_use_equals_fresh": repeats[2] == fresh,
            "after_other_trial_equals_fresh": after_other == fresh, "outcome_changed": after_other["strict_success"] != fresh["strict_success"],
            "first_divergent_physics_step": first, "setup_steps": len(fresh_trace)}


def sorted_chain(cfg: tuple[int, str, bool, int]) -> list[dict]:
    V.make_env = lambda: make(True)[0]  # this worker process only
    return V.chain(cfg)


def chains(n: int = 30) -> None:
    jobs = [(t, policy, rev, n) for policy, rev in CHAINS.values() for t in range(len(BENCHMARK_TASKS))]
    with ProcessPoolExecutor(max_workers=6, mp_context=multiprocessing.get_context("spawn")) as pool:
        parts = iter(list(pool.map(sorted_chain, jobs)))
    runs = {name: {item["id"]: sorted(next(parts), key=lambda r: r["seed"]) for item in BENCHMARK_TASKS} for name in CHAINS}
    with open(V.OUT, encoding="utf-8") as fh:
        default_fresh = json.load(fh)["runs"]["fresh_fwd"]
    comparisons = {name: _compare_regimes(runs["fresh"], run) for name, run in runs.items() if name != "fresh"}
    comparisons["fresh_default_setting"] = _compare_regimes(runs["fresh"], default_fresh)
    payload = {"label": "POST-HOC, deterministicOverlappingPairs=1 in every client, zero API",
               "strict_success": {name: {t: sum(r["strict_success"] for r in recs) for t, recs in run.items()} for name, run in runs.items()},
               "comparisons_with_fresh": comparisons, "runs": runs}
    with open(CHAINS_OUT, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=1)
    print({k: sum(v.values()) for k, v in payload["strict_success"].items()})
    for name, cmp in comparisons.items():
        print(name, {k: v for k, v in cmp.items() if k != "per_task"})


def main() -> None:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    jobs = [(t, s, det) for det in (False, True) for t in range(len(BENCHMARK_TASKS)) for s in R._seeds(t, n)]
    with ProcessPoolExecutor(max_workers=6, mp_context=multiprocessing.get_context("spawn")) as pool:
        rows = list(pool.map(carryover, jobs))
    keys = ("first_use_equals_fresh", "second_use_equals_fresh", "third_use_equals_fresh", "after_other_trial_equals_fresh", "outcome_changed")
    summary = {("pairs_sorted" if det else "default"): {"scenes": len(sub), **{k: sum(r[k] for r in sub) for k in keys},
               "diverges_during_setup": sum(r["first_divergent_physics_step"] is not None for r in sub),
               "first_divergent_steps": sorted({r["first_divergent_physics_step"] for r in sub if r["first_divergent_physics_step"] is not None})}
               for det in (False, True) for sub in [[r for r in rows if r["deterministic_pairs"] == det]]}
    payload = {"label": "POST-HOC check of saveState/restoreState usage, zero API", "api": readback_and_motors(), "summary": summary, "scenes": rows}
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=1)
    print(json.dumps({k: payload[k] for k in ("api", "summary")}, indent=1))


if __name__ == "__main__":
    chains() if "--chains" in sys.argv else main()
