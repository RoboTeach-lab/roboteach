"""Post-hoc re-analysis of the archived Tier 1-Full logs (zero API calls).

Every analysis in this file was specified AFTER the v1.0.0 results were known, in response to two
external reviews. It is therefore labelled post-hoc / sensitivity throughout and never overwrites
`final_rev_analysis.json`, which stays the frozen historical analysis.

Input : benchmark/results/final_rev/*.json   (read-only)
Output: benchmark/results/consolidated/reanalysis.json

Inference notes
  * Scene differences are multiples of 1/K, so the sign-flip null distribution is enumerated exactly
    by integer convolution. A 1,000,000-draw Monte Carlo run is kept only as a cross-check.
  * The sign-flip test assumes that, under H0, the two arm labels are exchangeable within a scene
    (or within a command cluster for the clustered E2 analysis). It needs equal repetition counts.
"""
from __future__ import annotations

import json
import math
import os
import sys
from collections import defaultdict
from typing import Any

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from benchmark.final_rev_analysis import extract_scene_matrix  # noqa: E402
from evaluation.stats import mcnemar_exact  # noqa: E402

FINAL_DIR = os.path.join(ROOT, "benchmark", "results", "final_rev")
OUT_DIR = os.path.join(ROOT, "benchmark", "results", "consolidated")
OUT_PATH = os.path.join(OUT_DIR, "reanalysis.json")

SEED = 2026
B_BOOT = 20_000
B_MC = 1_000_000
TOST_MARGINS_PP = (2.0, 3.0, 5.0)
T5, T6 = "T5_UNSTACK_SWAP", "T6_OBSTACLE_CLEARANCE"

# Same 12 pairs, in the same order, as `fam1_pairs` in the frozen final_rev_analysis.py.
FAMILY1 = (
    ("lift_no_parser_01_vs_00", "four_cameras_lift_01", "four_cameras_00"),
    ("parser_no_lift_10_vs_00", "roboteach_default_no_lift_10", "four_cameras_00"),
    ("lift_with_parser_11_vs_10", "roboteach_default_11", "roboteach_default_no_lift_10"),
    ("parser_with_lift_11_vs_01", "roboteach_default_11", "four_cameras_lift_01"),
    ("combined_11_vs_00", "roboteach_default_11", "four_cameras_00"),
    ("hybrid_vs_roboteach11", "hybrid_json_leakfree", "roboteach_default_11"),
    ("hybrid_vs_control_c", "hybrid_json_leakfree", "control_c_handbook"),
    ("control_c_vs_roboteach11", "control_c_handbook", "roboteach_default_11"),
    ("control_c_vs_four_cameras_lift", "control_c_handbook", "four_cameras_lift_01"),
    ("control_c_vs_control_d", "control_c_handbook", "control_d_fewshot"),
    ("control_d_vs_four_cameras00", "control_d_fewshot", "four_cameras_00"),
    ("hybrid_vs_four_cameras00", "hybrid_json_leakfree", "four_cameras_00"),
)
FACTORIAL_ARMS = ("four_cameras_00", "four_cameras_lift_01", "roboteach_default_no_lift_10", "roboteach_default_11")
FEASIBLE_UNSEEN = ("G1_L_CORNER_SHAPE", "G2_NEAR_FAR_BOX_SORT", "G3_T_SHAPE_FOUR", "C1_DIAGONAL_AND_BOX", "P1_UNSTACK_CLEAR_AND_BOX")
E2_PAIRS = (("control_c_handbook", "hybrid_json"), ("control_c_handbook", "direct_llm"), ("hybrid_json", "direct_llm"))

SceneMatrix = dict[tuple[str, int], list[int]]


def load(name: str) -> dict[str, Any]:
    with open(os.path.join(FINAL_DIR, name), encoding="utf-8") as fh:
        return json.load(fh)


# --------------------------------------------------------------------------- exact inference
def exact_signflip_p(int_diffs: list[int]) -> float:
    """Two-sided exact sign-flip p-value for integer differences, by convolution over +/-|d|."""
    mags = [abs(int(d)) for d in int_diffs if d]
    if not mags:
        return 1.0
    total = sum(mags)
    dist = np.zeros(2 * total + 1)
    dist[total] = 1.0
    for m in mags:
        dist = 0.5 * (np.roll(dist, m) + np.roll(dist, -m))  # support never reaches the edges early
    observed = abs(sum(int(d) for d in int_diffs))
    sums = np.arange(-total, total + 1)
    return float(min(1.0, dist[np.abs(sums) >= observed].sum()))


def mc_signflip(int_diffs: list[int], draws: int = B_MC, seed: int = SEED) -> dict[str, float]:
    """Monte Carlo sign-flip with the (b+1)/(B+1) estimator and its standard error."""
    d = np.array([x for x in int_diffs if x], dtype=np.int32)
    observed = abs(int(d.sum())) if d.size else 0
    rng = np.random.default_rng(seed)
    hits, left = 0, draws
    while left and d.size:
        n = min(left, 50_000)
        signs = rng.integers(0, 2, size=(n, d.size), dtype=np.int8) * 2 - 1
        hits += int((np.abs(signs @ d) >= observed).sum())
        left -= n
    if not d.size:
        hits = draws
    p = (hits + 1) / (draws + 1)
    return {"p": p, "draws": draws, "exceedances": hits, "mc_se": math.sqrt(p * (1 - p) / draws)}


# --------------------------------------------------------------------------- stratified bootstrap
def stratified_means(strata: dict[str, np.ndarray], b: int = B_BOOT, seed: int = SEED) -> np.ndarray:
    """Bootstrap distribution (b, k) of column means; rows are resampled within each stratum."""
    rng = np.random.default_rng(seed)
    n = sum(len(v) for v in strata.values())
    acc = 0.0
    for key in sorted(strata):
        x = strata[key]
        acc = acc + x[rng.integers(0, len(x), size=(b, len(x)))].sum(axis=1)
    return acc / n


def ci(samples: np.ndarray, level: float) -> list[float]:
    a = (100.0 - level) / 2.0
    return [round(float(v), 2) for v in np.percentile(samples, [a, 100.0 - a])]


# --------------------------------------------------------------------------- E1 contrasts
def contrast(ma: SceneMatrix, mb: SceneMatrix, mc: bool = False) -> dict[str, Any]:
    keys = sorted(set(ma) & set(mb))
    ka, kb = len(ma[keys[0]]), len(mb[keys[0]])
    if ka != kb:
        raise ValueError("sign-flip contrast needs equal repetition counts")
    ints = [sum(ma[k]) - sum(mb[k]) for k in keys]
    strata: dict[str, list] = defaultdict(list)
    for k, d in zip(keys, ints):
        strata[k[0]].append([100.0 * d / ka])
    boots = stratified_means({t: np.array(v) for t, v in strata.items()})[:, 0]
    ci90 = ci(boots, 90)
    out = {
        "n_scenes": len(keys), "reps": ka,
        "a": f"{sum(map(sum, (ma[k] for k in keys)))}/{len(keys) * ka}",
        "b": f"{sum(map(sum, (mb[k] for k in keys)))}/{len(keys) * kb}",
        "diff_pp": round(100.0 * sum(ints) / (ka * len(keys)), 2),
        "ci95_pp": ci(boots, 95), "ci90_pp": ci90,
        "p_exact": exact_signflip_p(ints),
        "equivalent_at_margin_pp": {str(m): bool(-m < ci90[0] and ci90[1] < m) for m in TOST_MARGINS_PP},
    }
    if mc:
        out["mc_1e6"] = mc_signflip(ints)
    return out


def family1(arms: dict[str, Any], reps: list[str] | None = None, mc: bool = False) -> dict[str, Any]:
    out = {
        name: contrast(extract_scene_matrix(arms[a], rep_keys=reps), extract_scene_matrix(arms[b], rep_keys=reps), mc)
        for name, a, b in FAMILY1
    }
    holm = holm_exact({k: v["p_exact"] for k, v in out.items()})
    return {k: {**v, "p_holm": holm[k]} for k, v in out.items()}


def holm_exact(p_map: dict[str, float]) -> dict[str, float]:
    """Holm step-down at full precision (the frozen helper rounds to five decimals)."""
    items = sorted(p_map.items(), key=lambda kv: kv[1])
    adj, running = {}, 0.0
    for rank, (key, p) in enumerate(items):
        running = max(running, min(1.0, (len(items) - rank) * p))
        adj[key] = running
    return adj


# --------------------------------------------------------------------------- factorial + Shapley
def factorial(cells: tuple[SceneMatrix, ...], drop: tuple[str, ...] = ()) -> dict[str, Any]:
    m00, m01, m10, m11 = cells
    keys = [k for k in sorted(set(m00) & set(m01) & set(m10) & set(m11)) if k[0] not in drop]
    strata: dict[str, list] = defaultdict(list)
    inter_int: list[int] = []
    for k in keys:
        s = [sum(m[k]) for m in cells]
        strata[k[0]].append([100.0 * v / len(m00[k]) for v in s])
        inter_int.append((s[3] - s[2]) - (s[1] - s[0]))
    arr = {t: np.array(v) for t, v in strata.items()}

    def derive(y: np.ndarray) -> np.ndarray:
        y00, y01, y10, y11 = (y[..., i] for i in range(4))
        ground = 0.5 * ((y10 - y00) + (y11 - y01))
        lift = 0.5 * ((y01 - y00) + (y11 - y10))
        gain = y11 - y00
        return np.stack([gain, ground, lift, (y11 - y10) - (y01 - y00), 100 * ground / gain, 100 * lift / gain], -1)

    point = derive(np.concatenate(list(arr.values())).mean(axis=0))
    boots = derive(stratified_means(arr))
    names = ("gain_pp", "shapley_package_pp", "shapley_lift_pp", "interaction_pp", "share_package_pct", "share_lift_pct")
    k_rep = len(m00[keys[0]])
    out: dict[str, Any] = {
        "n_scenes": len(keys), "tasks": sorted(arr),
        "cells": {c: f"{sum(sum(m[k]) for k in keys)}/{len(keys) * k_rep}" for c, m in zip(("00", "01", "10", "11"), cells)},
        "interaction_p_exact": exact_signflip_p(inter_int),
    }
    for i, name in enumerate(names):
        out[name] = {"value": round(float(point[i]), 2), "ci95": ci(boots[:, i], 95)}
    return out


def per_task_effects(cells: tuple[SceneMatrix, ...]) -> dict[str, Any]:
    out = {}
    for task in sorted({k[0] for k in cells[0]}):
        m00, m01, m10, m11 = ({k: v for k, v in m.items() if k[0] == task} for m in cells)
        out[task] = {
            "package_effect_lift_off": contrast(m10, m00), "package_effect_lift_on": contrast(m11, m01),
            "lift_effect_without_package": contrast(m01, m00), "lift_effect_with_package": contrast(m11, m10),
        }
    return out


def wall_contacts(arms: dict[str, Any]) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for arm, reps in arms.items():
        hits: dict[str, list[int]] = defaultdict(list)
        for tasks in reps.values():
            for tid, cell in tasks.items():
                hits[tid] += [int(r["wall_contact_robot_steps"] + r["wall_contact_cube_steps"] > 0) for r in cell["records"]]
        out[arm] = {t: f"{sum(v)}/{len(v)}" for t, v in hits.items()}
    return out


def replace_t6(base: SceneMatrix, alt: SceneMatrix) -> SceneMatrix:
    return {**{k: v for k, v in base.items() if k[0] != T6}, **alt}


def hybrid_stability(arm: dict[str, Any]) -> dict[str, int]:
    poses, routes = defaultdict(set), defaultdict(set)
    for tasks in arm.values():
        for tid, cell in tasks.items():
            for r in cell["records"]:
                poses[(tid, r["seed"])].add(json.dumps(r["final_poses"], sort_keys=True))
                routes[(tid, r["seed"])].add(r["parsed_family"])
    return {
        "n_scenes": len(poses),
        "bit_identical_final_poses_all_reps": sum(len(v) == 1 for v in poses.values()),
        "identical_family_all_reps": sum(len(v) == 1 for v in routes.values()),
    }


def hybrid_vs_rule_identity(hybrid: dict[str, Any], rule: dict[str, Any]) -> dict[str, int]:
    same = total = 0
    for tasks in hybrid.values():
        for tid, cell in tasks.items():
            ref = {r["seed"]: r for r in rule["rep1"][tid]["records"]}
            for r in cell["records"]:
                total += 1
                same += r["final_poses"] == ref[r["seed"]]["final_poses"]
    return {"trials": total, "bit_identical_to_rule_planner": same}


# --------------------------------------------------------------------------- E2 clustered
def e2_records(e2: dict[str, Any]) -> dict[str, dict[str, dict[str, Any]]]:
    return {
        arm: {r["trial_id"]: r for fam in FEASIBLE_UNSEEN for r in fams[fam]["records"]}
        for arm, fams in e2["results"].items()
    }


def e2_contrast(recs: dict, a: str, b: str, families: tuple[str, ...]) -> dict[str, Any]:
    ids = [i for i in sorted(recs[a]) if recs[a][i]["family_id"] in families]
    va = [bool(recs[a][i]["strict_success"]) for i in ids]
    vb = [bool(recs[b][i]["strict_success"]) for i in ids]
    clusters: dict[tuple[str, str], int] = defaultdict(int)
    sizes: dict[tuple[str, str], int] = defaultdict(int)
    for i, x, y in zip(ids, va, vb):
        cluster = (recs[a][i]["family_id"], recs[a][i]["command"])
        clusters[cluster] += int(x) - int(y)
        sizes[cluster] += 1
    fam_sum: dict[str, int] = defaultdict(int)
    by_fam: dict[str, list] = defaultdict(list)
    for (fam, cmd), d in clusters.items():
        fam_sum[fam] += d
        by_fam[fam].append([100.0 * d, float(sizes[(fam, cmd)])])
    sums = stratified_means({f: np.array(v) for f, v in by_fam.items()})
    boots = sums[:, 0] / sums[:, 1]  # ratio form: command clusters may lose scenes in sensitivity runs
    rng = np.random.default_rng(SEED)
    fam_means = np.array([np.sum(v, axis=0)[0] / np.sum(v, axis=0)[1] for v in by_fam.values()])
    fam_boot = fam_means[rng.integers(0, len(fam_means), size=(B_BOOT, len(fam_means)))].mean(axis=1)
    return {
        "n_scenes": len(ids), "n_commands": len(clusters), "n_families": len(fam_sum),
        "a": f"{sum(va)}/{len(ids)}", "b": f"{sum(vb)}/{len(ids)}",
        "diff_pp": round(100.0 * (sum(va) - sum(vb)) / len(ids), 2),
        "scene_mcnemar_p": mcnemar_exact(va, vb)["p_value"],
        "command_signflip_p": exact_signflip_p(list(clusters.values())),
        "command_signflip_min_attainable_p": 2.0 ** (1 - len(clusters)),
        "command_bootstrap_ci95_pp": ci(boots, 95),
        "family_signflip_p": exact_signflip_p(list(fam_sum.values())),
        "family_signflip_min_attainable_p": 2.0 ** (1 - len(fam_sum)),
        "family_bootstrap_ci95_pp": ci(fam_boot, 95),
        "commands_favouring_a_tie_b": [sum(d > 0 for d in clusters.values()), sum(d == 0 for d in clusters.values()), sum(d < 0 for d in clusters.values())],
    }


def analyze_e2(e2: dict[str, Any]) -> dict[str, Any]:
    recs = e2_records(e2)
    structure = {
        fam: {"commands": len({r["command"] for r in recs["direct_llm"].values() if r["family_id"] == fam}),
              "scenes": sum(r["family_id"] == fam for r in recs["direct_llm"].values())}
        for fam in FEASIBLE_UNSEEN
    }
    out: dict[str, Any] = {"structure": structure, "contrasts": {}}
    for a, b in E2_PAIRS:
        geo, comp = FEASIBLE_UNSEEN[:3], FEASIBLE_UNSEEN[3:]
        out["contrasts"][f"{a}_vs_{b}"] = {
            "all_feasible_unseen": e2_contrast(recs, a, b, FEASIBLE_UNSEEN),
            "by_family": {f: e2_contrast(recs, a, b, (f,)) for f in FEASIBLE_UNSEEN},
            "leave_one_family_out": {f: e2_contrast(recs, a, b, tuple(x for x in FEASIBLE_UNSEEN if x != f)) for f in FEASIBLE_UNSEEN},
            "exploratory_geometric_G1_G3": e2_contrast(recs, a, b, geo),
            "exploratory_compositional_C1_P1": e2_contrast(recs, a, b, comp),
        }
    main = {k: v["all_feasible_unseen"] for k, v in out["contrasts"].items()}
    out["holm_over_three_llm_pairs"] = {
        "scene_mcnemar": holm_exact({k: v["scene_mcnemar_p"] for k, v in main.items()}),
        "command_signflip": holm_exact({k: v["command_signflip_p"] for k, v in main.items()}),
    }
    commands: dict[str, dict[str, Any]] = {}
    for arm, rs in recs.items():
        for r in rs.values():
            row = commands.setdefault(r["command"], {"family": r["family_id"], "lang": r["lang"]})
            row[arm] = row.get(arm, 0) + int(bool(r["strict_success"]))
    out["per_command_successes_of_4"] = commands
    out["by_language"] = {
        arm: {lang: f"{sum(bool(r['strict_success']) for r in rs.values() if r['lang'] == lang)}/{sum(r['lang'] == lang for r in rs.values())}" for lang in ("tr", "en")}
        for arm, rs in recs.items()
    }
    out["a1_reclassification"] = a1_sensitivity(e2)
    return out


def a1_sensitivity(e2: dict[str, Any]) -> dict[str, Any]:
    """A1's 'blue box into the red box' command names objects that do not exist; regrade it apart."""
    contradictory = "mavi kutuyu kırmızı kutunun içine koy"
    out = {}
    for arm, fams in e2["results"].items():
        a1 = fams["A1_AMBIGUOUS_COMMANDS"]["records"]
        i1 = fams["I1_IMPOSSIBLE_COMMANDS"]["records"]
        by_cmd: dict[str, list[int]] = defaultdict(list)
        for r in a1:
            by_cmd[r["command"]].append(int(bool(r["abstained"])))
        contra = by_cmd[contradictory]
        rest = [v for c, vs in by_cmd.items() if c != contradictory for v in vs]
        refusals = [int(bool(r["refusal_success"])) for r in i1]
        out[arm] = {
            "recorded_labels": {"A1_abstained": f"{sum(contra) + sum(rest)}/12", "I1_refused": f"{sum(refusals)}/16"},
            "alternative_labels": {"underspecified_abstained": f"{sum(rest)}/{len(rest)}",
                                   "impossible_or_contradictory_refused": f"{sum(refusals) + sum(contra)}/{len(refusals) + len(contra)}"},
            "abstained_by_command": {c: f"{sum(v)}/{len(v)}" for c, v in by_cmd.items()},
        }
    return out


# --------------------------------------------------------------------------- duplicate-call audit
def call_accounting(experiments: dict[str, dict[str, Any]], ledger: dict[str, Any]) -> dict[str, Any]:
    rows = {}
    for exp, data in experiments.items():
        for arm, groups in data["results"].items():
            trials = calls = 0
            cells = groups.values() if exp.startswith("e2") else (c for rep in groups.values() for c in rep.values())
            for cell in cells:
                trials += len(cell["records"])
                calls += sum(len(r["llm_call_logs"]) for r in cell["records"])
            billed = ledger["by_experiment"].get(f"{exp}:{arm}", {}).get("calls", 0)
            rows[f"{exp}:{arm}"] = {"trials": trials, "logged_calls": calls, "billed_calls": billed, "unlogged": billed - calls}
    totals = {k: sum(r[k] for r in rows.values()) for k in ("trials", "logged_calls", "billed_calls", "unlogged")}
    return {"by_arm": rows, "totals": totals, "ledger_total_calls": ledger["total_calls"]}


def rep_subset_summary(arms: dict[str, Any], reps: list[str]) -> dict[str, float]:
    out = {}
    for arm, data in arms.items():
        mat = extract_scene_matrix(data, rep_keys=["rep1"] if arm == "rule_planner" else reps)
        out[arm] = round(100.0 * sum(map(sum, mat.values())) / sum(map(len, mat.values())), 2)
    return out


def invalid_scenes(experiment: str) -> dict[str, set[int]]:
    """Seeds per task or family whose bodies interpenetrate at spawn (outcome-blind scene_geometry_audit.py)."""
    with open(os.path.join(OUT_DIR, "scene_geometry_audit.json"), encoding="utf-8") as fh:
        rows = [s for s in json.load(fh)["scenes"] if s["experiment"] == experiment and not s["valid"]]
    out: dict[str, set[int]] = defaultdict(set)
    for s in rows:
        out[s["stratum"]].add(s["seed"])
    return dict(out)


def valid_cells(cells: dict[str, Any], bad: dict[str, set[int]]) -> dict[str, Any]:
    """{task or family: cell} without the records of the invalid scenes."""
    return {t: {**cell, "records": [r for r in cell["records"] if r["seed"] not in bad.get(t, set())]} for t, cell in cells.items()}


def valid_arm(reps: dict[str, Any], bad: dict[str, set[int]]) -> dict[str, Any]:
    return {rep: valid_cells(tasks, bad) for rep, tasks in reps.items()}


def equal_task_weight(ma: SceneMatrix, mb: SceneMatrix) -> dict[str, Any]:
    """Mean of the per-task differences, so a task that loses scenes keeps the same weight as the others."""
    strata: dict[str, list] = defaultdict(list)
    for k in sorted(set(ma) & set(mb)):
        strata[k[0]].append([100.0 * (sum(ma[k]) / len(ma[k]) - sum(mb[k]) / len(mb[k]))])
    arrays = {t: np.array(v) for t, v in strata.items()}
    boots = np.mean([stratified_means({t: v}, seed=SEED + i)[:, 0] for i, (t, v) in enumerate(sorted(arrays.items()))], axis=0)
    return {"diff_pp": round(float(np.mean([v.mean() for v in arrays.values()])), 2), "ci95_pp": ci(boots, 95),
            "scenes_per_task": {t: len(v) for t, v in sorted(arrays.items())}}


def overlap_excluded(arms: dict[str, Any], e2: dict[str, Any]) -> dict[str, Any]:
    """Families 1 and E2 without the geometrically invalid scenes."""
    bad, bad2 = invalid_scenes("E1"), invalid_scenes("E2")
    kept = {arm: valid_arm(reps, bad) for arm, reps in arms.items()}
    recs = e2_records({"results": {arm: valid_cells(fams, bad2) for arm, fams in e2["results"].items()}})
    e2_out = {f"{a}_vs_{b}": e2_contrast(recs, a, b, FEASIBLE_UNSEEN) for a, b in E2_PAIRS}
    return {"excluded_scenes": sorted((t, s) for t, seeds in bad.items() for s in seeds), "family1": family1(kept),
            "factorial": factorial(tuple(extract_scene_matrix(kept[a]) for a in FACTORIAL_ARMS)),
            "equal_task_weight": {name: equal_task_weight(extract_scene_matrix(kept[a]), extract_scene_matrix(kept[b])) for name, a, b in FAMILY1},
            "e2_excluded_scenes": sorted((t, s) for t, seeds in bad2.items() for s in seeds), "e2": e2_out,
            "e2_holm_command": holm_exact({k: v["command_signflip_p"] for k, v in e2_out.items()}),
            "e2_holm_scene": holm_exact({k: v["scene_mcnemar_p"] for k, v in e2_out.items()})}


def main() -> None:
    e1, obs, e2 = (load(f)["results"] if i < 2 else load(f) for i, f in enumerate(("e1_main_isolated.json", "e1_obstacle_decouple.json", "e2_unseen_leakfree.json")))
    cells = tuple(extract_scene_matrix(e1[a]) for a in FACTORIAL_ARMS)
    alt = (cells[0], cells[1],
           replace_t6(cells[2], extract_scene_matrix(obs["obstacle_unrestricted_no_lift"])),
           replace_t6(cells[3], extract_scene_matrix(obs["obstacle_unrestricted_lift"])))
    r23 = ["rep2", "rep3"]
    cells23 = tuple(extract_scene_matrix(e1[a], rep_keys=r23) for a in FACTORIAL_ARMS)
    experiments = {n: load(f"{n}.json") for n in (
        "e1_main_isolated", "e1_obstacle_decouple", "e2_unseen_leakfree", "e3_top3d_llm_isolated",
        "e1_main_isolated_pilot1", "e1_obstacle_decouple_pilot2", "e2_unseen_pilot1", "e3_top3d_llm_isolated_pilot1")}

    payload = {
        "label": "POST-HOC SENSITIVITY ANALYSIS; specified after v1.0.0 results were known",
        "settings": {"seed": SEED, "b_bootstrap": B_BOOT, "b_monte_carlo": B_MC, "p_values": "exact sign-flip enumeration"},
        "family1": family1(e1, mc=True),
        "factorial": {
            "frozen_prompt": factorial(cells), "alternative_t6_prompt": factorial(alt),
            "frozen_without_t5": factorial(cells, (T5,)), "frozen_without_t6": factorial(cells, (T6,)),
            "frozen_without_t5_t6": factorial(cells, (T5, T6)), "alternative_without_t5": factorial(alt, (T5,)),
        },
        "per_task_effects": per_task_effects(cells),
        "obstacle_contrasts": {
            "restricted_to_advice_lift_off": contrast(extract_scene_matrix(obs["obstacle_unrestricted_no_lift"]), {k: v for k, v in cells[2].items() if k[0] == T6}),
            "lift_under_advice_prompt": contrast(extract_scene_matrix(obs["obstacle_unrestricted_lift"]), extract_scene_matrix(obs["obstacle_unrestricted_no_lift"])),
            "lift_under_restricted_prompt": contrast({k: v for k, v in cells[3].items() if k[0] == T6}, {k: v for k, v in cells[2].items() if k[0] == T6}),
        },
        "wall_contacts": wall_contacts({**e1, **obs}),
        "equal_lift_comparisons": {
            "control_c_vs_lift_on_reference": contrast(extract_scene_matrix(e1["control_c_handbook"]), cells[1]),
            "control_d_vs_lift_off_reference": contrast(extract_scene_matrix(e1["control_d_fewshot"]), cells[0]),
        },
        "hybrid_stability": hybrid_stability(e1["hybrid_json_leakfree"]),
        "hybrid_vs_rule_identity": hybrid_vs_rule_identity(e1["hybrid_json_leakfree"], e1["rule_planner"]),
        "e2": analyze_e2(e2),
        "rep1_excluded": {
            "success_pct_all_reps": rep_subset_summary(e1, ["rep1", *r23]), "success_pct_rep2_rep3": rep_subset_summary(e1, r23),
            "family1": family1(e1, r23), "factorial": factorial(cells23),
        },
        "overlapping_spawns_excluded": overlap_excluded(e1, e2),
        "call_accounting": call_accounting(experiments, load("global_api_budget.json")),
    }
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=1, ensure_ascii=False)
    print(f"saved {OUT_PATH}")


if __name__ == "__main__":
    main()
