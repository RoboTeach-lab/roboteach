"""Cross-process POSIX flock-synchronized API budget ledger & telemetry client.

Enforces a single shared hard USD cap across all concurrent worker processes and
experiments, reserving worst-case max call cost before every HTTP request so
parallel workers can never overshoot the global budget limit.
"""
from __future__ import annotations

import fcntl
import json
import os
import time
from typing import Any

from planner.openai_client import OpenAIChatClient

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "benchmark", "results", "final_rev")
DEFAULT_LEDGER_PATH = os.path.join(OUT_DIR, "global_api_budget.json")

# Official OpenAI gpt-6-luna Standard tier rates (USD per 1M tokens)
STD_IN_PER_M = 0.10
STD_OUT_PER_M = 0.50
CACHED_IN_PER_M = 0.01
CAP_IN_PER_M = 2.50
CAP_OUT_PER_M = 10.00
PILOT_SEED_OFFSET = 70000


def calc_std_usd(in_tok: int, out_tok: int) -> float:
    return (in_tok / 1e6) * STD_IN_PER_M + (out_tok / 1e6) * STD_OUT_PER_M


def calc_cached_adj_usd(in_tok: int, cached_tok: int, out_tok: int) -> float:
    uncached = max(0, in_tok - cached_tok)
    return (uncached / 1e6) * STD_IN_PER_M + (cached_tok / 1e6) * CACHED_IN_PER_M + (out_tok / 1e6) * STD_OUT_PER_M


class BudgetExceededError(RuntimeError):
    """Raised before issuing an API call that would breach `--max-cost-usd`."""
    _fatal_abort = True


class UnexpectedModelError(RuntimeError):
    """Raised if OpenAI responds with a model family different from expected prefix."""
    _fatal_abort = True


class GlobalBudgetLedger:
    """POSIX flock-synchronized cross-process budget guard with in-flight reservation."""

    def __init__(self, ledger_path: str = DEFAULT_LEDGER_PATH, limit_usd: float = 2.00):
        self.ledger_path = ledger_path
        self.lock_path = ledger_path + ".lock"
        self.limit_usd = float(limit_usd)
        os.makedirs(os.path.dirname(ledger_path), exist_ok=True)

    def _read_unlocked(self) -> dict[str, Any]:
        if os.path.exists(self.ledger_path):
            with open(self.ledger_path, "r", encoding="utf-8") as fh:
                return json.load(fh)
        return {
            "limit_usd": self.limit_usd,
            "spent_std_usd": 0.0,
            "spent_cached_adj_usd": 0.0,
            "reserved_inflight_usd": 0.0,
            "total_calls": 0,
            "total_retries": 0,
            "prompt_tokens": 0,
            "cached_tokens": 0,
            "completion_tokens": 0,
            "reasoning_tokens": 0,
            "returned_models": {},
            "by_experiment": {},
        }

    def _write_unlocked(self, data: dict[str, Any]):
        tmp = self.ledger_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
        os.replace(tmp, self.ledger_path)

    def read_snapshot(self) -> dict[str, Any]:
        with open(self.lock_path, "a+") as lf:
            fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
            try:
                return self._read_unlocked()
            finally:
                fcntl.flock(lf.fileno(), fcntl.LOCK_UN)

    def reserve(self, max_call_usd: float, exp_tag: str = "default") -> float:
        max_call_usd = max(0.0, float(max_call_usd))
        with open(self.lock_path, "a+") as lf:
            fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
            try:
                data = self._read_unlocked()
                effective_limit = self.limit_usd if self.limit_usd > 0 else float(data.get("limit_usd", 2.0))
                data["limit_usd"] = effective_limit
                projected = float(data["spent_std_usd"]) + float(data["reserved_inflight_usd"]) + max_call_usd
                if effective_limit > 0 and projected > effective_limit + 1e-12:
                    raise BudgetExceededError(
                        f"Global budget limit breached ({exp_tag}): spent=${data['spent_std_usd']:.5f} + "
                        f"inflight=${data['reserved_inflight_usd']:.5f} + next_max=${max_call_usd:.5f} "
                        f"= ${projected:.5f} > ${effective_limit:.4f}"
                    )
                data["reserved_inflight_usd"] = round(float(data["reserved_inflight_usd"]) + max_call_usd, 8)
                self._write_unlocked(data)
                return max_call_usd
            finally:
                fcntl.flock(lf.fileno(), fcntl.LOCK_UN)

    def settle(
        self,
        reserved_usd: float,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        cached_tokens: int = 0,
        reasoning_tokens: int = 0,
        retries: int = 0,
        returned_model: str = "",
        exp_tag: str = "default",
        succeeded: bool = True,
    ):
        std_cost = calc_std_usd(prompt_tokens, completion_tokens) if succeeded else 0.0
        adj_cost = calc_cached_adj_usd(prompt_tokens, cached_tokens, completion_tokens) if succeeded else 0.0
        with open(self.lock_path, "a+") as lf:
            fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
            try:
                data = self._read_unlocked()
                data["reserved_inflight_usd"] = round(max(0.0, float(data["reserved_inflight_usd"]) - reserved_usd), 8)
                if succeeded:
                    data["spent_std_usd"] = round(float(data["spent_std_usd"]) + std_cost, 8)
                    data["spent_cached_adj_usd"] = round(float(data["spent_cached_adj_usd"]) + adj_cost, 8)
                    data["total_calls"] = int(data["total_calls"]) + 1
                    data["total_retries"] = int(data["total_retries"]) + int(retries)
                    data["prompt_tokens"] = int(data["prompt_tokens"]) + int(prompt_tokens)
                    data["cached_tokens"] = int(data["cached_tokens"]) + int(cached_tokens)
                    data["completion_tokens"] = int(data["completion_tokens"]) + int(completion_tokens)
                    data["reasoning_tokens"] = int(data["reasoning_tokens"]) + int(reasoning_tokens)
                    if returned_model:
                        rm = data.setdefault("returned_models", {})
                        rm[returned_model] = int(rm.get(returned_model, 0)) + 1
                    by_e = data.setdefault("by_experiment", {}).setdefault(
                        exp_tag,
                        {"calls": 0, "retries": 0, "prompt_tokens": 0, "cached_tokens": 0,
                         "completion_tokens": 0, "reasoning_tokens": 0, "std_usd": 0.0, "cached_adj_usd": 0.0},
                    )
                    by_e["calls"] += 1
                    by_e["retries"] += int(retries)
                    by_e["prompt_tokens"] += int(prompt_tokens)
                    by_e["cached_tokens"] += int(cached_tokens)
                    by_e["completion_tokens"] += int(completion_tokens)
                    by_e["reasoning_tokens"] += int(reasoning_tokens)
                    by_e["std_usd"] = round(by_e["std_usd"] + std_cost, 8)
                    by_e["cached_adj_usd"] = round(by_e["cached_adj_usd"] + adj_cost, 8)
                self._write_unlocked(data)
            finally:
                fcntl.flock(lf.fileno(), fcntl.LOCK_UN)


class BudgetedRecordingClient(OpenAIChatClient):
    """Records exact prompts, raw responses, reasoning/cached tokens, retries, and enforces
    shared cross-process hard USD budget with in-flight max-call reservation."""

    def __init__(
        self,
        max_cost_usd: float,
        ledger_path: str = DEFAULT_LEDGER_PATH,
        exp_tag: str = "default",
        expected_model_prefix: str = "gpt-6-luna",
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.max_cost_usd = float(max_cost_usd)
        self.ledger = GlobalBudgetLedger(ledger_path=ledger_path, limit_usd=self.max_cost_usd)
        self.exp_tag = exp_tag
        self.expected_model_prefix = expected_model_prefix
        self.call_logs: list[dict[str, Any]] = []

    def reset_trial_logs(self):
        self.call_logs = []

    def current_std_usd(self) -> float:
        return calc_std_usd(self.prompt_tokens, self.completion_tokens)

    @staticmethod
    def _estimate_worst_case_call_usd(kwargs: dict[str, Any]) -> float:
        msgs = kwargs.get("messages") or []
        chars = sum(len(str(m.get("content", ""))) for m in msgs if isinstance(m, dict))
        est_in = max(500, int(chars / 2.5) + 300)
        max_out = int(kwargs.get("max_completion_tokens") or kwargs.get("max_tokens") or 1800)
        return calc_std_usd(est_in, max_out)

    def _create_chat_completion(self, **kwargs):
        worst_usd = self._estimate_worst_case_call_usd(kwargs)
        reserved = self.ledger.reserve(worst_usd, exp_tag=self.exp_tag)
        succeeded = False
        pt = ct = cached_t = reas_t = retries = 0
        ret_model = ""
        try:
            t0 = time.perf_counter()
            resp = super()._create_chat_completion(**kwargs)
            dt_s = time.perf_counter() - t0
            raw_text = (resp.choices[0].message.content or "") if resp.choices else ""
            pt = int(getattr(resp.usage, "prompt_tokens", 0) or 0)
            ct = int(getattr(resp.usage, "completion_tokens", 0) or 0)
            cached_t = int(getattr(resp.usage, "cached_tokens", 0) or 0)
            reas_t = int(getattr(resp.usage, "reasoning_tokens", 0) or 0)
            retries = int(getattr(resp, "retries", 0) or 0)
            ret_model = str(getattr(resp, "model", "") or kwargs.get("model", ""))
            succeeded = True
            self.call_logs.append(
                {
                    "requested_model": str(kwargs.get("model", "")),
                    "returned_model": ret_model,
                    "reasoning_effort": kwargs.get("reasoning_effort", "low"),
                    "messages": kwargs.get("messages"),
                    "raw_response": raw_text,
                    "prompt_tokens": pt,
                    "cached_tokens": cached_t,
                    "completion_tokens": ct,
                    "reasoning_tokens": reas_t,
                    "retries": retries,
                    "latency_s": round(dt_s, 4),
                }
            )
            if self.expected_model_prefix and ret_model and not ret_model.startswith(self.expected_model_prefix):
                raise UnexpectedModelError(
                    f"Unexpected model returned: got {ret_model!r}, expected prefix {self.expected_model_prefix!r}"
                )
            return resp
        finally:
            self.ledger.settle(
                reserved_usd=reserved,
                prompt_tokens=pt,
                completion_tokens=ct,
                cached_tokens=cached_t,
                reasoning_tokens=reas_t,
                retries=retries,
                returned_model=ret_model,
                exp_tag=self.exp_tag,
                succeeded=succeeded,
            )
