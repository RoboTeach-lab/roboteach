"""POST-HOC description of E9 beside the archived E1 and E2 records. Reads JSON only, no API and no simulation.

The confirmatory E9 contrasts are in e7e9_analysis.py. This file adds what their table cannot show: success of
both models per task, explicit refusals of feasible commands, truncated answers, and whether the router chose
the right arguments and not only the right task family.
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
from benchmark.e7e9_analysis import E9_E1_PAIRS  # noqa: E402
from benchmark.final_rev_analysis import extract_scene_matrix  # noqa: E402

OUT = os.path.join(C.OUT_DIR, "cross_model_summary.json")
SUCCESS = {"I1_IMPOSSIBLE_COMMANDS": "refusal_success", "A1_AMBIGUOUS_COMMANDS": "abstained"}


def refused(rec: dict[str, Any]) -> bool:
    return bool(rec["llm_call_logs"]) and "IMPOSSIBLE" in rec["llm_call_logs"][-1]["raw_response"].upper()


def cell(records: list[dict[str, Any]], field: str = "strict_success") -> dict[str, int]:
    logs = [c for r in records for c in r["llm_call_logs"]]
    return {"n": len(records), "success": sum(bool(r.get(field)) for r in records), "refused": sum(map(refused, records)),
            "truncated_answers": sum(c.get("finish_reason") == "length" for c in logs)}


def e1_table(arms: dict[str, Any], names) -> dict[str, Any]:
    return {a: {t: cell([r for rep in arms[a].values() for r in rep[t]["records"]]) for t in arms[a]["rep1"]} for a in names}


def e2_table(arms: dict[str, Any], names) -> dict[str, Any]:
    return {a: {f: cell(c["records"], SUCCESS.get(f, "strict_success")) for f, c in arms[a].items()} for a in names}


def router_arguments(hybrid: dict[str, Any], rule: dict[str, Any]) -> dict[str, Any]:
    """Trials whose family is right, and whose template call also equals the one of the rule-based parser."""
    out = {}
    for t, ref in rule["rep1"].items():
        plans = {r["seed"]: r for r in ref["records"]}
        recs = [r for rep in hybrid.values() for r in rep[t]["records"]]
        out[t] = {"n": len(recs), "family_correct": sum(r["parsed_family"] == plans[r["seed"]]["parsed_family"] for r in recs),
                  "same_plan_as_parser": sum(r["generated_codes"] == plans[r["seed"]]["generated_codes"] for r in recs)}
    return out


def main() -> None:
    read = lambda path: json.load(open(path, encoding="utf-8"))["results"]  # noqa: E731
    luna1, luna2 = C.load("e1_main_isolated.json")["results"], C.load("e2_unseen_leakfree.json")["results"]
    qwen1 = read(os.path.join(P.OUT_DIR, "e9_qwen_e1.json"))
    qwen2 = read(os.path.join(P.OUT_DIR, "e9_qwen_e2", "e2_unseen_leakfree.json"))
    logs = [c for rep in qwen1.values() for t in rep.values() for s in t.values() for r in s["records"] for c in r["llm_call_logs"]]
    logs += [c for fams in qwen2.values() for s in fams.values() for r in s["records"] for c in r["llm_call_logs"]]
    payload = {
        "label": "POST-HOC description; the confirmatory E9 contrasts are in benchmark/results/e7e9/analysis.json",
        "e1": {"gpt-6-luna": e1_table(luna1, qwen1), "qwen3.8-27b": e1_table(qwen1, qwen1)},
        "e2": {"gpt-6-luna": e2_table(luna2, qwen2), "qwen3.8-27b": e2_table(qwen2, qwen2)},
        "gpt-6-luna_same_contrasts": {f"{a}_vs_{b}": C.contrast(extract_scene_matrix(luna1[a]), extract_scene_matrix(luna1[b])) for a, b in E9_E1_PAIRS},
        "router_arguments": {"gpt-6-luna": router_arguments(luna1["hybrid_json_leakfree"], luna1["rule_planner"]),
                             "qwen3.8-27b": router_arguments(qwen1["hybrid_json_leakfree"], luna1["rule_planner"])},
        "e9_calls": {"stored": len(logs), "models": sorted({c["returned_model"] for c in logs}), "providers": sorted({str(c.get("provider")) for c in logs}),
                     "reasoning_tokens": sum(c["reasoning_tokens"] for c in logs), "billed_usd": round(sum(c.get("billed_usd") or 0 for c in logs), 6),
                     "no_response": sum(bool(c.get("no_response")) for c in logs)},
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=1)
    print(json.dumps({k: payload[k] for k in ("router_arguments", "e9_calls")}, indent=1))


if __name__ == "__main__":
    main()
