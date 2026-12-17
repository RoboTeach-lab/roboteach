"""Clean Isolated Experiment Runner for Final Methodology Revision (E1, E2, E3-API).

Strictly adheres to all pre-specified methodological safeguards:
  - Fresh PyBullet physics client per trial (eliminates env.reset() solver drift).
  - Exact `command_tr` parity across ALL E1 arms (zero command_tr vs synonym_tr confound).
  - Leak-free `CanonicalTaskOntology.JSON_PARSER_SYSTEM_PROMPT` (zero UNKNOWN examples).
  - Strict 3D-corner Box containment as primary Box metric (legacy 68 mm logged alongside).
  - Start-of-trial precondition assertions (`assert_scene_preconditions`) preventing silent
    INVALID_SCENE_SETUP bugs.
  - Verbatim logging of system/user prompts, raw LLM output, parsed JSON/code, SHA-256
    hashes, git SHA, initial_poses, final_poses, wall contacts, grasp order, token usage,
    official & conservative USD cost, and separated planning/perception/execution timings.
  - Mandatory `--pilot N` smoke-test support and hard `--max-cost-usd` kill-switch.
  - Strictly writes ONLY under `benchmark/results/final_rev/` (never touches legacy logs).

Subcommands:
  --exp e1_main      : Isolated 2x2 factorial + Hybrid + Rule + Control C + Control D (command_tr)
  --exp e1_obstacle  : Isolated 2x2 OBSTACLE prompt-decoupling sub-factorial (restrictive OFF/ON x lift OFF/ON)
  --exp e2_unseen    : 6-category leak-free unseen generalization (126 unique scenes x 4 arms)
  --exp e3_top3d_llm : Isolated Top-3D-only VisionLocator LLM arm (180 scenes, command_tr)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import multiprocessing
import os
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from typing import Any

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(ROOT, ".env"), override=True)

import pybullet as p  # noqa: E402

from benchmark.ablation_suite import BENCHMARK_TASKS, collect_scene  # noqa: E402
from benchmark.budget_guard import (  # noqa: E402
    BudgetExceededError,
    BudgetedRecordingClient,
    DEFAULT_LEDGER_PATH,
    GlobalBudgetLedger,
    OUT_DIR,
    PILOT_SEED_OFFSET,
    UnexpectedModelError,
    calc_cached_adj_usd,
    calc_std_usd,
)
from benchmark.final_rev_tasks import build_e2_trials, evaluate_e2_trial  # noqa: E402
from benchmark import revision_experiments as R  # noqa: E402
from benchmark.r3_controls_and_torque import CONTROL_C_HANDBOOK, CONTROL_D_FEWSHOT  # noqa: E402
from calibration.memory import DEFAULT_KINEMATIC_PRIORS  # noqa: E402
from calibration.ontology import CanonicalTaskOntology, TaskSpec  # noqa: E402
from evaluation.oracle import GroundTruthOracle  # noqa: E402
from evaluation.stats import wilson_ci  # noqa: E402
from evaluation.strict_oracle import (  # noqa: E402
    assert_scene_preconditions,
    evaluate_box_poses,
    evaluate_row_poses,
)
from perception.vision_locator import VisionLocator  # noqa: E402
from planner.cap import CaP  # noqa: E402
from planner.progprompt import ProgPrompt  # noqa: E402
from simulation.camera import SimCamera  # noqa: E402
from simulation.env import RoboTeachEnv  # noqa: E402
from skills.primitives import RobotSkills  # noqa: E402


def _sha256_text(txt: str) -> str:
    return hashlib.sha256(txt.encode("utf-8")).hexdigest()[:16]


def _sha256_file(rel_path: str) -> str:
    full = os.path.join(ROOT, rel_path)
    with open(full, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()[:16]


def _git_sha() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True).strip()
    except Exception:
        return "unknown"


def _full_poses(env: RoboTeachEnv) -> dict[str, list[float]]:
    out = {}
    for name, oid in sorted(env.objects.items()):
        pos, orn = p.getBasePositionAndOrientation(oid, physicsClientId=env.client)
        out[name] = [round(float(v), 6) for v in list(pos) + list(orn)]
    return out


def _wrap_timing_and_grasp(loc: VisionLocator, skills: RobotSkills) -> dict[str, Any]:
    """Non-invasively tracks perception_s and grasp_order on a single fresh trial."""
    tracker: dict[str, Any] = {"perception_s": 0.0, "grasp_order": []}
    orig_loc_det = loc.locate_detailed

    def timed_loc_det(*args, **kwargs):
        t0 = time.perf_counter()
        out = orig_loc_det(*args, **kwargs)
        tracker["perception_s"] += time.perf_counter() - t0
        return out

    loc.locate_detailed = timed_loc_det  # type: ignore[method-assign]

    orig_grasp = skills.grasp

    def tracked_grasp(name: str):
        tracker["grasp_order"].append(name)
        return orig_grasp(name)

    skills.grasp = tracked_grasp  # type: ignore[method-assign]
    return tracker


def _run_isolated_trial_e1(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    """Worker running a slice of E1/E3 scenes with a FRESH PyBullet client per trial."""
    seeds: list[int] = cfg["seeds"]
    cmd: str = cfg["cmd"]
    canonical_cmd: str = cfg["canonical_cmd"]
    arm_cfg: dict[str, Any] = cfg["arm_cfg"]
    max_cost_usd: float = float(cfg.get("max_cost_usd", 0.0))

    planner_kind = arm_cfg.get("planner", "llm")  # "llm" | "rule" | "hybrid_json"
    use_lateral = bool(arm_cfg.get("use_lateral_views", True))
    use_cache = bool(arm_cfg.get("use_cache", True))
    use_ontology = bool(arm_cfg.get("use_ontology", True))
    use_checkpoints = bool(arm_cfg.get("use_checkpoints", True))
    auto_safe_lift = bool(arm_cfg.get("auto_safe_lift", False))
    unrestrict_obstacle = bool(arm_cfg.get("unrestrict_obstacle_prompt", False))
    success_conditions = arm_cfg.get("success_conditions")
    priors = dict(DEFAULT_KINEMATIC_PRIORS, auto_safe_lift=auto_safe_lift)

    model = os.getenv("OPENAI_MODEL", "gpt-6-luna")
    ledger_path = cfg.get("ledger_path", DEFAULT_LEDGER_PATH)
    exp_tag = cfg.get("exp_tag", "e1")
    client = (
        BudgetedRecordingClient(max_cost_usd=max_cost_usd, ledger_path=ledger_path, exp_tag=exp_tag)
        if planner_kind != "rule"
        else None
    )
    planner = ProgPrompt(client=client, model=model) if planner_kind != "rule" else None
    ont = CanonicalTaskOntology(llm_client=client, model=model)
    gt_spec = ont.parse(canonical_cmd)
    scene_cfg = gt_spec.to_scene_config()

    records: list[dict[str, Any]] = []
    for seed in seeds:
        t_trial0 = time.perf_counter()
        if client is not None:
            client.reset_trial_logs()

        # Fresh PyBullet client per trial (verified P0 isolation!)
        env = RoboTeachEnv(headless=True, seed=500, include_container=True, include_obstacle=False)
        camera = SimCamera(headless=True, physics_client_id=env.client)
        loc = VisionLocator(
            camera,
            env.object_dimensions,
            use_lateral_views=use_lateral,
            use_cache=use_cache,
        )
        skills = RobotSkills(
            env.robot_id, env.objects, loc, control_mode="pd", realtime=False, physics_client_id=env.client
        )
        oracle = GroundTruthOracle(env)
        cap = CaP(skills, physics_client_id=env.client)
        monitor = R.WallContactMonitor(env)
        monitor.install()
        tracker = _wrap_timing_and_grasp(loc, skills)

        try:
            env.reset()
            env.randomize(scene_cfg, seed=seed, domain_randomization=False)
            skills.home()
            skills.configure_params(priors)
            init_poses = _full_poses(env)
            pre_ok, pre_msg = assert_scene_preconditions(init_poses, scene_cfg)
            monitor.reset()

            if not pre_ok:
                records.append(
                    {
                        "seed": seed,
                        "precondition_ok": False,
                        "precondition_msg": pre_msg,
                        "success": None,
                        "strict_success": None,
                        "legacy_success": None,
                        "failure_code": "INVALID_SCENE_SETUP",
                        "initial_poses": init_poses,
                        "final_poses": init_poses,
                    }
                )
                continue

            # Routing stage
            parsed_spec: TaskSpec | None = None
            used_template = False
            if planner_kind == "hybrid_json":
                parsed_spec = ont.parse_json(cmd, llm_client=client, model=model)
                checkpoints = ont.decompose_checkpoints(parsed_spec) if parsed_spec.matched else [cmd]
            elif planner_kind == "rule":
                parsed_spec = ont.parse(cmd)
                checkpoints = ont.decompose_checkpoints(parsed_spec) if parsed_spec.matched else [cmd]
            else:
                parsed_spec = ont.parse(cmd) if use_ontology else None
                checkpoints = (
                    ont.decompose_checkpoints(parsed_spec)
                    if (use_ontology and use_checkpoints and parsed_spec and parsed_spec.matched)
                    else [cmd]
                )

            counts = {"plans": 0, "empty_plans": 0, "ast_rejected": 0, "runtime_errors": 0}
            generated_codes: list[str] = []
            ok_all = True
            fail_code = "None"

            for cp_idx, cp in enumerate(checkpoints):
                loc.clear_cache()
                objs, desc, _ = collect_scene(loc)
                counts["plans"] += 1
                if planner_kind == "rule" or (
                    planner_kind == "hybrid_json" and parsed_spec is not None and parsed_spec.matched
                ):
                    plan = R.deterministic_plan(parsed_spec, cp_idx, priors)
                    used_template = True
                else:
                    assert planner is not None
                    plan = planner.plan(
                        task=cp,
                        scene_description=desc,
                        objects=objs,
                        kinematic_priors=priors,
                        canonical_type=(parsed_spec.canonical_type if (use_ontology and parsed_spec) else None),
                        task_spec=(parsed_spec if (use_ontology and len(checkpoints) == 1) else None),
                        success_conditions=success_conditions,
                        unrestrict_obstacle_prompt=unrestrict_obstacle,
                    )
                generated_codes.append(plan or "")
                if not plan:
                    counts["empty_plans"] += 1
                    ok_all, fail_code = False, "F_API_EMPTY"
                    skills.home()
                    break
                if not cap.execute(plan, scorer=None, enable_step_integrity=False):
                    err = cap.last_error or ""
                    if err.startswith(("SyntaxError", "Disallowed", "Empty plan")) or "not allowed" in err:
                        counts["ast_rejected"] += 1
                    else:
                        counts["runtime_errors"] += 1
                    ok_all = False
                    fail_code = cap.last_failure_code or "F_EXEC_SYNTAX"
                    skills.home()
                    break
                skills.home()

            final_poses = _full_poses(env)
            gt = oracle.evaluate(gt_spec)
            legacy_ok = bool(ok_all and gt["success"])
            strict_ok = legacy_ok
            extra_eval: dict[str, Any] = {}
            if gt_spec.canonical_type == "PLACE_INSIDE":
                sb = evaluate_box_poses(final_poses, gt_spec.ordered_objects, gt_spec.target_container or "brown_box")
                strict_ok = bool(ok_all and sb["strict_cavity_primary"])
                extra_eval["box_strict_corners_anyz"] = bool(ok_all and sb["strict_corners_anyz"])
                extra_eval["box_reason"] = sb["reason"]
            elif gt_spec.canonical_type == "ALIGN_ROW":
                sr = evaluate_row_poses(final_poses, gt_spec.ordered_objects, check_color_order=True)
                extra_eval["row_order_monotonic"] = bool(sr["order_monotonic"])
                strict_ok = bool(ok_all and sr["success_with_order"])

            if not strict_ok and fail_code == "None":
                fail_code = gt.get("failure_code", "F_XY_ALIGN")

            total_s = time.perf_counter() - t_trial0
            call_logs = list(client.call_logs) if client is not None else []
            planning_api_s = sum(c["latency_s"] for c in call_logs)
            perception_s = float(tracker["perception_s"])
            execution_sim_s = max(0.0, total_s - planning_api_s - perception_s)
            pt = sum(c["prompt_tokens"] for c in call_logs)
            ct = sum(c["completion_tokens"] for c in call_logs)
            cached_t = sum(c.get("cached_tokens", 0) for c in call_logs)
            reas_t = sum(c.get("reasoning_tokens", 0) for c in call_logs)
            retries = sum(c.get("retries", 0) for c in call_logs)

            records.append(
                {
                    "seed": seed,
                    "command": cmd,
                    "precondition_ok": True,
                    "success": strict_ok,  # Strict primary criterion!
                    "strict_success": strict_ok,
                    "legacy_success": legacy_ok,
                    "score": float(gt["score"]),
                    "failure_code": fail_code,
                    "parsed_family": parsed_spec.canonical_type if parsed_spec else None,
                    "parsed_matched": bool(parsed_spec.matched) if parsed_spec else False,
                    "used_template": used_template,
                    "wall_contact_robot_steps": int(monitor.robot_hits),
                    "wall_contact_cube_steps": int(monitor.cube_hits),
                    "grasp_order": list(tracker["grasp_order"]),
                    "generated_codes": generated_codes,
                    "llm_call_logs": call_logs,
                    "prompt_tokens": pt,
                    "cached_tokens": cached_t,
                    "completion_tokens": ct,
                    "reasoning_tokens": reas_t,
                    "retries": retries,
                    "cost_usd_std": round(calc_std_usd(pt, ct), 6),
                    "cost_usd_cached_adj": round(calc_cached_adj_usd(pt, cached_t, ct), 6),
                    "planning_api_s": round(planning_api_s, 3),
                    "perception_s": round(perception_s, 3),
                    "execution_sim_s": round(execution_sim_s, 3),
                    "total_s": round(total_s, 3),
                    "initial_poses": init_poses,
                    "final_poses": final_poses,
                    **counts,
                    **extra_eval,
                }
            )
        finally:
            env.close()

    return records


def _run_isolated_trial_e2(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    """Worker running a slice of E2 unique-scene trials with FRESH PyBullet client per trial."""
    trials: list[dict[str, Any]] = cfg["trials"]
    arm: str = cfg["arm"]  # "rule_planner" | "direct_llm" | "control_c_handbook" | "hybrid_json"
    max_cost_usd: float = float(cfg.get("max_cost_usd", 0.0))

    priors = dict(DEFAULT_KINEMATIC_PRIORS, auto_safe_lift=True)
    model = os.getenv("OPENAI_MODEL", "gpt-6-luna")
    ledger_path = cfg.get("ledger_path", DEFAULT_LEDGER_PATH)
    exp_tag = cfg.get("exp_tag", "e2")
    client = (
        BudgetedRecordingClient(max_cost_usd=max_cost_usd, ledger_path=ledger_path, exp_tag=exp_tag)
        if arm != "rule_planner"
        else None
    )
    planner = ProgPrompt(client=client, model=model) if arm != "rule_planner" else None
    ont = CanonicalTaskOntology(llm_client=client, model=model)

    records: list[dict[str, Any]] = []
    for tr in trials:
        t_trial0 = time.perf_counter()
        if client is not None:
            client.reset_trial_logs()
        cmd = tr["command"]
        scene_cfg = tr["scene_cfg"]

        env = RoboTeachEnv(headless=True, seed=500, include_container=True, include_obstacle=False)
        camera = SimCamera(headless=True, physics_client_id=env.client)
        loc = VisionLocator(camera, env.object_dimensions, use_lateral_views=True, use_cache=True)
        skills = RobotSkills(
            env.robot_id, env.objects, loc, control_mode="pd", realtime=False, physics_client_id=env.client
        )
        cap = CaP(skills, physics_client_id=env.client)
        monitor = R.WallContactMonitor(env)
        monitor.install()
        tracker = _wrap_timing_and_grasp(loc, skills)

        try:
            env.reset()
            env.randomize(scene_cfg, seed=tr["seed"], domain_randomization=False)
            skills.home()
            skills.configure_params(priors)
            init_poses = _full_poses(env)
            pre_ok, pre_msg = assert_scene_preconditions(init_poses, scene_cfg)
            monitor.reset()

            if not pre_ok:
                records.append(
                    {
                        "trial_id": tr["trial_id"],
                        "family_id": tr["family_id"],
                        "sub_id": tr["sub_id"],
                        "category": tr["category"],
                        "seed": tr["seed"],
                        "precondition_ok": False,
                        "precondition_msg": pre_msg,
                        "failure_code": "INVALID_SCENE_SETUP",
                        "initial_poses": init_poses,
                        "final_poses": init_poses,
                    }
                )
                continue

            # Router decision
            parsed_spec: TaskSpec | None = None
            use_template = False
            if arm == "hybrid_json":
                parsed_spec = ont.parse_json(cmd, llm_client=client, model=model)
                use_template = bool(parsed_spec.matched)
            elif arm == "rule_planner":
                parsed_spec = ont.parse(cmd)
                use_template = bool(parsed_spec.matched)

            checkpoints = ont.decompose_checkpoints(parsed_spec) if (use_template and parsed_spec) else [cmd]
            plan_executed = False
            refused_explicitly = False
            generated_codes: list[str] = []
            ok_exec = True
            exec_fail_code = "None"

            for cp_idx, cp in enumerate(checkpoints):
                loc.clear_cache()
                objs, desc, _ = collect_scene(loc)
                if arm == "rule_planner":
                    plan = R.deterministic_plan(parsed_spec, cp_idx, priors) if use_template else None
                    if plan is None:
                        refused_explicitly = True
                elif arm == "hybrid_json" and use_template:
                    plan = R.deterministic_plan(parsed_spec, cp_idx, priors)
                else:
                    assert planner is not None
                    plan = planner.plan(
                        task=cp,
                        scene_description=desc,
                        objects=objs,
                        kinematic_priors=priors,
                        canonical_type=None,
                        task_spec=None,
                        success_conditions=(CONTROL_C_HANDBOOK if arm == "control_c_handbook" else None),
                    )
                    if plan is None:
                        # Distinguish explicit IMPOSSIBLE: refusal from empty API error via call_logs
                        last_raw = (client.call_logs[-1]["raw_response"] if (client and client.call_logs) else "").strip()
                        if "IMPOSSIBLE" in last_raw.upper():
                            refused_explicitly = True
                generated_codes.append(plan or "")
                if not plan:
                    ok_exec = False
                    exec_fail_code = "F_REFUSED_IMPOSSIBLE" if refused_explicitly else "F_NO_PLAN"
                    skills.home()
                    break
                plan_executed = True
                if not cap.execute(plan, scorer=None, enable_step_integrity=False):
                    ok_exec = False
                    exec_fail_code = cap.last_failure_code or "F_EXEC_SYNTAX"
                    skills.home()
                    break
                skills.home()

            final_poses = _full_poses(env)
            ev = evaluate_e2_trial(
                tr,
                init_poses=init_poses,
                final_poses=final_poses,
                plan_executed=plan_executed,
                refused_explicitly=refused_explicitly,
                grasp_order=list(tracker["grasp_order"]),
            )
            routed_fam = parsed_spec.canonical_type if parsed_spec else "BYPASSED"
            router_correct = (routed_fam == tr["expected_router_family"]) if parsed_spec else None

            total_s = time.perf_counter() - t_trial0
            call_logs = list(client.call_logs) if client is not None else []
            planning_api_s = sum(c["latency_s"] for c in call_logs)
            perception_s = float(tracker["perception_s"])
            execution_sim_s = max(0.0, total_s - planning_api_s - perception_s)
            pt = sum(c["prompt_tokens"] for c in call_logs)
            ct = sum(c["completion_tokens"] for c in call_logs)
            cached_t = sum(c.get("cached_tokens", 0) for c in call_logs)
            reas_t = sum(c.get("reasoning_tokens", 0) for c in call_logs)
            retries = sum(c.get("retries", 0) for c in call_logs)

            rec = {
                "trial_id": tr["trial_id"],
                "family_id": tr["family_id"],
                "sub_id": tr["sub_id"],
                "category": tr["category"],
                "feasible": tr["feasible"],
                "lang": tr["lang"],
                "seed": tr["seed"],
                "command": cmd,
                "precondition_ok": True,
                "expected_router_family": tr["expected_router_family"],
                "routed_family": routed_fam,
                "router_correct": router_correct,
                "used_template": use_template,
                "plan_executed": plan_executed,
                "refused_explicitly": refused_explicitly,
                "exec_ok": ok_exec,
                "wall_contact_robot_steps": int(monitor.robot_hits),
                "wall_contact_cube_steps": int(monitor.cube_hits),
                "grasp_order": list(tracker["grasp_order"]),
                "generated_codes": generated_codes,
                "llm_call_logs": call_logs,
                "prompt_tokens": pt,
                "cached_tokens": cached_t,
                "completion_tokens": ct,
                "reasoning_tokens": reas_t,
                "retries": retries,
                "cost_usd_std": round(calc_std_usd(pt, ct), 6),
                "cost_usd_cached_adj": round(calc_cached_adj_usd(pt, cached_t, ct), 6),
                "planning_api_s": round(planning_api_s, 3),
                "perception_s": round(perception_s, 3),
                "execution_sim_s": round(execution_sim_s, 3),
                "total_s": round(total_s, 3),
                "initial_poses": init_poses,
                "final_poses": final_poses,
                **ev,
            }
            if tr["feasible"]:
                rec["success"] = bool(ok_exec and ev.get("success", False))
                rec["strict_success"] = bool(ok_exec and ev.get("strict_success", False))
                rec["legacy_success"] = bool(ok_exec and ev.get("legacy_success", False))
                if not rec["success"] and exec_fail_code != "None":
                    rec["failure_code"] = exec_fail_code
            records.append(rec)
        finally:
            env.close()
    return records


def _load_json(name: str) -> dict[str, Any]:
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, f"{name}.json")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    return {}


def _save_json(name: str, payload: dict[str, Any]):
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, f"{name}.json")
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


def _provenance_header(exp_id: str, purpose: str) -> dict[str, Any]:
    return {
        "exp_id": exp_id,
        "purpose": purpose,
        "git_sha": _git_sha(),
        "model": os.getenv("OPENAI_MODEL", "gpt-6-luna"),
        "isolation_policy": "fresh_pybullet_client_per_trial",
        "primary_box_criterion": "strict_cavity_primary_8_rotated_corners",
        "hashes": {
            "router_prompt_sha256": _sha256_text(CanonicalTaskOntology.JSON_PARSER_SYSTEM_PROMPT),
            "control_c_handbook_sha256": _sha256_text(CONTROL_C_HANDBOOK),
            "control_d_fewshot_sha256": _sha256_text(CONTROL_D_FEWSHOT),
            "strict_oracle_py_sha256": _sha256_file("evaluation/strict_oracle.py"),
            "final_rev_tasks_py_sha256": _sha256_file("benchmark/final_rev_tasks.py"),
            "progprompt_py_sha256": _sha256_file("planner/progprompt.py"),
        },
    }


def _build_e1_main_arms() -> dict[str, dict[str, Any]]:
    return {
        "rule_planner": dict(planner="rule", use_lateral_views=True, use_ontology=True, use_checkpoints=True, auto_safe_lift=True),
        "four_cameras_00": dict(planner="llm", use_lateral_views=True, use_ontology=False, use_checkpoints=False, auto_safe_lift=False),
        "four_cameras_lift_01": dict(planner="llm", use_lateral_views=True, use_ontology=False, use_checkpoints=False, auto_safe_lift=True),
        "roboteach_default_no_lift_10": dict(planner="llm", use_lateral_views=True, use_ontology=True, use_checkpoints=True, auto_safe_lift=False),
        "roboteach_default_11": dict(planner="llm", use_lateral_views=True, use_ontology=True, use_checkpoints=True, auto_safe_lift=True),
        "control_c_handbook": dict(planner="llm", use_lateral_views=True, use_ontology=False, use_checkpoints=False, auto_safe_lift=True, success_conditions=CONTROL_C_HANDBOOK),
        "control_d_fewshot": dict(planner="llm", use_lateral_views=True, use_ontology=False, use_checkpoints=False, auto_safe_lift=False, success_conditions=CONTROL_D_FEWSHOT),
        "hybrid_json_leakfree": dict(planner="hybrid_json", use_lateral_views=True, use_ontology=True, use_checkpoints=True, auto_safe_lift=True),
    }


def _build_e1_obstacle_arms() -> dict[str, dict[str, Any]]:
    return {
        "obstacle_unrestricted_no_lift": dict(
            planner="llm", use_lateral_views=True, use_ontology=True, use_checkpoints=True,
            auto_safe_lift=False, unrestrict_obstacle_prompt=True,
        ),
        "obstacle_unrestricted_lift": dict(
            planner="llm", use_lateral_views=True, use_ontology=True, use_checkpoints=True,
            auto_safe_lift=True, unrestrict_obstacle_prompt=True,
        ),
    }


def run_e1_family(args, exp_name: str, arms: dict[str, dict[str, Any]], tasks: list[dict], purpose: str):
    out_name = f"{exp_name}_pilot{args.pilot}" if args.pilot > 0 else exp_name
    payload = _load_json(out_name)
    payload["protocol"] = _provenance_header(out_name, purpose)
    res = payload.setdefault("results", {})

    wanted_arms = {a.strip() for a in args.arms.split(",") if a.strip()}
    if wanted_arms:
        arms = {k: v for k, v in arms.items() if k in wanted_arms}
    wanted_tasks = {t.strip() for t in args.tasks.split(",") if t.strip()}

    n_trials = args.pilot if args.pilot > 0 else args.trials
    seed_offset = PILOT_SEED_OFFSET if args.pilot > 0 else 0
    ledger = GlobalBudgetLedger(ledger_path=args.ledger_path, limit_usd=args.max_cost_usd)
    ctx = multiprocessing.get_context("spawn")

    for rep in range(1, args.reps + 1):
        rep_key = f"rep{rep}"
        for arm_name, arm_cfg in arms.items():
            # Deterministic rule_planner needs only 1 rep (zero stochasticity under fresh client)
            if arm_cfg.get("planner") == "rule" and rep > 1:
                continue
            for t_idx, item in enumerate(BENCHMARK_TASKS):
                tid = item["id"]
                if item not in tasks:
                    continue
                if wanted_tasks and tid not in wanted_tasks:
                    continue
                if tid in res.get(arm_name, {}).get(rep_key, {}):
                    continue
                snap = ledger.read_snapshot()
                if args.max_cost_usd > 0 and snap["spent_std_usd"] >= args.max_cost_usd:
                    raise SystemExit(
                        f"[ABORT] Global budget ceiling reached before {arm_name}/{rep_key}/{tid}: "
                        f"${snap['spent_std_usd']:.4f} >= ${args.max_cost_usd:.4f}"
                    )

                seeds = [s + seed_offset for s in R._seeds(t_idx, n_trials)]
                chunks = [seeds[i::args.workers] for i in range(args.workers) if seeds[i::args.workers]]
                t0 = time.perf_counter()
                with ProcessPoolExecutor(max_workers=len(chunks), mp_context=ctx) as pool:
                    parts = list(
                        pool.map(
                            _run_isolated_trial_e1,
                            [
                                {
                                    "seeds": ch,
                                    "cmd": item["command_tr"],  # EXACT command_tr parity across ALL arms!
                                    "canonical_cmd": item["command_tr"],
                                    "arm_cfg": arm_cfg,
                                    "max_cost_usd": args.max_cost_usd,
                                    "ledger_path": args.ledger_path,
                                    "exp_tag": f"{out_name}:{arm_name}",
                                }
                                for ch in chunks
                            ],
                        )
                    )
                by_s = {r["seed"]: r for part in parts for r in part}
                recs = [by_s[s] for s in seeds]
                valid = [r for r in recs if r.get("precondition_ok", True)]
                strict_s = sum(1 for r in valid if r["strict_success"])
                legacy_s = sum(1 for r in valid if r["legacy_success"])
                pt = sum(r.get("prompt_tokens", 0) for r in recs)
                ct = sum(r.get("completion_tokens", 0) for r in recs)
                cached_t = sum(r.get("cached_tokens", 0) for r in recs)
                reas_t = sum(r.get("reasoning_tokens", 0) for r in recs)
                cell_usd = calc_std_usd(pt, ct)
                global_spent = ledger.read_snapshot()["spent_std_usd"]

                cell = {
                    "trials": len(recs),
                    "valid_trials": len(valid),
                    "strict_success": strict_s,
                    "legacy_success": legacy_s,
                    "strict_ci95_wilson": list(wilson_ci(strict_s, len(valid))),
                    "legacy_ci95_wilson": list(wilson_ci(legacy_s, len(valid))),
                    "wall_contact_trials": sum(1 for r in valid if (r.get("wall_contact_robot_steps", 0) + r.get("wall_contact_cube_steps", 0)) > 0),
                    "prompt_tokens": pt,
                    "cached_tokens": cached_t,
                    "completion_tokens": ct,
                    "reasoning_tokens": reas_t,
                    "cost_usd_std": round(cell_usd, 5),
                    "cost_usd_cached_adj": round(calc_cached_adj_usd(pt, cached_t, ct), 5),
                    "elapsed_s": round(time.perf_counter() - t0, 1),
                    "records": recs,
                }
                res.setdefault(arm_name, {}).setdefault(rep_key, {})[tid] = cell
                _save_json(out_name, payload)
                print(
                    f"[{out_name}] {rep_key} {arm_name:<28} {tid:<22} "
                    f"strict={strict_s:2d}/{len(valid)} leg={legacy_s:2d}/{len(valid)} "
                    f"tok={pt}/{ct}(reas={reas_t},cache={cached_t}) ${cell_usd:.4f} (global ${global_spent:.4f}) [{cell['elapsed_s']:.0f}s]",
                    flush=True,
                )


def run_e2(args):
    out_name = f"e2_unseen_pilot{args.pilot}" if args.pilot > 0 else "e2_unseen_leakfree"
    payload = _load_json(out_name)
    payload["protocol"] = _provenance_header(
        out_name,
        "E2: Leak-free 6-category true generalization benchmark (126 unique physical scenes x 4 arms, zero UNKNOWN prompt examples).",
    )
    res = payload.setdefault("results", {})
    all_trials = build_e2_trials()
    by_family: dict[str, list[dict[str, Any]]] = {}
    for tr in all_trials:
        by_family.setdefault(tr["family_id"], []).append(tr)

    arms = ["rule_planner", "direct_llm", "control_c_handbook", "hybrid_json"]
    wanted_arms = {a.strip() for a in args.arms.split(",") if a.strip()}
    if wanted_arms:
        arms = [a for a in arms if a in wanted_arms]

    ctx = multiprocessing.get_context("spawn")
    ledger = GlobalBudgetLedger(ledger_path=args.ledger_path, limit_usd=args.max_cost_usd)
    for arm in arms:
        for fam_id, fam_trials in by_family.items():
            if args.pilot > 0:
                sub_trials = [
                    {**tr, "seed": tr["seed"] + PILOT_SEED_OFFSET, "trial_id": f"PILOT_{tr['trial_id']}"}
                    for tr in fam_trials[: args.pilot]
                ]
            else:
                sub_trials = fam_trials
            if fam_id in res.get(arm, {}):
                continue
            snap = ledger.read_snapshot()
            if args.max_cost_usd > 0 and snap["spent_std_usd"] >= args.max_cost_usd:
                raise SystemExit(
                    f"[ABORT] Global budget ceiling reached before E2 {arm}/{fam_id}: "
                    f"${snap['spent_std_usd']:.4f} >= ${args.max_cost_usd:.4f}"
                )

            chunks = [sub_trials[i::args.workers] for i in range(args.workers) if sub_trials[i::args.workers]]
            t0 = time.perf_counter()
            with ProcessPoolExecutor(max_workers=len(chunks), mp_context=ctx) as pool:
                parts = list(
                    pool.map(
                        _run_isolated_trial_e2,
                        [
                            {
                                "trials": ch,
                                "arm": arm,
                                "max_cost_usd": args.max_cost_usd,
                                "ledger_path": args.ledger_path,
                                "exp_tag": f"{out_name}:{arm}",
                            }
                            for ch in chunks
                        ],
                    )
                )
            by_id = {r["trial_id"]: r for part in parts for r in part}
            recs = [by_id[tr["trial_id"]] for tr in sub_trials]
            valid = [r for r in recs if r.get("precondition_ok", True)]
            pt = sum(r.get("prompt_tokens", 0) for r in recs)
            ct = sum(r.get("completion_tokens", 0) for r in recs)
            cached_t = sum(r.get("cached_tokens", 0) for r in recs)
            reas_t = sum(r.get("reasoning_tokens", 0) for r in recs)
            cell_usd = calc_std_usd(pt, ct)
            global_spent = ledger.read_snapshot()["spent_std_usd"]

            cat = sub_trials[0]["category"]
            summary = {
                "category": cat,
                "trials": len(recs),
                "valid_trials": len(valid),
                "prompt_tokens": pt,
                "cached_tokens": cached_t,
                "completion_tokens": ct,
                "reasoning_tokens": reas_t,
                "cost_usd_std": round(cell_usd, 5),
                "cost_usd_cached_adj": round(calc_cached_adj_usd(pt, cached_t, ct), 5),
                "elapsed_s": round(time.perf_counter() - t0, 1),
                "records": recs,
            }
            if cat == "impossible_command":
                summary["refusal_success"] = sum(1 for r in valid if r.get("refusal_success"))
                metric_str = f"refuse={summary['refusal_success']}/{len(valid)}"
            elif cat == "ambiguous_command":
                summary["abstained"] = sum(1 for r in valid if r.get("abstained"))
                summary["routed_unknown"] = sum(1 for r in valid if r.get("routed_family") == "UNKNOWN")
                metric_str = f"abstain={summary['abstained']}/{len(valid)} unk={summary['routed_unknown']}/{len(valid)}"
            else:
                summary["strict_success"] = sum(1 for r in valid if r.get("strict_success"))
                summary["legacy_success"] = sum(1 for r in valid if r.get("legacy_success"))
                summary["router_correct"] = sum(1 for r in valid if r.get("router_correct"))
                metric_str = f"strict={summary['strict_success']}/{len(valid)} rtr={summary['router_correct']}/{len(valid)}"

            res.setdefault(arm, {})[fam_id] = summary
            _save_json(out_name, payload)
            print(
                f"[{out_name}] {arm:<20} {fam_id:<26} {metric_str:<24} "
                f"tok={pt}/{ct}(reas={reas_t},cache={cached_t}) ${cell_usd:.4f} (global ${global_spent:.4f}) [{summary['elapsed_s']:.0f}s]",
                flush=True,
            )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", choices=("e1_main", "e1_obstacle", "e2_unseen", "e3_top3d_llm"), required=True)
    ap.add_argument("--trials", type=int, default=30)
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--pilot", type=int, default=0, help="Run small N-scene disjoint-seed smoke pilot into *_pilotN.json")
    ap.add_argument("--max-cost-usd", type=float, default=2.0, help="Global shared hard USD cap across all experiments & workers")
    ap.add_argument("--ledger-path", type=str, default=DEFAULT_LEDGER_PATH, help="Shared flock-synchronized global budget ledger JSON")
    ap.add_argument("--arms", type=str, default="")
    ap.add_argument("--tasks", type=str, default="")
    args = ap.parse_args()

    if args.exp == "e1_main":
        run_e1_family(
            args,
            "e1_main_isolated",
            _build_e1_main_arms(),
            BENCHMARK_TASKS,
            "E1: Isolated fresh-client equal-command (command_tr) full factorial, Hybrid, Rule, Control C, Control D.",
        )
    elif args.exp == "e1_obstacle":
        obs_task = [it for it in BENCHMARK_TASKS if it["id"] == "T6_OBSTACLE_CLEARANCE"]
        run_e1_family(
            args,
            "e1_obstacle_decouple",
            _build_e1_obstacle_arms(),
            obs_task,
            "E1-Obstacle: Isolates OBSTACLE_CLEARANCE prompt restriction (progprompt.py:75) OFF vs ON crossed with auto_safe_lift OFF vs ON.",
        )
    elif args.exp == "e2_unseen":
        run_e2(args)
    elif args.exp == "e3_top3d_llm":
        arms_e3 = {
            "roboteach_top3d_nocache": dict(
                planner="llm", use_lateral_views=False, use_cache=False, use_ontology=True, use_checkpoints=True, auto_safe_lift=True
            ),
            "roboteach_top3d_withcache": dict(
                planner="llm", use_lateral_views=False, use_cache=True, use_ontology=True, use_checkpoints=True, auto_safe_lift=True
            ),
        }
        run_e1_family(
            args,
            "e3_top3d_llm_isolated",
            arms_e3,
            BENCHMARK_TASKS,
            "E3-API: Isolated Top-camera-only VisionLocator (same 3D cloud estimator, lateral views disabled) with LLM planner.",
        )


if __name__ == "__main__":
    main()
