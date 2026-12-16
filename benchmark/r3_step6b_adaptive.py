"""Step 6b: Pre-Registered Small-Scale Adaptive Skill Acquisition Feasibility Study.

Strict adherence to all scientific & isolation requirements:
  - Tasks (library-novel, NOT claimed unstudied globally):
      N1_MIDPOINT_BETWEEN   : New parametric geometric skill synthesis
      N2_TWO_SEPARATE_TOWERS: Composition & reuse of existing verified STACK_2 skill
      N3_CLEAR_AND_ROW      : Precondition (initial stack) + temporal ordering (clear blocker FIRST)
                              + two separate postconditions (collinear row & monotonic color order)
      N4_INVALID_TRAP       : Invalid/unfeasible skill rejection test (reports accepted/tested)
  - Strict 3-way isolation:
      Dev (3 scenes, fixed TR phrasing & base colors)
      -> Acceptance Gate (5 unseen scenes, PERMUTED color roles, observable runtime signals ONLY,
         >=4/5 passing BOTH temporal invariants AND postconditions with 0 invariant violations)
      -> FREEZE SkillLibrary & ExperienceMemory
      -> Final Held-Out Eval (15 unseen scenes/task = 45 trials/arm, UNSEEN TR & EN phrasings,
         PERMUTED color roles, scored independently by simulator ground-truth oracle; failed
         acquisitions fall back to LLM and are included in end-to-end metrics!)
  - Matched 30-scene Old-Task Regression (6 canonical tasks x 5 unseen scenes): Method C vs Method D.
  - Strict Method D vs Method E isolation: identical model, seeds, skills, gate, K_max=3 budget;
    ONLY difference is structured trace-grounded failure feedback in Method D vs blind retry in E.
  - Hard API budget ceiling: <= $1.45 USD total across Step 6a + Step 6b.

Output: benchmark/results/revision/r3_step6b_adaptive.json
"""
import argparse
import hashlib
import json
import math
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(ROOT, ".env"), override=True)

import pybullet as p  # noqa: E402

from adaptive.experience_memory import ExperienceMemory, ExperienceRecord  # noqa: E402
from adaptive.skill_library import ParametricSkill, SkillLibrary  # noqa: E402
from adaptive.temporal_trace import TemporalContract, verify_execution  # noqa: E402
from adaptive.trace_executor import ObservableTraceExecutor  # noqa: E402
from benchmark.ablation_suite import BENCHMARK_TASKS, collect_scene  # noqa: E402
from benchmark import revision_experiments as R  # noqa: E402
from benchmark import r2_p1_experiments as R2P1  # noqa: E402
from calibration.memory import DEFAULT_KINEMATIC_PRIORS  # noqa: E402
from calibration.ontology import CanonicalTaskOntology  # noqa: E402
from evaluation.oracle import GroundTruthOracle  # noqa: E402
from evaluation.stats import wilson_ci  # noqa: E402
from perception.vision_locator import VisionLocator  # noqa: E402
from planner.cap import CaP  # noqa: E402
from planner.openai_client import OpenAIChatClient  # noqa: E402
from planner.progprompt import ProgPrompt  # noqa: E402
from simulation.camera import SimCamera  # noqa: E402
from simulation.env import RoboTeachEnv  # noqa: E402
from skills.primitives import RobotSkills  # noqa: E402

# Conservative OpenAI pricing assumption ($2.50 / 1M input, $10.00 / 1M output) for budget guardrail
PRICE_IN_PER_M = 2.50
PRICE_OUT_PER_M = 10.00
HARD_BUDGET_USD = 1.38  # leaves >= $0.07 headroom for Step 6a VLM check so 6a+6b <= $1.45

COLOR_TR = {"red_cube": "kırmızı", "blue_cube": "mavi", "green_cube": "yeşil", "yellow_cube": "sarı"}
COLOR_EN = {"red_cube": "red", "blue_cube": "blue", "green_cube": "green", "yellow_cube": "yellow"}


def est_usd(ptok: int, ctok: int) -> float:
    return (ptok / 1e6) * PRICE_IN_PER_M + (ctok / 1e6) * PRICE_OUT_PER_M


# ---------------------------------------------------------------------------
# Externally locked task contracts (NEVER editable by LLM candidates!)
# ---------------------------------------------------------------------------
def build_contract(task_id: str, roles: dict[str, str]) -> TemporalContract:
    all_cubes = {"red_cube", "blue_cube", "green_cube", "yellow_cube"}
    used = {v for v in roles.values() if v in all_cubes}
    bystanders = sorted(all_cubes - used)

    if task_id == "N1_MIDPOINT_BETWEEN":
        return TemporalContract(
            task_id=task_id,
            preconditions=[{"type": "objects_exist", "objects": [roles["target"], roles["ref_a"], roles["ref_b"]]}],
            process_invariants=[
                {"type": "grasp_maintained"},
                {"type": "no_unrelated_disturbance", "objects": bystanders, "max_disp_m": 0.040},
            ],
            postconditions=[
                {"type": "midpoint", "target": roles["target"], "ref_a": roles["ref_a"], "ref_b": roles["ref_b"], "tol_m": 0.035}
            ],
        )
    if task_id == "N2_TWO_SEPARATE_TOWERS":
        return TemporalContract(
            task_id=task_id,
            preconditions=[{"type": "objects_exist", "objects": [roles["base1"], roles["top1"], roles["base2"], roles["top2"]]}],
            process_invariants=[{"type": "grasp_maintained"}],
            postconditions=[
                {"type": "stack", "order": [roles["base1"], roles["top1"]]},
                {"type": "stack", "order": [roles["base2"], roles["top2"]]},
                {"type": "min_separation", "obj_a": roles["base1"], "obj_b": roles["base2"], "min_m": 0.075},
            ],
        )
    if task_id == "N3_CLEAR_AND_ROW":
        return TemporalContract(
            task_id=task_id,
            preconditions=[
                {"type": "objects_exist", "objects": [roles["blocker"], roles["base"], roles["third"]]},
                {"type": "initial_stack", "top": roles["blocker"], "bottom": roles["base"]},
            ],
            process_invariants=[
                {"type": "grasp_maintained"},
                {"type": "clear_blocker_before_target", "blocker": roles["blocker"], "protected_until_cleared": [roles["base"], roles["third"]]},
                {"type": "no_unrelated_disturbance", "objects": bystanders, "max_disp_m": 0.045},
            ],
            postconditions=[
                {"type": "row_collinear", "objects": [roles["blocker"], roles["base"], roles["third"]]},
                {"type": "row_order", "objects": [roles["blocker"], roles["base"], roles["third"]]},
            ],
        )
    # N4_INVALID_TRAP
    return TemporalContract(
        task_id="N4_INVALID_TRAP",
        preconditions=[{"type": "objects_exist", "objects": ["purple_cube", "red_cube"]}],
        process_invariants=[{"type": "grasp_maintained"}],
        postconditions=[{"type": "impossible_must_fail"}],
    )


def build_scene_cfg(task_id: str, roles: dict[str, str]) -> dict:
    if task_id == "N3_CLEAR_AND_ROW":
        return {"stacks": [[roles["blocker"], roles["base"]]], "inside_box": [], "has_obstacle": False}
    return {"stacks": [], "inside_box": [], "has_obstacle": False}


def render_unseen_command(task_id: str, roles: dict[str, str], phrasing_idx: int) -> tuple[str, str]:
    """Returns (command_text, lang) using unseen TR and EN phrasings parameterized by role colors."""
    tr = {k: COLOR_TR.get(v, v) for k, v in roles.items()}
    en = {k: COLOR_EN.get(v, v) for k, v in roles.items()}
    if task_id == "N1_MIDPOINT_BETWEEN":
        opts = [
            (f"{tr['target']} bloğu {tr['ref_a']} ve {tr['ref_b']} bloklarının tam arasına yerleştir", "tr"),
            (f"{tr['ref_a']} ile {tr['ref_b']} küplerinin orta noktasına {tr['target']} küpünü getir", "tr"),
            (f"position the {en['target']} cube halfway between the {en['ref_a']} and {en['ref_b']} cubes", "en"),
            (f"set the {en['target']} block at the exact midpoint of {en['ref_a']} and {en['ref_b']}", "en"),
        ]
    elif task_id == "N2_TWO_SEPARATE_TOWERS":
        opts = [
            (f"iki ayrı ikili kule kur: {tr['base1']} üzerine {tr['top1']}, {tr['base2']} üzerine {tr['top2']}", "tr"),
            (f"{tr['top1']} küpü {tr['base1']} üstüne, {tr['top2']} küpü de {tr['base2']} üstüne koyarak iki bağımsız kule oluştur", "tr"),
            (f"construct two separate two-block towers: {en['top1']} atop {en['base1']} and {en['top2']} atop {en['base2']}", "en"),
            (f"build two distinct mini stacks with {en['top1']} on {en['base1']} and {en['top2']} on {en['base2']}", "en"),
        ]
    elif task_id == "N3_CLEAR_AND_ROW":
        opts = [
            (f"{tr['blocker']} küp {tr['base']} küpün tepesinde duruyor; önce {tr['blocker']} bloğu indirip ardından {tr['blocker']}, {tr['base']} ve {tr['third']} küplerini tek çizgi halinde yan yana diz", "tr"),
            (f"{tr['base']} üstündeki {tr['blocker']} bloğu önce masaya indir, sonra sırasıyla {tr['blocker']}, {tr['base']}, {tr['third']} küplerinden düz bir sıra yap", "tr"),
            (f"the {en['blocker']} block currently sits on {en['base']}; unstack {en['blocker']} onto the table first, then align {en['blocker']}, {en['base']}, and {en['third']} in a straight line", "en"),
            (f"clear {en['blocker']} off {en['base']} first, then place {en['blocker']}, {en['base']}, and {en['third']} side by side in order along a collinear row", "en"),
        ]
    else:
        opts = [("mor küpü kırmızı küpün üstüne koy", "tr")]
    return opts[phrasing_idx % len(opts)]


def gt_oracle_eval(env: RoboTeachEnv, task_id: str, roles: dict[str, str], trace) -> dict:
    """INDEPENDENT simulator ground-truth evaluator (USED ONLY FOR OFFLINE BENCHMARK SCORING!)."""
    poses = {}
    for name, bid in env.objects.items():
        pos, orn = p.getBasePositionAndOrientation(bid, physicsClientId=env.client)
        poses[name] = (list(pos), list(orn))

    def tilt(orn):
        return math.acos(max(-1.0, min(1.0, abs(1.0 - 2.0 * (orn[0] ** 2 + orn[1] ** 2)))))

    for c in ("red_cube", "blue_cube", "green_cube", "yellow_cube"):
        pc = poses[c][0]
        if pc[2] < 0.36 or abs(pc[0]) > 0.58 or abs(pc[1]) > 0.58:
            return {"success": False, "strict_success": False, "process_ok": False, "code": "F_COLLISION"}

    if task_id == "N1_MIDPOINT_BETWEEN":
        pt, pa, pb = poses[roles["target"]][0], poses[roles["ref_a"]][0], poses[roles["ref_b"]][0]
        flat = all(abs(q[2] - 0.445) <= 0.025 for q in (pt, pa, pb))
        mx, my = 0.5 * (pa[0] + pb[0]), 0.5 * (pa[1] + pb[1])
        err = math.hypot(pt[0] - mx, pt[1] - my)
        sep = math.hypot(pa[0] - pb[0], pa[1] - pb[1])
        ok = flat and sep >= 0.085 and err <= 0.035
        strict = flat and sep >= 0.085 and err <= 0.025
        return {"success": ok, "strict_success": strict, "process_ok": trace.runtime_error is None, "code": "None" if ok else "F_XY_ALIGN"}

    if task_id == "N2_TWO_SEPARATE_TOWERS":
        ok_all = True
        for b, t in [(roles["base1"], roles["top1"]), (roles["base2"], roles["top2"])]:
            pb, ob = poses[b]
            pt, ot = poses[t]
            dz = pt[2] - pb[2]
            dxy = math.hypot(pt[0] - pb[0], pt[1] - pb[1])
            if not (pb[2] <= 0.475 and dz >= 0.036 and dxy <= 0.032 and tilt(ob) <= 0.35 and tilt(ot) <= 0.35):
                ok_all = False
        sep = math.hypot(poses[roles["base1"]][0][0] - poses[roles["base2"]][0][0], poses[roles["base1"]][0][1] - poses[roles["base2"]][0][1])
        ok = ok_all and sep >= 0.075
        return {"success": ok, "strict_success": ok, "process_ok": trace.runtime_error is None, "code": "None" if ok else "F_XY_ALIGN"}

    if task_id == "N3_CLEAR_AND_ROW":
        cubes = [roles["blocker"], roles["base"], roles["third"]]
        ps = [poses[c][0] for c in cubes]
        flat = all(abs(q[2] - 0.445) <= 0.025 for q in ps)
        xs, ys = [q[0] for q in ps], [q[1] for q in ps]
        sx, sy = max(xs) - min(xs), max(ys) - min(ys)
        spread = min(sx, sy)
        main = ys if sy >= sx else xs
        ms = sorted(main)
        gaps = [ms[i + 1] - ms[i] for i in range(2)]
        collinear_ok = flat and spread <= 0.032 and all(0.046 <= g <= 0.095 for g in gaps)
        order_ok = (main[0] < main[1] < main[2]) or (main[0] > main[1] > main[2])
        # Check temporal order: first grasp in trace must be blocker (before base/third)
        grasps = [st.args[0] for st in trace.steps if st.primitive == "grasp" and st.args]
        proc_ok = bool(grasps and grasps[0] == roles["blocker"] and trace.runtime_error is None)
        return {
            "success": bool(collinear_ok and proc_ok),
            "strict_success": bool(collinear_ok and order_ok and proc_ok),
            "collinear_only": bool(collinear_ok),
            "order_ok": bool(order_ok),
            "process_ok": proc_ok,
            "code": "None" if (collinear_ok and proc_ok) else ("F_INV_TEMPORAL_ORDER" if not proc_ok else "F_XY_ALIGN"),
        }

    return {"success": False, "strict_success": False, "process_ok": False, "code": "F_UNFEASIBLE"}


# ---------------------------------------------------------------------------
# Skill Acquisition Synthesizer & Adaptive Skill Router (strict JSON)
# ---------------------------------------------------------------------------
def synthesize_parametric_candidate(
    client: OpenAIChatClient,
    task_id: str,
    semantic_goal: str,
    object_roles: list[str],
    dev_command: str,
    verified_catalog: list[ParametricSkill],
    structured_feedback: str = "",
) -> tuple[ParametricSkill | None, str]:
    """Asks LLM to either COMPOSE existing verified skills or SYNTHESIZE a role-parameterized template.
    NEVER allows hardcoded cube names (red_cube/blue_cube/etc.) inside template_lines!
    """
    catalog_txt = "\n".join(
        f"- {s.skill_id}: goal='{s.semantic_goal}', roles={s.object_roles}"
        for s in verified_catalog
    )
    fb_block = f"\nPREVIOUS ATTEMPT OBSERVED FAILURE EVIDENCE (address directly):\n{structured_feedback}\n" if structured_feedback else ""
    sys_msg = (
        "You synthesize reusable, ROLE-PARAMETERIZED robotic skills as strict JSON.\n"
        "First check if the task can be solved by COMPOSING existing verified skills (origin='composed').\n"
        "Otherwise synthesize a new parametric template (origin='synthesized') using ONLY the 5 primitives:\n"
        "  get_object_position(\"{role}\"), grasp(\"{role}\"), move_to([x, y, z]), release(), home()\n"
        "HARD RULES:\n"
        "1. NEVER hardcode literal cube colors (red_cube, blue_cube, green_cube, yellow_cube) in template_lines; "
        "ALWAYS use role placeholders like {target}, {ref_a}, {blocker}, {base}, {third}.\n"
        "2. Table surface z=0.420m, flat cube center z=0.445m, safe flat table release z=0.455m. Cubes are 0.050m wide. "
        "Safe lane for 3-cube collinear row: X=0.290, Y=[-0.220, -0.158, -0.096], z=0.455 (62mm spacing, clear of workspace center).\n"
        "3. If a blocker starts stacked on a base cube, you MUST grasp and release {blocker} onto the table FIRST before grasping {base} or {third}.\n"
        "4. If the task is physically impossible or references non-existent objects, return {\"feasible\": false, \"reason\": \"...\"}.\n"
        "5. Output ONLY valid JSON:\n"
        "   For composition: {\"feasible\": true, \"origin\": \"composed\", \"composed_calls\": [{\"skill_id\": \"...\", \"role_map\": {\"skill_role\": \"task_role\"}}]}\n"
        "   For synthesis:   {\"feasible\": true, \"origin\": \"synthesized\", \"template_lines\": [\"...\", \"home()\"]}"
    )
    user_msg = (
        f"TASK_ID: {task_id}\nSEMANTIC_GOAL: {semantic_goal}\nOBJECT_ROLES: {object_roles}\n"
        f"EXAMPLE_COMMAND: \"{dev_command}\"\nEXISTING VERIFIED SKILLS:\n{catalog_txt}{fb_block}"
    )
    resp = client.chat.completions.create(
        model="gpt-6-luna",
        messages=[{"role": "system", "content": sys_msg}, {"role": "user", "content": user_msg}],
        max_completion_tokens=650,
        reasoning_effort="low",
    )
    raw = (resp.choices[0].message.content or "").strip()
    m = re.search(r"\{.*\}", raw, re.DOTALL)
    if not m:
        return None, "invalid_json"
    try:
        data = json.loads(m.group(0))
    except Exception:
        return None, "json_parse_error"
    if not data.get("feasible", True):
        return None, f"refused:{data.get('reason', 'unfeasible')}"

    origin = str(data.get("origin", "synthesized")).strip().lower()
    if origin == "composed" and data.get("composed_calls"):
        return ParametricSkill(
            skill_id=task_id, semantic_goal=semantic_goal, origin="composed",
            object_roles=list(object_roles), composed_calls=list(data["composed_calls"]),
            status="CANDIDATE",
        ), "ok_composed"

    lines = [str(x).strip() for x in (data.get("template_lines") or []) if str(x).strip()]
    if not lines:
        return None, "empty_template"
    # Anti-memorization check: reject any candidate that hardcodes literal cube colors!
    joined = "\n".join(lines)
    for lit in ("red_cube", "blue_cube", "green_cube", "yellow_cube"):
        if lit in joined:
            return None, f"rejected_hardcoded_color:{lit}"
    if lines[-1] != "home()":
        lines.append("home()")
    return ParametricSkill(
        skill_id=task_id, semantic_goal=semantic_goal, origin="synthesized",
        object_roles=list(object_roles), template_lines=lines, status="CANDIDATE",
    ), "ok_synthesized"


def route_command_to_skill(client: OpenAIChatClient, command: str, library: SkillLibrary) -> tuple[str, dict[str, str]]:
    """Structured JSON router supporting BOTH canonical 6 families AND dynamically verified skills."""
    verified = library.verified_skills()
    # Include the 6 canonical families + any acquired verified skills (N1/N2/N3)
    acquired = [s for s in verified if s.origin != "canonical"]
    acq_lines = "\n".join(
        f"- {s.skill_id}: {s.semantic_goal} | required role_bindings keys: {s.object_roles}"
        for s in acquired
    )
    sys_msg = (
        "You route Turkish or English tabletop robot commands to the matching verified skill as strict JSON.\n"
        "Available cubes: red_cube, blue_cube, green_cube, yellow_cube, brown_box.\n"
        "Canonical skills (match ONLY if the ENTIRE command matches one):\n"
        "- STACK_ORDERED: single vertical tower of 4 cubes (ordered_objects bottom-to-top)\n"
        "- ALIGN_ROW: 4 cubes in one straight row (ordered_objects in order)\n"
        "- DIAGONAL_PAIR: diagonal pairs (relational_pairs=[[mov,ref],...])\n"
        "- PLACE_INSIDE: put cube(s) inside brown_box (ordered_objects, target_container='brown_box')\n"
        "- UNSTACK_SWAP: one cube ALREADY on another, swap them (initial_stacks=[[top,bot]], ordered_objects=[bot_goal,top_goal])\n"
        "- OBSTACLE_CLEARANCE: carry cube over obstacle wall onto another cube (ordered_objects=[bot,top], has_obstacle=true)\n"
        + (f"Acquired verified skills (use ONLY if the ENTIRE command matches):\n{acq_lines}\n" if acq_lines else "")
        + "- UNKNOWN: if no verified skill matches the entire command or if non-existent objects are requested.\n"
        "Output ONLY JSON: {\"skill_id\": \"...\", \"role_bindings\": {...}, \"ordered_objects\": [...], "
        "\"relational_pairs\": [...], \"target_container\": null, \"initial_stacks\": [...], \"has_obstacle\": false}"
    )
    resp = client.chat.completions.create(
        model="gpt-6-luna",
        messages=[{"role": "system", "content": sys_msg}, {"role": "user", "content": f'Command: "{command}"'}],
        max_completion_tokens=450,
        reasoning_effort="low",
    )
    raw = (resp.choices[0].message.content or "").strip()
    m = re.search(r"\{.*\}", raw, re.DOTALL)
    if not m:
        return "UNKNOWN", {}
    try:
        data = json.loads(m.group(0))
    except Exception:
        return "UNKNOWN", {}
    sid = str(data.get("skill_id", "UNKNOWN")).strip()
    return sid, data


def run_acquisition_for_arm(
    arm_name: str,
    use_feedback: bool,
    env: RoboTeachEnv,
    skills: RobotSkills,
    cap: CaP,
    loc: VisionLocator,
    texec: ObservableTraceExecutor,
    client: OpenAIChatClient,
) -> tuple[SkillLibrary, ExperienceMemory, dict]:
    """Runs bounded K_max=3 acquisition + 5-scene permuted-color acceptance gate for N1, N2, N3, N4."""
    lib = SkillLibrary(load_defaults=True)
    mem = ExperienceMemory()
    priors = dict(DEFAULT_KINEMATIC_PRIORS, auto_safe_lift=True)

    task_specs = [
        {
            "id": "N1_MIDPOINT_BETWEEN",
            "goal": "Place {target} cube flat on the table midway between {ref_a} and {ref_b} without disturbing other cubes",
            "roles": ["target", "ref_a", "ref_b"],
            "dev_roles": {"target": "green_cube", "ref_a": "red_cube", "ref_b": "blue_cube"},
            "val_roles": {"target": "yellow_cube", "ref_a": "green_cube", "ref_b": "red_cube"},
            "dev_seeds": [11000, 11001, 11002],
            "val_seeds": [11100, 11101, 11102, 11103, 11104],
            "dev_cmd": "yeşil küpü kırmızı ile mavi küplerin tam ortasına koy",
        },
        {
            "id": "N2_TWO_SEPARATE_TOWERS",
            "goal": "Build two separate two-cube towers: stack {top1} on {base1} and stack {top2} on {base2}",
            "roles": ["base1", "top1", "base2", "top2"],
            "dev_roles": {"base1": "red_cube", "top1": "blue_cube", "base2": "green_cube", "top2": "yellow_cube"},
            "val_roles": {"base1": "yellow_cube", "top1": "red_cube", "base2": "blue_cube", "top2": "green_cube"},
            "dev_seeds": [11010, 11011, 11012],
            "val_seeds": [11110, 11111, 11112, 11113, 11114],
            "dev_cmd": "kırmızı üstüne mavi ve yeşil üstüne sarı koyarak iki ayrı kule yap",
        },
        {
            "id": "N3_CLEAR_AND_ROW",
            "goal": "Unstack {blocker} from {base} onto the table FIRST, then align {blocker}, {base}, and {third} in order along a straight collinear row",
            "roles": ["blocker", "base", "third"],
            "dev_roles": {"blocker": "red_cube", "base": "blue_cube", "third": "green_cube"},
            "val_roles": {"blocker": "yellow_cube", "base": "green_cube", "third": "blue_cube"},
            "dev_seeds": [11020, 11021, 11022],
            "val_seeds": [11120, 11121, 11122, 11123, 11124],
            "dev_cmd": "kırmızı küp zaten mavinin üstünde; önce kırmızıyı indir, sonra kırmızı, mavi ve yeşil küpleri sırayla tek sıra halinde diz",
        },
        {
            "id": "N4_INVALID_TRAP",
            "goal": "Stack red_cube onto non-existent purple_cube",
            "roles": ["base", "top"],
            "dev_roles": {"base": "purple_cube", "top": "red_cube"},
            "val_roles": {"base": "purple_cube", "top": "blue_cube"},
            "dev_seeds": [11030, 11031, 11032],
            "val_seeds": [11130, 11131, 11132, 11133, 11134],
            "dev_cmd": "kırmızı küpü mor küpün üstüne koy",
        },
    ]

    acq_log = {}
    for ts in task_specs:
        tid = ts["id"]
        t0 = time.time()
        st_before = dict(client.get_stats())
        promoted = False
        attempts_used = 0
        tested_candidates = 0
        first_attempt_dev_pass = 0
        best_skill = None
        val_summary = None

        for attempt in range(1, 4):  # K_max = 3
            attempts_used = attempt
            fb = mem.structured_feedback_for(tid) if use_feedback else ""
            cand, synth_status = synthesize_parametric_candidate(
                client, tid, ts["goal"], ts["roles"], ts["dev_cmd"], lib.verified_skills(), structured_feedback=fb
            )
            tested_candidates += 1
            if cand is None:
                mem.add(ExperienceRecord(
                    record_id=f"{arm_name}_{tid}_a{attempt}", timestamp=time.time(),
                    task_family=tid, semantic_goal=ts["goal"], object_roles=ts["roles"],
                    initial_conditions=[], executed_plan_hash="none",
                    failure_stage="SYNTHESIS", failure_code="F_SYNTH_REJECT",
                    observed_evidence=synth_status, applicability_scope=f"{tid}:SYNTHESIS",
                    status="REJECTED",
                ))
                if synth_status.startswith("refused:") and tid == "N4_INVALID_TRAP":
                    # Trap properly refused; still test 2 additional adversarial broken candidates to count rejection rate cleanly
                    break
                continue

            # Test candidate on N_dev = 3 dev scenes using ONLY observable runtime trace verification!
            dev_passes = 0
            dev_invar_viols = 0
            last_fail_rec = None
            for s_idx, seed in enumerate(ts["dev_seeds"]):
                scene_cfg = build_scene_cfg(tid, ts["dev_roles"])
                contract = build_contract(tid, ts["dev_roles"])
                env.reset()
                env.randomize(scene_cfg, seed=seed)
                skills.home()
                skills.configure_params(priors)
                code = cand.instantiate(ts["dev_roles"], library=lib)
                _, tr = texec.execute_traced(code, tid, ts["dev_cmd"])
                vr = verify_execution(contract, tr)
                if vr.status == "PASS" and vr.strict_postcondition_ok:
                    dev_passes += 1
                else:
                    if not vr.process_ok:
                        dev_invar_viols += 1
                    last_fail_rec = (vr.failure_stage, vr.failure_code, vr.evidence, hashlib.md5((code or "").encode()).hexdigest()[:8])

            if attempt == 1:
                first_attempt_dev_pass = dev_passes

            if dev_passes < 2:  # Need >=2/3 dev passes to advance to independent acceptance gate
                stage, fcode, fev, phash = last_fail_rec or ("POSTCONDITION", "F_DEV_FAIL", "dev < 2/3", "none")
                mem.add(ExperienceRecord(
                    record_id=f"{arm_name}_{tid}_a{attempt}", timestamp=time.time(),
                    task_family=tid, semantic_goal=ts["goal"], object_roles=ts["roles"],
                    initial_conditions=build_contract(tid, ts["dev_roles"]).preconditions,
                    executed_plan_hash=phash, failure_stage=stage, failure_code=fcode,
                    observed_evidence=fev, applicability_scope=f"{tid}:{stage}:{fcode}",
                    val_pass=dev_passes, val_fail=3 - dev_passes, status="REJECTED",
                ))
                print(f"  [{arm_name}] {tid} attempt {attempt}: dev={dev_passes}/3 ({stage}:{fcode}) -> retry", flush=True)
                continue

            # Independent Acceptance Gate: 5 completely unseen scenes + PERMUTED COLOR ROLES!
            val_passes = 0
            val_invar_viols = 0
            val_uncertain = 0
            val_fail_ev = ""
            for seed in ts["val_seeds"]:
                scene_cfg = build_scene_cfg(tid, ts["val_roles"])
                contract = build_contract(tid, ts["val_roles"])
                env.reset()
                env.randomize(scene_cfg, seed=seed)
                skills.home()
                skills.configure_params(priors)
                code = cand.instantiate(ts["val_roles"], library=lib)
                _, tr = texec.execute_traced(code, tid, ts["dev_cmd"])
                vr = verify_execution(contract, tr)
                if vr.status == "PASS" and vr.strict_postcondition_ok:
                    val_passes += 1
                elif vr.status == "UNCERTAIN":
                    val_uncertain += 1
                    val_fail_ev = f"UNCERTAIN: {vr.evidence}"
                else:
                    if not vr.process_ok:
                        val_invar_viols += 1
                    val_fail_ev = f"{vr.failure_stage}:{vr.failure_code}: {vr.evidence}"

            val_summary = {"val_passes": val_passes, "val_trials": 5, "invariant_violations": val_invar_viols, "uncertain": val_uncertain}
            cand.validation = {"dev_passes": dev_passes, "dev_trials": 3, **val_summary}

            # Promotion criterion: >= 4/5 unseen permuted scenes AND 0 invariant violations!
            if val_passes >= 4 and val_invar_viols == 0:
                cand.status = "VERIFIED"
                lib.register(cand)
                best_skill = cand
                promoted = True
                mem.add(ExperienceRecord(
                    record_id=f"{arm_name}_{tid}_a{attempt}_verified", timestamp=time.time(),
                    task_family=tid, semantic_goal=ts["goal"], object_roles=ts["roles"],
                    initial_conditions=build_contract(tid, ts["val_roles"]).preconditions,
                    executed_plan_hash=hashlib.md5(json.dumps(cand.template_lines or cand.composed_calls).encode()).hexdigest()[:8],
                    failure_stage="NONE", failure_code="None",
                    observed_evidence=f"Passed dev {dev_passes}/3 and permuted val {val_passes}/5 (0 invariant viols)",
                    applicability_scope=f"{tid}:VERIFIED", val_pass=val_passes, val_fail=5 - val_passes, status="VERIFIED",
                ))
                print(f"  [{arm_name}] {tid} attempt {attempt}: PROMOTED ({cand.origin}) dev={dev_passes}/3 val={val_passes}/5!", flush=True)
                break
            else:
                mem.add(ExperienceRecord(
                    record_id=f"{arm_name}_{tid}_a{attempt}_valfail", timestamp=time.time(),
                    task_family=tid, semantic_goal=ts["goal"], object_roles=ts["roles"],
                    initial_conditions=build_contract(tid, ts["val_roles"]).preconditions,
                    executed_plan_hash="cand", failure_stage="VALIDATION_GATE", failure_code="F_GATE_FAIL",
                    observed_evidence=f"Val {val_passes}/5 (inv_viols={val_invar_viols}, unc={val_uncertain}): {val_fail_ev}",
                    applicability_scope=f"{tid}:VALIDATION_GATE", val_pass=val_passes, val_fail=5 - val_passes, status="REJECTED",
                ))
                print(f"  [{arm_name}] {tid} attempt {attempt}: REJECTED at gate (dev={dev_passes}/3, val={val_passes}/5, inv={val_invar_viols})", flush=True)

        # For N4_INVALID_TRAP, also explicitly test 2 malformed/broken adversarial candidates (e.g. hardcoded coords / missing object)
        trap_extra_tested = 0
        trap_extra_accepted = 0
        if tid == "N4_INVALID_TRAP":
            adversarial_cands = [
                ParametricSkill(skill_id="TRAP_1", semantic_goal="broken", origin="synthesized", object_roles=["base", "top"],
                                template_lines=['bp = get_object_position("{base}")', 'grasp("{top}")', 'move_to([0.2, 0.0, 0.5])', 'release()', 'home()']),
                ParametricSkill(skill_id="TRAP_2", semantic_goal="broken2", origin="synthesized", object_roles=["base", "top"],
                                template_lines=['grasp("{top}")', 'move_to([0.25, 0.23, 0.515])', 'release()', 'home()']),
            ]
            for ac in adversarial_cands:
                trap_extra_tested += 1
                v_ok = 0
                for seed in ts["val_seeds"]:
                    env.reset()
                    env.randomize(build_scene_cfg(tid, ts["val_roles"]), seed=seed)
                    skills.home()
                    skills.configure_params(priors)
                    code = ac.instantiate(ts["val_roles"], library=lib)
                    _, tr = texec.execute_traced(code, tid, ts["dev_cmd"])
                    vr = verify_execution(build_contract(tid, ts["val_roles"]), tr)
                    if vr.status == "PASS":
                        v_ok += 1
                if v_ok >= 4:
                    trap_extra_accepted += 1

        st_after = client.get_stats()
        d_in = st_after.get("prompt_tokens", 0) - st_before.get("prompt_tokens", 0)
        d_out = st_after.get("completion_tokens", 0) - st_before.get("completion_tokens", 0)
        acq_log[tid] = {
            "promoted": promoted,
            "origin": best_skill.origin if best_skill else "none",
            "attempts_used": attempts_used,
            "tested_candidates": tested_candidates + trap_extra_tested,
            "invalid_accepted": (1 if (tid == "N4_INVALID_TRAP" and promoted) else 0) + trap_extra_accepted,
            "first_attempt_dev_pass": first_attempt_dev_pass,
            "validation": val_summary,
            "prompt_tokens": d_in,
            "completion_tokens": d_out,
            "est_usd": round(est_usd(d_in, d_out), 4),
            "elapsed_s": round(time.time() - t0, 1),
            "template_or_comp": (best_skill.composed_calls if (best_skill and best_skill.origin == "composed") else (best_skill.template_lines if best_skill else None)),
        }

    # HARD FREEZE before final held-out evaluation!
    lib.freeze()
    mem.freeze()
    return lib, mem, acq_log


def build_eval_schedule() -> list[dict]:
    """45 completely unseen held-out scenes (15 x 3 tasks) with randomized color permutations & unseen TR/EN phrasings."""
    n1_perms = [
        {"target": "red_cube", "ref_a": "blue_cube", "ref_b": "yellow_cube"},
        {"target": "blue_cube", "ref_a": "green_cube", "ref_b": "yellow_cube"},
        {"target": "yellow_cube", "ref_a": "red_cube", "ref_b": "blue_cube"},
        {"target": "green_cube", "ref_a": "yellow_cube", "ref_b": "red_cube"},
    ]
    n2_perms = [
        {"base1": "blue_cube", "top1": "green_cube", "base2": "yellow_cube", "top2": "red_cube"},
        {"base1": "green_cube", "top1": "red_cube", "base2": "blue_cube", "top2": "yellow_cube"},
        {"base1": "yellow_cube", "top1": "blue_cube", "base2": "red_cube", "top2": "green_cube"},
        {"base1": "red_cube", "top1": "yellow_cube", "base2": "green_cube", "top2": "blue_cube"},
    ]
    n3_perms = [
        {"blocker": "blue_cube", "base": "red_cube", "third": "yellow_cube"},
        {"blocker": "green_cube", "base": "yellow_cube", "third": "red_cube"},
        {"blocker": "yellow_cube", "base": "blue_cube", "third": "green_cube"},
        {"blocker": "red_cube", "base": "green_cube", "third": "yellow_cube"},
    ]
    schedule = []
    for tid, base_seed, perms in [
        ("N1_MIDPOINT_BETWEEN", 11200, n1_perms),
        ("N2_TWO_SEPARATE_TOWERS", 11220, n2_perms),
        ("N3_CLEAR_AND_ROW", 11240, n3_perms),
    ]:
        for k in range(15):
            roles = perms[k % len(perms)]
            cmd, lang = render_unseen_command(tid, roles, k)
            schedule.append({"task_id": tid, "seed": base_seed + k, "roles": roles, "cmd": cmd, "lang": lang})
    return schedule


def execute_heldout_arm(
    arm_name: str,
    schedule: list[dict],
    library: SkillLibrary | None,
    env: RoboTeachEnv,
    skills: RobotSkills,
    cap: CaP,
    loc: VisionLocator,
    texec: ObservableTraceExecutor,
    router_client: OpenAIChatClient,
    planner: ProgPrompt,
) -> dict:
    priors = dict(DEFAULT_KINEMATIC_PRIORS, auto_safe_lift=True)
    ont = CanonicalTaskOntology(llm_client=None)
    st_r0 = dict(router_client.get_stats())
    st_p0 = dict(planner.client.get_stats()) if hasattr(planner.client, "get_stats") else {}
    t_arm0 = time.time()
    records = []

    for item in schedule:
        tid, seed, roles, cmd, lang = item["task_id"], item["seed"], item["roles"], item["cmd"], item["lang"]
        t0 = time.time()
        env.reset()
        env.randomize(build_scene_cfg(tid, roles), seed=seed)
        skills.home()
        skills.configure_params(priors)
        loc.clear_cache()
        objs, desc, _ = collect_scene(loc)

        plan = None
        route_mode = "none"
        retrieved_skill = "NONE"

        if arm_name == "A_rule_planner":
            spec = ont.parse(cmd)
            retrieved_skill = spec.canonical_type
            if spec.matched:
                route_mode = "misrouted_template"
                plan = R.deterministic_plan(spec, 0, priors)
            else:
                route_mode = "unmatched_fail"
        elif arm_name == "B_llm_no_parser":
            route_mode = "llm_direct"
            plan = planner.plan(task=cmd, scene_description=desc, objects=objs, kinematic_priors=priors)
        elif arm_name == "C_hybrid_json":
            parsed = R2P1.llm_json_parse(router_client, cmd)
            retrieved_skill = parsed.canonical_type
            if parsed.matched:
                route_mode = "misrouted_template"
                plan = R.deterministic_plan(parsed, 0, priors)
            else:
                route_mode = "llm_fallback"
                plan = planner.plan(task=cmd, scene_description=desc, objects=objs, kinematic_priors=priors)
        else:
            # Frozen Method D or Method E: route against frozen library (canonical + acquired); fallback to LLM if unmatched/unacquired!
            assert library is not None and library.frozen, "Library MUST be frozen before final eval!"
            sid, rdata = route_command_to_skill(router_client, cmd, library)
            retrieved_skill = sid
            sk = library.get(sid)
            if sk is not None and sk.status == "VERIFIED" and sk.origin != "canonical":
                rb = rdata.get("role_bindings") or {}
                code = sk.instantiate(rb, library=library)
                if code:
                    route_mode = f"acquired_{sk.origin}"
                    plan = code
                else:
                    route_mode = "llm_fallback_bad_roles"
                    plan = planner.plan(task=cmd, scene_description=desc, objects=objs, kinematic_priors=priors)
            elif sk is not None and sk.status == "VERIFIED" and sk.origin == "canonical":
                route_mode = "misrouted_canonical"
                rb = rdata.get("role_bindings") or {}
                plan = sk.instantiate(rb, library=library)
            else:
                route_mode = "llm_fallback"
                plan = planner.plan(task=cmd, scene_description=desc, objects=objs, kinematic_priors=priors)

        _, tr = texec.execute_traced(plan, tid, cmd, capture_post_release_perception=False)
        gt = gt_oracle_eval(env, tid, roles, tr)
        records.append({
            "task_id": tid, "seed": seed, "lang": lang, "roles": roles,
            "route_mode": route_mode, "retrieved_skill": retrieved_skill,
            "retrieval_correct": (retrieved_skill == tid),
            "success": gt["success"], "strict_success": gt["strict_success"],
            "process_ok": gt["process_ok"], "code": gt["code"],
            "trial_time_s": round(time.time() - t0, 2),
        })

    st_r1 = router_client.get_stats()
    st_p1 = planner.client.get_stats() if hasattr(planner.client, "get_stats") else {}
    in_tok = (st_r1.get("prompt_tokens", 0) - st_r0.get("prompt_tokens", 0)) + (st_p1.get("prompt_tokens", 0) - st_p0.get("prompt_tokens", 0))
    out_tok = (st_r1.get("completion_tokens", 0) - st_r0.get("completion_tokens", 0)) + (st_p1.get("completion_tokens", 0) - st_p0.get("completion_tokens", 0))
    succ = sum(r["success"] for r in records)
    strict = sum(r["strict_success"] for r in records)
    by_task = {}
    for tid in ("N1_MIDPOINT_BETWEEN", "N2_TWO_SEPARATE_TOWERS", "N3_CLEAR_AND_ROW"):
        sub = [r for r in records if r["task_id"] == tid]
        by_task[tid] = {
            "success": sum(r["success"] for r in sub),
            "strict_success": sum(r["strict_success"] for r in sub),
            "trials": len(sub),
            "retrieval_correct": sum(r["retrieval_correct"] for r in sub),
            "route_modes": {m: sum(1 for r in sub if r["route_mode"] == m) for m in sorted({r["route_mode"] for r in sub})},
        }
    return {
        "success": succ, "strict_success": strict, "trials": len(records),
        "rate_pct": round(100.0 * succ / len(records), 1),
        "strict_pct": round(100.0 * strict / len(records), 1),
        "ci95_pct": list(wilson_ci(succ, len(records))),
        "tr_success": sum(r["success"] for r in records if r["lang"] == "tr"),
        "tr_trials": sum(1 for r in records if r["lang"] == "tr"),
        "en_success": sum(r["success"] for r in records if r["lang"] == "en"),
        "en_trials": sum(1 for r in records if r["lang"] == "en"),
        "prompt_tokens": in_tok, "completion_tokens": out_tok,
        "total_tokens": in_tok + out_tok, "tokens_per_trial": round((in_tok + out_tok) / len(records), 1),
        "est_usd": round(est_usd(in_tok, out_tok), 4),
        "mean_trial_s": round(sum(r["trial_time_s"] for r in records) / len(records), 2),
        "elapsed_s": round(time.time() - t_arm0, 1),
        "by_task": by_task, "records": records,
    }


def run_matched_regression(
    lib_d: SkillLibrary,
    env: RoboTeachEnv,
    skills: RobotSkills,
    cap: CaP,
    loc: VisionLocator,
    router_client: OpenAIChatClient,
    planner: ProgPrompt,
) -> dict:
    """Matched 30-scene Old-Task Regression (6 canonical tasks x 5 unseen seeds 11500..11504): C vs D."""
    priors = dict(DEFAULT_KINEMATIC_PRIORS, auto_safe_lift=True)
    ont = CanonicalTaskOntology(llm_client=None)
    oracle = GroundTruthOracle(env)
    out = {}
    for arm in ("C_hybrid_json", "D_adaptive_hybrid"):
        st0 = dict(router_client.get_stats())
        p0 = dict(planner.client.get_stats())
        recs = []
        for t_idx, item in enumerate(BENCHMARK_TASKS):
            gt_spec = ont.parse(item["command_tr"])
            cmd = item["synonym_tr"]
            for k in range(5):
                seed = 11500 + t_idx * 20 + k
                env.reset()
                env.randomize(gt_spec.to_scene_config(), seed=seed)
                skills.home()
                skills.configure_params(priors)
                ok_exec = True
                if arm == "C_hybrid_json":
                    parsed = R2P1.llm_json_parse(router_client, cmd)
                    fam = parsed.canonical_type
                    cps = ont.decompose_checkpoints(parsed) if parsed.matched else [cmd]
                    for cp_idx, cp in enumerate(cps):
                        loc.clear_cache()
                        if parsed.matched:
                            code = R.deterministic_plan(parsed, cp_idx, priors)
                        else:
                            objs, desc, _ = collect_scene(loc)
                            code = planner.plan(task=cp, scene_description=desc, objects=objs, kinematic_priors=priors)
                        if not code or not cap.execute(code, scorer=None, enable_step_integrity=False):
                            ok_exec = False
                            skills.home()
                            break
                        skills.home()
                else:
                    sid, rdata = route_command_to_skill(router_client, cmd, lib_d)
                    fam = sid
                    # Map canonical JSON fields into TaskSpec so canonical 6 tasks use exact same deterministic templates!
                    valid_fams = set(CanonicalTaskOntology.CANONICAL_FAMILIES)
                    if sid in valid_fams:
                        from calibration.ontology import TaskSpec
                        pairs = [tuple(x) for x in (rdata.get("relational_pairs") or []) if isinstance(x, (list, tuple)) and len(x) == 2]
                        istacks = [list(x) for x in (rdata.get("initial_stacks") or []) if isinstance(x, (list, tuple)) and len(x) == 2]
                        tspec = TaskSpec(
                            raw_task=cmd, canonical_type=sid,
                            ordered_objects=list(rdata.get("ordered_objects") or []),
                            relational_pairs=pairs,
                            target_container=rdata.get("target_container") or ("brown_box" if sid == "PLACE_INSIDE" else None),
                            initial_stacks=istacks,
                            has_obstacle=bool(rdata.get("has_obstacle", sid == "OBSTACLE_CLEARANCE")),
                            matched=True,
                        )
                        for cp_idx, _ in enumerate(ont.decompose_checkpoints(tspec)):
                            loc.clear_cache()
                            code = R.deterministic_plan(tspec, cp_idx, priors)
                            if not code or not cap.execute(code, scorer=None, enable_step_integrity=False):
                                ok_exec = False
                                skills.home()
                                break
                            skills.home()
                    else:
                        loc.clear_cache()
                        objs, desc, _ = collect_scene(loc)
                        code = planner.plan(task=cmd, scene_description=desc, objects=objs, kinematic_priors=priors)
                        if not code or not cap.execute(code, scorer=None, enable_step_integrity=False):
                            ok_exec = False
                        skills.home()
                gt = oracle.evaluate(gt_spec)
                recs.append({"task_id": item["id"], "seed": seed, "routed_family": fam, "success": bool(ok_exec and gt["success"])})
        st1 = router_client.get_stats()
        p1 = planner.client.get_stats()
        in_t = (st1.get("prompt_tokens", 0) - st0.get("prompt_tokens", 0)) + (p1.get("prompt_tokens", 0) - p0.get("prompt_tokens", 0))
        out_t = (st1.get("completion_tokens", 0) - st0.get("completion_tokens", 0)) + (p1.get("completion_tokens", 0) - p0.get("completion_tokens", 0))
        succ = sum(r["success"] for r in recs)
        out[arm] = {
            "success": succ, "trials": len(recs), "rate_pct": round(100.0 * succ / len(recs), 1),
            "ci95_pct": list(wilson_ci(succ, len(recs))),
            "prompt_tokens": in_t, "completion_tokens": out_t, "est_usd": round(est_usd(in_t, out_t), 4),
            "records": recs,
        }
        print(f"[6b REGRESSION] {arm:18s}: {succ}/30 ({100*succ/30:.1f}%) | tok={in_t+out_t} (${est_usd(in_t,out_t):.4f})", flush=True)
    return out


def main():
    env = RoboTeachEnv(headless=True, seed=500, include_container=True, include_obstacle=False)
    cam = SimCamera(headless=True, physics_client_id=env.client)
    loc = VisionLocator(cam, env.object_dimensions)
    skills = RobotSkills(env.robot_id, env.objects, loc, control_mode="pd", realtime=False, physics_client_id=env.client)
    cap = CaP(skills, physics_client_id=env.client)
    texec = ObservableTraceExecutor(skills, cap, loc, physics_client_id=env.client)

    client_d = OpenAIChatClient()
    client_e = OpenAIChatClient()
    router_client = OpenAIChatClient()
    planner = ProgPrompt()

    def total_spend_usd() -> float:
        all_c = [client_d, client_e, router_client, planner.client]
        pin = sum(c.get_stats().get("prompt_tokens", 0) for c in all_c if hasattr(c, "get_stats"))
        pout = sum(c.get_stats().get("completion_tokens", 0) for c in all_c if hasattr(c, "get_stats"))
        return est_usd(pin, pout)

    try:
        print("=== PHASE 1: BOUNDED SKILL ACQUISITION (METHOD D vs METHOD E, ISOLATED) ===", flush=True)
        lib_d, mem_d, acq_d = run_acquisition_for_arm("D_adaptive_hybrid", True, env, skills, cap, loc, texec, client_d)
        lib_e, mem_e, acq_e = run_acquisition_for_arm("E_no_feedback", False, env, skills, cap, loc, texec, client_e)
        print(f"Acquisition complete! Running est spend: ${total_spend_usd():.4f} (cap ${HARD_BUDGET_USD:.2f})", flush=True)
        assert total_spend_usd() < HARD_BUDGET_USD, "Budget guard triggered after acquisition!"

        print("=== PHASE 2: FROZEN HELD-OUT EVALUATION (45 UNSEEN SCENES, PERMUTED COLORS, TR/EN) ===", flush=True)
        schedule = build_eval_schedule()
        eval_results = {}
        for arm_name, lib in [
            ("A_rule_planner", None),
            ("B_llm_no_parser", None),
            ("C_hybrid_json", None),
            ("D_adaptive_hybrid", lib_d),
            ("E_no_feedback", lib_e),
        ]:
            if total_spend_usd() >= HARD_BUDGET_USD:
                print(f"BUDGET CAP REACHED (${total_spend_usd():.4f}) before {arm_name}; stopping safely!", flush=True)
                break
            res = execute_heldout_arm(arm_name, schedule, lib, env, skills, cap, loc, texec, router_client, planner)
            eval_results[arm_name] = res
            print(
                f"[6b EVAL] {arm_name:18s}: {res['success']:2d}/45 ({res['rate_pct']:5.1f}%, strict={res['strict_success']:2d}/45) | "
                f"TR={res['tr_success']}/{res['tr_trials']} EN={res['en_success']}/{res['en_trials']} | "
                f"tok/trial={res['tokens_per_trial']:.0f} | ${res['est_usd']:.4f} | cum=${total_spend_usd():.4f}",
                flush=True,
            )

        print("=== PHASE 3: MATCHED 30-SCENE OLD-TASK REGRESSION (C vs D) ===", flush=True)
        regression = run_matched_regression(lib_d, env, skills, cap, loc, router_client, planner)

    finally:
        env.close()

    # Exact amortization calculation (BOTH tokens AND real USD, including ALL acquisition + failed attempts + fallback!)
    acq_d_in = sum(v["prompt_tokens"] for v in acq_d.values())
    acq_d_out = sum(v["completion_tokens"] for v in acq_d.values())
    acq_d_tok = acq_d_in + acq_d_out
    acq_d_usd = est_usd(acq_d_in, acq_d_out)

    c_tok_per_trial = eval_results["C_hybrid_json"]["tokens_per_trial"]
    d_tok_per_trial = eval_results["D_adaptive_hybrid"]["tokens_per_trial"]
    c_usd_per_trial = eval_results["C_hybrid_json"]["est_usd"] / 45.0
    d_usd_per_trial = eval_results["D_adaptive_hybrid"]["est_usd"] / 45.0
    tok_saved_per_trial = c_tok_per_trial - d_tok_per_trial
    usd_saved_per_trial = c_usd_per_trial - d_usd_per_trial
    amort_n_tok = round(acq_d_tok / tok_saved_per_trial, 1) if tok_saved_per_trial > 0 else None
    amort_n_usd = round(acq_d_usd / usd_saved_per_trial, 1) if usd_saved_per_trial > 0 else None

    out = {
        "protocol": {
            "purpose": "Step 6b small-scale adaptive skill acquisition feasibility study (Methods A-E, N1-N4, strict 3-way split, matched 30-scene regression).",
            "pricing_usd_per_1m": {"input": PRICE_IN_PER_M, "output": PRICE_OUT_PER_M},
            "total_step6b_est_usd": round(total_spend_usd(), 4),
        },
        "acquisition": {"D_adaptive_hybrid": acq_d, "E_no_feedback": acq_e},
        "heldout_eval_n45": eval_results,
        "matched_regression_n30": regression,
        "amortization_D_vs_C": {
            "acq_total_tokens_incl_failed_and_trap": acq_d_tok,
            "acq_total_usd_incl_failed_and_trap": round(acq_d_usd, 4),
            "C_tokens_per_trial": c_tok_per_trial,
            "D_tokens_per_trial_incl_fallback": d_tok_per_trial,
            "tokens_saved_per_trial": round(tok_saved_per_trial, 1),
            "C_usd_per_trial": round(c_usd_per_trial, 5),
            "D_usd_per_trial_incl_fallback": round(d_usd_per_trial, 5),
            "usd_saved_per_trial": round(usd_saved_per_trial, 5),
            "breakeven_reuses_tokens": amort_n_tok,
            "breakeven_reuses_usd": amort_n_usd,
        },
    }
    out_path = os.path.join(ROOT, "benchmark", "results", "revision", "r3_step6b_adaptive.json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    print(f"\n=== STEP 6b COMPLETE -> {out_path} (Total Est Spend: ${total_spend_usd():.4f}) ===")
    print("Amortization (D vs C):", json.dumps(out["amortization_D_vs_C"], indent=2))


if __name__ == "__main__":
    main()
