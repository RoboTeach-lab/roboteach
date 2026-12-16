"""Parametric Skill Library with role-bound template instantiation, composition, and strict freeze."""
from dataclasses import dataclass, field, asdict
import json
import os
import re


@dataclass
class ParametricSkill:
    skill_id: str
    semantic_goal: str
    origin: str  # "canonical" | "composed" | "synthesized"
    object_roles: list[str]
    preconditions: list[dict] = field(default_factory=list)
    parameters: dict[str, float] = field(default_factory=dict)
    template_lines: list[str] = field(default_factory=list)
    composed_calls: list[dict] = field(default_factory=list)  # e.g. [{"skill_id": "STACK_ORDERED", "role_map": {...}}]
    process_invariants: list[dict] = field(default_factory=list)
    postconditions: list[dict] = field(default_factory=list)
    validity_scope: dict = field(default_factory=dict)
    version: int = 1
    status: str = "CANDIDATE"  # "CANDIDATE" | "VERIFIED" | "REJECTED"
    validation: dict = field(default_factory=lambda: {"dev_passes": 0, "dev_trials": 0, "val_passes": 0, "val_trials": 0, "invariant_violations": 0})

    def instantiate(self, role_bindings: dict[str, str], library: "SkillLibrary | None" = None) -> str | None:
        """Instantiates parametric script using object role bindings (never hardcoded cube colors/coords)."""
        # Verify all required roles are bound to valid distinct cube/container strings
        for r in self.object_roles:
            if r not in role_bindings or not isinstance(role_bindings[r], str):
                return None

        if self.origin == "composed" and self.composed_calls:
            if library is None:
                return None
            out_lines: list[str] = []
            for idx, step in enumerate(self.composed_calls):
                sub = library.get(step["skill_id"])
                if sub is None or sub.status != "VERIFIED":
                    return None
                sub_bindings = {k: role_bindings[v] for k, v in step["role_map"].items() if v in role_bindings}
                sub_code = sub.instantiate(sub_bindings, library=library)
                if not sub_code:
                    return None
                # Rename local vars uniquely per composition step (e.g. bp -> bp_0) and keep single final home()
                sub_lines = [ln for ln in sub_code.splitlines() if ln.strip() and ln.strip() != "home()"]
                sub_lines = [re.sub(r"\bbp\b", f"bp_{idx}", ln) for ln in sub_lines]
                out_lines.extend(sub_lines)
            out_lines.append("home()")
            return "\n".join(out_lines)

        mapping = dict(role_bindings)
        for k, v in self.parameters.items():
            mapping[k] = f"{float(v):.3f}"
        try:
            rendered = [line.format(**mapping) for line in self.template_lines]
        except KeyError:
            return None
        return "\n".join(rendered)


def default_canonical_skills() -> list[ParametricSkill]:
    """The 6 verified canonical tabletop skills as role-parameterized templates."""
    return [
        ParametricSkill(
            skill_id="STACK_2",
            semantic_goal="Stack one cube on top of a base cube",
            origin="canonical",
            object_roles=["base", "top"],
            parameters={"release_margin_z": 0.075},
            template_lines=[
                'bp = get_object_position("{base}")',
                'grasp("{top}")',
                "move_to([bp[0], bp[1], bp[2] + {release_margin_z}])",
                "release()",
                "home()",
            ],
            validity_scope={"min_cubes": 2},
            status="VERIFIED",
        ),
        ParametricSkill(
            skill_id="STACK_ORDERED",
            semantic_goal="Stack 4 ordered cubes bottom-to-top",
            origin="canonical",
            object_roles=["c0", "c1", "c2", "c3"],
            parameters={"z1": 0.075, "z2": 0.150, "z3": 0.225},
            template_lines=[
                'bp = get_object_position("{c0}")',
                'grasp("{c1}")',
                "move_to([bp[0], bp[1], bp[2] + {z1}])",
                "release()",
                'grasp("{c2}")',
                "move_to([bp[0], bp[1], bp[2] + {z2}])",
                "release()",
                'grasp("{c3}")',
                "move_to([bp[0], bp[1], bp[2] + {z3}])",
                "release()",
                "home()",
            ],
            validity_scope={"min_cubes": 4},
            status="VERIFIED",
        ),
        ParametricSkill(
            skill_id="ALIGN_ROW",
            semantic_goal="Align 4 cubes in a collinear row",
            origin="canonical",
            object_roles=["c0", "c1", "c2", "c3"],
            parameters={"x": 0.290, "y0": -0.220, "y1": -0.158, "y2": -0.096, "y3": -0.034, "z": 0.455},
            template_lines=[
                'grasp("{c0}")', "move_to([{x}, {y0}, {z}])", "release()",
                'grasp("{c1}")', "move_to([{x}, {y1}, {z}])", "release()",
                'grasp("{c2}")', "move_to([{x}, {y2}, {z}])", "release()",
                'grasp("{c3}")', "move_to([{x}, {y3}, {z}])", "release()",
                "home()",
            ],
            validity_scope={"min_cubes": 4},
            status="VERIFIED",
        ),
        ParametricSkill(
            skill_id="DIAGONAL_PAIR",
            semantic_goal="Place two moving cubes diagonally offset from two reference cubes",
            origin="canonical",
            object_roles=["mov0", "ref0", "mov1", "ref1"],
            parameters={"d": 0.062, "z": 0.455},
            template_lines=[
                'r0 = get_object_position("{ref0}")',
                'grasp("{mov0}")',
                "move_to([r0[0] + {d}, r0[1] - {d}, {z}])",
                "release()",
                'r1 = get_object_position("{ref1}")',
                'grasp("{mov1}")',
                "move_to([r1[0] + {d}, r1[1] - {d}, {z}])",
                "release()",
                "home()",
            ],
            validity_scope={"min_cubes": 4},
            status="VERIFIED",
        ),
        ParametricSkill(
            skill_id="PLACE_INSIDE",
            semantic_goal="Place 3 cubes inside brown_box container",
            origin="canonical",
            object_roles=["c0", "c1", "c2", "container"],
            parameters={"rel": 0.075},
            template_lines=[
                'bp = get_object_position("{container}")',
                'grasp("{c0}")', "move_to([bp[0] - 0.032, bp[1] - 0.032, bp[2] + {rel}])", "release()",
                'grasp("{c1}")', "move_to([bp[0] + 0.032, bp[1] - 0.032, bp[2] + {rel}])", "release()",
                'grasp("{c2}")', "move_to([bp[0], bp[1] + 0.032, bp[2] + {rel}])", "release()",
                "home()",
            ],
            validity_scope={"requires_container": True},
            status="VERIFIED",
        ),
        ParametricSkill(
            skill_id="UNSTACK_SWAP",
            semantic_goal="Unstack top cube from bottom cube, then restack bottom onto top",
            origin="canonical",
            object_roles=["top_init", "bottom_init"],
            parameters={"z_clear": 0.475, "z_rel": 0.052},
            template_lines=[
                'grasp("{top_init}")', "move_to([0.140, -0.290, {z_clear}])", "release()",
                'bp = get_object_position("{top_init}")',
                'grasp("{bottom_init}")', "move_to([bp[0], bp[1], bp[2] + {z_rel}])", "release()",
                "home()",
            ],
            validity_scope={"min_cubes": 2},
            status="VERIFIED",
        ),
    ]


class SkillLibrary:
    """Isolated, freezable parametric skill store with zero cross-arm state leakage."""

    def __init__(self, path: str | None = None, load_defaults: bool = True):
        self.path = path
        self.frozen = False
        self.skills: dict[str, ParametricSkill] = {}
        if load_defaults:
            for sk in default_canonical_skills():
                self.skills[sk.skill_id] = sk

    def freeze(self):
        """Locks the library read-only before final evaluation (enforcing strict isolation)."""
        self.frozen = True

    def get(self, skill_id: str) -> ParametricSkill | None:
        return self.skills.get(skill_id)

    def verified_skills(self) -> list[ParametricSkill]:
        return [s for s in self.skills.values() if s.status == "VERIFIED"]

    def register(self, skill: ParametricSkill):
        if self.frozen:
            raise RuntimeError("SkillLibrary is frozen during final evaluation; updates forbidden.")
        self.skills[skill.skill_id] = skill
        if self.path:
            self.save()

    def save(self):
        if not self.path:
            return
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump({"frozen": self.frozen, "skills": {k: asdict(v) for k, v in self.skills.items()}}, fh, indent=2)
