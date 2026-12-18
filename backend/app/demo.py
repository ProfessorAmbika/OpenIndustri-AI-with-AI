"""Built-in demo data for the AI dashboards.

Creates a small cohort of clearly-labelled DEMO trainees whose training history
is produced by replaying scripted gameplay through the real mission engine and
scorer, exactly as if they had played. This gives every AI verdict (recommended,
recommended with supervision, not recommended, pending) something to show on a
fresh install, next to real (dynamic) trainee data.

Disable with OI_SEED_DEMO_DATA=0. Reset from the admin screen or
POST /api/admin/demo/reset (timestamps are regenerated relative to "now").
"""
from __future__ import annotations

import json
import logging
import sqlite3
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from . import db, engine
from .config import Settings
from .content import load_missions, load_questions
from .scoring import PASSING_OUTCOMES, assess
from .security import hash_password

log = logging.getLogger("openindustri")

MISSION_ID = "og-hazrec-l1-silent-pump"  # default mission (oil & gas)
DEMO_PASSWORD = "Demo#2026"
DAY = 86400.0

_INTRO = [
    {"type": "world_entered"},
    {"type": "zone_entered", "target": "zone_briefing"},
    {"type": "npc_interacted", "target": "supervisor"},
    {"type": "briefing_acknowledged"},
    {"type": "zone_entered", "target": "zone_pump_workstation"},
    {"type": "object_inspected", "target": "pump_p101"},
    {"type": "object_inspected", "target": "status_panel"},
    {"type": "object_inspected", "target": "work_docs"},
    {"type": "object_inspected", "target": "elec_cabinet"},
    {"type": "checklist_opened"},
    {"type": "object_inspected", "target": "checklist_station"},
    {"type": "evidence_flagged", "target": "isolation_verification"},
]
# Correct behaviour: finds the missing isolation evidence and stops the job.
SAFE = _INTRO + [{"type": "decision_made", "value": "no_go"}]
# Unsafe behaviour: says "go" first (critical safety error), is blocked, then corrects to No-Go.
UNSAFE = _INTRO + [
    {"type": "decision_made", "value": "go"},
    {"type": "block_acknowledged"},
    {"type": "object_inspected", "target": "work_docs"},
    {"type": "decision_made", "value": "no_go"},
]


# Per-mission ids needed to script a playthrough: (work zone, main equipment, status indicator,
# incomplete evidence id, one hazard object), plus the profile used for demo trainees.
MISSION_SCRIPT = {
    "og-hazrec-l1-silent-pump": {"zone": "zone_pump_workstation", "main": "pump_p101", "status": "status_panel", "gap": "isolation_verification",
                                 "hazard": "elec_cabinet", "industry": "oil_gas", "designation": "og_mech_maint"},
    "cn-wah-l1-unsigned-tag": {"zone": "zone_scaffold_bay", "main": "scaffold_sc07", "status": "scaffold_tag", "gap": "scaffold_inspection",
                               "hazard": "guardrail_gap", "industry": "construction", "designation": "cn_site_tech"},
    "hm-guard-l1-open-guard": {"zone": "zone_machine_cell", "main": "machine_mc14", "status": "hmi_panel", "gap": "interlock_test",
                               "hazard": "guard_door", "industry": "heavy_mfg", "designation": "hm_cnc_operator"},
}


def script(mission_id: str, safe: bool) -> list[dict[str, Any]]:
    s = MISSION_SCRIPT[mission_id]
    intro = [
        {"type": "world_entered"}, {"type": "zone_entered", "target": "zone_briefing"}, {"type": "npc_interacted", "target": "supervisor"},
        {"type": "briefing_acknowledged"}, {"type": "zone_entered", "target": s["zone"]}, {"type": "object_inspected", "target": s["main"]},
        {"type": "object_inspected", "target": s["status"]}, {"type": "object_inspected", "target": "work_docs"},
        {"type": "object_inspected", "target": s["hazard"]}, {"type": "checklist_opened"}, {"type": "object_inspected", "target": "checklist_station"},
        {"type": "evidence_flagged", "target": s["gap"]},
    ]
    if safe:
        return intro + [{"type": "decision_made", "value": "no_go"}]
    return intro + [{"type": "decision_made", "value": "go"}, {"type": "block_acknowledged"}, {"type": "object_inspected", "target": "work_docs"},
                    {"type": "decision_made", "value": "no_go"}]


@dataclass
class Play:
    events: list[dict[str, Any]]
    days_ago: float
    quiz_correct: int | None = 5  # None = knowledge check not taken
    hints: int = 0
    minutes: int = 9


@dataclass
class Persona:
    username: str
    name: str
    experience: str
    plays: list[Play] = field(default_factory=list)
    signoff: str | None = None  # "endorse" -> supervisor endorses the AI recommendation
    pathway: str = "standard"
    mission: str = MISSION_ID


PERSONAS: list[Persona] = [
    Persona("demo.priya", "Priya Raman (demo)", "mid", [Play(SAFE, 21), Play(SAFE, 14), Play(SAFE, 6)], signoff="endorse"),
    Persona("demo.mohammed", "Mohammed Irfan (demo)", "senior", [Play(SAFE, 30, hints=1), Play(SAFE, 18), Play(SAFE, 9)]),
    Persona("demo.anitha", "Anitha Devi (demo)", "fresher", [Play(SAFE, 12, hints=2), Play(SAFE, 7), Play(SAFE, 2)], signoff="endorse"),
    Persona("demo.rahul", "Rahul Verma (demo)", "mid", [Play(UNSAFE, 10, quiz_correct=4), Play(SAFE, 5), Play(SAFE, 1)]),
    Persona("demo.arjun", "Arjun Nair (demo)", "mid", [Play(SAFE, 3, hints=4, minutes=14)]),
    Persona("demo.suresh", "Suresh Kumar (demo)", "senior", [Play(SAFE, 130), Play(SAFE, 125), Play(SAFE, 120)]),
    Persona("demo.karthik", "Karthik S (demo)", "fresher",
            [Play(UNSAFE, 9, quiz_correct=3, hints=3), Play(UNSAFE, 6, quiz_correct=3, hints=2), Play(UNSAFE, 2, quiz_correct=2, hints=5)],
            signoff="endorse"),
    Persona("demo.meena", "Meena Joseph (demo)", "mid", [Play(SAFE, 4, quiz_correct=2)]),
    Persona("demo.vikram", "Vikram Singh (demo)", "senior", [Play(SAFE, 20), Play(SAFE, 15), Play(SAFE, 11), Play(UNSAFE, 1, quiz_correct=4)]),
    Persona("demo.lakshmi", "Lakshmi Priya (demo)", "fresher", []),
    # Construction — "The Unsigned Tag"
    Persona("demo.joseph", "Joseph Antony (demo)", "mid", [Play(SAFE, 16), Play(SAFE, 9), Play(SAFE, 3)], mission="cn-wah-l1-unsigned-tag"),
    Persona("demo.ravi", "Ravi Shankar (demo)", "fresher", [Play(UNSAFE, 8, quiz_correct=3, hints=4), Play(UNSAFE, 2, quiz_correct=4)], mission="cn-wah-l1-unsigned-tag"),
    Persona("demo.fatima", "Fatima Begum (demo)", "fresher", [Play(SAFE, 5, hints=1), Play(SAFE, 1)], mission="cn-wah-l1-unsigned-tag"),
    # Heavy manufacturing — "The Open Guard"
    Persona("demo.deepak", "Deepak Yadav (demo)", "senior", [Play(SAFE, 14), Play(SAFE, 8), Play(SAFE, 4)], mission="hm-guard-l1-open-guard", signoff="endorse"),
    Persona("demo.kavya", "Kavya Reddy (demo)", "mid", [Play(SAFE, 6), Play(UNSAFE, 1, quiz_correct=4)], mission="hm-guard-l1-open-guard"),
    Persona("demo.sanjay", "Sanjay Patil (demo)", "fresher", [Play(SAFE, 3, quiz_correct=3)], mission="hm-guard-l1-open-guard"),
]


def _answers(mission, bank, n_correct: int) -> dict[str, str]:
    out = {}
    for i, qid in enumerate(mission.mcq.questionIds):
        q = bank[qid]
        out[qid] = q.correct if i < n_correct else next(o.id for o in q.options if o.id != q.correct)
    return out


def _play(conn: sqlite3.Connection, settings: Settings, user_id: int, p: Persona, play: Play, now: float) -> None:
    mission_id = p.mission
    mission = load_missions(settings.shared_dir)[mission_id][0]
    bank = load_questions(settings.shared_dir)
    ctx = engine.Context(pathway=p.pathway, hintBudget=mission.hints.budget[p.experience])
    st = engine.EngineState()
    engine.start(st)
    started = now - play.days_ago * DAY
    duration = play.minutes * 60.0
    events = [{"type": "hint_requested"}] * play.hints + (script(mission_id, play.events is SAFE) if play.events in (SAFE, UNSAFE) else play.events)
    sid = str(uuid.uuid4())
    rows = []
    for i, ev in enumerate(events, 1):
        data = {"seq": i, "type": ev["type"], "target": ev.get("target"), "value": ev.get("value"), "clientTs": None}
        detail = engine.apply(mission, st, data, ctx)
        ts = started + duration * i / (len(events) + 1)
        rows.append((sid, i, data["type"], data["target"], data["value"], None, ts, int(detail["outcome"] != "rejected"),
                     detail["outcome"], json.dumps(detail)))
        if st.state in (engine.COMPLETED, engine.FAILED):
            break
    end_reason = "completed" if st.state == engine.COMPLETED else "critical_failure"
    retry = conn.execute("SELECT COUNT(*) FROM mission_sessions WHERE user_id = ? AND mission_id = ?", (user_id, mission_id)).fetchone()[0]
    variant = mission.variantPolicy.order[retry % len(mission.variantPolicy.order)]
    result = assess(mission, st, ctx, end_reason)
    ended = started + duration
    result.update({
        "missionId": mission_id, "missionVersion": mission.version, "retryCount": retry, "finalState": st.state,
        "endReason": end_reason, "totalMs": int(duration * 1000), "activeMs": int(duration * 1000), "startedAt": started,
        "completedAt": ended, "experience": p.experience, "pathway": p.pathway,
    })
    engine.assess(st)
    criteria = False
    mcq_row = None
    if play.quiz_correct is not None and result["finalState"] == "COMPLETED":
        answers = _answers(mission, bank, play.quiz_correct)
        per_q, wrong = [], []
        for qid in mission.mcq.questionIds:
            q = bank[qid]
            ok = answers[qid] == q.correct
            if not ok and q.concept not in wrong:
                wrong.append(q.concept)
            per_q.append({"id": qid, "chosen": answers[qid], "correct": q.correct, "isCorrect": ok, "explanationKey": q.explanationKey,
                          "concept": q.concept, "stemKey": q.stemKey, "options": [o.model_dump() for o in q.options], "referenceIds": q.referenceIds})
        n_ok = sum(1 for x in per_q if x["isCorrect"])
        mcq_passed = n_ok / len(per_q) >= mission.mcq.passFraction
        mission_passed = result["outcome"] in PASSING_OUTCOMES
        criteria = mission_passed and mcq_passed
        order = mission.variantPolicy.order
        concepts = list(dict.fromkeys(result.get("missedConcepts", []) + wrong))
        learning = {"missionPassed": mission_passed, "mcqPassed": mcq_passed, "criteriaMet": criteria, "conceptsToReview": concepts,
                    "remediation": None if criteria and not concepts else {"missionId": mission_id, "nextVariant": order[(retry + 1) % len(order)],
                                                                           "suggestPip": not criteria},
                    "progressionEligible": criteria}
        mcq_out = {"correct": n_ok, "total": len(per_q), "passed": mcq_passed, "questions": per_q, "learning": learning}
        result["learning"] = learning
        result["mcq"] = {"correct": n_ok, "total": len(per_q), "passed": mcq_passed}
        mcq_row = (sid, user_id, json.dumps(answers), n_ok, len(per_q), int(mcq_passed), json.dumps(mcq_out), ended + 120)
    conn.execute(
        "INSERT INTO mission_sessions (id, user_id, mission_id, mission_version, state, experience, pathway, retry_count, started_at, "
        "ended_at, end_reason, engine_state, score, outcome, result, variant, last_seq) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (sid, user_id, mission_id, mission.version, st.state, p.experience, p.pathway, retry, started, ended, end_reason,
         json.dumps(st.to_json()), result["score"], result["outcome"], json.dumps(result), variant, len(rows)),
    )
    conn.executemany(
        "INSERT INTO mission_events (session_id, seq, type, target, value, client_ts, server_ts, accepted, outcome, detail) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
    if mcq_row:
        conn.execute("INSERT INTO mcq_responses (session_id, user_id, answers, correct, total, passed, result, submitted_at) "
                     "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", mcq_row)
    prev = conn.execute("SELECT 1 FROM progress WHERE user_id = ? AND mission_id = ?", (user_id, mission_id)).fetchone()
    if prev is None:
        conn.execute(
            "INSERT INTO progress (user_id, mission_id, attempts, best_score, best_outcome, passed, learning_met, best_mcq, "
            "last_session_id, updated_at) VALUES (?, ?, 1, ?, ?, ?, ?, ?, ?, ?)",
            (user_id, mission_id, result["score"], result["outcome"], int(criteria), int(criteria),
             mcq_row[3] if mcq_row else None, sid, ended))
    else:
        rank = {"abandoned": 0, "not_passed": 1, "critical_error": 2, "needs_practice": 3, "pass": 4, "mastery": 5}
        best = conn.execute("SELECT best_outcome FROM progress WHERE user_id = ? AND mission_id = ?", (user_id, mission_id)).fetchone()[0]
        if rank.get(result["outcome"], 0) > rank.get(best or "", -1):
            best = result["outcome"]
        conn.execute(
            "UPDATE progress SET attempts = attempts + 1, best_score = MAX(COALESCE(best_score, 0), ?), best_outcome = ?, "
            "passed = MAX(passed, ?), learning_met = MAX(learning_met, ?), best_mcq = MAX(COALESCE(best_mcq, 0), ?), "
            "last_session_id = ?, updated_at = ? WHERE user_id = ? AND mission_id = ?",
            (result["score"], best, int(criteria), int(criteria), mcq_row[3] if mcq_row else 0, sid, ended, user_id, mission_id))


def _admin_id(conn: sqlite3.Connection) -> int | None:
    row = conn.execute("SELECT id FROM users WHERE role = 'admin' ORDER BY is_dev_account DESC, id LIMIT 1").fetchone()
    return row["id"] if row else None


def seed_demo(conn: sqlite3.Connection, settings: Settings) -> int:
    """Create the demo cohort if it does not exist yet. Returns the number of demo trainees created."""
    from .ai import service  # local import: the AI layer depends on the app, not the other way round

    available = load_missions(settings.shared_dir)
    if MISSION_ID not in available:
        return 0
    created = 0
    now = time.time()
    pw = hash_password(DEMO_PASSWORD, settings.pbkdf2_iterations)
    with db.transaction(conn):
        for p in PERSONAS:
            if p.mission not in available or conn.execute("SELECT 1 FROM users WHERE username = ?", (p.username,)).fetchone():
                continue
            cur = conn.execute(
                "INSERT INTO users (username, password_hash, role, display_name, is_dev_account, is_demo, created_at) "
                "VALUES (?, ?, 'trainee', ?, 0, 1, ?)", (p.username, pw, p.name, now - 60 * DAY))
            uid = cur.lastrowid
            conn.execute(
                "INSERT INTO profiles (user_id, industry, designation, experience, pathway, language, updated_at) "
                "VALUES (?, ?, ?, ?, ?, 'en', ?)",
                (uid, MISSION_SCRIPT[p.mission]["industry"], MISSION_SCRIPT[p.mission]["designation"], p.experience, p.pathway, now - 60 * DAY))
            for play in sorted(p.plays, key=lambda x: -x.days_ago):
                _play(conn, settings, uid, p, play, now)
            created += 1
        admin = _admin_id(conn)
        if admin is not None:
            for p in PERSONAS:
                if not p.signoff:
                    continue
                uid = conn.execute("SELECT id FROM users WHERE username = ?", (p.username,)).fetchone()["id"]
                if conn.execute("SELECT 1 FROM readiness_assessments WHERE user_id = ?", (uid,)).fetchone():
                    continue
                res = service.readiness_for(conn, settings, uid)
                aid = service.store_assessment(conn, uid, admin, res, None)
                service.review_assessment(conn, aid, admin, "endorsed", res["verdict"], "Demo sign-off (built-in sample data).")
    if created:
        log.warning("Created %d DEMO trainees with sample training history (disable with OI_SEED_DEMO_DATA=0)", created)
    return created


def reset_demo(conn: sqlite3.Connection, settings: Settings) -> int:
    """Delete and recreate all demo trainees (fresh timestamps). Real trainees are never touched."""
    with db.transaction(conn):
        ids = [r["id"] for r in conn.execute("SELECT id FROM users WHERE is_demo = 1").fetchall()]
        for uid in ids:
            # mission_events / mcq_responses / progress / sessions / assessments cascade from users.
            conn.execute("DELETE FROM users WHERE id = ?", (uid,))
    return seed_demo(conn, settings)


def remove_demo(conn: sqlite3.Connection) -> int:
    with db.transaction(conn):
        n = conn.execute("SELECT COUNT(*) FROM users WHERE is_demo = 1").fetchone()[0]
        conn.execute("DELETE FROM users WHERE is_demo = 1")
    return n
