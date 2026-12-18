"""POST-HOC SIMULATOR SENSITIVITY ANALYSIS: the same inferences from archived and from replayed outcomes.

Reads the archived records (default pair order) and the open-plan replay of pair_order_replay.py (sorted pair
order). Both columns are computed by the same functions. The question is whether a conclusion about a
difference between conditions survives; neither setting is treated as the correct one.

A replayed trial that would need a new planning call has no outcome. Its scene is removed from every
condition and from both columns, and `unreplayed_bounds` repeats the contrasts with these outcomes set
against and in favour of the first condition.
"""
from __future__ import annotations

import json
import os
import sys
from collections import Counter
from typing import Any

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from benchmark import consolidated_reanalysis as C  # noqa: E402
from benchmark import e7e9_analysis as E  # noqa: E402
from benchmark import pair_order_replay as R  # noqa: E402
from benchmark.final_rev_analysis import extract_scene_matrix as matrix  # noqa: E402
from benchmark.t1_failure_diagnosis import links, stack_ok  # noqa: E402
from evaluation.stats import mcnemar_exact  # noqa: E402

Arm = dict[str, Any]
OUT = os.path.join(R.OUT_DIR, "analysis.json")
T1, BOX_TASK = "T1_STACK_ORDERED", "T4_PLACE_INSIDE"


def records(arm: Arm):
    return ((t, r) for rep in arm.values() for t, cell in rep.items() for r in cell["records"])


def unreplayed(arms: dict[str, Arm]) -> dict[str, set[int]]:
    out: dict[str, set[int]] = {}
    for arm in arms.values():
        for t, r in records(arm):
            if r.get("needs_new_llm_call"):
                out.setdefault(t, set()).add(r["seed"])
    return out


def filled(arm: Arm, success: bool) -> Arm:
    """The arm with every unreplayed outcome set to `success`."""
    return {rep: {t: {"records": [{**r, "strict_success": success, "precondition_ok": True} if r.get("needs_new_llm_call") else r for r in c["records"]]}
                  for t, c in tasks.items()} for rep, tasks in arm.items()}


def t1_outcome(rec: dict[str, Any]) -> str:
    """First rule of the stacking criterion that the final poses break."""
    if rec["strict_success"]:
        return "success"
    rows = links(rec["final_poses"])
    if any(r["dz_mm"] < 36.0 for r in rows):
        return "not_stacked"
    if stack_ok(rows, tilt=float("inf")):
        return "tilted" if not stack_ok(rows) else "stacked_but_plan_failed"
    return "offset"


def success_by_task(arms: dict[str, Arm], field: str = "strict_success") -> dict[str, dict[str, str]]:
    out = {}
    for name, arm in arms.items():
        wins, total = Counter(), Counter()
        for t, r in records(arm):
            wins[t] += bool(r[field])
            total[t] += 1
        out[name] = {**{t: f"{wins[t]}/{total[t]}" for t in total}, "all": f"{sum(wins.values())}/{sum(total.values())}"}
    return out


def ranking(table: dict[str, dict[str, str]]) -> list[str]:
    share = {a: int(row["all"].split("/")[0]) / int(row["all"].split("/")[1]) for a, row in table.items()}
    return sorted(share, key=share.get, reverse=True)


def e1_block(e1: dict[str, Arm], obs: dict[str, Arm], e7: Arm, e8: Arm) -> dict[str, Any]:
    """All E1-type inferences of the paper for one pair-order setting."""
    cells = tuple(matrix(e1[a]) for a in C.FACTORIAL_ARMS)
    alt = (cells[0], cells[1], C.replace_t6(cells[2], matrix(obs["obstacle_unrestricted_no_lift"])),
           C.replace_t6(cells[3], matrix(obs["obstacle_unrestricted_lift"])))
    table = success_by_task({**e1, "neutral_fewshot_lift_01": e7})
    return {
        "success_by_task": table, "ranking": ranking(table), "family1": C.family1(e1),
        "factorial": {"frozen_prompt": C.factorial(cells), "alternative_t6_prompt": C.factorial(alt)},
        "e7": E.compare({"neutral_vs_lift_01": (e7, e1["four_cameras_lift_01"]), "handbook_vs_neutral": (e1["control_c_handbook"], e7)}),
        "e8": E.compare({"removal_only": (e8, e1["roboteach_default_no_lift_10"]), "advice_given_removal": (obs["obstacle_unrestricted_no_lift"], e8)}, tasks=[C.T6]),
        "wall_contacts": C.wall_contacts({**e1, **obs, "neutral_fewshot_lift_01": e7, "obstacle_clause_deleted_no_lift": e8}),
        "box_centre_only_success": {a: row[BOX_TASK] for a, row in success_by_task(e1, "legacy_success").items()},
        "t1_outcomes": {a: dict(Counter(t1_outcome(r) for t, r in records(arm) if t == T1)) for a, arm in {**e1, "neutral_fewshot_lift_01": e7}.items()},
        "hybrid_vs_rule_identity": C.hybrid_vs_rule_identity(e1["hybrid_json_leakfree"], e1["rule_planner"]),
    }


def e9_block(arms: dict[str, Arm]) -> dict[str, Any]:
    table = success_by_task(arms)
    return {"success_by_task": table, "ranking": ranking(table), "wall_contacts": C.wall_contacts(arms),
            "family": E.compare({f"{a}_vs_{b}": (arms[a], arms[b]) for a, b in E.E9_E1_PAIRS})}


def e2_block(cells: dict[str, Any]) -> dict[str, Any]:
    feasible = {a: {f: c for f, c in fams.items() if f in C.FEASIBLE_UNSEEN} for a, fams in cells.items()}
    return {"success_by_family": {a: {f: f"{sum(bool(r['strict_success']) for r in c['records'])}/{len(c['records'])}" for f, c in fams.items()}
                                  for a, fams in feasible.items()}, "family_command_clustered": E.e2_family(feasible)}


def changes(old: dict[str, Any], new: dict[str, Any]) -> dict[str, int]:
    """Trial-level agreement between the archive and the replay; arguments are {condition: {task: cell}} maps."""
    n = Counter()
    for arm, cells in new.items():
        for t, cell in cells.items():
            for a, b in zip(old[arm][t]["records"], cell["records"]):
                n["trials"] += 1
                if b.get("needs_new_llm_call"):
                    n["needs_new_llm_call"] += 1
                    continue
                n["failure_to_success"] += (not a.get("strict_success")) and bool(b.get("strict_success"))
                n["success_to_failure"] += bool(a.get("strict_success")) and not b.get("strict_success")
                n["prompts_compared"] += len(b["prompts"])
                n["prompts_identical"] += sum(c["identical"] for c in b["prompts"])
                n["prompts_with_other_words"] += sum(c["max_number_diff"] is None for c in b["prompts"])
                n["trials_with_changed_prompt"] += any(not c["identical"] for c in b["prompts"])
    diffs = [c["max_number_diff"] or 0.0 for cells in new.values() for cell in cells.values() for r in cell["records"] for c in r["prompts"]]
    return {**n, "max_number_diff_in_prompt": max(diffs, default=0.0)}


def flat(arms: dict[str, Arm]) -> dict[str, Any]:
    return {f"{a}|{rep}": cells for a, reps in arms.items() for rep, cells in reps.items()}


def both(fn, *pairs, kind: str) -> dict[str, Any]:
    """fn on (archive, replay) after removing unreplayed scenes, and again on the geometrically valid scenes."""
    missing: dict[str, set[int]] = {}
    for _, new, _ in pairs:
        for t, seeds in (unreplayed({"x": {"r": c} for c in new.values()} if kind == "E2" else new)).items():
            missing.setdefault(t, set()).update(seeds)
    if kind == "E2":
        for cells in pairs[0][1].values():
            for f, cell in cells.items():
                missing.setdefault(f, set()).update(r["seed"] for r in cell["records"] if r.get("needs_new_llm_call"))
    bad = {t: C.invalid_scenes(kind).get(t, set()) | missing.get(t, set()) for t in {*C.invalid_scenes(kind), *missing}}

    def run(side: int, drop: dict[str, set[int]]) -> dict[str, Any]:
        cut = C.valid_cells if kind == "E2" else C.valid_arm
        args = [{a: cut(arm, drop) for a, arm in p[side].items()} for p in pairs]
        return fn(*[v if p[2] is None else v[p[2]] for v, p in zip(args, pairs)])

    return {"unreplayed_scenes": sorted((t, s) for t, v in missing.items() for s in v),
            "default": run(0, missing), "sorted": run(1, missing),
            "default_valid_scenes": run(0, bad), "sorted_valid_scenes": run(1, bad)}


def bounds(arms: dict[str, Arm], pairs) -> dict[str, Any]:
    """Contrasts with the unreplayed outcomes set against and in favour of the first condition."""
    return {f"{a}_vs_{b}": {name: {k: c[k] for k in ("a", "b", "diff_pp", "p_exact")} for name, c in (
        ("against", C.contrast(matrix(filled(arms[a], False)), matrix(filled(arms[b], True)))),
        ("in_favour", C.contrast(matrix(filled(arms[a], True)), matrix(filled(arms[b], False)))))} for a, b in pairs}


def with_seeds(old: Any, new: Any) -> Any:
    """Copies the archived seed into replay records, because an unreplayed trial has no record of its own."""
    if "records" in new:
        return {**new, "records": [{**n, "seed": o["seed"]} for o, n in zip(old["records"], new["records"], strict=True)]}
    return {k: with_seeds(old[k], v) for k, v in new.items()}


def scenes_with_changed_prompt(arms: dict[str, Arm], limit: float = 0.0015) -> dict[str, set[int]]:
    """Scenes in which some condition would have sent a coordinate that differs by more than 1 mm, the last printed digit."""
    out: dict[str, set[int]] = {}
    for arm in arms.values():
        for t, r in records(arm):
            if any(c["max_number_diff"] is None or c["max_number_diff"] > limit for c in r["prompts"]):
                out.setdefault(t, set()).add(r["seed"])
    return out


def e1_unchanged_prompts(old: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    """The E1 and E7 contrasts without the scenes whose prompt text changed under the sorted setting."""
    drop = scenes_with_changed_prompt({**new["e1"], **new["e7"]})

    def run(src: dict[str, Any]) -> dict[str, Any]:
        e1, e7 = ({a: C.valid_arm(arm, drop) for a, arm in src[k].items()} for k in ("e1", "e7"))
        neutral = e7["neutral_fewshot_lift_01"]
        return {"family1": C.family1(e1), "e7": E.compare({"neutral_vs_lift_01": (neutral, e1["four_cameras_lift_01"]), "handbook_vs_neutral": (e1["control_c_handbook"], neutral)})}

    return {"dropped_scenes": {t: sorted(v) for t, v in sorted(drop.items())}, "default": run(old), "sorted": run(new)}


def e3_block(trials: list[dict[str, Any]]) -> dict[str, Any]:
    """Success by task and paired four-camera contrasts of the deterministic E3 conditions."""
    by_mode = {m: {(t["task"], t["seed"]): bool(t["strict_success"]) for t in trials if t["mode"] == m} for m in R.E3_MODES}
    tasks = list(dict.fromkeys(t["task"] for t in trials))
    table = {m: {**{t: f"{sum(v for k, v in x.items() if k[0] == t)}/{sum(k[0] == t for k in x)}" for t in tasks}, "all": f"{sum(x.values())}/{len(x)}"} for m, x in by_mode.items()}
    four, pairs = by_mode["4cam_3d_withcache"], {}
    for m in R.E3_MODES[:-1]:
        b, c = (sum(x[k] and not y[k] for k in four) for x, y in ((four, by_mode[m]), (by_mode[m], four)))
        pairs[f"4cam_vs_{m}"] = {"diff_pp": 100 * (b - c) / len(four), "b": b, "c": c, "mcnemar_p": mcnemar_exact([four[k] for k in four], [by_mode[m][k] for k in four])["p_value"]}
    return {"success_by_task": table, "contrasts": pairs}


def e3_archive() -> list[dict[str, Any]]:
    with open(os.path.join(R.RES, "final_rev", "t0_camera_occlusion_study.json"), encoding="utf-8") as fh:
        data = json.load(fh)["dynamic_execution"]
    return [{"mode": m, "task": t, **r} for m in R.E3_MODES for t, cell in data[m]["per_task"].items() for r in cell["records"]]


def replayed(source: str) -> dict[str, Any]:
    with open(os.path.join(R.OUT_DIR, f"{source}.json"), encoding="utf-8") as fh:
        return json.load(fh)["results"]


def main() -> None:
    old = {s: R.load(rel) for s, rel in {**{k: v[0] for k, v in R.E1_SOURCES.items()}, **R.E2_SOURCES}.items()}
    new = {s: with_seeds(old[s], replayed(s)) for s in old}
    with open(os.path.join(R.OUT_DIR, "e3.json"), encoding="utf-8") as fh:
        sorted_e3 = json.load(fh)["trials"]
    pair = lambda s, arm=None: (old[s], new[s], arm)  # noqa: E731
    out = {
        "label": "POST-HOC SIMULATOR SENSITIVITY ANALYSIS: recorded plans replayed with deterministicOverlappingPairs=1; not a new end-to-end experiment",
        "trial_changes": {s: changes(old[s], new[s]) if s in R.E2_SOURCES else changes(flat(old[s]), flat(new[s])) for s in old},
        "e1": both(e1_block, pair("e1"), pair("e1_obstacle"), pair("e7", "neutral_fewshot_lift_01"), pair("e8", "obstacle_clause_deleted_no_lift"), kind="E1"),
        "e1_unreplayed_bounds": bounds({a: v for a, v in new["e1"].items() if a != "rule_planner"}, [(a, b) for _, a, b in C.FAMILY1]),
        "e1_scenes_with_unchanged_prompts": e1_unchanged_prompts(old, new),
        "e2": both(e2_block, pair("e2"), kind="E2"),
        "e9_e1": both(e9_block, pair("e9_e1"), kind="E1"), "e9_e1_unreplayed_bounds": bounds(new["e9_e1"], E.E9_E1_PAIRS),
        "e9_e2": both(e2_block, pair("e9_e2"), kind="E2"),
        "e3": {"default": e3_block(e3_archive()), "sorted": e3_block(sorted_e3)},
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
    print("saved", OUT)


if __name__ == "__main__":
    main()
