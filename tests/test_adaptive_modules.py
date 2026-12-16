"""Unit tests verifying isolation, freeze guards, uncertainty handling, composition, and zero-PyBullet core."""
import inspect
import unittest

import adaptive.experience_memory as em_mod
import adaptive.skill_library as sl_mod
import adaptive.temporal_trace as tt_mod
from adaptive.experience_memory import ExperienceMemory, ExperienceRecord
from adaptive.skill_library import ParametricSkill, SkillLibrary
from adaptive.temporal_trace import ExecutionTrace, TemporalContract, TraceStep, verify_execution


class TestAdaptiveModules(unittest.TestCase):
    def test_core_adaptive_modules_zero_pybullet_imports(self):
        for mod in (tt_mod, sl_mod, em_mod):
            src = inspect.getsource(mod)
            self.assertNotIn("import pybullet", src)
            self.assertNotIn("from pybullet", src)

    def test_library_and_memory_freeze_enforcement(self):
        lib = SkillLibrary(load_defaults=True)
        lib.freeze()
        with self.assertRaises(RuntimeError):
            lib.register(ParametricSkill(skill_id="NEW", semantic_goal="x", origin="synthesized", object_roles=["a"]))

        mem = ExperienceMemory()
        mem.freeze()
        with self.assertRaises(RuntimeError):
            mem.add(ExperienceRecord(
                record_id="r1", timestamp=0.0, task_family="T", semantic_goal="g",
                object_roles=[], initial_conditions=[], executed_plan_hash="h",
                failure_stage="POSTCONDITION", failure_code="F_XY_ALIGN", observed_evidence="ev",
            ))

    def test_experience_memory_conflict_separation(self):
        mem = ExperienceMemory()
        mem.add(ExperienceRecord(
            record_id="r1", timestamp=1.0, task_family="N1", semantic_goal="g",
            object_roles=["target"], initial_conditions=[], executed_plan_hash="h1",
            failure_stage="POSTCONDITION", failure_code="F_XY_ALIGN", observed_evidence="e1",
            applied_fix="use z=0.455", applicability_scope="N1:POST:XY", status="VERIFIED",
        ))
        r2 = ExperienceRecord(
            record_id="r2", timestamp=2.0, task_family="N1", semantic_goal="g",
            object_roles=["target"], initial_conditions=[], executed_plan_hash="h2",
            failure_stage="POSTCONDITION", failure_code="F_XY_ALIGN", observed_evidence="e2",
            applied_fix="use z=0.490", applicability_scope="N1:POST:XY", status="RECORDED",
        )
        mem.add(r2)
        self.assertEqual(r2.status, "CONFLICTING")
        # Conflicting record must NOT appear in feedback
        self.assertNotIn("z=0.490", mem.structured_feedback_for("N1"))

    def test_skill_composition_instantiation(self):
        lib = SkillLibrary(load_defaults=True)
        comp = ParametricSkill(
            skill_id="N2_COMP", semantic_goal="two towers", origin="composed",
            object_roles=["base1", "top1", "base2", "top2"],
            composed_calls=[
                {"skill_id": "STACK_2", "role_map": {"base": "base1", "top": "top1"}},
                {"skill_id": "STACK_2", "role_map": {"base": "base2", "top": "top2"}},
            ],
            status="VERIFIED",
        )
        code = comp.instantiate({"base1": "red_cube", "top1": "blue_cube", "base2": "green_cube", "top2": "yellow_cube"}, library=lib)
        self.assertIsNotNone(code)
        self.assertIn('bp_0 = get_object_position("red_cube")', code)
        self.assertIn('bp_1 = get_object_position("green_cube")', code)
        self.assertTrue(code.endswith("home()"))

    def test_missing_observation_yields_uncertain_never_pass(self):
        contract = TemporalContract(
            task_id="T",
            preconditions=[{"type": "objects_exist", "objects": ["red_cube", "blue_cube"]}],
            process_invariants=[{"type": "no_unrelated_disturbance", "objects": ["yellow_cube"], "max_disp_m": 0.035}],
            postconditions=[{"type": "stack", "order": ["red_cube", "blue_cube"]}],
        )
        trace = ExecutionTrace(
            task_id="T", command="stack",
            initial_perceived={"red_cube": [0.2, 0.0, 0.445], "blue_cube": [0.1, 0.1, 0.445]},  # yellow missing!
            final_perceived={"red_cube": [0.2, 0.0, 0.445], "blue_cube": [0.2, 0.0, 0.495]},
        )
        res = verify_execution(contract, trace)
        self.assertEqual(res.status, "UNCERTAIN")
        self.assertNotEqual(res.status, "PASS")


if __name__ == "__main__":
    unittest.main(verbosity=2)
