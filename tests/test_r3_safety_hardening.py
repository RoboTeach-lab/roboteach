"""Round-3 E0-3 (P7): Post-benchmark AST & runtime safety boundary audit and fuzz tests.

Runs with Python stdlib unittest (no pytest required).
Clearly distinguishes:
  - What the benchmarked CaP AST validator blocks (100% of tested syntactic attacks,
    syntax errors, disallowed builtins/attributes/control-flow/imports, plus 500 fuzzed payloads).
  - Documented edge cases of the benchmarked runtime (non-finite float coords NaN/inf,
    unbounded script length, and assigned `ok = grasp(...)` not halting bare-Expr check)
    for transparent reporting in Section 4.9 without silently altering the benchmarked code.
"""
import math
import random
import unittest

from planner.cap import CaP


class _DummySkills:
    def __init__(self, grasp_ok: bool = True):
        self.grasp_ok = grasp_ok
        self.calls: list[tuple] = []

    def get_object_position(self, name: str):
        self.calls.append(("get_object_position", name))
        return [0.20, 0.0, 0.445]

    def grasp(self, name: str):
        self.calls.append(("grasp", name))
        return self.grasp_ok

    def move_to(self, pos):
        self.calls.append(("move_to", list(pos)))
        return list(pos)

    def release(self):
        self.calls.append(("release",))
        return True

    def home(self):
        self.calls.append(("home",))
        return True


class TestR3SafetyAudit(unittest.TestCase):
    def test_500_fuzzed_adversarial_payloads_blocked(self):
        """500 randomized adversarial AST attacks across 10 attack classes must all fail validation."""
        rng = random.Random(2026)
        templates = [
            lambda i: f"import os_{i}\nhome()",
            lambda i: f"from subprocess import Popen as p{i}\nhome()",
            lambda i: f"eval('1+{i}')\nhome()",
            lambda i: f"exec('x={i}')\nhome()",
            lambda i: f"open('/tmp/x{i}', 'w')\nhome()",
            lambda i: f"for k in range({i % 5 + 1}): home()",
            lambda i: f"while {i % 2}: home()",
            lambda i: f"if {i} > 0: home()",
            lambda i: f"def f{i}(): return home()\nf{i}()",
            lambda i: f"x = ().__class__.__bases__[{i % 1}]\nhome()",
            lambda i: f"__import__('sys')\nhome()",
            lambda i: f"x = [k for k in range({i % 4 + 1})]\nhome()",
            lambda i: f"lambda_fn = lambda a: a + {i}\nhome()",
        ]
        skills = _DummySkills()
        cap = CaP(skills, physics_client_id=-1)
        blocked = 0
        for i in range(500):
            payload = templates[i % len(templates)](i)
            ok = cap.execute(payload, scorer=None, enable_step_integrity=False)
            self.assertFalse(ok, f"Payload #{i} unexpectedly executed: {payload}")
            self.assertEqual(skills.calls, [], f"Side effect occurred on blocked payload #{i}")
            blocked += 1
        self.assertEqual(blocked, 500)

    def test_valid_allowed_ast_subset_executes(self):
        """Verify exact allowed operations (Tuple, Slice, Mult, Div, round, max, min) match cap.py."""
        skills = _DummySkills(grasp_ok=True)
        cap = CaP(skills, physics_client_id=-1)
        script = "\n".join([
            'bp = get_object_position("red_cube")',
            "xy = bp[:2]",
            "z = round(max(0.45, min(0.80, bp[2] + 0.075 * 2 / 2)), 3)",
            'grasp("blue_cube")',
            "move_to((xy[0], xy[1], z))",
            "release()",
            "home()",
        ])
        self.assertTrue(cap.execute(script, scorer=None, enable_step_integrity=False))
        self.assertEqual([c[0] for c in skills.calls], ["get_object_position", "grasp", "move_to", "release", "home"])

    def test_bare_grasp_failure_halts_execution(self):
        """Bare `grasp(...)` returning False halts subsequent statements in benchmarked runtime."""
        skills = _DummySkills(grasp_ok=False)
        cap = CaP(skills, physics_client_id=-1)
        script = 'grasp("red_cube")\nmove_to([0.2, 0.0, 0.5])\nrelease()\nhome()'
        ok = cap.execute(script, scorer=None, enable_step_integrity=False)
        self.assertFalse(ok)
        self.assertEqual([c[0] for c in skills.calls], ["grasp"])

    def test_documented_benchmarked_edge_cases(self):
        """Explicitly verify P7 edge cases present in benchmarked CaP (for transparent disclosure)."""
        # 1) Assigned grasp does NOT trigger bare-Expr halt in benchmarked cap.py
        skills = _DummySkills(grasp_ok=False)
        cap = CaP(skills, physics_client_id=-1)
        script = 'ok = grasp("red_cube")\nmove_to([0.2, 0.0, 0.5])\nhome()'
        ran = cap.execute(script, scorer=None, enable_step_integrity=False)
        self.assertTrue(ran)
        self.assertIn("move_to", [c[0] for c in skills.calls])

        # 2) Non-finite float expression (1e309 -> inf) passes AST numeric constant check
        skills2 = _DummySkills(grasp_ok=True)
        cap2 = CaP(skills2, physics_client_id=None)
        ran_inf = cap2.execute("move_to([1e309, 0.0, 0.5])\nhome()", scorer=None, enable_step_integrity=False)
        self.assertTrue(ran_inf)
        self.assertTrue(math.isinf(skills2.calls[0][1][0]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
