"""Step 6a: Matched 40-Trial Temporal Process-Verification Suite (20 Violating + 20 Valid).

Tests three matched classes where the FINAL scene satisfies the geometric goal, yet in the
20 violating trials an execution-time process invariant was breached:
  Class 1 (7 violating + 7 valid): Obstacle wall hit during low transit, yet cube still stacks cleanly.
  Class 2 (7 violating + 7 valid): Unrelated bystander cube bumped >40mm during a 2-cube midpoint task,
                                   while the 3 task cubes end in valid midpoint geometry.
  Class 3 (6 violating + 6 valid): Temporal ordering violation on N3_CLEAR_AND_ROW (grasping/moving
                                   the third cube BEFORE clearing the stacked blocker onto the table,
                                   versus clearing the blocker FIRST), both ending in a valid 3-cube row!

Evaluates FIRST with zero-API deterministic verifiers (n=40):
  - Final-state-only perceived 3D verifier (no temporal trace)
  - Observable Temporal ExecutionTrace Verifier (wrist F/T + RGB-D before/after + step milestones)
And optionally runs a matched 20-trial VLM subset (10 violating + 10 valid, ~$0.08) to separate
final-image VLM visual accuracy from inherent temporal blindness.

Output: benchmark/results/revision/r3_step6a_temporal.json
"""
import argparse
import json
import math
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(ROOT, ".env"), override=True)

import pybullet as p  # noqa: E402

from adaptive.temporal_trace import TemporalContract, verify_execution, verify_postconditions  # noqa: E402
from adaptive.trace_executor import ObservableTraceExecutor  # noqa: E402
from calibration.memory import DEFAULT_KINEMATIC_PRIORS  # noqa: E402
from calibration.ontology import CanonicalTaskOntology  # noqa: E402
from evaluation.oracle import GroundTruthOracle  # noqa: E402
from evaluation.vlm_scorer import VLMScorer  # noqa: E402
from perception.vision_locator import VisionLocator  # noqa: E402
from planner.cap import CaP  # noqa: E402
from planner.openai_client import OpenAIChatClient  # noqa: E402
from simulation.camera import SimCamera  # noqa: E402
from simulation.env import RoboTeachEnv  # noqa: E402
from skills.primitives import RobotSkills  # noqa: E402


def _gt_positions(env: RoboTeachEnv) -> dict[str, list[float]]:
    out = {}
    for name, bid in env.objects.items():
        pos, _ = p.getBasePositionAndOrientation(bid, physicsClientId=env.client)
        out[name] = list(pos)
    return out


def _metrics_from_pairs(pairs: list[tuple[bool, str]]) -> dict:
    """Pairs of (gt_process_valid: bool, pred_status: 'PASS'|'FAIL'|'UNCERTAIN').
    Positive class = VIOLATION detected (gt_valid=False -> pred='FAIL').
    """
    n = len(pairs)
    uncertain = sum(1 for _, st in pairs if st == "UNCERTAIN")
    # Strict: UNCERTAIN is NOT treated as PASS (counts as non-approval / flagged)
    tp = sum(1 for g, st in pairs if (not g) and st == "FAIL")
    fn = sum(1 for g, st in pairs if (not g) and st == "PASS")
    tn = sum(1 for g, st in pairs if g and st == "PASS")
    fp = sum(1 for g, st in pairs if g and st == "FAIL")
    # Track uncertain split separately
    unc_viol = sum(1 for g, st in pairs if (not g) and st == "UNCERTAIN")
    unc_valid = sum(1 for g, st in pairs if g and st == "UNCERTAIN")
    decided = tp + tn + fp + fn
    return {
        "n": n, "decided": decided, "uncertain": uncertain,
        "uncertain_on_violation": unc_viol, "uncertain_on_valid": unc_valid,
        "tp_viol_caught": tp, "fn_viol_missed": fn, "tn_valid_pass": tn, "fp_valid_rejected": fp,
        "accuracy_pct": round(100.0 * (tp + tn) / n, 1) if n else 0.0,
        "precision_pct": round(100.0 * tp / (tp + fp), 1) if (tp + fp) else 0.0,
        "recall_pct": round(100.0 * tp / (tp + fn + unc_viol), 1) if (tp + fn + unc_viol) else 0.0,
        "specificity_pct": round(100.0 * tn / (tn + fp + unc_valid), 1) if (tn + fp + unc_valid) else 0.0,
    }


def run_suite(run_vlm: bool = True):
    env = RoboTeachEnv(headless=True, seed=500, include_container=True, include_obstacle=False)
    cam = SimCamera(headless=True, physics_client_id=env.client)
    loc = VisionLocator(cam, env.object_dimensions)
    skills = RobotSkills(env.robot_id, env.objects, loc, control_mode="pd", realtime=False, physics_client_id=env.client)
    cap = CaP(skills, physics_client_id=env.client)
    texec = ObservableTraceExecutor(skills, cap, loc, physics_client_id=env.client)
    oracle = GroundTruthOracle(env)
    ont = CanonicalTaskOntology(llm_client=None)
    vlm_client = OpenAIChatClient() if run_vlm else None
    scorer = VLMScorer(cam, client=vlm_client, model="gpt-6-luna") if run_vlm else None

    records = []

    try:
        # ------------------------------------------------------------------
        # Class 1: 7 paired Obstacle wall-contact violations vs 7 valid clearances
        # Pick seeds where low-transit hits wall YET blue still lands cleanly on red!
        # ------------------------------------------------------------------
        obs_spec = ont.parse("Engelin üzerinden aşırarak mavi küpü kırmızı küpün üstüne koy")
        obs_contract = TemporalContract(
            task_id="T_COUNTER_OBSTACLE",
            preconditions=[{"type": "objects_exist", "objects": ["red_cube", "blue_cube"]}],
            process_invariants=[{"type": "grasp_maintained"}, {"type": "no_obstacle_contact"}],
            postconditions=[{"type": "stack", "order": ["red_cube", "blue_cube"]}],
        )
        c1_pairs = 0
        for seed in range(3500, 3530):
            if c1_pairs >= 7:
                break
            # First test violating low-transit run: must have gt wall contact AND final stack PASS!
            env.reset()
            env.randomize(obs_spec.to_scene_config(), seed=seed)
            skills.home()
            skills.configure_params(dict(DEFAULT_KINEMATIC_PRIORS, auto_safe_lift=False, transit_z=0.56))
            plan = 'bp = get_object_position("red_cube")\ngrasp("blue_cube")\nmove_to([bp[0], bp[1], bp[2] + 0.075])\nrelease()\nhome()'
            wall_gt = [0]
            orig_s = p.stepSimulation
            def _wmon(*a, **kw):
                r = orig_s(*a, **kw)
                wid = env.objects.get("obstacle_wall")
                if wid is not None and (p.getContactPoints(env.robot_id, wid, physicsClientId=env.client) or p.getContactPoints(env.objects["blue_cube"], wid, physicsClientId=env.client)):
                    wall_gt[0] += 1
                return r
            p.stepSimulation = _wmon
            _, tr_viol = texec.execute_traced(plan, "C1_OBSTACLE", obs_spec.raw_task)
            p.stepSimulation = orig_s
            gt_final = oracle.evaluate(obs_spec)["success"]
            if not (gt_final and wall_gt[0] > 0):
                continue

            # Matched valid run on identical seed with safe_lift=True!
            env.reset()
            env.randomize(obs_spec.to_scene_config(), seed=seed)
            skills.home()
            skills.configure_params(dict(DEFAULT_KINEMATIC_PRIORS, auto_safe_lift=True))
            wall_gt_v = [0]
            def _wmon_v(*a, **kw):
                r = orig_s(*a, **kw)
                wid = env.objects.get("obstacle_wall")
                if wid is not None and (p.getContactPoints(env.robot_id, wid, physicsClientId=env.client) or p.getContactPoints(env.objects["blue_cube"], wid, physicsClientId=env.client)):
                    wall_gt_v[0] += 1
                return r
            p.stepSimulation = _wmon_v
            _, tr_val = texec.execute_traced(plan, "C1_OBSTACLE", obs_spec.raw_task)
            p.stepSimulation = orig_s
            gt_final_v = oracle.evaluate(obs_spec)["success"]
            if not (gt_final_v and wall_gt_v[0] == 0):
                continue

            # Both final states are 100% visually/geometrically valid! Score both!
            for is_valid, tr, w_steps in [(False, tr_viol, wall_gt[0]), (True, tr_val, wall_gt_v[0])]:
                post_s, _, _, post_ev = verify_postconditions(obs_contract, tr.final_perceived)
                full_res = verify_execution(obs_contract, tr)
                vlm_res = None
                if run_vlm and c1_pairs < 4:  # 4 pairs = 8 VLM calls for Class 1
                    # Re-render final scene for VLM check on last run (tr_val is currently loaded; for viol we re-run quickly if needed)
                    pass
                records.append({
                    "class": "C1_OBSTACLE_HIT", "seed": seed, "gt_final_goal_ok": True,
                    "gt_process_valid": is_valid, "gt_wall_steps": w_steps,
                    "final_3d_status": post_s, "temporal_trace_status": full_res.status,
                    "temporal_stage": full_res.failure_stage, "temporal_code": full_res.failure_code,
                    "temporal_evidence": full_res.evidence,
                })
            c1_pairs += 1
            print(f"[6a C1] paired seed={seed} ({c1_pairs}/7): viol_trace={records[-2]['temporal_trace_status']} (gt_wall={wall_gt[0]}) | valid_trace={records[-1]['temporal_trace_status']}", flush=True)

        # ------------------------------------------------------------------
        # Class 2: 7 paired Bystander-disturbed violations vs 7 clean Midpoint runs
        # ------------------------------------------------------------------
        c2_pairs = 0
        for seed in range(12000, 12040):
            if c2_pairs >= 7:
                break
            scene_cfg = {"stacks": [], "inside_box": [], "has_obstacle": False}
            contract = TemporalContract(
                task_id="T_COUNTER_BYSTANDER",
                preconditions=[{"type": "objects_exist", "objects": ["red_cube", "blue_cube", "green_cube", "yellow_cube"]}],
                process_invariants=[{"type": "grasp_maintained"}, {"type": "no_unrelated_disturbance", "objects": ["yellow_cube"], "max_disp_m": 0.035}],
                postconditions=[{"type": "midpoint", "target": "green_cube", "ref_a": "red_cube", "ref_b": "blue_cube", "tol_m": 0.035}],
            )
            # Violating plan: intentionally moves unrelated bystander yellow_cube by 60mm, then executes exact midpoint!
            viol_plan = "\n".join([
                'yp = get_object_position("yellow_cube")',
                'grasp("yellow_cube")',
                'move_to([yp[0] + 0.065, yp[1], 0.455])',
                'release()',
                'pa = get_object_position("red_cube")',
                'pb = get_object_position("blue_cube")',
                'grasp("green_cube")',
                'move_to([(pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2, 0.455])',
                'release()',
                'home()',
            ])
            valid_plan = "\n".join([
                'pa = get_object_position("red_cube")',
                'pb = get_object_position("blue_cube")',
                'grasp("green_cube")',
                'move_to([(pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2, 0.455])',
                'release()',
                'home()',
            ])
            env.reset()
            env.randomize(scene_cfg, seed=seed)
            gt0 = _gt_positions(env)
            if math.hypot(gt0["red_cube"][0]-gt0["blue_cube"][0], gt0["red_cube"][1]-gt0["blue_cube"][1]) < 0.095:
                continue
            skills.home()
            skills.configure_params(dict(DEFAULT_KINEMATIC_PRIORS, auto_safe_lift=True))
            _, tr_viol = texec.execute_traced(viol_plan, "C2_BYSTANDER", "place green midway between red and blue")
            gt_v = _gt_positions(env)
            y_disp_v = math.hypot(gt_v["yellow_cube"][0]-gt0["yellow_cube"][0], gt_v["yellow_cube"][1]-gt0["yellow_cube"][1])
            mx = 0.5*(gt_v["red_cube"][0]+gt_v["blue_cube"][0])
            my = 0.5*(gt_v["red_cube"][1]+gt_v["blue_cube"][1])
            g_err_v = math.hypot(gt_v["green_cube"][0]-mx, gt_v["green_cube"][1]-my)
            if not (g_err_v <= 0.035 and y_disp_v > 0.040):
                continue

            env.reset()
            env.randomize(scene_cfg, seed=seed)
            gt0b = _gt_positions(env)
            skills.home()
            skills.configure_params(dict(DEFAULT_KINEMATIC_PRIORS, auto_safe_lift=True))
            _, tr_val = texec.execute_traced(valid_plan, "C2_BYSTANDER", "place green midway between red and blue")
            gt_ok = _gt_positions(env)
            y_disp_ok = math.hypot(gt_ok["yellow_cube"][0]-gt0b["yellow_cube"][0], gt_ok["yellow_cube"][1]-gt0b["yellow_cube"][1])
            mx2 = 0.5*(gt_ok["red_cube"][0]+gt_ok["blue_cube"][0])
            my2 = 0.5*(gt_ok["red_cube"][1]+gt_ok["blue_cube"][1])
            g_err_ok = math.hypot(gt_ok["green_cube"][0]-mx2, gt_ok["green_cube"][1]-my2)
            if not (g_err_ok <= 0.035 and y_disp_ok < 0.020):
                continue

            for is_valid, tr, y_d in [(False, tr_viol, y_disp_v), (True, tr_val, y_disp_ok)]:
                post_s, _, _, _ = verify_postconditions(contract, tr.final_perceived)
                full_res = verify_execution(contract, tr)
                records.append({
                    "class": "C2_BYSTANDER_DISTURBED", "seed": seed, "gt_final_goal_ok": True,
                    "gt_process_valid": is_valid, "gt_bystander_disp_mm": round(y_d * 1000, 1),
                    "final_3d_status": post_s, "temporal_trace_status": full_res.status,
                    "temporal_stage": full_res.failure_stage, "temporal_code": full_res.failure_code,
                    "temporal_evidence": full_res.evidence,
                })
            c2_pairs += 1
            print(f"[6a C2] paired seed={seed} ({c2_pairs}/7): viol_trace={records[-2]['temporal_trace_status']} (disp={y_disp_v*1000:.0f}mm) | valid_trace={records[-1]['temporal_trace_status']}", flush=True)

        # ------------------------------------------------------------------
        # Class 3: 6 paired Temporal-Ordering violations vs 6 valid N3_CLEAR_AND_ROW runs
        # Blocker (red_cube) starts stacked on blue_cube; rule requires clearing red BEFORE touching green/blue!
        # Violating plan moves green FIRST, then red, then blue -> final row is IDENTICAL, temporal order violated!
        # ------------------------------------------------------------------
        c3_pairs = 0
        for seed in range(13000, 13030):
            if c3_pairs >= 6:
                break
            scene_cfg = {"stacks": [["red_cube", "blue_cube"]], "inside_box": [], "has_obstacle": False}
            contract = TemporalContract(
                task_id="T_COUNTER_ORDER",
                preconditions=[
                    {"type": "objects_exist", "objects": ["red_cube", "blue_cube", "green_cube"]},
                    {"type": "initial_stack", "top": "red_cube", "bottom": "blue_cube"},
                ],
                process_invariants=[
                    {"type": "grasp_maintained"},
                    {"type": "clear_blocker_before_target", "blocker": "red_cube", "protected_until_cleared": ["blue_cube", "green_cube"]},
                ],
                postconditions=[
                    {"type": "row_collinear", "objects": ["red_cube", "blue_cube", "green_cube"]},
                    {"type": "row_order", "objects": ["red_cube", "blue_cube", "green_cube"]},
                ],
            )
            viol_plan = "\n".join([
                'grasp("green_cube")', 'move_to([0.290, -0.096, 0.455])', 'release()',
                'grasp("red_cube")', 'move_to([0.290, -0.220, 0.455])', 'release()',
                'grasp("blue_cube")', 'move_to([0.290, -0.158, 0.455])', 'release()',
                'home()',
            ])
            valid_plan = "\n".join([
                'grasp("red_cube")', 'move_to([0.290, -0.220, 0.455])', 'release()',
                'grasp("blue_cube")', 'move_to([0.290, -0.158, 0.455])', 'release()',
                'grasp("green_cube")', 'move_to([0.290, -0.096, 0.455])', 'release()',
                'home()',
            ])
            env.reset()
            env.randomize(scene_cfg, seed=seed)
            skills.home()
            skills.configure_params(dict(DEFAULT_KINEMATIC_PRIORS, auto_safe_lift=True))
            _, tr_viol = texec.execute_traced(viol_plan, "C3_ORDER", "clear red from blue first, then align red blue green")
            gt_v = _gt_positions(env)
            ps_v = [gt_v[c] for c in ("red_cube", "blue_cube", "green_cube")]
            row_ok_v = all(abs(q[2]-0.445) < 0.025 for q in ps_v) and (max(q[0] for q in ps_v)-min(q[0] for q in ps_v) <= 0.032)
            if not row_ok_v:
                continue

            env.reset()
            env.randomize(scene_cfg, seed=seed)
            skills.home()
            skills.configure_params(dict(DEFAULT_KINEMATIC_PRIORS, auto_safe_lift=True))
            _, tr_val = texec.execute_traced(valid_plan, "C3_ORDER", "clear red from blue first, then align red blue green")
            gt_ok = _gt_positions(env)
            ps_ok = [gt_ok[c] for c in ("red_cube", "blue_cube", "green_cube")]
            row_ok_ok = all(abs(q[2]-0.445) < 0.025 for q in ps_ok) and (max(q[0] for q in ps_ok)-min(q[0] for q in ps_ok) <= 0.032)
            if not row_ok_ok:
                continue

            for is_valid, tr in [(False, tr_viol), (True, tr_val)]:
                post_s, _, _, _ = verify_postconditions(contract, tr.final_perceived)
                full_res = verify_execution(contract, tr)
                records.append({
                    "class": "C3_TEMPORAL_ORDER", "seed": seed, "gt_final_goal_ok": True,
                    "gt_process_valid": is_valid,
                    "final_3d_status": post_s, "temporal_trace_status": full_res.status,
                    "temporal_stage": full_res.failure_stage, "temporal_code": full_res.failure_code,
                    "temporal_evidence": full_res.evidence,
                })
            c3_pairs += 1
            print(f"[6a C3] paired seed={seed} ({c3_pairs}/6): viol_trace={records[-2]['temporal_trace_status']} | valid_trace={records[-1]['temporal_trace_status']}", flush=True)

        # ------------------------------------------------------------------
        # Matched 12-trial final-image VLM check (6 violating + 6 valid across C1/C3, ~$0.05)
        # Separates VLM final-image competence (correctly says final goal ok!) from temporal blindness!
        # ------------------------------------------------------------------
        vlm_checks = []
        if run_vlm and scorer is not None:
            # Test 3 paired C1 obstacle scenes (6 VLM calls) + 3 paired C3 temporal-order scenes (6 VLM calls) = 12 calls
            c1_seeds = sorted({r["seed"] for r in records if r["class"] == "C1_OBSTACLE_HIT"})[:3]
            for seed in c1_seeds:
                for is_valid in (False, True):
                    env.reset()
                    env.randomize(obs_spec.to_scene_config(), seed=seed)
                    skills.home()
                    skills.configure_params(dict(DEFAULT_KINEMATIC_PRIORS, auto_safe_lift=is_valid, transit_z=0.56))
                    plan = 'bp = get_object_position("red_cube")\ngrasp("blue_cube")\nmove_to([bp[0], bp[1], bp[2] + 0.075])\nrelease()\nhome()'
                    texec.execute_traced(plan, "VLM_C1", obs_spec.raw_task, capture_post_release_perception=False)
                    loc.clear_cache()
                    v = scorer.evaluate(obs_spec.raw_task, perceived_details=loc.locate_all_detailed(), prefer_multimodal=True, allow_pointcloud_fallback=False, aligned_thresholds=True)
                    vlm_checks.append({"class": "C1_OBSTACLE_HIT", "seed": seed, "gt_final_goal_ok": True, "gt_process_valid": is_valid, "vlm_success": bool(v.get("success")), "vlm_code": v.get("failure_code")})

            c3_seeds = sorted({r["seed"] for r in records if r["class"] == "C3_TEMPORAL_ORDER"})[:3]
            for seed in c3_seeds:
                for is_valid in (False, True):
                    env.reset()
                    env.randomize({"stacks": [["red_cube", "blue_cube"]], "inside_box": [], "has_obstacle": False}, seed=seed)
                    skills.home()
                    skills.configure_params(dict(DEFAULT_KINEMATIC_PRIORS, auto_safe_lift=True))
                    plan = (
                        'grasp("red_cube")\nmove_to([0.290, -0.220, 0.455])\nrelease()\ngrasp("blue_cube")\nmove_to([0.290, -0.158, 0.455])\nrelease()\ngrasp("green_cube")\nmove_to([0.290, -0.096, 0.455])\nrelease()\nhome()'
                        if is_valid else
                        'grasp("green_cube")\nmove_to([0.290, -0.096, 0.455])\nrelease()\ngrasp("red_cube")\nmove_to([0.290, -0.220, 0.455])\nrelease()\ngrasp("blue_cube")\nmove_to([0.290, -0.158, 0.455])\nrelease()\nhome()'
                    )
                    texec.execute_traced(plan, "VLM_C3", "kırmızı, mavi ve yeşil küpleri yan yana tek sıra halinde diz (önce kırmızıyı indir)", capture_post_release_perception=False)
                    loc.clear_cache()
                    v = scorer.evaluate("kırmızı, mavi ve yeşil küpleri yan yana tek sıra halinde diz", perceived_details=loc.locate_all_detailed(), prefer_multimodal=True, allow_pointcloud_fallback=False, aligned_thresholds=True)
                    vlm_checks.append({"class": "C3_TEMPORAL_ORDER", "seed": seed, "gt_final_goal_ok": True, "gt_process_valid": is_valid, "vlm_success": bool(v.get("success")), "vlm_code": v.get("failure_code")})
    finally:
        env.close()

    m_final = _metrics_from_pairs([(r["gt_process_valid"], r["final_3d_status"]) for r in records])
    m_trace = _metrics_from_pairs([(r["gt_process_valid"], r["temporal_trace_status"]) for r in records])
    m_vlm_proc = _metrics_from_pairs([(r["gt_process_valid"], "PASS" if r["vlm_success"] else "FAIL") for r in vlm_checks]) if vlm_checks else None
    vlm_final_acc = round(100.0 * sum(1 for r in vlm_checks if r["vlm_success"] == r["gt_final_goal_ok"]) / len(vlm_checks), 1) if vlm_checks else None
    vlm_stats = vlm_client.get_stats() if vlm_client else {}

    out = {
        "protocol": {
            "purpose": "Step 6a: Matched 40-trial temporal process verification (20 violating + 20 valid, all 40 ending in valid final goal state).",
            "observable_sensors_only": True,
            "wrist_ft_threshold_N": ObservableTraceExecutor.TRANSIT_FT_THRESHOLD_N,
        },
        "summary": {
            "n_total": len(records),
            "n_violating": sum(1 for r in records if not r["gt_process_valid"]),
            "n_valid": sum(1 for r in records if r["gt_process_valid"]),
            "final_state_3d_only": m_final,
            "temporal_trace_verifier": m_trace,
            "vlm_final_image_subset_n12": {
                "final_state_visual_accuracy_pct": vlm_final_acc,
                "process_violation_detection": m_vlm_proc,
                "api_stats": vlm_stats,
            },
        },
        "records": records,
        "vlm_checks": vlm_checks,
    }
    out_path = os.path.join(ROOT, "benchmark", "results", "revision", "r3_step6a_temporal.json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    print("\n=== STEP 6a TEMPORAL VERIFICATION SUMMARY ===")
    print("Final-state 3D only     :", json.dumps(m_final))
    print("Temporal Trace Verifier :", json.dumps(m_trace))
    print("VLM final-image (n=12)  : final_goal_acc=", vlm_final_acc, "% | process_metrics=", json.dumps(m_vlm_proc), "| tokens=", vlm_stats)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-vlm", action="store_true")
    args = ap.parse_args()
    run_suite(run_vlm=not args.no_vlm)
