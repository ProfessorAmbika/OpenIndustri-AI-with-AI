"""Evidence gathering: turns raw training records into a trainee dossier.

The dossier is the only input the agents see. It contains no names or
usernames, so it can be passed to a language model without exposing identity.
"""
from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict, dataclass, field
from typing import Any

from ..config import Settings
from ..content import MissionDef, load_missions
from .policy import ReadinessPolicy

PASSING_OUTCOMES = {"mastery", "pass"}


@dataclass
class Attempt:
    sessionId: str
    missionId: str
    variant: str
    startedAt: float
    completedAt: float | None
    outcome: str
    score: int
    finalState: str
    endReason: str
    experience: str
    pathway: str
    hintBudget: int
    counters: dict[str, int]
    missedConcepts: list[str]
    criticalCounts: dict[str, int]
    completedSteps: list[str]
    activeMs: int
    mcqCorrect: int | None = None
    mcqTotal: int | None = None
    mcqPassed: bool | None = None
    mcqWrongConcepts: list[str] = field(default_factory=list)

    @property
    def abandoned(self) -> bool:
        return self.outcome == "abandoned"

    @property
    def completed(self) -> bool:
        return self.finalState == "COMPLETED" and self.endReason == "completed"

    @property
    def mission_passed(self) -> bool:
        return self.outcome in PASSING_OUTCOMES

    @property
    def criteria_met(self) -> bool:
        """Mission passed AND knowledge check passed (the project's learning criteria)."""
        return self.mission_passed and bool(self.mcqPassed)

    @property
    def mcq_pct(self) -> int | None:
        if self.mcqCorrect is None or not self.mcqTotal:
            return None
        return round(100 * self.mcqCorrect / self.mcqTotal)

    @property
    def critical_errors(self) -> int:
        return int(self.counters.get("criticalErrors", 0))

    def all_missed_concepts(self) -> list[str]:
        return list(dict.fromkeys(self.missedConcepts + self.mcqWrongConcepts))


@dataclass
class RequiredMission:
    id: str
    titleKey: str
    level: int
    concepts: list[str]
    variants: list[str]
    variantOrder: list[str] = field(default_factory=list)
    attempts: int = 0
    bestScore: int | None = None
    learningMet: bool = False


@dataclass
class Dossier:
    userId: int
    industry: str | None
    designation: str | None
    experience: str | None
    pathway: str
    language: str
    requiredMissions: list[RequiredMission]
    attempts: list[Attempt]  # oldest first; only assessed sessions on required missions
    now: float

    def to_json(self) -> dict[str, Any]:
        d = asdict(self)
        d.pop("userId", None)
        return d


def required_missions(settings: Settings, policy: ReadinessPolicy, industry: str | None, designation: str | None) -> list[MissionDef]:
    if not industry or not designation:
        return []
    out = [
        m for m, _, _ in load_missions(settings.shared_dir).values()
        if m.industry == industry and designation in m.designations and m.level <= policy.requiredMaxLevel
    ]
    return sorted(out, key=lambda m: (m.level, m.id))


def _attempt_from_row(row: sqlite3.Row, mcq: sqlite3.Row | None) -> Attempt | None:
    if not row["result"]:
        return None
    res = json.loads(row["result"])
    a = Attempt(
        sessionId=row["id"], missionId=row["mission_id"], variant=row["variant"], startedAt=row["started_at"],
        completedAt=res.get("completedAt"), outcome=res.get("outcome", row["outcome"] or "not_passed"),
        score=int(res.get("score", row["score"] or 0)), finalState=res.get("finalState", ""),
        endReason=res.get("endReason", row["end_reason"] or ""), experience=row["experience"], pathway=row["pathway"],
        hintBudget=0, counters={k: int(v) for k, v in res.get("counters", {}).items()},
        missedConcepts=list(res.get("missedConcepts", [])), criticalCounts=dict(res.get("criticalCounts", {})),
        completedSteps=list(res.get("completedSteps", [])), activeMs=int(res.get("activeMs", 0)),
    )
    if mcq is not None:
        m = json.loads(mcq["result"])
        a.mcqCorrect, a.mcqTotal, a.mcqPassed = int(mcq["correct"]), int(mcq["total"]), bool(mcq["passed"])
        a.mcqWrongConcepts = list(dict.fromkeys(q["concept"] for q in m.get("questions", []) if not q.get("isCorrect")))
    return a


def load_attempts(conn: sqlite3.Connection, settings: Settings, user_id: int, mission_ids: set[str] | None = None) -> list[Attempt]:
    missions = load_missions(settings.shared_dir)
    rows = conn.execute(
        "SELECT * FROM mission_sessions WHERE user_id = ? AND result IS NOT NULL ORDER BY started_at ASC, rowid ASC",
        (user_id,),
    ).fetchall()
    out: list[Attempt] = []
    for row in rows:
        if mission_ids is not None and row["mission_id"] not in mission_ids:
            continue
        mcq = conn.execute("SELECT correct, total, passed, result FROM mcq_responses WHERE session_id = ?", (row["id"],)).fetchone()
        a = _attempt_from_row(row, mcq)
        if a is None:
            continue
        entry = missions.get(a.missionId)
        if entry is not None:
            a.hintBudget = entry[0].hints.budget.get(a.experience, 0)
        out.append(a)
    return out


def build_dossier(conn: sqlite3.Connection, settings: Settings, policy: ReadinessPolicy, user_id: int, now: float) -> Dossier:
    p = conn.execute("SELECT industry, designation, experience, pathway, language FROM profiles WHERE user_id = ?", (user_id,)).fetchone()
    if p is None:
        raise LookupError(f"no profile for user {user_id}")
    mission_defs = required_missions(settings, policy, p["industry"], p["designation"])
    progress = {r["mission_id"]: r for r in conn.execute(
        "SELECT mission_id, attempts, best_score, learning_met FROM progress WHERE user_id = ?", (user_id,)).fetchall()}
    required = []
    for m in mission_defs:
        pr = progress.get(m.id)
        concepts = list(dict.fromkeys([s.concept for s in m.steps if not s.optional] + [c.concept for c in m.criticalErrors]))
        required.append(RequiredMission(
            id=m.id, titleKey=m.titleKey, level=m.level, concepts=concepts, variants=[v.id for v in m.variants], variantOrder=list(m.variantPolicy.order),
            attempts=int(pr["attempts"]) if pr else 0, bestScore=pr["best_score"] if pr else None,
            learningMet=bool(pr and pr["learning_met"]),
        ))
    attempts = load_attempts(conn, settings, user_id, {m.id for m in mission_defs})
    return Dossier(
        userId=user_id, industry=p["industry"], designation=p["designation"], experience=p["experience"],
        pathway=p["pathway"], language=p["language"], requiredMissions=required, attempts=attempts, now=now,
    )
