"""Structured, scope-indexed Experience Memory (replaces free-text rule accumulation).

Hard isolation & anti-bloat guarantees:
  - Each record is strictly grounded in empirical ExecutionTrace evidence (never raw LLM guesses).
  - Scoped by (task_family, failure_stage, failure_code) so task-specific fixes never leak globally.
  - Detects and separates conflicting fixes rather than silently overwriting.
  - Never accumulates raw successful scripts into prompts.
  - Can be frozen alongside SkillLibrary before final evaluation.
"""
from dataclasses import dataclass, field, asdict
import json
import os
import time


@dataclass
class ExperienceRecord:
    record_id: str
    timestamp: float
    task_family: str
    semantic_goal: str
    object_roles: list[str]
    initial_conditions: list[dict]
    executed_plan_hash: str
    failure_stage: str  # PRECONDITION | PROCESS_INVARIANT | RUNTIME | POSTCONDITION | AST_SYNTAX | NONE
    failure_code: str
    observed_evidence: str
    applied_fix: str = ""
    applicability_scope: str = ""
    val_pass: int = 0
    val_fail: int = 0
    skill_version: int = 1
    status: str = "RECORDED"  # RECORDED | VERIFIED | REJECTED | CONFLICTING


class ExperienceMemory:
    def __init__(self, path: str | None = None):
        self.path = path
        self.frozen = False
        self.records: list[ExperienceRecord] = []

    def freeze(self):
        self.frozen = True

    def add(self, rec: ExperienceRecord):
        if self.frozen:
            raise RuntimeError("ExperienceMemory is frozen during final evaluation; writes forbidden.")
        # Check for conflicting applied_fix on identical scope
        if rec.applied_fix and rec.applicability_scope:
            for existing in self.records:
                if (
                    existing.applicability_scope == rec.applicability_scope
                    and existing.applied_fix
                    and existing.applied_fix != rec.applied_fix
                    and existing.status == "VERIFIED"
                ):
                    rec.status = "CONFLICTING"
        self.records.append(rec)
        if self.path:
            self.save()

    def structured_feedback_for(self, task_family: str, max_items: int = 3) -> str:
        """Returns compact, deduplicated, evidence-grounded failure feedback scoped strictly to task_family."""
        relevant = [
            r for r in self.records
            if r.task_family == task_family and r.failure_stage != "NONE" and r.status != "CONFLICTING"
        ]
        if not relevant:
            return ""
        # Deduplicate by (failure_stage, failure_code), keeping most recent observed evidence
        dedup: dict[tuple[str, str], ExperienceRecord] = {}
        for r in relevant:
            dedup[(r.failure_stage, r.failure_code)] = r
        lines = []
        for r in list(dedup.values())[-max_items:]:
            lines.append(
                f"- Stage={r.failure_stage} | Code={r.failure_code} | ObservedEvidence={r.observed_evidence}"
                + (f" | ScopedFix={r.applied_fix}" if r.applied_fix else "")
            )
        return "\n".join(lines)

    def save(self):
        if not self.path:
            return
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump({"frozen": self.frozen, "records": [asdict(r) for r in self.records]}, fh, indent=2)
