"""Cohort Insights Agent: training-gap analytics for supervisors and admins.

Aggregates readiness results and attempt evidence across all trainees to find
shared weak concepts, scenario variants that cause unsafe decisions, trainees
who are stuck, and trainees waiting for a supervisor sign-off.
"""
from __future__ import annotations

import time
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any

from .evidence import Attempt
from .policy import ReadinessPolicy
from .readiness import VERDICTS

ENGINE_VERSION = "insights-rules-v1"


@dataclass
class TraineeSnapshot:
    userId: int
    experience: str | None
    readiness: dict[str, Any]
    attempts: list[Attempt]
    reviewedFingerprint: str | None  # fingerprint of the latest signed-off assessment, if any


class CohortInsightsAgent:
    def __init__(self, policy: ReadinessPolicy):
        self.policy = policy

    def analyse(self, cohort: list[TraineeSnapshot]) -> dict[str, Any]:
        crit = set(self.policy.safetyCriticalConcepts)
        dist = {v: 0 for v in VERDICTS}
        for t in cohort:
            dist[t.readiness["verdict"]] += 1

        # Concept gaps: per trainee, concepts missed in their latest non-abandoned attempt.
        gap_counter: Counter[str] = Counter()
        assessed = 0
        for t in cohort:
            perf = [a for a in t.attempts if not a.abandoned]
            if not perf:
                continue
            assessed += 1
            for c in set(perf[-1].all_missed_concepts()):
                gap_counter[c] += 1
        concept_gaps = [
            {"concept": c, "trainees": n, "pct": round(100 * n / assessed) if assessed else 0, "safetyCritical": c in crit}
            for c, n in sorted(gap_counter.items(), key=lambda kv: (-kv[1], kv[0]))
        ]

        # Scenario variants: how often each one leads to a critical (unsafe) decision.
        by_variant: dict[str, list[Attempt]] = defaultdict(list)
        for t in cohort:
            for a in t.attempts:
                if not a.abandoned:
                    by_variant[f"{a.missionId}:{a.variant}"].append(a)
        variants = []
        for key, items in sorted(by_variant.items()):
            mission_id, variant = key.rsplit(":", 1)
            critical = sum(1 for a in items if a.critical_errors)
            variants.append({"missionId": mission_id, "variant": variant, "attempts": len(items), "critical": critical,
                             "criticalRate": round(100 * critical / len(items)), "avgScore": round(sum(a.score for a in items) / len(items))})

        # Average latest score per experience level.
        exp_scores: dict[str, list[int]] = defaultdict(list)
        for t in cohort:
            perf = [a for a in t.attempts if not a.abandoned]
            if perf and t.experience:
                exp_scores[t.experience].append(perf[-1].score)
        by_experience = [{"experience": e, "trainees": len(s), "avgScore": round(sum(s) / len(s))} for e, s in sorted(exp_scores.items())]

        at_risk = [
            {"userId": t.userId, "attempts": len([a for a in t.attempts if not a.abandoned]), "score": t.readiness.get("score")}
            for t in cohort
            if t.readiness["verdict"] == "not_ready" and len([a for a in t.attempts if not a.abandoned]) >= 3
        ]
        awaiting = [
            {"userId": t.userId, "verdict": t.readiness["verdict"]}
            for t in cohort
            if t.readiness["verdict"] in ("ready", "supervised") and t.reviewedFingerprint != t.readiness.get("fingerprint")
        ]

        recs: list[dict[str, Any]] = []
        for g in concept_gaps:
            if assessed >= 2 and g["pct"] >= 40:
                recs.append({"code": "cohort_refresher", "params": {"concept": g["concept"], "pct": g["pct"], "safetyCritical": g["safetyCritical"]}})
        for v in variants:
            if v["attempts"] >= 3 and v["criticalRate"] >= 50:
                recs.append({"code": "variant_unsafe_hotspot", "params": {"variant": v["variant"], "missionId": v["missionId"], "rate": v["criticalRate"]}})
        if at_risk:
            recs.append({"code": "mentor_at_risk", "params": {"count": len(at_risk)}})
        if awaiting:
            recs.append({"code": "pending_signoffs", "params": {"count": len(awaiting)}})
        if cohort and dist["insufficient_evidence"] / len(cohort) >= 0.5:
            recs.append({"code": "encourage_completion", "params": {"count": dist["insufficient_evidence"]}})

        return {
            "trainees": len(cohort),
            "assessedTrainees": assessed,
            "readinessDistribution": dist,
            "conceptGaps": concept_gaps,
            "variants": variants,
            "byExperience": by_experience,
            "atRisk": at_risk,
            "awaitingSignoff": awaiting,
            "recommendations": recs,
            "engine": ENGINE_VERSION,
            "generatedAt": time.time(),
        }
