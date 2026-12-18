"""Compare the two overlapping E1 rep1 processes cell by cell (zero API calls).

Two runner processes wrote the same rep1 cells on 2026-12-17. The raw records of the overwritten
process no longer exist, but both console logs survive outside the repository. This script parses
the per-cell summary lines, identifies which process produced the archived cell by its exact token
counts, and stores the aggregate comparison. Usage:

    python benchmark/duplicate_run_audit.py FIRST_LOG SECOND_LOG
"""
from __future__ import annotations

import json
import os
import re
import sys

from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
E1 = os.path.join(ROOT, "benchmark", "results", "final_rev", "e1_main_isolated.json")
OUT = os.path.join(ROOT, "benchmark", "results", "consolidated", "duplicate_run_audit.json")
LINE = re.compile(
    r"\[e1_main_isolated\] rep1 (\S+)\s+(T\d_\S+)\s+strict=\s*(\d+)/(\d+) leg=\s*(\d+)/\d+ tok=(\d+)/(\d+)\("
    r"reas=(\d+),cache=(\d+)\) \$\S+ \(global \$([\d.]+)\) \[(\d+)s\]"
)


def parse(path: str) -> dict[tuple[str, str], dict[str, float]]:
    with open(path, encoding="utf-8", errors="replace") as fh:
        rows = LINE.findall(fh.read())
    return {
        (a, t): {"strict": int(s), "n": int(n), "legacy": int(l), "prompt_tokens": int(pt), "completion_tokens": int(ct),
                 "reasoning_tokens": int(rt), "cached_tokens": int(cc), "elapsed_s": int(e)}
        for a, t, s, n, l, pt, ct, rt, cc, _, e in rows
    }


def main() -> None:
    first, second = parse(sys.argv[1]), parse(sys.argv[2])
    with open(E1, encoding="utf-8") as fh:
        rep1 = {arm: reps["rep1"] for arm, reps in json.load(fh)["results"].items()}

    def matches(cell: dict, row: dict) -> bool:
        return all(cell[k] == row[k] for k in ("prompt_tokens", "completion_tokens", "reasoning_tokens", "cached_tokens"))

    cells = []
    for key in sorted(set(first) & set(second)):
        arm, task = key
        archived = rep1[arm][task]
        kept = [name for name, run in (("first", first), ("second", second)) if matches(archived, run[key])]
        cells.append({"arm": arm, "task": task, "archived_from": kept, "archived_strict": archived["strict_success"],
                      "first": first[key], "second": second[key]})
    totals: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for c in cells:
        for run in ("first", "second"):
            totals[c["arm"]][f"{run}_strict"] += c[run]["strict"]
            totals[c["arm"]][f"{run}_legacy"] += c[run]["legacy"]
        totals[c["arm"]]["trials"] += c["first"]["n"]
    nonoverlap_ok = all(matches(rep1[a][t], r) for (a, t), r in first.items() if (a, t) not in second)
    payload = {
        "label": "POST-HOC AUDIT from console logs; raw records of the overwritten run are not recoverable",
        "cells_first": len(first), "cells_second": len(second), "overlapping_cells": len(cells),
        "non_overlapping_cells_match_first_run": nonoverlap_ok,
        "by_arm": {a: dict(v) for a, v in totals.items()}, "cells": cells,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=1)
    for c in cells:
        print(c["arm"], c["task"], "archived:", c["archived_strict"], c["archived_from"], "first", c["first"]["strict"], "second", c["second"]["strict"])
    print(payload["by_arm"], "non-overlap ok:", nonoverlap_ok, len(first), len(second))


if __name__ == "__main__":
    main()
