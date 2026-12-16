"""Round-3 targeted peer-review validation experiments (E0-1 + E1-C + E1-D).

Strictly non-invasive: never modifies existing raw JSON files or core robot modules.
Resumable per (experiment, arm, task) cell under benchmark/results/revision/.

Subcommands:
  --exp torque   : E0-1 (Zero API) Full 180-scene rule_planner torque sensitivity
                   (240/140 Nm POS vs real Panda 87/12 Nm POS vs real Panda 87/12 Nm
                   TORQUE_CONTROL + PyBullet inverse-dynamics gravity compensation).
  --exp controls : E1-C (Task-Agnostic Geometric Handbook, no canonical routing, lift ON)
                   & E1-D (Few-Shot CaP-Inspired Direct LLM, no canonical routing, lift OFF)
                   on the exact 180 benchmark scenes (R._seeds, 1 rep each).
"""
import argparse
import json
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

from benchmark.ablation_suite import BENCHMARK_TASKS, collect_scene  # noqa: E402
from benchmark import revision_experiments as R  # noqa: E402
from calibration.memory import DEFAULT_KINEMATIC_PRIORS  # noqa: E402
from calibration.ontology import CanonicalTaskOntology  # noqa: E402
from evaluation.oracle import GroundTruthOracle  # noqa: E402
from evaluation.stats import wilson_ci  # noqa: E402
from perception.vision_locator import VisionLocator  # noqa: E402
from planner.cap import CaP  # noqa: E402
from planner.progprompt import ProgPrompt  # noqa: E402
from simulation.camera import SimCamera  # noqa: E402
from simulation.env import RoboTeachEnv  # noqa: E402
from skills.primitives import RobotSkills  # noqa: E402


# ---------------------------------------------------------------------------
# Control C: Task-agnostic geometric handbook (equivalent geometric recipes
# from planner/progprompt.py:68-95, WITHOUT canonical task routing or Swap split)
# ---------------------------------------------------------------------------
CONTROL_C_HANDBOOK = """GENERAL GEOMETRIC PLACEMENT RECIPES (apply whichever matches the user's command):
- Ordered stack / obstacle stack: Leave the bottom base cube ungrasped on the table; query bp = get_object_position(base) ONCE at the start while unoccluded. Stack each upper cube k=1,2,... bottom-to-top by moving directly after grasp(...) to [bp[0], bp[1], bp[2] + k * 0.075] without intermediate lower Z moves.
- Collinear row: Place the requested cubes along a clear lane at X=0.290, Y=-0.220 + k * 0.062 (k=0,1,...) and z=0.455 in the requested order.
- Diagonal pairs: Keep each reference cube in place and move each paired cube to [ref_x + 0.062, ref_y - 0.062, 0.455].
- Container ("brown_box"): Query bp = get_object_position("brown_box"). Do NOT drop multiple 0.05m cubes at the same [bp[0], bp[1]]; place into distinct interior sub-slots: [bp[0]-0.032, bp[1]-0.032, bp[2]+0.075], [bp[0]+0.032, bp[1]-0.032, bp[2]+0.075], [bp[0], bp[1]+0.032, bp[2]+0.075].
- Initially stacked / occluded swap (when one cube already sits on another): First grasp the upper blocking cube, place it aside at a clear table spot [0.140, -0.290, 0.475], release(); then re-query bp = get_object_position(...) for the target base cube, grasp the newly uncovered cube, and stack it at [bp[0], bp[1], bp[2] + 0.075]."""

# ---------------------------------------------------------------------------
# Control D: Few-shot Code-as-Policies-inspired direct LLM baseline (4 concise
# generic Python script examples, NO canonical routing, NO task-specific recipes)
# ---------------------------------------------------------------------------
CONTROL_D_FEWSHOT = """FEW-SHOT PYTHON EXAMPLES (showing primitive API patterns; adapt to the actual user command and workspace objects):
# Example 1: Stack cube_a on top of cube_b
bp = get_object_position("cube_b")
grasp("cube_a")
move_to([bp[0], bp[1], bp[2] + 0.075])
release()
home()

# Example 2: Line up cube_a and cube_b in a straight row
grasp("cube_a")
move_to([0.25, -0.10, 0.455])
release()
grasp("cube_b")
move_to([0.25, -0.038, 0.455])
release()
home()

# Example 3: Place cube_a inside a container box
box = get_object_position("container_box")
grasp("cube_a")
move_to([box[0], box[1], box[2] + 0.075])
release()
home()

# Example 4: Lift cube_a over a divider wall onto cube_b
bp = get_object_position("cube_b")
grasp("cube_a")
move_to([bp[0], bp[1], 0.68])
move_to([bp[0], bp[1], bp[2] + 0.075])
release()
home()"""


# ---------------------------------------------------------------------------
# E0-1: 180-scene local PyBullet hardware-torque worker (zero API calls)
# ---------------------------------------------------------------------------
def _torque_worker(cfg: dict) -> list[dict]:
    seeds = cfg["seeds"]
    mode = cfg["mode"]  # "pos_240_140" | "pos_87_12" | "torque_87_12_gc"
    forces = [240.0, 240.0, 240.0, 240.0, 140.0, 140.0, 140.0] if mode == "pos_240_140" else [87.0, 87.0, 87.0, 87.0, 12.0, 12.0, 12.0]
    use_torque = mode == "torque_87_12_gc"
    # Critically damped computed-torque control (wn=25 rad/s, zeta=1.0) via PyBullet inverse dynamics
    kp_c, kd_c = 625.0, 50.0
    dt = 1.0 / 240.0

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

    state = {"q_des": list(skills.rest_poses), "qd_des": [0.0] * 7, "qdd_des": [0.0] * 7, "active": False}
    jidx = list(range(skills.num_joints))
    prev_step_fn = p.stepSimulation

    def apply_torque_step():
        q = [p.getJointState(skills.robot_id, i, physicsClientId=skills.client)[0] for i in jidx]
        qd = [p.getJointState(skills.robot_id, i, physicsClientId=skills.client)[1] for i in jidx]
        qdd_cmd = [
            state["qdd_des"][i] + kp_c * (state["q_des"][i] - q[i]) + kd_c * (state["qd_des"][i] - qd[i])
            for i in jidx
        ]
        q_all = q + [
            p.getJointState(skills.robot_id, 9, physicsClientId=skills.client)[0],
            p.getJointState(skills.robot_id, 10, physicsClientId=skills.client)[0],
        ]
        qd_all = qd + [
            p.getJointState(skills.robot_id, 9, physicsClientId=skills.client)[1],
            p.getJointState(skills.robot_id, 10, physicsClientId=skills.client)[1],
        ]
        tau_raw = p.calculateInverseDynamics(
            skills.robot_id, q_all, qd_all, qdd_cmd + [0.0, 0.0], physicsClientId=skills.client
        )
        torques = [max(-forces[i], min(forces[i], tau_raw[i])) for i in jidx]
        p.setJointMotorControlArray(skills.robot_id, jidx, p.TORQUE_CONTROL, forces=torques, physicsClientId=skills.client)

    def hooked_step_sim(*args, **kwargs):
        if use_torque and state["active"]:
            apply_torque_step()
        return prev_step_fn(*args, **kwargs)

    if use_torque:
        p.stepSimulation = hooked_step_sim

    def custom_move_joints(target_angles: list[float], duration_steps: int = 160):
        current = skills._get_joint_positions()
        kp = [0.28] * 7
        kd = [1.05] * 7
        T = duration_steps * dt
        for step in range(1, duration_steps + 1):
            tau_n = step / duration_steps
            s = tau_n * tau_n * tau_n * (10.0 + tau_n * (-15.0 + 6.0 * tau_n))
            sd = (30.0 * tau_n**2 - 60.0 * tau_n**3 + 30.0 * tau_n**4) / T
            sdd = (60.0 * tau_n - 180.0 * tau_n**2 + 120.0 * tau_n**3) / (T * T)
            desired = [current[i] + (target_angles[i] - current[i]) * s for i in range(7)]
            state["q_des"] = desired
            state["qd_des"] = [(target_angles[i] - current[i]) * sd for i in range(7)]
            state["qdd_des"] = [(target_angles[i] - current[i]) * sdd for i in range(7)]
            if not use_torque:
                p.setJointMotorControlArray(
                    skills.robot_id, jidx, p.POSITION_CONTROL,
                    targetPositions=desired, forces=forces, positionGains=kp, velocityGains=kd,
                    physicsClientId=skills.client,
                )
            skills._hold_gripper_command()
            skills._step_sim(1)
        state["q_des"] = list(target_angles)
        state["qd_des"] = [0.0] * 7
        state["qdd_des"] = [0.0] * 7
        for _ in range(35):
            if not use_torque:
                p.setJointMotorControlArray(
                    skills.robot_id, jidx, p.POSITION_CONTROL,
                    targetPositions=target_angles, forces=forces, positionGains=kp, velocityGains=kd,
                    physicsClientId=skills.client,
                )
            skills._hold_gripper_command()
            skills._step_sim(1)

    skills._move_joints = custom_move_joints

    priors = dict(DEFAULT_KINEMATIC_PRIORS, auto_safe_lift=True)
    spec = ont.parse(cfg["canonical_cmd"])
    scene_cfg = spec.to_scene_config()
    records = []
    try:
        for seed in seeds:
            t0 = time.time()
            state["active"] = False
            env.reset()
            env.randomize(scene_cfg, seed=seed, domain_randomization=False)
            state["q_des"] = skills._get_joint_positions()
            state["qd_des"] = [0.0] * 7
            state["qdd_des"] = [0.0] * 7
            if use_torque:
                p.setJointMotorControlArray(skills.robot_id, jidx, p.VELOCITY_CONTROL, forces=[0.0] * 7, physicsClientId=skills.client)
                state["active"] = True
            skills.home()
            skills.configure_params(priors)
            monitor.reset()
            cps = ont.decompose_checkpoints(spec)
            ok_all, fail_code = True, "None"
            for cp_idx, _ in enumerate(cps):
                loc.clear_cache()
                code = planner.synthesize_template(spec, checkpoint_idx=cp_idx, kinematic_priors=priors)
                if not code or not cap.execute(code, scorer=None, enable_step_integrity=False):
                    ok_all = False
                    fail_code = cap.last_failure_code or "F_EXEC_SYNTAX"
                    skills.home()
                    break
                skills.home()
            gt = oracle.evaluate(spec)
            success = bool(ok_all and gt["success"])
            if not success and fail_code == "None":
                fail_code = gt.get("failure_code", "F_XY_ALIGN")
            records.append({
                "seed": seed, "success": success, "score": float(gt["score"]), "failure_code": fail_code,
                "wall_contact_robot_steps": monitor.robot_hits, "wall_contact_cube_steps": monitor.cube_hits,
                "trial_time_s": round(time.time() - t0, 2), "final_poses": R._final_poses(env),
            })
    finally:
        if use_torque:
            p.stepSimulation = prev_step_fn
        env.close()
    return records


def exp_torque(args):
    payload = R._load("r3_torque_limits")
    payload["protocol"] = {
        "purpose": "E0-1 (P4): 180-scene rule_planner torque sensitivity (240/140 Nm POS vs real Panda 87/12 Nm POS vs real Panda 87/12 Nm TORQUE + grav comp).",
        "seeds": "R._seeds(t_idx, 30) — identical 180 scenes as e4_rule_planner",
    }
    res = payload.setdefault("results", {})
    ctx = multiprocessing.get_context("spawn")
    modes = ("pos_240_140", "pos_87_12", "torque_87_12_gc")
    for mode in modes:
        res.setdefault(mode, {}).setdefault("rep1", {})
        for t_idx, item in enumerate(BENCHMARK_TASKS):
            tid = item["id"]
            if tid in res[mode]["rep1"]:
                continue
            seeds = R._seeds(t_idx, args.trials)
            chunks = [seeds[i::args.workers] for i in range(args.workers) if seeds[i::args.workers]]
            t0 = time.time()
            with ProcessPoolExecutor(max_workers=len(chunks), mp_context=ctx) as pool:
                parts = list(pool.map(_torque_worker, [
                    {"seeds": ch, "canonical_cmd": item["command_tr"], "mode": mode} for ch in chunks
                ]))
            by_seed = {r["seed"]: r for part in parts for r in part}
            recs = [by_seed[s] for s in seeds]
            succ = sum(r["success"] for r in recs)
            wc = sum(1 for r in recs if (r["wall_contact_robot_steps"] + r["wall_contact_cube_steps"]) > 0)
            res[mode]["rep1"][tid] = {
                "success": succ, "trials": len(recs), "ci95_pct": list(wilson_ci(succ, len(recs))),
                "wall_contact_trials": wc, "records": recs, "elapsed_s": round(time.time() - t0, 1),
            }
            R._save("r3_torque_limits", payload)
            print(f"[torque] {mode:16s} {tid:22s}: {succ:2d}/{len(recs)} (wall={wc}) [{time.time()-t0:.1f}s]", flush=True)
        tot = sum(res[mode]["rep1"][it["id"]]["success"] for it in BENCHMARK_TASKS)
        print(f"==> [torque] {mode:16s} TOTAL: {tot}/{args.trials*6} ({100*tot/(args.trials*6):.1f}%)", flush=True)


def exp_controls(args):
    arms = {
        "control_c_geom_handbook_lift": lambda it, i: (
            it["command_tr"],
            dict(
                use_multiview=True, use_ontology=False, use_checkpoints=False,
                priors=dict(DEFAULT_KINEMATIC_PRIORS), auto_safe_lift=True,
                success_conditions=CONTROL_C_HANDBOOK,
            ),
        ),
        "control_d_cap_fewshot": lambda it, i: (
            it["command_tr"],
            dict(
                use_multiview=True, use_ontology=False, use_checkpoints=False,
                priors=dict(DEFAULT_KINEMATIC_PRIORS), auto_safe_lift=False,
                success_conditions=CONTROL_D_FEWSHOT,
            ),
        ),
    }
    R.run_arms("r3_controls_cd", arms, args, 1, {
        "purpose": "P1 Controlled Baselines: Control C (all equivalent geometric placement recipes in one task-agnostic handbook, NO canonical routing, safe lift ON) and Control D (4 few-shot Python demonstrations faithful to Code-as-Policies, NO canonical routing, safe lift OFF).",
        "control_c_handbook": CONTROL_C_HANDBOOK,
        "control_d_fewshot": CONTROL_D_FEWSHOT,
    })


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", choices=("torque", "controls", "all"), required=True)
    ap.add_argument("--trials", type=int, default=30)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--reps", type=int, default=1)
    ap.add_argument("--tasks", type=str, default="")
    ap.add_argument("--arms", type=str, default="")
    args = ap.parse_args()
    if args.exp in ("torque", "all"):
        exp_torque(args)
    if args.exp in ("controls", "all"):
        exp_controls(args)


if __name__ == "__main__":
    main()
