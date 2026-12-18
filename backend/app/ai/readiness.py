"""Site Readiness Agent.

Answers one question for a supervisor: *can this trainee go to site?*

Output verdicts (ordered from most to least permissive):
  ready                  - recommended for site work under standard supervision
  supervised             - recommended only under close / buddy supervision
  not_ready              - not recommended; further training required
  insufficient_evidence  - not enough completed training to judge

The agent is deterministic and policy-driven. It is a decision-SUPPORT tool:
every recommendation needs a supervisor sign-off before it takes effect.
"""
from __future__ import annotations

import hashlib
import json
import time
from collections import Counter
from typing import Any

from .evidence import Attempt, Dossier
from .policy import FACTORS, ReadinessPolicy

ENGINE_VERSION = "readiness-rules-v1"
READY, SUPERVISED, NOT_READY, INSUFFICIENT = "ready", "supervised", "not_ready", "insufficient_evidence"
VERDICT_RANK = {INSUFFICIENT: 0, NOT_READY: 1, SUPERVISED: 2, READY: 3}
VERDICTS = tuple(VERDICT_RANK)
# Most safety-relevant reason first (used for the dashboard's "key reason").
GATE_PRIORITY = ["latest_critical_error", "critical_concept_missed", "latest_mcq_failed", "latest_mcq_missing", "latest_not_completed",
                 "latest_below_pass", "required_mission_not_passed", "score_below_threshold", "no_completed_attempt", "no_required_missions"]
CAP_PRIORITY = ["recent_critical_error", "stale_evidence", "few_passing_attempts", "few_variants", "score_below_ready", "fresher_supervision"]


def _clamp(v: float) -> int:
    return int(max(0, min(100, round(v))))


def _item(code: str, **params: Any) -> dict[str, Any]:
    return {"code": code, "params": params}


def _next_variant(order: list[str], attempts: int) -> str | None:
    return order[attempts % len(order)] if order else None


class ReadinessAgent:
    """Rule-based, explainable readiness recommender."""

    def __init__(self, policy: ReadinessPolicy):
        self.policy = policy

    # ------------------------------------------------------------------ factors
    def _factors(self, recent: list[Attempt], latest: Attempt, latest_mcq: Attempt | None, concepts: list[str]) -> list[dict[str, Any]]:
        pen = self.policy.penalties
        weights = list(range(1, len(recent) + 1))  # newer attempts count more
        perf = sum(a.score * w for a, w in zip(recent, weights)) / sum(weights)

        prior_crit = sum(1 for a in recent[:-1] if a.critical_errors > 0)
        safety = 100 - (pen.criticalLatest if latest.critical_errors else 0) - pen.criticalPrior * prior_crit \
            - pen.incorrectDecision * latest.counters.get("incorrectDecisions", 0)

        knowledge = latest_mcq.mcq_pct if latest_mcq and latest_mcq.mcq_pct is not None else 0

        missed = set(latest.all_missed_concepts())
        covered = [c for c in concepts if c not in missed]
        hazard = 100 * len(covered) / len(concepts) if concepts else 0

        c = latest.counters
        independence = 100 - pen.hint * c.get("hints", 0) - pen.mistake * c.get("mistakes", 0) - pen.invalidAction * c.get("invalidActions", 0)

        met = [a for a in recent if a.criteria_met]
        variants_met = {a.variant for a in met}
        need_variants = max(1, self.policy.minVariantsForReady)
        consistency = 80 * len(met) / len(recent) + 20 * min(len(variants_met), need_variants) / need_variants

        raw = {
            "scenario_performance": (perf, {"recentScores": [a.score for a in recent]}),
            "safety_behaviour": (safety, {"latestCritical": latest.critical_errors, "priorCriticalAttempts": prior_crit,
                                          "incorrectDecisions": latest.counters.get("incorrectDecisions", 0)}),
            "knowledge": (knowledge, {"correct": latest_mcq.mcqCorrect if latest_mcq else None,
                                      "total": latest_mcq.mcqTotal if latest_mcq else None}),
            "hazard_recognition": (hazard, {"covered": len(covered), "total": len(concepts), "missed": sorted(missed & set(concepts))}),
            "independence": (independence, {"hints": c.get("hints", 0), "mistakes": c.get("mistakes", 0),
                                            "invalidActions": c.get("invalidActions", 0)}),
            "consistency": (consistency, {"passingAttempts": len(met), "recentAttempts": len(recent), "variantsPassed": sorted(variants_met)}),
        }
        return [{"id": f, "score": _clamp(raw[f][0]), "weight": self.policy.weights[f], "detail": raw[f][1]} for f in FACTORS]

    # ------------------------------------------------------------------ main
    def assess(self, d: Dossier) -> dict[str, Any]:
        pol = self.policy
        gates: list[dict[str, Any]] = []
        caps: list[dict[str, Any]] = []
        actions: list[dict[str, Any]] = []

        performance = [a for a in d.attempts if not a.abandoned]
        completed = [a for a in performance if a.completed]
        evidence = self._evidence_summary(d, performance)

        if not d.requiredMissions:
            gates.append(_item("no_required_missions"))
            actions.append(_item("complete_profile"))
            return self._result(INSUFFICIENT, None, "low", [], gates, caps, actions, [], [], evidence, d)
        if not completed:
            gates.append(_item("no_completed_attempt"))
            first = d.requiredMissions[0]
            actions.append(_item("complete_mission", missionId=first.id, titleKey=first.titleKey))
            return self._result(INSUFFICIENT, None, "low", [], gates, caps, actions, [], [], evidence, d)

        recent = performance[-pol.recentWindow:]
        latest = performance[-1]
        latest_mcq = next((a for a in reversed(recent) if a.mcqPassed is not None), None)
        mission = next((m for m in d.requiredMissions if m.id == latest.missionId), d.requiredMissions[0])
        concepts = mission.concepts

        factors = self._factors(recent, latest, latest_mcq, concepts)
        score = _clamp(sum(f["score"] * f["weight"] for f in factors))

        # ---------------- hard safety gates -> not_ready
        for m in d.requiredMissions:
            if not m.learningMet:
                gates.append(_item("required_mission_not_passed", missionId=m.id, titleKey=m.titleKey))
        if latest.critical_errors > 0:
            gates.append(_item("latest_critical_error", rules=sorted(latest.criticalCounts)))
        if not latest.completed:
            gates.append(_item("latest_not_completed", outcome=latest.outcome))
        elif latest.mcqPassed is None:
            gates.append(_item("latest_mcq_missing"))
        elif not latest.mcqPassed:
            gates.append(_item("latest_mcq_failed", correct=latest.mcqCorrect, total=latest.mcqTotal))
        if latest.completed and not latest.mission_passed and latest.critical_errors == 0:
            gates.append(_item("latest_below_pass", score=latest.score))
        critical_missed = [c for c in pol.safetyCriticalConcepts if c in latest.all_missed_concepts()]
        if critical_missed:
            gates.append(_item("critical_concept_missed", concepts=critical_missed))
        if score < pol.thresholds.supervised:
            gates.append(_item("score_below_threshold", score=score, threshold=pol.thresholds.supervised))

        # ---------------- caps -> at most "supervised"
        prior_crit = sum(1 for a in recent[:-1] if a.critical_errors > 0)
        if prior_crit:
            caps.append(_item("recent_critical_error", count=prior_crit))
        passing = [a for a in completed if a.criteria_met]
        if len(passing) < pol.minPassingAttemptsForReady:
            caps.append(_item("few_passing_attempts", count=len(passing), required=pol.minPassingAttemptsForReady))
        variants_passed = sorted({a.variant for a in passing if a.missionId == mission.id})
        need_variants = min(pol.minVariantsForReady, len(mission.variants) or 1)
        if len(variants_passed) < need_variants:
            caps.append(_item("few_variants", count=len(variants_passed), required=need_variants))
        if pol.fresherRequiresSupervision and d.experience == "fresher":
            caps.append(_item("fresher_supervision"))
        ref_ts = latest.completedAt or latest.startedAt
        age_days = int((d.now - ref_ts) // 86400)
        if age_days > pol.maxEvidenceAgeDays:
            caps.append(_item("stale_evidence", days=age_days, maxDays=pol.maxEvidenceAgeDays))
        if pol.thresholds.supervised <= score < pol.thresholds.ready:
            caps.append(_item("score_below_ready", score=score, threshold=pol.thresholds.ready))

        verdict = NOT_READY if gates else SUPERVISED if caps else READY

        gates.sort(key=lambda g: GATE_PRIORITY.index(g["code"]))
        caps.sort(key=lambda c: CAP_PRIORITY.index(c["code"]))

        # ---------------- strengths and gaps
        # "current" gaps = missed in the latest attempt; earlier-only misses are shown as resolved.
        recent_completed = [a for a in recent if a.completed] or [latest]
        miss_counts = Counter(c for a in recent_completed for c in a.all_missed_concepts())
        latest_missed = set(latest.all_missed_concepts())
        crit = set(pol.safetyCriticalConcepts)
        any_recent_critical = any(a.critical_errors for a in recent)
        # A trainee who made an unsafe decision recently has not *demonstrated* safety-critical concepts,
        # even if they later corrected themselves within the attempt.
        strengths = [c for c in concepts if miss_counts.get(c, 0) == 0 and not (any_recent_critical and c in crit)]
        gaps = [{"concept": c, "count": n, "of": len(recent_completed), "safetyCritical": c in crit, "current": c in latest_missed}
                for c, n in sorted(miss_counts.items(), key=lambda kv: (kv[0] not in latest_missed, kv[0] not in crit, -kv[1], kv[0]))]
        current_gaps = [g["concept"] for g in gaps if g["current"]]

        # ---------------- recommended actions
        nxt = _next_variant(mission.variantOrder, mission.attempts)
        if latest.critical_errors:
            actions.append(_item("revisit_stop_work"))
        if current_gaps:
            actions.append(_item("review_concepts", concepts=current_gaps))
        if verdict == NOT_READY:
            actions.append(_item("retry_mission", missionId=mission.id, titleKey=mission.titleKey, variant=nxt))
            failed_recent = sum(1 for a in recent if not a.criteria_met)
            if d.pathway != "pip" and failed_recent >= 2:
                actions.append(_item("switch_to_pip"))
        if latest.completed and latest.mcqPassed is False:
            actions.append(_item("retake_knowledge"))
        if latest.counters.get("hints", 0) >= 3:
            actions.append(_item("practice_without_hints", hints=latest.counters.get("hints", 0)))
        if verdict != NOT_READY and len(variants_passed) < need_variants:
            remaining = [v for v in mission.variantOrder if v not in variants_passed]
            actions.append(_item("practice_other_variants", variants=remaining))
        if age_days > pol.maxEvidenceAgeDays:
            actions.append(_item("refresh_training"))
        if verdict == SUPERVISED:
            actions.append(_item("buddy_first_visits"))
        if verdict == READY:
            actions.append(_item("supervisor_field_check"))
        if verdict in (READY, SUPERVISED):
            actions.append(_item("supervisor_signoff_required"))

        confidence = self._confidence(completed)
        return self._result(verdict, score, confidence, factors, gates, caps, actions, strengths, gaps, evidence, d)

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _confidence(completed: list[Attempt]) -> str:
        with_mcq = [a for a in completed if a.mcqPassed is not None]
        variants = {a.variant for a in with_mcq}
        if len(with_mcq) >= 3 and len(variants) >= 2:
            return "high"
        if len(with_mcq) >= 2:
            return "medium"
        return "low"

    @staticmethod
    def _evidence_summary(d: Dossier, performance: list[Attempt]) -> dict[str, Any]:
        return {
            "totalAttempts": len(d.attempts),
            "abandonedAttempts": sum(1 for a in d.attempts if a.abandoned),
            "completedAttempts": sum(1 for a in performance if a.completed),
            "knowledgeChecks": sum(1 for a in performance if a.mcqPassed is not None),
            "lastActivity": max((a.completedAt or a.startedAt for a in d.attempts), default=None),
            "requiredMissions": [
                {"id": m.id, "titleKey": m.titleKey, "attempts": m.attempts, "bestScore": m.bestScore, "learningMet": m.learningMet}
                for m in d.requiredMissions
            ],
            "trend": [
                {"sessionId": a.sessionId, "missionId": a.missionId, "variant": a.variant, "score": a.score, "outcome": a.outcome,
                 "mcqPct": a.mcq_pct, "critical": a.critical_errors, "startedAt": a.startedAt}
                for a in d.attempts[-10:]
            ],
        }

    def _result(self, verdict: str, score: int | None, confidence: str, factors: list, gates: list, caps: list,
                actions: list, strengths: list, gaps: list, evidence: dict, d: Dossier) -> dict[str, Any]:
        core = {"verdict": verdict, "score": score, "factors": factors, "gates": gates, "caps": caps}
        fingerprint = hashlib.sha256(json.dumps({**core, "evidence": evidence["trend"]}, sort_keys=True).encode()).hexdigest()[:16]
        return {
            **core,
            "confidence": confidence,
            "actions": actions,
            "strengths": strengths,
            "gaps": gaps,
            "evidence": evidence,
            "profile": {"experience": d.experience, "pathway": d.pathway, "designation": d.designation, "industry": d.industry},
            "thresholds": {"ready": self.policy.thresholds.ready, "supervised": self.policy.thresholds.supervised},
            "policyVersion": self.policy.version,
            "policyReviewStatus": self.policy.reviewStatus,
            "engine": ENGINE_VERSION,
            "fingerprint": fingerprint,
            "generatedAt": time.time(),
            "requiresSignoff": True,
        }
