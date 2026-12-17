"""Unit & PyBullet feasibility test suite for Final Methodology Revision (Zero API Calls).

Verifies:
  1. Zero task-family leakage in CanonicalTaskOntology.JSON_PARSER_SYSTEM_PROMPT.
  2. VisionLocator use_lateral_views / use_cache flags preserve defaults and isolate cleanly.
  3. Strict 3D-corner rotated Box containment & octahedral cube_face_tilt_rad edge cases.
  4. Start-of-trial precondition assertions (including blocking legacy 'initial_stacks' bug).
  5. E2 redesigned 6-category suite: 126 unique physical seeds, zero overlap, real PyBullet
     5-primitive physical feasibility proof for ALL 5 unseen feasible families (G1, G2, G3, C1, P1).
  6. Fresh PyBullet client bit-exact order invariance (0.000 mm difference).
  7. ProgPrompt unrestrict_obstacle_prompt flag & BudgetedRecordingClient hard cap.
"""
from __future__ import annotations

import math
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pybullet as p  # noqa: E402

from benchmark import r2_p1_experiments as R2P1  # noqa: E402
from benchmark.final_rev_runner import (  # noqa: E402
    BudgetExceededError,
    BudgetedRecordingClient,
    GlobalBudgetLedger,
    PILOT_SEED_OFFSET,
)
from benchmark.final_rev_tasks import build_e2_trials, evaluate_e2_trial  # noqa: E402
from calibration.memory import DEFAULT_KINEMATIC_PRIORS  # noqa: E402
from calibration.ontology import CanonicalTaskOntology  # noqa: E402
from evaluation.strict_oracle import (  # noqa: E402
    assert_scene_preconditions,
    cube_face_tilt_rad,
    eval_box_cube_metrics,
    evaluate_box_poses,
)
from perception.vision_locator import VisionLocator  # noqa: E402
from planner.cap import CaP  # noqa: E402
from planner.progprompt import ProgPrompt  # noqa: E402
from simulation.camera import SimCamera  # noqa: E402
from simulation.env import RoboTeachEnv  # noqa: E402
from skills.primitives import RobotSkills  # noqa: E402


def _full_poses(env: RoboTeachEnv) -> dict[str, list[float]]:
    out = {}
    for name, oid in sorted(env.objects.items()):
        pos, orn = p.getBasePositionAndOrientation(oid, physicsClientId=env.client)
        out[name] = [round(float(v), 6) for v in list(pos) + list(orn)]
    return out


class TestPromptLeakageAndGuards(unittest.TestCase):
    def test_router_prompt_zero_unseen_leakage(self):
        import re
        prompt = CanonicalTaskOntology.JSON_PARSER_SYSTEM_PROMPT.lower()
        forbidden = [
            "midpoint",
            "between",
            "15 cm",
            "two separate",
            "box+stack",
            "triangle",
            "square",
            "circle",
            "l-shape",
            "t-shape",
            "near",
            "far",
        ]
        for tok in forbidden:
            self.assertIsNone(
                re.search(rf"\b{re.escape(tok)}\b", prompt),
                f"Leaked unseen example token found in router prompt: {tok!r}",
            )
        self.assertEqual(R2P1.JSON_PARSER_SYS, CanonicalTaskOntology.JSON_PARSER_SYSTEM_PROMPT)

    def test_budget_client_aborts_before_call(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            lp = os.path.join(td, "budget.json")
            ledger = GlobalBudgetLedger(ledger_path=lp, limit_usd=0.0020)
            # Reserve $0.0015 in-flight -> only $0.0005 left
            r1 = ledger.reserve(0.0015, exp_tag="w1")
            # Second concurrent call needing $0.0010 MUST abort before HTTP send!
            with self.assertRaises(BudgetExceededError):
                ledger.reserve(0.0010, exp_tag="w2")
            # Settle first call with actual $0.0004 cost -> frees reservation
            ledger.settle(r1, prompt_tokens=1000, completion_tokens=600, cached_tokens=200, reasoning_tokens=100, returned_model="gpt-6-luna", exp_tag="w1")
            snap = ledger.read_snapshot()
            self.assertAlmostEqual(snap["reserved_inflight_usd"], 0.0, places=7)
            self.assertAlmostEqual(snap["spent_std_usd"], 0.0004, places=7)
            self.assertEqual(snap["reasoning_tokens"], 100)
            self.assertEqual(snap["cached_tokens"], 200)
            # Client with tiny limit must abort before any HTTP call
            client = BudgetedRecordingClient(max_cost_usd=0.0005, ledger_path=lp, api_key="dummy-never-called")
            with self.assertRaises(BudgetExceededError):
                client.chat.completions.create(model="gpt-6-luna", messages=[{"role": "user", "content": "hi"}], max_completion_tokens=1200)
            self.assertGreaterEqual(PILOT_SEED_OFFSET, 50000)

    def test_progprompt_obstacle_unrestricted_clause(self):
        ont = CanonicalTaskOntology()
        spec = ont.parse("engelin üzerinden aşırarak mavi küpü kırmızı küpün üstüne koy")
        # Verify offline prompt assembly by inspecting method behavior via mock client
        captured = {}

        class FakeClient:
            class chat:
                class completions:
                    @staticmethod
                    def create(**kwargs):
                        captured["prompt"] = kwargs["messages"][1]["content"]
                        raise RuntimeError("invalid_api_key")

        pp = ProgPrompt(client=FakeClient(), model="gpt-6-luna")
        pp.plan(
            task="test",
            scene_description="desc",
            objects=[{"name": "red_cube", "position": [0.1, -0.1, 0.445]}],
            task_spec=spec,
            unrestrict_obstacle_prompt=False,
        )
        self.assertIn("without intermediate lower Z moves", captured["prompt"])

        pp.plan(
            task="test",
            scene_description="desc",
            objects=[{"name": "red_cube", "position": [0.1, -0.1, 0.445]}],
            task_spec=spec,
            unrestrict_obstacle_prompt=True,
        )
        self.assertNotIn("without intermediate lower Z moves", captured["prompt"])
        self.assertIn("lift above the wall before horizontal transit", captured["prompt"])


class TestStrictBoxAndPreconditions(unittest.TestCase):
    BOX_POSE = [0.25, 0.23, 0.425, 0.0, 0.0, 0.0, 1.0]

    def test_flat_inside_and_90deg_face_flip_pass(self):
        # Upright flat cube at sub-slot (+32, -32) mm
        m1 = eval_box_cube_metrics([0.282, 0.198, 0.455, 0.0, 0.0, 0.0, 1.0], self.BOX_POSE)
        self.assertTrue(m1["strict_cavity_primary"])
        self.assertAlmostEqual(m1["tilt_rad"], 0.0, places=4)

        # Clean 90-degree roll onto adjacent face (still flat on floor, z=455 mm!)
        s45 = math.sin(math.pi / 4.0)
        q_roll90 = [s45, 0.0, 0.0, s45]
        self.assertAlmostEqual(cube_face_tilt_rad(q_roll90), 0.0, places=5)
        m2 = eval_box_cube_metrics([0.282, 0.198, 0.455, *q_roll90], self.BOX_POSE)
        self.assertTrue(m2["strict_cavity_primary"])

    def test_rotated_45deg_overhang_rim_perch_and_stacked_rejected(self):
        # 45 deg yaw at dx=40mm: corner reaches 40 + 25*sqrt(2) = 75.36 mm > 70 mm!
        q_yaw45 = [0.0, 0.0, math.sin(math.pi / 8.0), math.cos(math.pi / 8.0)]
        m_rot = eval_box_cube_metrics([0.290, 0.230, 0.455, *q_yaw45], self.BOX_POSE)
        self.assertTrue(m_rot["legacy_68mm"])
        self.assertFalse(m_rot["strict_cavity_primary"])
        self.assertFalse(m_rot["strict_corners_anyz"])

        # Rim-perched cube at dx=65mm, z=515mm
        m_rim = eval_box_cube_metrics([0.315, 0.230, 0.515, 0.0, 0.0, 0.0, 1.0], self.BOX_POSE)
        self.assertTrue(m_rim["legacy_68mm"])
        self.assertFalse(m_rim["strict_cavity_primary"])
        self.assertFalse(m_rim["strict_corners_anyz"])

        # Stacked cube centered inside cavity (z=505mm -> max corner z=530mm > 495mm rim)
        m_stk = eval_box_cube_metrics([0.250, 0.230, 0.505, 0.0, 0.0, 0.0, 1.0], self.BOX_POSE)
        self.assertTrue(m_stk["legacy_68mm"])
        self.assertTrue(m_stk["strict_corners_anyz"])
        self.assertFalse(m_stk["strict_cavity_primary"])

        # Wedged 45 deg pitch inside box
        q_pitch45 = [0.0, math.sin(math.pi / 8.0), 0.0, math.cos(math.pi / 8.0)]
        m_wedge = eval_box_cube_metrics([0.250, 0.230, 0.465, *q_pitch45], self.BOX_POSE)
        self.assertFalse(m_wedge["strict_cavity_primary"])

    def test_precondition_assertions_catch_legacy_key_and_unstacked(self):
        flat_poses = {
            "red_cube": [0.10, -0.10, 0.445, 0, 0, 0, 1],
            "blue_cube": [0.20, 0.05, 0.445, 0, 0, 0, 1],
            "green_cube": [0.15, -0.18, 0.445, 0, 0, 0, 1],
            "yellow_cube": [0.12, 0.02, 0.445, 0, 0, 0, 1],
        }
        # Legacy typo key must be caught immediately
        ok, msg = assert_scene_preconditions(flat_poses, {"initial_stacks": [("red_cube", "blue_cube")]})
        self.assertFalse(ok)
        self.assertIn("INVALID_SCENE_SETUP", msg)

        # Unstacked scene with valid 'stacks' key must fail assertion
        ok2, msg2 = assert_scene_preconditions(flat_poses, {"stacks": [["red_cube", "blue_cube"]]})
        self.assertFalse(ok2)
        self.assertIn("INVALID_SCENE_SETUP", msg2)

        # Properly stacked scene must pass
        stacked_poses = dict(flat_poses)
        stacked_poses["red_cube"] = [0.20, 0.05, 0.495, 0, 0, 0, 1]
        ok3, msg3 = assert_scene_preconditions(stacked_poses, {"stacks": [["red_cube", "blue_cube"]]})
        self.assertTrue(ok3, msg3)


class TestE2SuiteStructureAndPyBulletFeasibility(unittest.TestCase):
    def test_e2_trial_counts_categories_and_unique_seeds(self):
        trials = build_e2_trials()
        self.assertEqual(len(trials), 126)
        self.assertEqual(len({t["seed"] for t in trials}), 126)
        cats = {}
        for t in trials:
            cats[t["category"]] = cats.get(t["category"], 0) + 1
        self.assertEqual(
            cats,
            {
                "truly_unseen_geometric": 48,
                "unseen_composition": 16,
                "new_precondition_chain": 16,
                "known_task_unseen_phrasing": 18,
                "impossible_command": 16,
                "ambiguous_command": 12,
            },
        )

    def test_e2_unseen_families_5_primitive_physical_feasibility(self):
        """Executes concrete 5-primitive scripts in real PyBullet proving ALL 5 unseen
        feasible families (G1, G2, G3, C1, P1) are physically solvable and pass their oracles."""
        trials = build_e2_trials()
        first_by_fam = {}
        for t in trials:
            if t["family_id"] not in first_by_fam:
                first_by_fam[t["family_id"]] = t

        oracle_scripts = {
            "G1_L_CORNER_SHAPE": "\n".join([
                'grasp("red_cube")',
                "move_to([-0.060, -0.180, 0.455])",
                "release()",
                'grasp("blue_cube")',
                "move_to([0.040, -0.180, 0.455])",
                "release()",
                'grasp("green_cube")',
                "move_to([-0.060, -0.080, 0.455])",
                "release()",
                "home()",
            ]),
            "G2_NEAR_FAR_BOX_SORT": "\n".join([
                'bp = get_object_position("brown_box")',
                'grasp("red_cube")',
                "move_to([bp[0] - 0.145, bp[1] - 0.020, 0.455])",
                "release()",
                'grasp("yellow_cube")',
                "move_to([bp[0] - 0.010, bp[1] - 0.145, 0.455])",
                "release()",
                'grasp("blue_cube")',
                "move_to([-0.040, -0.220, 0.455])",
                "release()",
                'grasp("green_cube")',
                "move_to([0.050, -0.220, 0.455])",
                "release()",
                "home()",
            ]),
            "G3_T_SHAPE_FOUR": "\n".join([
                'grasp("blue_cube")',
                "move_to([-0.060, -0.140, 0.455])",
                "release()",
                'grasp("red_cube")',
                "move_to([-0.060, -0.240, 0.455])",
                "release()",
                'grasp("green_cube")',
                "move_to([-0.060, -0.040, 0.455])",
                "release()",
                'grasp("yellow_cube")',
                "move_to([0.040, -0.140, 0.455])",
                "release()",
                "home()",
            ]),
            "C1_DIAGONAL_AND_BOX": "\n".join([
                'bp = get_object_position("brown_box")',
                'grasp("red_cube")',
                "move_to([bp[0] - 0.032, bp[1] - 0.032, bp[2] + 0.065])",
                "release()",
                'grasp("blue_cube")',
                "move_to([bp[0] + 0.032, bp[1] + 0.032, bp[2] + 0.065])",
                "release()",
                'gp = get_object_position("green_cube")',
                'grasp("yellow_cube")',
                "move_to([gp[0] - 0.062, gp[1] - 0.062, 0.455])",
                "release()",
                "home()",
            ]),
            "P1_UNSTACK_CLEAR_AND_BOX": "\n".join([
                'bp = get_object_position("brown_box")',
                'grasp("red_cube")',
                "move_to([-0.040, -0.220, 0.455])",
                "release()",
                'grasp("blue_cube")',
                "move_to([bp[0] - 0.032, bp[1] - 0.032, bp[2] + 0.065])",
                "release()",
                'grasp("green_cube")',
                "move_to([bp[0] + 0.032, bp[1] + 0.032, bp[2] + 0.065])",
                "release()",
                "home()",
            ]),
        }

        priors = dict(DEFAULT_KINEMATIC_PRIORS, auto_safe_lift=True)
        for fam_id, code in oracle_scripts.items():
            tr = first_by_fam[fam_id]
            env = RoboTeachEnv(headless=True, seed=500, include_container=True, include_obstacle=False)
            cam = SimCamera(headless=True, physics_client_id=env.client)
            loc = VisionLocator(cam, env.object_dimensions, use_lateral_views=True, use_cache=True)
            skills = RobotSkills(env.robot_id, env.objects, loc, control_mode="pd", realtime=False, physics_client_id=env.client)
            cap = CaP(skills, physics_client_id=env.client)
            try:
                env.reset()
                env.randomize(tr["scene_cfg"], seed=tr["seed"], domain_randomization=False)
                skills.home()
                skills.configure_params(priors)
                init_p = _full_poses(env)
                pre_ok, pre_msg = assert_scene_preconditions(init_p, tr["scene_cfg"])
                self.assertTrue(pre_ok, f"{fam_id} precondition failed: {pre_msg}")
                ok_exec = cap.execute(code, scorer=None, enable_step_integrity=False)
                self.assertTrue(ok_exec, f"{fam_id} execution failed: {cap.last_error}")
                skills.home()
                final_p = _full_poses(env)
                ev = evaluate_e2_trial(
                    tr, init_poses=init_p, final_poses=final_p,
                    plan_executed=True, refused_explicitly=False,
                    grasp_order=["red_cube", "blue_cube", "green_cube"],
                )
                self.assertTrue(ev["strict_success"], f"{fam_id} oracle failed: {ev['reason']}")
            finally:
                env.close()

    def test_fresh_client_order_invariance_and_vision_flags(self):
        def run_one(seed: int) -> dict[str, list[float]]:
            env = RoboTeachEnv(headless=True, seed=500, include_container=True, include_obstacle=False)
            cam = SimCamera(headless=True, physics_client_id=env.client)
            loc = VisionLocator(cam, env.object_dimensions, use_lateral_views=False, use_cache=False)
            try:
                env.reset()
                env.randomize({"stacks": [], "has_obstacle": False}, seed=seed)
                # Place blue directly under overhead camera nadir [0.16, 0.0] and stack red atop it
                p.resetBasePositionAndOrientation(env.objects["blue_cube"], [0.16, 0.0, 0.445], [0, 0, 0, 1], physicsClientId=env.client)
                p.resetBasePositionAndOrientation(env.objects["red_cube"], [0.16, 0.0, 0.495], [0, 0, 0, 1], physicsClientId=env.client)
                # Bottom cube must NOT be detected when lateral views and cache are both OFF
                self.assertIsNone(loc.locate("blue_cube"))
                # Turning lateral views ON recovers it cleanly
                loc.use_lateral_views = True
                info = loc.locate_detailed("blue_cube")
                self.assertIsNotNone(info)
                self.assertEqual(info["source_view"], "multi_lateral")
                return _full_poses(env)
            finally:
                env.close()

        p_a = run_one(3400)
        _ = run_one(3401)
        p_b = run_one(3400)
        self.assertEqual(p_a, p_b)


if __name__ == "__main__":
    unittest.main()
