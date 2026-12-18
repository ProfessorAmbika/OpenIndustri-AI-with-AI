"""HTTP API for the AI agents.

Trainee:  /api/ai/status, /api/ai/readiness/me, /api/ai/coach/{session_id}
Admin:    /api/admin/readiness[...], /api/admin/insights
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, Query, Request

from .. import db, demo
from ..ai import service
from ..ai.narrator import Narrator
from ..ai.policy import load_policy
from ..ai.readiness import ENGINE_VERSION as READINESS_ENGINE
from ..config import Settings
from ..content import Language
from ..deps import CurrentUser, current_user, get_conn, get_settings_dep, require_admin, require_client_header, require_trainee
from ..errors import APIError
from ..schemas import ReadinessAssessRequest, ReadinessReviewRequest

router = APIRouter(prefix="/api/ai", tags=["ai"], dependencies=[Depends(require_client_header)])
admin_router = APIRouter(prefix="/api/admin", tags=["admin-ai"], dependencies=[Depends(require_client_header), Depends(require_admin)])

MIN_OVERRIDE_NOTE = 15


def get_narrator(request: Request) -> Narrator:
    return request.app.state.ai_narrator


def _trainee_meta(conn: sqlite3.Connection, user_id: int) -> dict[str, Any]:
    row = conn.execute(
        "SELECT u.id, u.username, u.display_name, u.role, u.is_dev_account, u.is_demo, p.industry, p.designation, p.experience, p.pathway "
        "FROM users u JOIN profiles p ON p.user_id = u.id WHERE u.id = ?", (user_id,)).fetchone()
    if row is None or row["role"] != "trainee":
        raise APIError(404, "TRAINEE_NOT_FOUND", "That trainee was not found.")
    return dict(row)


# ================================================================= trainee / shared
@router.get("/status")
def status(_: CurrentUser = Depends(current_user), settings: Settings = Depends(get_settings_dep),
           narrator: Narrator = Depends(get_narrator)) -> dict[str, Any]:
    policy = load_policy(settings.shared_dir)
    p = narrator.provider
    return {
        "agents": ["readiness", "coach", "cohort_insights"],
        "engine": READINESS_ENGINE,
        "narrativeEnabled": narrator.enabled,
        "provider": p.name if p else None,
        "model": p.model if p else None,
        "policyVersion": policy.version,
        "policyReviewStatus": policy.reviewStatus,
    }


@router.get("/readiness/me")
def my_readiness(user: CurrentUser = Depends(require_trainee), conn: sqlite3.Connection = Depends(get_conn),
                 settings: Settings = Depends(get_settings_dep)) -> dict[str, Any]:
    result = service.readiness_for(conn, settings, user.id)
    review = service.latest_review(conn, user.id)
    if review:
        review.pop("reviewerId", None)
    return {"assessment": result, "review": review,
            "reviewCurrent": bool(review and review["fingerprint"] == result["fingerprint"])}


@router.get("/coach/{session_id}")
def coach(session_id: str, lang: Language = Query(default="en"), narrative: bool = Query(default=True),
          user: CurrentUser = Depends(require_trainee), conn: sqlite3.Connection = Depends(get_conn),
          settings: Settings = Depends(get_settings_dep), narrator: Narrator = Depends(get_narrator)) -> dict[str, Any]:
    owner = conn.execute("SELECT user_id, result FROM mission_sessions WHERE id = ?", (session_id,)).fetchone()
    if owner is None or owner["user_id"] != user.id:
        raise APIError(404, "SESSION_NOT_FOUND", "That training session was not found.")
    if owner["result"] is None:
        raise APIError(409, "RESULT_NOT_READY", "This session has not been assessed yet.")
    fb = service.coach_for_session(conn, settings, user.id, session_id)
    if fb is None:
        raise APIError(404, "SESSION_NOT_FOUND", "That training session was not found.")
    text = None
    if narrative:
        # The cache key changes once the knowledge check is submitted (new evidence).
        key = f"{session_id}:{fb['headline']}:{len(fb['strengths'])}:{len(fb['improvements'])}"
        text = service.cached_narrative(conn, narrator, "coach", key, lang, lambda: narrator.coach(fb, lang))
    return {**fb, "narrative": text}


# ================================================================= admin
@admin_router.get("/readiness")
def readiness_overview(conn: sqlite3.Connection = Depends(get_conn), settings: Settings = Depends(get_settings_dep)) -> list[dict[str, Any]]:
    out = []
    for r in service.cohort_rows(conn, settings):
        res, u = r["readiness"], r["user"]
        out.append({
            "userId": u["id"], "username": u["username"], "displayName": u["display_name"], "isDevAccount": bool(u["is_dev_account"]),
            "isDemo": bool(u["is_demo"]),
            "designation": u["designation"], "experience": u["experience"], "pathway": u["pathway"],
            "verdict": res["verdict"], "score": res["score"], "confidence": res["confidence"],
            "gates": [g["code"] for g in res["gates"]], "caps": [c["code"] for c in res["caps"]],
            # The single most important reason, with parameters, for the dashboard's "Key reason" column.
            "topReason": ({"group": "gate", **res["gates"][0]} if res["gates"]
                          else {"group": "cap", **res["caps"][0]} if res["caps"] else None),
            "lastActivity": res["evidence"]["lastActivity"],
            "review": r["review"], "reviewCurrent": r["reviewCurrent"],
        })
    return out


@admin_router.get("/readiness/{user_id}")
def readiness_detail(user_id: int, conn: sqlite3.Connection = Depends(get_conn),
                     settings: Settings = Depends(get_settings_dep)) -> dict[str, Any]:
    meta = _trainee_meta(conn, user_id)
    return {"trainee": meta, "assessment": service.readiness_for(conn, settings, user_id),
            "history": service.history(conn, user_id)}


@admin_router.post("/readiness/{user_id}/assess", status_code=201)
def run_assessment(user_id: int, body: ReadinessAssessRequest, admin: CurrentUser = Depends(require_admin),
                   conn: sqlite3.Connection = Depends(get_conn), settings: Settings = Depends(get_settings_dep),
                   narrator: Narrator = Depends(get_narrator)) -> dict[str, Any]:
    """Snapshot the agent's recommendation (with an optional AI narrative) so a supervisor can sign it off."""
    _trainee_meta(conn, user_id)
    result = service.readiness_for(conn, settings, user_id)
    text = None
    if body.narrative:
        text = service.cached_narrative(conn, narrator, "readiness", result["fingerprint"], body.language,
                                        lambda: narrator.readiness(result, body.language))
    with db.transaction(conn):
        aid = service.store_assessment(conn, user_id, admin.id, result, text)
    return service.get_assessment(conn, aid)


@admin_router.post("/readiness/assessments/{assessment_id}/review")
def review(assessment_id: int, body: ReadinessReviewRequest, admin: CurrentUser = Depends(require_admin),
           conn: sqlite3.Connection = Depends(get_conn)) -> dict[str, Any]:
    """Human-in-the-loop sign-off. The supervisor either endorses the AI recommendation or
    overrides it; overrides require a written justification."""
    with db.transaction(conn):
        current = service.get_assessment(conn, assessment_id)
        if current is None:
            raise APIError(404, "ASSESSMENT_NOT_FOUND", "That readiness assessment was not found.")
        if current["reviewedAt"] is not None:
            raise APIError(409, "ASSESSMENT_ALREADY_REVIEWED", "This assessment has already been signed off.")
        latest = conn.execute("SELECT id FROM readiness_assessments WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT 1",
                              (current["userId"],)).fetchone()
        if latest["id"] != assessment_id:
            raise APIError(409, "ASSESSMENT_SUPERSEDED", "A newer assessment exists for this trainee. Review the latest one.")
        ai_verdict = current["verdict"]
        note = (body.note or "").strip() or None
        if body.decision == "endorsed":
            final = ai_verdict
        else:
            if body.finalVerdict is None or body.finalVerdict == ai_verdict:
                raise APIError(422, "OVERRIDE_VERDICT_REQUIRED", "Choose a different final verdict to override the recommendation.")
            if note is None or len(note) < MIN_OVERRIDE_NOTE:
                raise APIError(422, "OVERRIDE_NOTE_REQUIRED", "Explain the reason for overriding the AI recommendation.",
                               {"minLength": MIN_OVERRIDE_NOTE})
            final = body.finalVerdict
        service.review_assessment(conn, assessment_id, admin.id, body.decision, final, note)
    out = service.get_assessment(conn, assessment_id)
    out["upgradedByReviewer"] = service.is_upgrade(ai_verdict, final)
    return out


@admin_router.get("/insights")
def insights(lang: Language = Query(default="en"), narrative: bool = Query(default=False),
             conn: sqlite3.Connection = Depends(get_conn), settings: Settings = Depends(get_settings_dep),
             narrator: Narrator = Depends(get_narrator)) -> dict[str, Any]:
    result = service.cohort_insights(conn, settings)
    text = None
    if narrative:
        basis = json.dumps([result["readinessDistribution"], result["conceptGaps"], result["variants"]], sort_keys=True)
        key = hashlib.sha256(basis.encode()).hexdigest()[:16]
        text = service.cached_narrative(conn, narrator, "insights", key, lang, lambda: narrator.insights(result, lang))
    return {**result, "narrative": text}


# ================================================================= built-in demo data
@admin_router.get("/demo")
def demo_status(conn: sqlite3.Connection = Depends(get_conn), settings: Settings = Depends(get_settings_dep)) -> dict[str, Any]:
    n = conn.execute("SELECT COUNT(*) FROM users WHERE is_demo = 1").fetchone()[0]
    return {"demoTrainees": n, "seedOnStartup": settings.seed_demo_data, "password": demo.DEMO_PASSWORD if n else None}


@admin_router.post("/demo/reset")
def demo_reset(conn: sqlite3.Connection = Depends(get_conn), settings: Settings = Depends(get_settings_dep)) -> dict[str, Any]:
    """(Re)create the built-in demo trainees with fresh timestamps. Real trainees are never touched."""
    return {"demoTrainees": demo.reset_demo(conn, settings)}


@admin_router.delete("/demo")
def demo_remove(conn: sqlite3.Connection = Depends(get_conn)) -> dict[str, Any]:
    """Remove all demo trainees (they come back on the next restart unless OI_SEED_DEMO_DATA=0)."""
    return {"removed": demo.remove_demo(conn)}
