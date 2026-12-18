"""Pre-execution definitions for E7, E8 and E9: prompts, conditions, decision rules, cost model.

Written after the v1.0.0 results were known and before any E7-E9 call. Importing or running this
module makes no API call; `python benchmark/e7e9_protocol.py` prints hashes and the cost estimate.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from typing import Any

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from benchmark.r3_controls_and_torque import CONTROL_C_HANDBOOK, CONTROL_D_FEWSHOT  # noqa: E402

FINAL_DIR = os.path.join(ROOT, "benchmark", "results", "final_rev")
OUT_DIR = os.path.join(ROOT, "benchmark", "results", "e7e9")

# E7: four syntax-only examples. No stack, row, diagonal, container or wall example, no two objects
# released at one point, and none of the metric constants used by the recipes or the handbook.
NEUTRAL_FEWSHOT = """FEW-SHOT PYTHON EXAMPLES (showing primitive API patterns; adapt to the actual user command and workspace objects):
# Example 1: Shift object_a 4 cm toward the robot base
pa = get_object_position("object_a")
grasp("object_a")
move_to([pa[0] - 0.040, pa[1], pa[2]])
release()
home()

# Example 2: Carry object_b to a given free table coordinate
grasp("object_b")
move_to([0.120, -0.180, 0.460])
release()
home()

# Example 3: Pick up object_c, raise it, and put it back where it was
pc = get_object_position("object_c")
grasp("object_c")
move_to([pc[0], pc[1], pc[2] + 0.120])
move_to([pc[0], pc[1], pc[2]])
release()
home()

# Example 4: Shift object_d 3 cm to the left, then object_e 3 cm to the right
pd = get_object_position("object_d")
pe = get_object_position("object_e")
grasp("object_d")
move_to([pd[0], pd[1] + 0.030, pd[2]])
release()
grasp("object_e")
move_to([pe[0], pe[1] - 0.030, pe[2]])
release()
home()"""

# E8: the only edit is the deletion of this clause from the frozen T6 prompt.
RESTRICTIVE_CLAUSE = " directly without intermediate lower Z moves"

LLM_BASE = dict(planner="llm", use_lateral_views=True, use_ontology=False, use_checkpoints=False)
PACKAGE = dict(planner="llm", use_lateral_views=True, use_ontology=True, use_checkpoints=True)
HYBRID = dict(planner="hybrid_json", use_lateral_views=True, use_ontology=True, use_checkpoints=True, auto_safe_lift=True)

E7_ARMS = {"neutral_fewshot_lift_01": dict(LLM_BASE, auto_safe_lift=True, success_conditions=NEUTRAL_FEWSHOT)}
E7_DRIFT_ARMS = {"drift_four_cameras_lift_01": dict(LLM_BASE, auto_safe_lift=True)}
E8_ARMS = {"obstacle_clause_deleted_no_lift": dict(PACKAGE, auto_safe_lift=False)}
E8_LIFT_ARMS = {"obstacle_clause_deleted_lift": dict(PACKAGE, auto_safe_lift=True)}
E9_E1_ARMS = {
    "four_cameras_00": dict(LLM_BASE, auto_safe_lift=False),
    "four_cameras_lift_01": dict(LLM_BASE, auto_safe_lift=True),
    "control_c_handbook": dict(LLM_BASE, auto_safe_lift=True, success_conditions=CONTROL_C_HANDBOOK),
    "control_d_fewshot": dict(LLM_BASE, auto_safe_lift=False, success_conditions=CONTROL_D_FEWSHOT),
    "hybrid_json_leakfree": HYBRID,
}
E9_E2_ARMS = ("direct_llm", "control_c_handbook", "hybrid_json")

E9_MODEL: dict[str, Any] = {
    "id": "qwen/qwen3.8-27b", "weights": "Qwen/Qwen3.8-27B", "weights_revision": "37561816e66b5b9153b1b64c10968c18c1e6f4a0",
    "license": "apache-2.0", "base_url": "https://openrouter.ai/api/v1", "api_key_env": "OPENROUTER_API_KEY",
    "provider": "Crusoe", "quantization": "bf16", "temperature": 0.0, "seed": 2026, "reasoning_effort": "none",
    "usd_in_per_m": 0.25, "usd_cached_in_per_m": 0.15, "usd_out_per_m": 2.00, "price_checked": "2026-12-18",
}
# Hard caps in USD, enforced by ledgers separate from the archived one; pilots share them. Sum: 3.60.
CAPS = {"e7": 0.50, "e8": 0.10, "e9": 3.00}

# The runner refuses to spend money unless all of these are committed, pushed and unmodified.
FROZEN_FILES = (
    "docs/revision/FINAL_ADDITIONAL_EXPERIMENT_PROTOCOL.md", "benchmark/e7e9_protocol.py", "benchmark/e7e9_runner.py",
    "benchmark/e7e9_analysis.py", "benchmark/consolidated_reanalysis.py", "benchmark/scene_geometry_audit.py",
    "benchmark/results/consolidated/scene_geometry_audit.json", "tests/test_e7e9.py", "benchmark/final_rev_runner.py",
    "benchmark/final_rev_tasks.py", "benchmark/budget_guard.py", "planner/progprompt.py", "planner/openai_client.py",
    "calibration/ontology.py", "simulation/env.py", "evaluation/strict_oracle.py",
)


def sha16(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _usage(cells: list[dict[str, Any]]) -> tuple[int, int, int, int]:
    calls = [c for cell in cells for r in cell["records"] for c in r["llm_call_logs"]]
    return (len(calls), sum(c["prompt_tokens"] for c in calls), sum(c["completion_tokens"] for c in calls),
            sum(c["reasoning_tokens"] for c in calls))


def _load(name: str) -> dict[str, Any]:
    with open(os.path.join(FINAL_DIR, name), encoding="utf-8") as fh:
        return json.load(fh)["results"]


def cost_estimate() -> dict[str, dict[str, float]]:
    """Expected cost from archived token counts; the Qwen figure adds 30 % for a different tokenizer."""
    e1, e2 = _load("e1_main_isolated.json"), _load("e2_unseen_leakfree.json")
    luna = lambda i, o: i / 1e6 * 0.10 + o / 1e6 * 0.50  # noqa: E731
    all_reps = lambda arm, task=None: [c for rep in e1[arm].values() for t, c in rep.items() if task in (None, t)]  # noqa: E731
    out: dict[str, dict[str, float]] = {}

    def row(name: str, trials: int, calls: int, tin: float, tout: float, usd: float) -> None:
        out[name] = {"trials": trials, "calls": calls, "input_tokens": round(tin), "output_tokens": round(tout), "usd": round(usd, 4)}

    d_calls, d_in, d_out, _ = _usage(all_reps("control_d_fewshot"))
    _, _, base_out, _ = _usage(all_reps("four_cameras_lift_01"))
    row("E7 neutral few-shot", 540, d_calls, d_in, max(d_out, base_out), luna(d_in, max(d_out, base_out)))
    c, i, o, _ = _usage(list(e1["four_cameras_lift_01"]["rep2"].values()))
    row("E7 drift check (optional, 1 rep)", 180, c, i, o, luna(i, o))
    c, i, o, _ = _usage(all_reps("roboteach_default_no_lift_10", "T6_OBSTACLE_CLEARANCE"))
    row("E8 lift OFF", 90, c, i, o, luna(i, o))
    c, i, o, _ = _usage(all_reps("roboteach_default_11", "T6_OBSTACLE_CLEARANCE"))
    row("E8 lift ON (optional)", 90, c, i, o, luna(i, o))
    cells = [c for a in E9_E1_ARMS for c in e1[a]["rep2"].values()] + [c for a in E9_E2_ARMS for c in e2[a].values()]
    c, i, o, r = _usage(cells)
    qin, qout = 1.3 * i, 1.3 * (o - r)  # thinking is disabled in E9
    price = lambda a, b: a / 1e6 * E9_MODEL["usd_in_per_m"] + b / 1e6 * E9_MODEL["usd_out_per_m"]  # noqa: E731
    row("E9 Qwen3.8-27B", 1278, c, qin, qout, price(qin, qout))
    row("E9 same tokens if thinking cannot be disabled", 1278, c, qin, 1.3 * o, price(qin, 1.3 * o))
    return out


if __name__ == "__main__":
    print(json.dumps({"neutral_fewshot_sha256": sha16(NEUTRAL_FEWSHOT), "caps_usd": CAPS, "estimate": cost_estimate()}, indent=1))
