"""Orchestration: wires evidence -> agents -> (optional) narrator -> storage."""
from __future__ import annotations

import json
import sqlite3
import time
from typing import Any

from ..config import Settings
from ..content import load_missions
from .coach import CoachAgent
from .evidence import Attempt, build_dossier, load_attempts
from .insights import CohortInsightsAgent, TraineeSnapshot
from .narrator import Narrator
from .policy import load_policy
from .readiness import VERDICT_RANK, ReadinessAgent


# ---------------------------------------------------------------- readiness
def readiness_for(conn: sqlite3.Connection, settings: Settings, user_id: int) -> dict[str, Any]:
    policy = load_policy(settings.shared_dir)
    dossier = build_dossier(conn, settings, policy, user_id, time.time())
    return ReadinessAgent(policy).assess(dossier)


def _assessment_row(row: sqlite3.Row, include_payload: bool = True) -> dict[str, Any]:
    out = {
        "id": row["id"], "userId": row["user_id"], "createdAt": row["created_at"], "verdict": row["verdict"],
        "score": row["score"], "confidence": row["confidence"], "fingerprint": row["fingerprint"],
        "reviewDecision": row["review_decision"], "finalVerdict": row["final_verdict"], "reviewNote": row["review_note"],
        "reviewedAt": row["reviewed_at"], "reviewerId": row["reviewer_id"],
        "reviewerName": row["reviewer_name"] if "reviewer_name" in row.keys() else None,
        "narrative": json.loads(row["narrative"]) if row["narrative"] else None,
    }
    if include_payload:
        out["assessment"] = json.loads(row["payload"])
    return out


_ASSESSMENT_SELECT = ("SELECT a.*, r.display_name AS reviewer_name FROM readiness_assessments a "
                      "LEFT JOIN users r ON r.id = a.reviewer_id ")


def latest_review(conn: sqlite3.Connection, user_id: int) -> dict[str, Any] | None:
    row = conn.execute(_ASSESSMENT_SELECT + "WHERE a.user_id = ? AND a.reviewed_at IS NOT NULL ORDER BY a.reviewed_at DESC LIMIT 1",
                       (user_id,)).fetchone()
    return _assessment_row(row, include_payload=False) if row else None


def history(conn: sqlite3.Connection, user_id: int, limit: int = 20) -> list[dict[str, Any]]:
    rows = conn.execute(_ASSESSMENT_SELECT + "WHERE a.user_id = ? ORDER BY a.created_at DESC, a.id DESC LIMIT ?", (user_id, limit)).fetchall()
    return [_assessment_row(r, include_payload=False) for r in rows]


def get_assessment(conn: sqlite3.Connection, assessment_id: int) -> dict[str, Any] | None:
    row = conn.execute(_ASSESSMENT_SELECT + "WHERE a.id = ?", (assessment_id,)).fetchone()
    return _assessment_row(row) if row else None


def store_assessment(conn: sqlite3.Connection, user_id: int, requested_by: int, result: dict[str, Any],
                     narrative: dict[str, Any] | None) -> int:
    cur = conn.execute(
        "INSERT INTO readiness_assessments (user_id, requested_by, created_at, verdict, score, confidence, fingerprint, payload, narrative) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (user_id, requested_by, time.time(), result["verdict"], result["score"], result["confidence"], result["fingerprint"],
         json.dumps(result), json.dumps(narrative) if narrative else None),
    )
    return int(cur.lastrowid)


def review_assessment(conn: sqlite3.Connection, assessment_id: int, reviewer_id: int, decision: str,
                      final_verdict: str, note: str | None) -> None:
    conn.execute(
        "UPDATE readiness_assessments SET review_decision = ?, final_verdict = ?, reviewer_id = ?, review_note = ?, reviewed_at = ? "
        "WHERE id = ? AND reviewed_at IS NULL",
        (decision, final_verdict, reviewer_id, note, time.time(), assessment_id),
    )


def is_upgrade(ai_verdict: str, final_verdict: str) -> bool:
    return VERDICT_RANK[final_verdict] > VERDICT_RANK[ai_verdict]


# ---------------------------------------------------------------- narratives (cached)
def cached_narrative(conn: sqlite3.Connection, narrator: Narrator, kind: str, key: str, lang: str,
                     produce) -> dict[str, Any] | None:
    if not narrator.enabled:
        return None
    p = narrator.provider
    cache_key = f"{kind}:{key}:{lang}:{p.name}:{p.model}"
    row = conn.execute("SELECT payload FROM ai_narratives WHERE cache_key = ?", (cache_key,)).fetchone()
    if row:
        return json.loads(row["payload"])
    out = produce()
    if out is not None:
        conn.execute("INSERT OR REPLACE INTO ai_narratives (cache_key, kind, payload, created_at) VALUES (?, ?, ?, ?)",
                     (cache_key, kind, json.dumps(out, ensure_ascii=False), time.time()))
    return out


# ---------------------------------------------------------------- coach
def coach_for_session(conn: sqlite3.Connection, settings: Settings, user_id: int, session_id: str) -> dict[str, Any] | None:
    policy = load_policy(settings.shared_dir)
    attempts = load_attempts(conn, settings, user_id)
    target = next((a for a in attempts if a.sessionId == session_id), None)
    if target is None:
        return None
    previous: list[Attempt] = []
    for a in attempts:
        if a.sessionId == session_id:
            break
        if a.missionId == target.missionId:
            previous.append(a)
    entry = load_missions(settings.shared_dir).get(target.missionId)
    order = list(entry[0].variantPolicy.order) if entry else []
    pathway = conn.execute("SELECT pathway FROM profiles WHERE user_id = ?", (user_id,)).fetchone()["pathway"]
    return CoachAgent(policy).feedback(target, previous, order, pathway)


# ---------------------------------------------------------------- cohort
def cohort_rows(conn: sqlite3.Connection, settings: Settings) -> list[dict[str, Any]]:
    """Live readiness for every trainee, plus their latest supervisor review."""
    users = conn.execute(
        "SELECT u.id, u.username, u.display_name, u.is_dev_account, u.is_demo, p.industry, p.designation, p.experience, p.pathway "
        "FROM users u JOIN profiles p ON p.user_id = u.id WHERE u.role = 'trainee' AND u.is_active = 1 ORDER BY u.username"
    ).fetchall()
    out = []
    for u in users:
        res = readiness_for(conn, settings, u["id"])
        review = latest_review(conn, u["id"])
        out.append({"user": dict(u), "readiness": res, "review": review,
                    "reviewCurrent": bool(review and review["fingerprint"] == res["fingerprint"])})
    return out


def cohort_insights(conn: sqlite3.Connection, settings: Settings, rows: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    policy = load_policy(settings.shared_dir)
    rows = rows if rows is not None else cohort_rows(conn, settings)
    snaps = [
        TraineeSnapshot(
            userId=r["user"]["id"], experience=r["user"]["experience"], readiness=r["readiness"],
            attempts=load_attempts(conn, settings, r["user"]["id"]),
            reviewedFingerprint=r["review"]["fingerprint"] if r["review"] else None,
        )
        for r in rows
    ]
    result = CohortInsightsAgent(policy).analyse(snaps)
    # Label scenario variants with their mission so the dashboard can tell missions apart.
    missions = load_missions(settings.shared_dir)
    title = lambda mid: missions[mid][0].titleKey if mid in missions else mid  # noqa: E731
    for v in result["variants"]:
        v["titleKey"] = title(v["missionId"])
    for r in result["recommendations"]:
        if "missionId" in r["params"]:
            r["params"]["titleKey"] = title(r["params"]["missionId"])
    return result
