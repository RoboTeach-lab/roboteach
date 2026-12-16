"""Unit tests for core RoboTeach improvements: AST safety, JSON/failsafe parsing, VisionLocator, 3D verifier, and hybrid templates."""
import json
import os
import sys
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from calibration.ontology import CanonicalTaskOntology, TaskSpec
from evaluation.stats import mcnemar_exact, scene_clustered_bootstrap_ci
from evaluation.vlm_scorer import VLMScorer
from perception.vision_locator import VisionLocator
from planner.cap import CaP
from planner.progprompt import ProgPrompt


class _DummySkills:
    def __init__(self, fail_grasp=False):
        self.fail_grasp = fail_grasp
        self.calls = []
        self.last_move = None

    def get_object_position(self, name):
        self.calls.append(("get", name))
        return [0.18, 0.0, 0.445]

    def grasp(self, name):
        self.calls.append(("grasp", name))
        if self.fail_grasp or name == "brown_box" or name == "unknown_cube":
            return False
        return True

    def move_to(self, target):
        self.calls.append(("move_to", list(target)))
        self.last_move = [
            max(-0.35, min(0.40, float(target[0]))),
            max(-0.32, min(0.35, float(target[1]))),
            max(0.43, min(0.84, float(target[2]))),
        ]
        return True

    def release(self):
        self.calls.append(("release",))
        return True

    def home(self):
        self.calls.append(("home",))
        return True


def test_ast_and_runtime_safety():
    skills = _DummySkills()
    cap = CaP(skills, physics_client_id=0)
    bad_scripts = [
        "grasp('red_cube'",
        "import os\nhome()",
        "__import__('os').system('echo x')",
        "for i in range(2):\n    home()",
        "if True:\n    home()",
        "def f():\n    home()",
        "a = get_object_position('red_cube').__class__",
        "open('/etc/passwd')",
        "eval('1+1')",
        "",
    ]
    for code in bad_scripts:
        assert cap.execute(code, scorer=None, enable_step_integrity=False) is False
        assert cap.last_failure_code == "F_EXEC_SYNTAX"

    # Failed grasp must halt subsequent commands immediately
    s_fail = _DummySkills(fail_grasp=True)
    cap_fail = CaP(s_fail, physics_client_id=0)
    ok = cap_fail.execute('grasp("red_cube")\nmove_to([0.2, 0.0, 0.5])\nrelease()\nhome()', scorer=None, enable_step_integrity=False)
    assert ok is False
    assert cap_fail.last_failure_code == "F_COLLISION"
    assert ("release",) not in s_fail.calls

    # Valid flat plan executes cleanly
    s_ok = _DummySkills()
    cap_ok = CaP(s_ok, physics_client_id=0)
    assert cap_ok.execute('p = get_object_position("red_cube")\ngrasp("blue_cube")\nmove_to([p[0], p[1], p[2] + 0.075])\nrelease()\nhome()', scorer=None, enable_step_integrity=False) is True


def test_ontology_failsafe_and_json_parser():
    ont = CanonicalTaskOntology(llm_client=None)
    # Multi-tower and compound commands caught by ambiguity_failsafe=True
    s_two = ont.parse("mavi küpü kırmızının üstüne, sarı küpü yeşilin üstüne koyarak iki ayrı kule yap", ambiguity_failsafe=True)
    assert s_two.matched is False and s_two.canonical_type == "UNKNOWN"
    s_comp = ont.parse("kırmızı ve mavi küpleri kahverengi kutunun içine koy, sarı küpü de yeşilin üstüne çıkar", ambiguity_failsafe=True)
    assert s_comp.matched is False and s_comp.canonical_type == "UNKNOWN"
    # Known single-goal tasks stay unaffected
    s_known = ont.parse("Kutuları kule gibi üst üste diz: en altta mavi, üstünde kırmızı, üstünde yeşil, en üstte sarı", ambiguity_failsafe=True)
    assert s_known.matched is True and s_known.canonical_type == "STACK_ORDERED"

    # Mocked structured JSON parser
    class _FakeClient:
        class chat:
            class completions:
                @staticmethod
                def create(**kwargs):
                    cmd = kwargs["messages"][1]["content"]
                    if "midpoint" in cmd:
                        body = '{"canonical_type":"UNKNOWN","ordered_objects":[],"relational_pairs":[],"target_container":null,"initial_stacks":[],"has_obstacle":false}'
                    else:
                        body = '{"canonical_type":"PLACE_INSIDE","ordered_objects":["red_cube","blue_cube"],"relational_pairs":[],"target_container":"brown_box","initial_stacks":[],"has_obstacle":false}'
                    return types.SimpleNamespace(choices=[types.SimpleNamespace(message=types.SimpleNamespace(content=body))])

    j_ood = ont.parse_json("put green at the midpoint between red and blue", llm_client=_FakeClient(), model="gpt-6-luna")
    assert j_ood.matched is False and j_ood.canonical_type == "UNKNOWN"
    j_box = ont.parse_json("put red and blue in the brown box", llm_client=_FakeClient(), model="gpt-6-luna")
    assert j_box.matched is True and j_box.canonical_type == "PLACE_INSIDE" and j_box.ordered_objects == ["red_cube", "blue_cube"]


def test_hybrid_template_and_vision_params():
    spec = TaskSpec(raw_task="box", canonical_type="PLACE_INSIDE", ordered_objects=["red_cube", "blue_cube", "green_cube"], target_container="brown_box", matched=True)
    plan = ProgPrompt.synthesize_template(spec)
    assert plan is not None and 'get_object_position("brown_box")' in plan and plan.endswith("home()")
    assert ProgPrompt.synthesize_template(TaskSpec(raw_task="x", canonical_type="UNKNOWN", matched=False)) is None

    loc_def = VisionLocator(camera=None, object_dimensions={})
    assert loc_def.lateral_ray_coeff == 0.82 and loc_def.min_top_points == 24
    loc_cal = VisionLocator(camera=None, object_dimensions={}, lateral_ray_coeff=1.20, min_top_points=120)
    assert loc_cal.lateral_ray_coeff == 1.20 and loc_cal.min_top_points == 120


def test_perceived_3d_verifier_and_stats():
    spec = TaskSpec(raw_task="stack", canonical_type="STACK_ORDERED", ordered_objects=["blue_cube", "red_cube"], matched=True)
    ok_res = VLMScorer.evaluate_perceived_3d(spec, {
        "blue_cube": {"position": [0.15, 0.0, 0.445]},
        "red_cube": {"position": [0.16, 0.01, 0.495]},
    })
    assert ok_res["success"] is True and ok_res["failure_code"] == "None"
    bad_res = VLMScorer.evaluate_perceived_3d(spec, {
        "blue_cube": {"position": [0.15, 0.0, 0.445]},
        "red_cube": {"position": [0.22, 0.0, 0.495]},
    })
    assert bad_res["success"] is False and bad_res["failure_code"] == "F_XY_ALIGN"

    ci = scene_clustered_bootstrap_ci([[100.0, 100.0], [0.0, 0.0], [100.0, 0.0]], n_boot=500, seed=42)
    assert 0.0 <= ci["ci95"][0] <= ci["estimate"] <= ci["ci95"][1] <= 100.0
    mc = mcnemar_exact([1, 1, 1, 1, 1, 1, 1, 1, 0, 0], [0, 0, 0, 0, 0, 0, 0, 0, 0, 0])
    assert mc["b_only_a"] == 8 and mc["c_only_b"] == 0 and mc["p_value"] < 0.01


if __name__ == "__main__":
    for fn in (
        test_ast_and_runtime_safety,
        test_ontology_failsafe_and_json_parser,
        test_hybrid_template_and_vision_params,
        test_perceived_3d_verifier_and_stats,
    ):
        fn()
        print("PASS:", fn.__name__)
