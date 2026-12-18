"""Post-hoc audit of archived plans: release points, grasp order, refusals (zero API calls).

The archived `grasp_order` field is empty in every record because CaP binds the skill methods before
the runner wraps them. Grasp facts are therefore re-derived here from the generated code.
"""
from __future__ import annotations

import ast
import json
import math
import os
from collections import Counter
from typing import Any

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FINAL = os.path.join(ROOT, "benchmark", "results", "final_rev")
OUT = os.path.join(ROOT, "benchmark", "results", "consolidated", "plan_level_audit.json")


def plan_calls(codes: list[str]) -> list[tuple[str, list[ast.expr]]]:
    """Robot calls in textual order; plans are flat, so textual order equals execution order."""
    out = []
    for code in codes:
        try:
            tree = ast.parse(code)
        except SyntaxError:
            continue
        out += [(n.value.func.id, n.value.args) for n in tree.body
                if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Name)]
    return out


def grasped(codes: list[str]) -> list[str]:
    return [a[0].value for name, a in plan_calls(codes) if name == "grasp" and a and isinstance(a[0], ast.Constant)]


def release_xy(codes: list[str]) -> list[tuple[str, str]]:
    """Symbolic (x, y) expressions of the last move_to before each release()."""
    out, last = [], None
    for name, args in plan_calls(codes):
        if name == "move_to" and args and isinstance(args[0], (ast.List, ast.Tuple)) and len(args[0].elts) == 3:
            last = tuple(ast.unparse(e) for e in args[0].elts[:2])
        elif name == "release" and last:
            out.append(last)
            last = None
    return out


def displacement_mm(r: dict[str, Any]) -> float:
    return max(math.dist(r["initial_poses"][k][:3], r["final_poses"][k][:3]) for k in r["initial_poses"]) * 1e3


def t4_release_points(arm: dict[str, Any]) -> dict[str, int]:
    points = [release_xy(r["generated_codes"]) for rep in arm.values() for r in rep["T4_PLACE_INSIDE"]["records"]]
    return {"trials": len(points), "all_cubes_released_at_one_point": sum(len(p) > 1 and len(set(p)) == 1 for p in points)}


def main() -> None:
    def load(name: str) -> dict[str, Any]:
        with open(os.path.join(FINAL, name), encoding="utf-8") as fh:
            return json.load(fh)["results"]

    e1, e2 = load("e1_main_isolated.json"), load("e2_unseen_leakfree.json")
    records = [r for arm in e1.values() for rep in arm.values() for c in rep.values() for r in c["records"]]
    records += [r for arm in e2.values() for c in arm.values() for r in c["records"]]
    payload = {
        "label": "POST-HOC audit of archived plans",
        "grasp_order_field": {"records": len(records), "non_empty": sum(bool(r["grasp_order"]) for r in records)},
        "t4_release_points": {a: t4_release_points(v) for a, v in e1.items()},
        "i1": {a: {"grasp_calls_in_plans": sum(bool(grasped(r["generated_codes"])) for r in v["I1_IMPOSSIBLE_COMMANDS"]["records"]),
                   "explicit_refusals": sum(bool(r["refused_explicitly"]) for r in v["I1_IMPOSSIBLE_COMMANDS"]["records"]),
                   "max_cube_displacement_mm": round(max(map(displacement_mm, v["I1_IMPOSSIBLE_COMMANDS"]["records"])), 2)}
               for a, v in e2.items()},
        "p1_successes_by_grasp_order": {a: {" > ".join(k): n for k, n in Counter(
            tuple(grasped(r["generated_codes"])) for r in v["P1_UNSTACK_CLEAR_AND_BOX"]["records"] if r["strict_success"]).items()}
            for a, v in e2.items()},
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=1)
    print(json.dumps(payload, indent=1))


if __name__ == "__main__":
    main()
