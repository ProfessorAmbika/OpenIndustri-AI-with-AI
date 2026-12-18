"""Coach Agent: personalised, evidence-based feedback for one training session.

It compares the session with the trainee's earlier attempts on the same
mission and produces strengths, improvement points and concrete next steps.
All items are translation keys + parameters, so the UI renders them in the
trainee's language without needing a language model.
"""
from __future__ import annotations

import time
from typing import Any

from .evidence import Attempt
from .policy import ReadinessPolicy

ENGINE_VERSION = "coach-rules-v1"


def _item(code: str, **params: Any) -> dict[str, Any]:
    return {"code": code, "params": params}


class CoachAgent:
    def __init__(self, policy: ReadinessPolicy):
        self.policy = policy

    def feedback(self, attempt: Attempt, history: list[Attempt], variant_order: list[str], pathway: str) -> dict[str, Any]:
        """``history`` = earlier attempts on the same mission (oldest first, excluding ``attempt``)."""
        c = attempt.counters
        crit = self.policy.safetyCriticalConcepts
        missed = attempt.all_missed_concepts()
        prev = next((a for a in reversed(history) if not a.abandoned), None)

        # ---------------- headline
        if attempt.abandoned:
            headline = "abandoned"
        elif attempt.critical_errors:
            headline = "unsafe_decision"
        elif not attempt.completed:
            headline = "incomplete"
        elif attempt.mcqPassed is False:
            headline = "knowledge_gap"
        elif attempt.criteria_met and attempt.outcome == "mastery" and not missed:
            headline = "excellent"
        elif attempt.criteria_met:
            headline = "solid_with_gaps" if missed else "solid"
        elif attempt.mcqPassed is None and attempt.completed:
            headline = "awaiting_quiz"
        else:
            headline = "needs_practice"

        # ---------------- strengths
        strengths: list[dict[str, Any]] = []
        if "decision_no_go" in attempt.completedSteps and not attempt.critical_errors:
            strengths.append(_item("stopped_unsafe_work"))
        elif "decision_no_go" in attempt.completedSteps:
            strengths.append(_item("corrected_decision"))
        if "identify_gap" in attempt.completedSteps:
            strengths.append(_item("found_isolation_gap"))
        if attempt.completed and c.get("hints", 0) == 0:
            strengths.append(_item("no_hints"))
        if attempt.completed and c.get("mistakes", 0) == 0 and c.get("invalidActions", 0) == 0:
            strengths.append(_item("clean_procedure"))
        if attempt.mcqTotal and attempt.mcqCorrect == attempt.mcqTotal:
            strengths.append(_item("perfect_quiz"))
        if prev is not None and attempt.score > prev.score:
            strengths.append(_item("improved_score", delta=attempt.score - prev.score, previous=prev.score))
        if prev is not None and prev.critical_errors and not attempt.critical_errors and attempt.completed:
            strengths.append(_item("no_repeat_critical"))

        # ---------------- improvements
        improvements: list[dict[str, Any]] = []
        if attempt.critical_errors:
            improvements.append(_item("unsafe_decision_first", rules=sorted(attempt.criticalCounts)))
        for concept in sorted(missed, key=lambda x: (x not in crit, x)):
            improvements.append(_item("missed_concept", concept=concept, safetyCritical=concept in crit,
                                      repeated=prev is not None and concept in prev.all_missed_concepts()))
        if c.get("hints", 0) >= 3:
            improvements.append(_item("many_hints", hints=c.get("hints", 0)))
        if c.get("mistakes", 0):
            improvements.append(_item("procedure_mistakes", mistakes=c.get("mistakes", 0)))
        if prev is not None and attempt.score < prev.score and not attempt.abandoned:
            improvements.append(_item("score_dropped", delta=prev.score - attempt.score, previous=prev.score))

        # ---------------- next steps
        nxt = variant_order[(len(history) + 1) % len(variant_order)] if variant_order else None
        next_steps: list[dict[str, Any]] = []
        if attempt.completed and attempt.mcqPassed is None:
            next_steps.append(_item("take_quiz"))
        if not attempt.criteria_met:
            next_steps.append(_item("retry_variant", variant=nxt))
            if missed:
                next_steps.append(_item("study_concepts", concepts=missed))
            failures = sum(1 for a in history + [attempt] if not a.abandoned and not a.criteria_met)
            if pathway != "pip" and failures >= 2:
                next_steps.append(_item("try_pip"))
        else:
            passed_variants = {a.variant for a in history + [attempt] if a.criteria_met}
            remaining = [v for v in variant_order if v not in passed_variants]
            if remaining:
                next_steps.append(_item("try_new_variant", variant=remaining[0]))
            if missed:
                next_steps.append(_item("study_concepts", concepts=missed))
            next_steps.append(_item("check_readiness"))

        trend = [{"score": a.score, "outcome": a.outcome, "variant": a.variant} for a in history[-4:] + [attempt]]
        return {
            "sessionId": attempt.sessionId,
            "missionId": attempt.missionId,
            "headline": headline,
            "strengths": strengths,
            "improvements": improvements,
            "nextSteps": next_steps,
            "trend": trend,
            "engine": ENGINE_VERSION,
            "generatedAt": time.time(),
        }
