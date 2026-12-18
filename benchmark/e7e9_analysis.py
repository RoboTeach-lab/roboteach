"""Analysis of E7, E8 and E9, written and tested on synthetic records before any result exists.

Families (Holm within each): E7 m=2, E8 m=2, E9-E1 m=4, E9-E2 m=3 (command-clustered).
Every family is computed on all scenes (primary) and again on the scenes that passed the outcome-blind
geometry audit, with scene weights and with equal task weights. All other contrasts are descriptive.
Wall contact is reported beside success, never merged into it.
"""
from __future__ import annotations

import json
import os
import sys
from typing import Any

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from benchmark import consolidated_reanalysis as C  # noqa: E402
from benchmark import e7e9_protocol as P  # noqa: E402
from benchmark.final_rev_analysis import extract_scene_matrix  # noqa: E402

Arm = dict[str, Any]
E9_E1_PAIRS = (("control_c_handbook", "four_cameras_lift_01"), ("control_d_fewshot", "four_cameras_00"),
               ("hybrid_json_leakfree", "four_cameras_lift_01"), ("hybrid_json_leakfree", "control_c_handbook"))


def compare(pairs: dict[str, tuple[Arm, Arm]], tasks: list[str] | None = None) -> dict[str, Any]:
    mats = {k: (extract_scene_matrix(a, tasks=tasks), extract_scene_matrix(b, tasks=tasks)) for k, (a, b) in pairs.items()}
    out = {k: C.contrast(*m) for k, m in mats.items()}
    holm = C.holm_exact({k: v["p_exact"] for k, v in out.items()})
    return {k: {**v, "p_holm": holm[k], "equal_task_weight": C.equal_task_weight(*mats[k])} for k, v in out.items()}


def both_scene_sets(pairs: dict[str, tuple[Arm, Arm]], tasks: list[str] | None = None) -> dict[str, Any]:
    bad = C.invalid_scenes("E1")
    valid = {k: (C.valid_arm(a, bad), C.valid_arm(b, bad)) for k, (a, b) in pairs.items()}
    return {"family": compare(pairs, tasks), "family_valid_scenes": compare(valid, tasks)}


def prompt_parity(new: Arm, old: Arm, expected) -> dict[str, int]:
    """First planning prompt of each new trial against the archived prompt of the same scene after `expected`."""
    ref = {(t, r["seed"]): r for t, c in old[min(old)].items() for r in c["records"]}
    total = same = same_start = 0
    for tasks in new.values():
        for t, cell in tasks.items():
            for r in cell["records"]:
                if (t, r["seed"]) not in ref:
                    continue
                o = ref[(t, r["seed"])]
                total += 1
                same += [m["content"] for m in r["llm_call_logs"][0]["messages"]] == [expected(m["content"]) for m in o["llm_call_logs"][0]["messages"]]
                same_start += r["initial_poses"] == o["initial_poses"]
    return {"trials": total, "prompt_as_expected": same, "start_poses_equal_archive": same_start}


def add_neutral_examples(text: str) -> str:
    marker = "\n\nOBJECT COLOR ALIASES:"
    return text.replace(marker, "\n\nTASK SUCCESS CONDITIONS (checked after execution):\n" + P.NEUTRAL_FEWSHOT + marker)


def analyze_e7(neutral: Arm, archived: dict[str, Arm], drift: Arm | None = None) -> dict[str, Any]:
    reference = archived["four_cameras_lift_01"]
    out = {
        **both_scene_sets({"neutral_vs_lift_01": (neutral, reference), "handbook_vs_neutral": (archived["control_c_handbook"], neutral)}),
        "wall_contacts": C.wall_contacts({"neutral": neutral}),
        "usage": usage([c for rep in neutral.values() for c in rep.values()]),
        "parity": prompt_parity(neutral, reference, add_neutral_examples),
    }
    if drift:
        out["drift_descriptive"] = {rep: compare({"drift": (drift, {"rep1": reference[rep]})})["drift"] for rep in ("rep1", "rep2", "rep3")}
        out["drift_parity"] = prompt_parity(drift, reference, str)
    return out


def analyze_e8(deleted: Arm, original: Arm, with_advice: Arm, deleted_lift: Arm | None = None, original_lift: Arm | None = None) -> dict[str, Any]:
    """Splits the archived +38.89 pp into clause removal and the added wall-clearance advice."""
    contacts = C.wall_contacts({"original": original, "clause_deleted": deleted, "advice_added": with_advice, **({"clause_deleted_lift": deleted_lift} if deleted_lift else {})})
    out = {
        **both_scene_sets({"removal_only": (deleted, original), "advice_given_removal": (with_advice, deleted)}, tasks=[C.T6]),
        "wall_contacts": {k: v[C.T6] for k, v in contacts.items()},
        "usage": usage([c for rep in deleted.values() for c in rep.values()]),
        "parity": prompt_parity(deleted, original, lambda text: text.replace(P.RESTRICTIVE_CLAUSE, "")),
    }
    if deleted_lift and original_lift:
        out["lift_on_descriptive"] = compare({"removal_only_lift_on": (deleted_lift, original_lift)}, tasks=[C.T6])["removal_only_lift_on"]
    return out


def usage(cells: list[dict[str, Any]]) -> dict[str, float]:
    recs = [r for c in cells for r in c["records"]]
    n = len(recs)
    return {"trials": n, "tokens_per_trial": round(sum(r["prompt_tokens"] + r["completion_tokens"] for r in recs) / n, 1),
            "api_s_per_trial": round(sum(r["planning_api_s"] for r in recs) / n, 3),
            "missing_trials": sum(bool(r["llm_call_logs"] and r["llm_call_logs"][-1].get("no_response")) for r in recs),
            "reasoning_tokens": sum(r["reasoning_tokens"] for r in recs),
            "ast_rejected_trials": sum(bool(r.get("ast_rejected")) for r in recs),
            "runtime_error_trials": sum(bool(r.get("runtime_errors")) for r in recs),
            "empty_plan_trials": sum(bool(r.get("empty_plans")) for r in recs)}


def routing(hybrid_e1: Arm, hybrid_e2: dict[str, Any], rule: Arm) -> dict[str, Any]:
    """Router correctness against execution success; E1 truth is the family parsed by the rule planner."""
    truth = {t: c["records"][0]["parsed_family"] for t, c in rule["rep1"].items()}
    rows = [("E1 known tasks", r["parsed_family"] == truth[t], bool(r["strict_success"]))
            for rep in hybrid_e1.values() for t, c in rep.items() for r in c["records"]]
    rows += [(f, bool(r["router_correct"]), bool(r.get("strict_success"))) for f, c in hybrid_e2.items() for r in c["records"]]
    out = {}
    for group in dict.fromkeys(g for g, _, _ in rows):
        sub = [(ok, won) for g, ok, won in rows if g == group]
        out[group] = {"trials": len(sub), "routed_correctly": sum(ok for ok, _ in sub),
                      "success_when_routed_correctly": sum(won for ok, won in sub if ok), "success_when_misrouted": sum(won for ok, won in sub if not ok)}
    return out


def e2_family(e2: dict[str, Any]) -> dict[str, Any]:
    recs = C.e2_records({"results": e2})
    pairs = {f"{a}_vs_{b}": C.e2_contrast(recs, a, b, C.FEASIBLE_UNSEEN) for a, b in C.E2_PAIRS}
    holm = C.holm_exact({k: v["command_signflip_p"] for k, v in pairs.items()})
    return {k: {**v, "p_holm_command": holm[k]} for k, v in pairs.items()}


def analyze_e9(e1: dict[str, Arm], e2: dict[str, Any], archived: dict[str, Arm]) -> dict[str, Any]:
    use = {a: usage([c for rep in reps.values() for c in rep.values()]) for a, reps in e1.items()}
    bad = C.invalid_scenes("E2")
    hybrid = use["hybrid_json_leakfree"]["tokens_per_trial"]
    scenes = both_scene_sets({f"{a}_vs_{b}": (e1[a], e1[b]) for a, b in E9_E1_PAIRS})
    return {
        "e1_family": scenes["family"], "e1_family_valid_scenes": scenes["family_valid_scenes"],
        "e1_success_by_task": {a: {t: f"{sum(bool(r['strict_success']) for r in c['records'])}/{len(c['records'])}" for t, c in reps["rep1"].items()} for a, reps in e1.items()},
        "e1_usage": use, "e1_wall_contacts": C.wall_contacts(e1),
        "e1_parity": {a: prompt_parity(reps, archived[a], str) for a, reps in e1.items()},
        "hybrid_relative_token_saving_pct": {a: round(100 * (1 - hybrid / use[a]["tokens_per_trial"]), 1)
                                             for a in ("control_c_handbook", "four_cameras_lift_01")},
        "e2_family_command_clustered": e2_family(e2),
        "e2_family_valid_scenes": e2_family({arm: C.valid_cells(fams, bad) for arm, fams in e2.items()}),
        "e2_success_by_family": {a: {f: f"{sum(bool(r.get('strict_success')) for r in c['records'])}/{len(c['records'])}" for f, c in fams.items()
                                     if c["records"][0]["feasible"]} for a, fams in e2.items()},
        "e2_usage": {a: usage(list(fams.values())) for a, fams in e2.items()},
        "e2_a1_i1": C.a1_sensitivity({"results": e2}),
        "routing": routing(e1["hybrid_json_leakfree"], e2["hybrid_json"], archived["rule_planner"]),
    }


def _read(path: str) -> dict[str, Any] | None:
    full = os.path.join(P.OUT_DIR, path)
    if not os.path.exists(full):
        return None
    with open(full, encoding="utf-8") as fh:
        return json.load(fh)["results"]


def main() -> None:
    arch = C.load("e1_main_isolated.json")["results"]
    e7, drift = _read("e7_neutral_fewshot.json"), _read("e7_drift_check.json")
    e8, e8_lift = _read("e8_clause_deleted.json"), _read("e8_clause_deleted_lift.json")
    q1, q2 = _read("e9_qwen_e1.json"), _read("e9_qwen_e2/e2_unseen_leakfree.json")
    out: dict[str, Any] = {}
    if e7:
        out["e7"] = analyze_e7(e7["neutral_fewshot_lift_01"], arch, drift and drift["drift_four_cameras_lift_01"])
    if e8:
        out["e8"] = analyze_e8(e8["obstacle_clause_deleted_no_lift"], arch["roboteach_default_no_lift_10"],
                               C.load("e1_obstacle_decouple.json")["results"]["obstacle_unrestricted_no_lift"],
                               e8_lift and e8_lift["obstacle_clause_deleted_lift"], arch["roboteach_default_11"])
    if q1 and q2:
        out["e9"] = analyze_e9(q1, q2, arch)
    if not out:
        raise SystemExit("No E7-E9 results exist; the experiments have not been run.")
    with open(os.path.join(P.OUT_DIR, "analysis.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
