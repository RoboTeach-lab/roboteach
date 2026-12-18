"""Runner for E7, E8 and E9. Dry run by default; paid calls need --execute after author approval.

The frozen trial workers in final_rev_runner.py are reused unchanged. Differences are confined to the
API client: E8 deletes one clause from the prompt, E9 talks to a pinned open-weight endpoint.
Results go to benchmark/results/e7e9/ with a separate budget ledger.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from typing import Any

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from benchmark import budget_guard as BG  # noqa: E402
from benchmark import e7e9_protocol as P  # noqa: E402
from benchmark import final_rev_runner as FR  # noqa: E402
from benchmark.ablation_suite import BENCHMARK_TASKS  # noqa: E402
from benchmark.final_rev_tasks import build_e2_trials  # noqa: E402

_FROZEN_E1, _FROZEN_E2 = FR._run_isolated_trial_e1, FR._run_isolated_trial_e2
LUNA = "gpt-6-luna"


class AuditedClient(BG.BudgetedRecordingClient):
    """Adds provider, finish reason and billed cost to every call log, and logs calls that got no response."""

    expected_provider: str | None = None
    logged_effort: str | None = None

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._meta: dict[str, Any] = {}
        self._http.event_hooks = {"response": [self._capture]}

    def _capture(self, response) -> None:
        response.read()
        self._meta = {"http_status": response.status_code}
        if response.status_code != 200:
            return
        data = response.json()
        choice = (data.get("choices") or [{}])[0]
        self._meta = {**self._meta, "response_id": data.get("id"), "provider": data.get("provider"),
                      "system_fingerprint": data.get("system_fingerprint"), "finish_reason": choice.get("finish_reason"),
                      "billed_usd": (data.get("usage") or {}).get("cost"), "error": data.get("error") or choice.get("error")}

    def _create_chat_completion(self, **kwargs):
        self._meta, before, t0 = {}, len(self.call_logs), time.perf_counter()
        try:
            resp = super()._create_chat_completion(**kwargs)
            if not resp.choices or self._meta.get("error"):
                raise RuntimeError(f"HTTP 200 without a completion: {str(self._meta.get('error'))[:200]}")
            if self.expected_provider and self._meta.get("provider") != self.expected_provider:
                raise BG.UnexpectedModelError(f"provider {self._meta.get('provider')!r}, expected {self.expected_provider!r}")
            return resp
        except Exception as exc:
            if getattr(exc, "_fatal_abort", False):
                raise
            if len(self.call_logs) == before:
                self.call_logs.append({"requested_model": str(kwargs.get("model", "")), "returned_model": "", "messages": kwargs.get("messages"),
                                       "raw_response": "", "prompt_tokens": 0, "cached_tokens": 0, "completion_tokens": 0, "reasoning_tokens": 0,
                                       "retries": self.max_retries - 1, "latency_s": round(time.perf_counter() - t0, 4)})
            self.call_logs[-1]["no_response"] = f"{type(exc).__name__}: {str(exc)[:200]}"
            raise
        finally:
            if len(self.call_logs) > before:
                effort = {"reasoning_effort": self.logged_effort} if self.logged_effort else {}
                self.call_logs[-1].update({**self._meta, **effort})


class ClauseDeletedClient(AuditedClient):
    """E8: removes the restrictive clause and refuses to send a prompt that does not contain it once."""

    def _create_chat_completion(self, **kwargs):
        system, user = kwargs["messages"]
        if user["content"].count(P.RESTRICTIVE_CLAUSE) != 1:
            raise RuntimeError("E8 expects the restrictive clause exactly once in the user prompt")
        edited = {**user, "content": user["content"].replace(P.RESTRICTIVE_CLAUSE, "")}
        return super()._create_chat_completion(**{**kwargs, "messages": [system, edited]})


class OpenWeightClient(AuditedClient):
    """E9: pinned provider and precision, thinking disabled, temperature 0."""

    expected_provider = P.E9_MODEL["provider"]
    logged_effort = P.E9_MODEL["reasoning_effort"]

    def __init__(self, **kwargs):
        key = (os.getenv(P.E9_MODEL["api_key_env"]) or "").strip()
        if not key:  # never fall back to the OpenAI key on a third-party endpoint
            raise RuntimeError(f"{P.E9_MODEL['api_key_env']} is not set")
        super().__init__(**{**kwargs, "api_key": key, "base_url": P.E9_MODEL["base_url"], "timeout": 90.0, "max_retries": 6,
                            "expected_model_prefix": P.E9_MODEL["id"]})

    def _build_payload(self, **kwargs) -> dict[str, Any]:
        payload = {k: v for k, v in kwargs.items() if v is not None}
        return {**payload, "temperature": P.E9_MODEL["temperature"], "seed": P.E9_MODEL["seed"],
                "reasoning_effort": P.E9_MODEL["reasoning_effort"],
                "provider": {"order": [P.E9_MODEL["provider"]], "allow_fallbacks": False,
                             "quantizations": [P.E9_MODEL["quantization"]], "require_parameters": True}}


def _configure(exp: str) -> None:
    """Selects client, model and price in the current process (parent or spawned worker)."""
    FR.BudgetedRecordingClient = {"e8": ClauseDeletedClient, "e9": OpenWeightClient}.get(exp, AuditedClient)
    os.environ["OPENAI_MODEL"] = P.E9_MODEL["id"] if exp == "e9" else LUNA
    if exp == "e9":
        BG.STD_IN_PER_M, BG.CACHED_IN_PER_M = P.E9_MODEL["usd_in_per_m"], P.E9_MODEL["usd_cached_in_per_m"]
        BG.STD_OUT_PER_M = P.E9_MODEL["usd_out_per_m"]


def _worker_e1(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    _configure(cfg["exp_tag"][:2])
    return _FROZEN_E1(cfg)


def _worker_e2(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    _configure("e9")
    return _FROZEN_E2(cfg)


def protocol_commit() -> str:
    """Commit that froze protocol, code and tests; refuses to run from edited or unpushed files."""
    def git(*cmd: str) -> str:
        return subprocess.check_output(["git", *cmd], cwd=ROOT, text=True).strip()

    if git("status", "--porcelain", "--", *P.FROZEN_FILES):
        raise SystemExit("[ABORT] a frozen protocol file differs from the committed version")
    commit = git("log", "-1", "--format=%H", "--", *P.FROZEN_FILES)
    if not git("branch", "-r", "--contains", commit):
        raise SystemExit("[ABORT] the protocol commit has not been pushed")
    return commit


def _provenance(frozen, commit: str):
    def header(exp_id: str, purpose: str) -> dict[str, Any]:
        return {**frozen(exp_id, purpose), "protocol_document": "docs/revision/FINAL_ADDITIONAL_EXPERIMENT_PROTOCOL.md",
                "protocol_commit": commit, "neutral_fewshot_sha256": P.sha16(P.NEUTRAL_FEWSHOT), "deleted_clause": P.RESTRICTIVE_CLAUSE,
                "e9_model": P.E9_MODEL if FR.OUT_DIR != P.OUT_DIR or exp_id.startswith("e9") else None}
    return header


def is_missing(record: dict[str, Any]) -> bool:
    """The last planning call of the trial got no response after all transport retries."""
    return bool(record["llm_call_logs"] and record["llm_call_logs"][-1].get("no_response"))


def rerun_missing(path: str, config_for, worker) -> int:
    """Repeats every missing trial once with unchanged settings; a trial missing twice stays a failure."""
    with open(path, encoding="utf-8") as fh:
        payload = json.load(fh)
    count = 0
    for arm, groups in payload["results"].items():
        cells = [(f, c) for f, c in groups.items()] if "records" in next(iter(groups.values())) else [(t, c) for rep in groups.values() for t, c in rep.items()]
        for stratum, cell in cells:
            for i, rec in enumerate(cell["records"]):
                if is_missing(rec) and "first_attempt_missing" not in rec:
                    again = worker(config_for(arm, stratum, rec))[0]
                    cell["records"][i] = {**again, "first_attempt_missing": rec["llm_call_logs"][-1]["no_response"]}
                    count += 1
            for key in ("strict_success", "legacy_success"):
                if key in cell:
                    cell[key] = sum(bool(r.get(key)) for r in cell["records"])
    if count:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, ensure_ascii=False)
    return count


def run(args: argparse.Namespace) -> None:
    exp = args.exp[:2]
    commit = protocol_commit()
    _configure(exp)
    FR.OUT_DIR = P.OUT_DIR
    FR._run_isolated_trial_e1, FR._run_isolated_trial_e2 = _worker_e1, _worker_e2
    FR._provenance_header = _provenance(FR._provenance_header, commit)
    args.ledger_path = os.path.join(P.OUT_DIR, f"{exp}_budget.json")
    args.max_cost_usd = P.CAPS[exp]
    suffix = f"_pilot{args.pilot}" if args.pilot else ""
    shared = {"max_cost_usd": args.max_cost_usd, "ledger_path": args.ledger_path}
    t6 = [t for t in BENCHMARK_TASKS if t["id"] == "T6_OBSTACLE_CLEARANCE"]
    plans = {
        "e7": ("e7_neutral_fewshot", P.E7_ARMS, BENCHMARK_TASKS, 3),
        "e7_drift": ("e7_drift_check", P.E7_DRIFT_ARMS, BENCHMARK_TASKS, 1),
        "e8": ("e8_clause_deleted", P.E8_ARMS, t6, 3),
        "e8_lift": ("e8_clause_deleted_lift", P.E8_LIFT_ARMS, t6, 3),
        "e9_e1": ("e9_qwen_e1", P.E9_E1_ARMS, BENCHMARK_TASKS, 1),
    }
    if args.exp == "e9_e2":
        args.arms = ",".join(P.E9_E2_ARMS)
        # run_e2 fixes its file name; a subdirectory keeps it apart from the archived file.
        FR.OUT_DIR = os.path.join(P.OUT_DIR, "e9_qwen_e2")
        FR.run_e2(args)
        name = f"e2_unseen{suffix}" if args.pilot else "e2_unseen_leakfree"
        trials = {t["trial_id"]: t for t in build_e2_trials()}

        def config_for(arm: str, _family: str, rec: dict[str, Any]) -> dict[str, Any]:
            return {"trials": [{**trials[rec["trial_id"].removeprefix("PILOT_")], "seed": rec["seed"], "trial_id": rec["trial_id"]}],
                    "arm": arm, "exp_tag": f"{name}:{arm}", **shared}
        worker = _worker_e2
    else:
        name, arms, tasks, args.reps = plans[args.exp]
        if args.pilot:
            args.reps = 1
        FR.run_e1_family(args, name, arms, tasks, f"{name}: see protocol document")
        name += suffix
        commands = {t["id"]: t["command_tr"] for t in BENCHMARK_TASKS}

        def config_for(arm: str, task: str, rec: dict[str, Any]) -> dict[str, Any]:
            return {"seeds": [rec["seed"]], "cmd": commands[task], "canonical_cmd": commands[task], "arm_cfg": arms[arm],
                    "exp_tag": f"{name}:{arm}", **shared}
        worker = _worker_e1
    print("missing trials rerun:", rerun_missing(os.path.join(FR.OUT_DIR, f"{name}.json"), config_for, worker))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", required=True, choices=("e7", "e7_drift", "e8", "e8_lift", "e9_e1", "e9_e2"))
    ap.add_argument("--execute", action="store_true", help="make paid API calls; requires author approval")
    ap.add_argument("--pilot", type=int, default=0)
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    args.trials, args.arms, args.tasks, args.reps = 30, "", "", 1
    if not args.execute:
        print(json.dumps({"dry_run": True, "exp": args.exp, "cap_usd": P.CAPS[args.exp[:2]], "estimate": P.cost_estimate()}, indent=1))
        return
    run(args)


if __name__ == "__main__":
    main()
