"""POST-HOC SIMULATOR SENSITIVITY ANALYSIS: recorded plans replayed with sorted contact pairs. Zero API calls.

Question: do the differences between conditions survive a change of PyBullet's deterministicOverlappingPairs
setting? The sorted setting is an alternative, not a more realistic or more correct one, and the archived
results stay the primary results.

The frozen trial workers of final_rev_runner.py run unchanged. Two objects around them are replaced: the LLM
client returns the recorded responses of the trial in order, and the simulator factory sets the pair-order
flag right after the client is created. Perception, grasping and scoring therefore run live. What is missing
compared with a new end-to-end experiment is the LLM's reaction to a changed scene text. Every prompt that
the replay would have sent is compared with the recorded one. A trial that needs a response which was never
recorded is marked `needs_new_llm_call` and never filled in.

  verify     default setting on a subset fixed here: E1-type scenes k=0,1,2 of repetition 1 in every
             condition, and every fourth E2 scene. Must reproduce the archive before the sorted replay is allowed.
  sorted     all recorded trials with the flag on. Trials with the same scene, plans and lift setting are
             simulated once.
  t1         logged T1 runs of the deterministic plan with the flag on.
  e3         deterministic camera conditions of E3 (no LLM involved). A default-setting subset (k=0,1,2 of each
             task) must match the archived outcomes first.
"""
from __future__ import annotations

import copy
import json
import multiprocessing
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from types import SimpleNamespace
from typing import Any

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pybullet as p  # noqa: E402

from benchmark import e7e9_protocol as P  # noqa: E402
from benchmark import final_rev_runner as FR  # noqa: E402
from benchmark.ablation_suite import BENCHMARK_TASKS  # noqa: E402
from benchmark.final_rev_tasks import build_e2_trials  # noqa: E402
from simulation.env import RoboTeachEnv  # noqa: E402

RES = os.path.join(ROOT, "benchmark", "results")
OUT_DIR = os.path.join(RES, "pair_order_replay")
OBSTACLE_ARMS = FR._build_e1_obstacle_arms()
E1_SOURCES = {  # name: (recorded file, condition settings)
    "e1": ("final_rev/e1_main_isolated.json", FR._build_e1_main_arms()),
    "e1_obstacle": ("final_rev/e1_obstacle_decouple.json", OBSTACLE_ARMS),
    "e7": ("e7e9/e7_neutral_fewshot.json", P.E7_ARMS),
    "e8": ("e7e9/e8_clause_deleted.json", P.E8_ARMS),
    "e8_lift": ("e7e9/e8_clause_deleted_lift.json", P.E8_LIFT_ARMS),
    "e9_e1": ("e7e9/e9_qwen_e1.json", P.E9_E1_ARMS),
}
E2_SOURCES = {"e2": "final_rev/e2_unseen_leakfree.json", "e9_e2": "e7e9/e9_qwen_e2/e2_unseen_leakfree.json"}
KEEP = ("seed", "trial_id", "family_id", "command", "feasible", "lang", "precondition_ok", "success", "strict_success", "legacy_success", "failure_code",
        "refused_explicitly", "plan_executed", "wall_contact_robot_steps", "wall_contact_cube_steps", "ast_rejected",
        "runtime_errors", "empty_plans", "initial_poses", "final_poses")


class NoRecordedResponse(RuntimeError):
    _fatal_abort = True  # the planner re-raises these instead of retrying


class ReplayClient:
    """Stands in for the API client. `queue` holds the recorded calls of the current trial."""

    queue: list[dict[str, Any]] = []
    checks: list[dict[str, Any]] = []

    def __init__(self, **_kwargs):
        self.call_logs: list[dict[str, Any]] = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def reset_trial_logs(self) -> None:
        self.call_logs = []

    def _create(self, **kwargs):
        if not ReplayClient.queue:
            raise NoRecordedResponse("the replay reached a planning call that was not recorded")
        log = ReplayClient.queue.pop(0)
        ReplayClient.checks.append(compare_prompt(kwargs["messages"], log["messages"]))
        self.call_logs.append(log)
        if log.get("no_response"):
            raise RuntimeError(log["no_response"])
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=log["raw_response"]))])


def compare_prompt(now: list[dict], then: list[dict]) -> dict[str, Any]:
    """Equal text, or the largest difference between the numbers of two otherwise equal prompts."""
    a, b = ("\n".join(m["content"] for m in msgs) for msgs in (now, then))
    if P.RESTRICTIVE_CLAUSE not in b:
        a = a.replace(P.RESTRICTIVE_CLAUSE, "")  # E8 edits the prompt in the client
    if a == b:
        return {"identical": True, "max_number_diff": 0.0}
    number = r"-?\d+\.\d+"
    x, y = ([float(v) for v in re.findall(number, t)] for t in (a, b))
    same_words = re.sub(number, "#", a) == re.sub(number, "#", b) and len(x) == len(y)
    return {"identical": False, "max_number_diff": max(abs(i - j) for i, j in zip(x, y)) if same_words else None}


def _env_factory(sorted_pairs: bool):
    def make(*args, **kwargs):
        env = RoboTeachEnv(*args, **kwargs)
        if sorted_pairs:
            p.setPhysicsEngineParameter(deterministicOverlappingPairs=1, physicsClientId=env.client)
        return env
    return make


def simulate(job: dict[str, Any]) -> dict[str, Any]:
    """One replayed trial in this worker process."""
    FR.BudgetedRecordingClient = ReplayClient
    FR.RoboTeachEnv = _env_factory(job["sorted_pairs"])
    ReplayClient.queue, ReplayClient.checks = list(job["calls"]), []
    try:
        rec = (FR._run_isolated_trial_e1 if job["kind"] == "e1" else FR._run_isolated_trial_e2)(job["cfg"])[0]
        out = {k: rec[k] for k in KEEP if k in rec}
    except NoRecordedResponse:
        out = {"needs_new_llm_call": True}
    return {**out, "unused_responses": len(ReplayClient.queue), "prompts": ReplayClient.checks}


def load(rel: str) -> dict[str, Any] | None:
    path = os.path.join(RES, rel)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)["results"]


def behaviour_key(kind: str, scene: Any, cfg: dict[str, Any], rec: dict[str, Any]) -> str:
    """Trials with equal keys run the same code in the same scene, whatever prompt produced it."""
    template = bool(rec.get("used_template"))
    family = (rec.get("routed_family") or rec.get("parsed_family")) if template else None  # decides the subtasks of a template
    return json.dumps([kind, scene, bool(cfg.get("auto_safe_lift", True)), template, family, bool(cfg.get("use_checkpoints")) and not template,
                       rec.get("refused_explicitly"), rec["generated_codes"]])


def jobs_for(source: str, results: dict[str, Any], sorted_pairs: bool) -> list[dict[str, Any]]:
    out = []
    if source in E2_SOURCES:
        trials = {t["trial_id"]: t for t in build_e2_trials()}
        for arm, cells in results.items():
            for stratum, cell in cells.items():
                for i, r in enumerate(cell["records"]):
                    out.append({"kind": "e2", "where": (arm, "rep1", stratum, i), "calls": r["llm_call_logs"], "sorted_pairs": sorted_pairs,
                                "cfg": {"trials": [trials[r["trial_id"]]], "arm": arm}, "key": behaviour_key("e2", r["trial_id"], {}, r)})
        return out
    arms, commands = E1_SOURCES[source][1], {t["id"]: t["command_tr"] for t in BENCHMARK_TASKS}
    for arm, reps in results.items():
        for rep, cells in reps.items():
            for task, cell in cells.items():
                for i, r in enumerate(cell["records"]):
                    cfg = {"seeds": [r["seed"]], "cmd": commands[task], "canonical_cmd": commands[task], "arm_cfg": arms[arm]}
                    out.append({"kind": "e1", "where": (arm, rep, task, i), "calls": r["llm_call_logs"], "sorted_pairs": sorted_pairs,
                                "cfg": cfg, "key": behaviour_key("e1", (task, r["seed"]), arms[arm], r)})
    return out


def run_pool(jobs: list[dict[str, Any]], workers: int) -> list[dict[str, Any]]:
    with ProcessPoolExecutor(max_workers=workers, mp_context=multiprocessing.get_context("spawn")) as pool:
        return list(pool.map(simulate, jobs, chunksize=4))


def save(name: str, payload: dict[str, Any]) -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    tmp = os.path.join(OUT_DIR, f"{name}.json.tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=1, ensure_ascii=False)
    os.replace(tmp, tmp[:-4])


def verify(workers: int, only: list[str]) -> None:
    jobs, refs = [], []
    for source in only or (*E1_SOURCES, *E2_SOURCES):
        results = load(E2_SOURCES[source] if source in E2_SOURCES else E1_SOURCES[source][0])
        for job in jobs_for(source, results, False) if results else []:
            arm, rep, stratum, i = job["where"]
            cell = results[arm][stratum] if source in E2_SOURCES else results[arm][rep][stratum]
            if (i % 4 == 0) if source in E2_SOURCES else (rep == "rep1" and i < 3):
                jobs.append(job)
                refs.append((source, cell["records"][i]))
    rows = []
    for job, (source, old), new in zip(jobs, refs, run_pool(jobs, workers)):
        same = {k: new.get(k) == old.get(k) for k in ("strict_success", "legacy_success", "failure_code", "initial_poses", "final_poses",
                                                     "wall_contact_robot_steps", "wall_contact_cube_steps")}
        rows.append({"source": source, "where": job["where"], **same, "prompts_identical": all(c["identical"] for c in new["prompts"]),
                     "complete": not new.get("needs_new_llm_call") and new["unused_responses"] == 0})
    checks = [k for k in rows[0] if k not in ("source", "where")]
    path = os.path.join(OUT_DIR, "verify_default_setting.json")
    old = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {"summary": {}, "mismatches": []}
    summary = dict(old["summary"])
    for source in dict.fromkeys(r["source"] for r in rows):
        sub = [r for r in rows if r["source"] == source]
        summary[source] = {"passed": all(r[k] for r in sub for k in checks), "trials": len(sub), **{k: sum(r[k] for r in sub) for k in checks}}
    kept = [r for r in old["mismatches"] if r["source"] not in {x["source"] for x in rows}]
    save("verify_default_setting", {"label": "POST-HOC replay check, default setting, zero API", "summary": summary,
                                    "mismatches": kept + [r for r in rows if not all(r[k] for k in checks)]})
    print(json.dumps(summary, indent=1))


def replay_sorted(workers: int, only: list[str]) -> None:
    with open(os.path.join(OUT_DIR, "verify_default_setting.json"), encoding="utf-8") as fh:
        check = json.load(fh)
    for source in only or (*E1_SOURCES, *E2_SOURCES):
        rel = E2_SOURCES[source] if source in E2_SOURCES else E1_SOURCES[source][0]
        results = load(rel)
        if results is None or not check["summary"].get(source, {}).get("passed"):
            print(source, "skipped: no records, or the default-setting replay did not reproduce the archive")
            continue
        jobs = jobs_for(source, results, True)
        unique = {j["key"]: j for j in jobs}
        done = dict(zip(unique, run_pool(list(unique.values()), workers)))
        out: dict[str, Any] = {}
        for j in jobs:
            arm, rep, stratum, _ = j["where"]
            group = out.setdefault(arm, {}) if source in E2_SOURCES else out.setdefault(arm, {}).setdefault(rep, {})
            group.setdefault(stratum, {"records": []})["records"].append({**copy.deepcopy(done[j["key"]]), "simulated_for": unique[j["key"]]["where"]})
        save(source, {"label": "POST-HOC SIMULATOR SENSITIVITY ANALYSIS: replay of recorded plans, deterministicOverlappingPairs=1, zero API",
                      "source": rel, "trials": len(jobs), "simulated": len(unique), "results": out})
        print(source, len(jobs), "trials,", len(unique), "simulated,", sum(bool(done[j["key"]].get("needs_new_llm_call")) for j in jobs), "need a new call", flush=True)


def _t1_trial(seed: int) -> dict[str, Any]:
    from benchmark import t1_failure_diagnosis as T

    T.RoboTeachEnv = _env_factory(True)
    return T.run_seed(seed)


def t1(workers: int) -> None:
    with ProcessPoolExecutor(max_workers=workers, mp_context=multiprocessing.get_context("spawn")) as pool:
        trials = list(pool.map(_t1_trial, range(3000, 3030)))
    save("t1_logged_sorted", {"label": "POST-HOC logged deterministic T1 runs, deterministicOverlappingPairs=1", "trials": trials})
    print("T1 success", sum(t["success"] for t in trials), "/ 30")


E3_MODES = ("1cam_single_pixel", "1cam_top3d_nocache", "1cam_top3d_withcache", "4cam_3d_withcache")


def _e3_trial(job: dict[str, Any]) -> dict[str, Any]:
    from benchmark import t0_camera_occlusion_study as T

    T.RoboTeachEnv = _env_factory(job["sorted_pairs"])
    rec = T._dynamic_worker({"seeds": [job["seed"]], "canonical_cmd": job["command"], "mode": job["mode"]})[0]
    return {"mode": job["mode"], "task": job["task"], **{k: rec[k] for k in ("seed", "success", "strict_success", "failure_code")}}


def e3(workers: int) -> None:
    with open(os.path.join(RES, "final_rev", "t0_camera_occlusion_study.json"), encoding="utf-8") as fh:
        archive = json.load(fh)["dynamic_execution"]
    jobs = [{"mode": m, "task": t["id"], "command": t["command_tr"], "seed": 3000 + 100 * i + k} for m in E3_MODES for i, t in enumerate(BENCHMARK_TASKS) for k in range(30)]
    subset = [j for j in jobs if j["seed"] % 100 < 3]
    with ProcessPoolExecutor(max_workers=workers, mp_context=multiprocessing.get_context("spawn")) as pool:
        check = list(pool.map(_e3_trial, [{**j, "sorted_pairs": False} for j in subset]))
        fields = ("seed", "success", "strict_success", "failure_code")
        bad = [c for c in check if {k: c[k] for k in fields} not in archive[c["mode"]]["per_task"][c["task"]]["records"]]
        print("E3 default setting:", len(check) - len(bad), "/", len(check), "outcomes equal the archive", flush=True)
        if bad:
            raise SystemExit(f"default-setting replay differs from the archive: {bad}")
        trials = list(pool.map(_e3_trial, [{**j, "sorted_pairs": True} for j in jobs], chunksize=4))
    save("e3", {"label": "POST-HOC SIMULATOR SENSITIVITY ANALYSIS: deterministic E3 conditions, deterministicOverlappingPairs=1, zero API",
                "default_setting_check": {"trials": len(check), "equal_outcomes": len(check) - len(bad)}, "trials": trials})
    for m in E3_MODES:
        print(m, sum(t["strict_success"] for t in trials if t["mode"] == m), "/ 180")


def main() -> None:
    import argparse

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=("verify", "sorted", "t1", "e3"))
    ap.add_argument("--only", default="", help="comma-separated sources; default all")
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    only = [s for s in args.only.split(",") if s]
    if args.mode == "verify":
        verify(args.workers, only)
    elif args.mode == "sorted":
        replay_sorted(args.workers, only)
    elif args.mode == "t1":
        t1(args.workers)
    else:
        e3(args.workers)


if __name__ == "__main__":
    main()
