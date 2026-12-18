"""AI agent tests driven by the real mission engine and scorer.

These tests need no web framework, so they also run with `--noconftest`.
"""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path

import pytest

from app import db, engine
from app.ai import service
from app.ai.evidence import Attempt
from app.ai.llm import LLMError, make_provider
from app.ai.narrator import Narrator
from app.ai.policy import load_policy
from app.config import REPO_DIR, Settings
from app.content import load_missions, load_questions
from app.scoring import assess
from app.seed import initialise

MID = "og-hazrec-l1-silent-pump"
SAFE = [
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
    {"type": "decision_made", "value": "no_go"},
]
UNSAFE = SAFE[:12] + [
    {"type": "decision_made", "value": "go"},
    {"type": "block_acknowledged"},
    {"type": "object_inspected", "target": "work_docs"},
    {"type": "decision_made", "value": "no_go"},
]


# ---------------------------------------------------------------- fixtures / helpers
@pytest.fixture()
def settings(tmp_path: Path) -> Settings:
    return Settings(db_path=tmp_path / "ai.db", pbkdf2_iterations=1000, seed_demo_data=False)


@pytest.fixture()
def conn(settings: Settings):
    initialise(settings)
    c = db.connect(settings.db_path)
    yield c
    c.close()


def uid(conn, username="trainee.dev") -> int:
    return conn.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()["id"]


def set_profile(conn, user_id: int, **fields):
    for k, v in fields.items():
        conn.execute(f"UPDATE profiles SET {k} = ? WHERE user_id = ?", (v, user_id))


def record_attempt(conn, settings, user_id, events, mcq_correct: int | None = 5, started_at: float | None = None,
                   hints: int = 0) -> str:
    """Play `events` through the real engine, score it, and store it like the API does."""
    mission = load_missions(settings.shared_dir)[MID][0]
    prof = conn.execute("SELECT experience, pathway FROM profiles WHERE user_id = ?", (user_id,)).fetchone()
    ctx = engine.Context(pathway=prof["pathway"], hintBudget=mission.hints.budget[prof["experience"]])
    st = engine.EngineState()
    engine.start(st)
    evs = [{"type": "hint_requested", "target": None, "value": None}] * hints + events
    for i, ev in enumerate(evs, 1):
        engine.apply(mission, st, {"seq": i, "target": None, "value": None, **ev}, ctx)
    retry = conn.execute("SELECT COUNT(*) FROM mission_sessions WHERE user_id = ? AND mission_id = ?", (user_id, MID)).fetchone()[0]
    variant = mission.variantPolicy.order[retry % len(mission.variantPolicy.order)]
    end_reason = "completed" if st.state == engine.COMPLETED else "critical_failure"
    result = assess(mission, st, ctx, end_reason)
    t0 = started_at or time.time()
    result.update({"missionId": MID, "finalState": st.state, "endReason": end_reason, "totalMs": 60000, "activeMs": 60000,
                   "startedAt": t0, "completedAt": t0 + 60, "experience": prof["experience"], "pathway": prof["pathway"]})
    sid = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO mission_sessions (id, user_id, mission_id, mission_version, state, experience, pathway, retry_count, started_at, "
        "engine_state, score, outcome, result, variant, end_reason) VALUES (?, ?, ?, ?, 'ASSESSED', ?, ?, ?, ?, '{}', ?, ?, ?, ?, ?)",
        (sid, user_id, MID, mission.version, prof["experience"], prof["pathway"], retry, t0, result["score"], result["outcome"],
         json.dumps(result), variant, end_reason),
    )
    criteria = False
    if mcq_correct is not None and st.state == engine.COMPLETED:
        bank = load_questions(settings.shared_dir)
        qs = []
        for i, qid in enumerate(mission.mcq.questionIds):
            q = bank[qid]
            ok = i < mcq_correct
            qs.append({"id": qid, "concept": q.concept, "isCorrect": ok})
        passed = mcq_correct / len(qs) >= mission.mcq.passFraction
        conn.execute("INSERT INTO mcq_responses VALUES (?, ?, '{}', ?, ?, ?, ?, ?)",
                     (sid, user_id, mcq_correct, len(qs), int(passed), json.dumps({"questions": qs}), t0 + 90))
        criteria = passed and result["outcome"] in ("mastery", "pass")
    prev = conn.execute("SELECT 1 FROM progress WHERE user_id = ? AND mission_id = ?", (user_id, MID)).fetchone()
    if prev is None:
        conn.execute("INSERT INTO progress (user_id, mission_id, attempts, best_score, best_outcome, passed, learning_met, updated_at) "
                     "VALUES (?, ?, 1, ?, ?, ?, ?, ?)", (user_id, MID, result["score"], result["outcome"], int(criteria), int(criteria), t0))
    else:
        conn.execute("UPDATE progress SET attempts = attempts + 1, best_score = MAX(best_score, ?), passed = MAX(passed, ?), "
                     "learning_met = MAX(learning_met, ?) WHERE user_id = ? AND mission_id = ?",
                     (result["score"], int(criteria), int(criteria), user_id, MID))
    return sid


def codes(items):
    return [i["code"] for i in items]


# ---------------------------------------------------------------- policy
def test_policy_loads_and_is_consistent(settings):
    pol = load_policy(settings.shared_dir)
    assert abs(sum(pol.weights.values()) - 1) < 1e-9
    assert pol.thresholds.supervised <= pol.thresholds.ready
    assert "stop_work_authority" in pol.safetyCriticalConcepts


# ---------------------------------------------------------------- readiness agent
def test_no_training_is_insufficient_evidence(conn, settings):
    r = service.readiness_for(conn, settings, uid(conn))
    assert r["verdict"] == "insufficient_evidence" and r["score"] is None
    assert codes(r["gates"]) == ["no_completed_attempt"]
    assert codes(r["actions"]) == ["complete_mission"]
    assert r["requiresSignoff"] is True


def test_incomplete_profile_is_insufficient_evidence(conn, settings):
    r = service.readiness_for(conn, settings, uid(conn, "trainee.new"))
    assert r["verdict"] == "insufficient_evidence"
    assert codes(r["gates"]) == ["no_required_missions"]


def test_unsafe_go_decision_blocks_site_entry(conn, settings):
    u = uid(conn)
    record_attempt(conn, settings, u, UNSAFE)
    r = service.readiness_for(conn, settings, u)
    assert r["verdict"] == "not_ready"
    gate_codes = codes(r["gates"])
    assert "latest_critical_error" in gate_codes and "critical_concept_missed" in gate_codes
    assert "revisit_stop_work" in codes(r["actions"]) and "retry_mission" in codes(r["actions"])
    safety = next(f for f in r["factors"] if f["id"] == "safety_behaviour")
    assert safety["score"] <= 40


def test_failed_knowledge_check_blocks_site_entry(conn, settings):
    u = uid(conn)
    record_attempt(conn, settings, u, SAFE, mcq_correct=2)
    r = service.readiness_for(conn, settings, u)
    assert r["verdict"] == "not_ready"
    assert "latest_mcq_failed" in codes(r["gates"]) and "retake_knowledge" in codes(r["actions"])


def test_quiz_not_taken_blocks(conn, settings):
    u = uid(conn)
    record_attempt(conn, settings, u, SAFE, mcq_correct=None)
    r = service.readiness_for(conn, settings, u)
    assert r["verdict"] == "not_ready" and "latest_mcq_missing" in codes(r["gates"])


def test_single_good_attempt_fresher_is_supervised_only(conn, settings):
    u = uid(conn)  # trainee.dev is a fresher
    record_attempt(conn, settings, u, SAFE)
    r = service.readiness_for(conn, settings, u)
    assert r["verdict"] == "supervised"
    assert {"few_passing_attempts", "few_variants", "fresher_supervision"} <= set(codes(r["caps"]))
    assert "buddy_first_visits" in codes(r["actions"]) and "supervisor_signoff_required" in codes(r["actions"])
    assert r["confidence"] == "low"


def test_consistent_mid_level_trainee_is_ready(conn, settings):
    u = uid(conn)
    set_profile(conn, u, experience="mid")
    for _ in range(3):
        record_attempt(conn, settings, u, SAFE)
    r = service.readiness_for(conn, settings, u)
    assert r["verdict"] == "ready", (r["gates"], r["caps"])
    assert r["score"] >= 90 and r["confidence"] == "high"
    assert r["gates"] == [] and r["caps"] == []
    assert "supervisor_field_check" in codes(r["actions"])


def test_recovery_after_unsafe_attempt_is_capped(conn, settings):
    u = uid(conn)
    set_profile(conn, u, experience="mid")
    record_attempt(conn, settings, u, SAFE)
    record_attempt(conn, settings, u, UNSAFE)
    record_attempt(conn, settings, u, SAFE)
    r = service.readiness_for(conn, settings, u)
    # Latest attempt is safe, but a recent unsafe decision keeps it at "supervised".
    assert r["verdict"] == "supervised"
    assert "recent_critical_error" in codes(r["caps"])


def test_regression_after_ready_returns_not_ready(conn, settings):
    u = uid(conn)
    set_profile(conn, u, experience="mid")
    for _ in range(3):
        record_attempt(conn, settings, u, SAFE)
    record_attempt(conn, settings, u, UNSAFE)
    assert service.readiness_for(conn, settings, u)["verdict"] == "not_ready"


def test_stale_evidence_caps_verdict(conn, settings):
    u = uid(conn)
    set_profile(conn, u, experience="senior")
    old = time.time() - 200 * 86400
    for i in range(3):
        record_attempt(conn, settings, u, SAFE, started_at=old + i)
    r = service.readiness_for(conn, settings, u)
    assert r["verdict"] == "supervised" and "stale_evidence" in codes(r["caps"])
    assert "refresh_training" in codes(r["actions"])


def test_pip_suggested_after_repeated_failures(conn, settings):
    u = uid(conn)
    record_attempt(conn, settings, u, UNSAFE)
    record_attempt(conn, settings, u, UNSAFE)
    r = service.readiness_for(conn, settings, u)
    assert "switch_to_pip" in codes(r["actions"])


def test_fingerprint_is_stable(conn, settings):
    u = uid(conn)
    record_attempt(conn, settings, u, SAFE)
    a = service.readiness_for(conn, settings, u)
    b = service.readiness_for(conn, settings, u)
    assert a["fingerprint"] == b["fingerprint"]
    record_attempt(conn, settings, u, SAFE)
    assert service.readiness_for(conn, settings, u)["fingerprint"] != a["fingerprint"]


# ---------------------------------------------------------------- coach agent
def test_coach_safe_attempt(conn, settings):
    u = uid(conn)
    sid = record_attempt(conn, settings, u, SAFE)
    fb = service.coach_for_session(conn, settings, u, sid)
    assert fb["headline"] == "excellent"
    assert {"stopped_unsafe_work", "found_isolation_gap", "no_hints", "perfect_quiz"} <= set(codes(fb["strengths"]))
    assert codes(fb["nextSteps"])[0] == "try_new_variant" and fb["nextSteps"][0]["params"]["variant"] == "B"


def test_coach_unsafe_then_improved(conn, settings):
    u = uid(conn)
    s1 = record_attempt(conn, settings, u, UNSAFE)
    fb1 = service.coach_for_session(conn, settings, u, s1)
    assert fb1["headline"] == "unsafe_decision"
    assert codes(fb1["improvements"])[0] == "unsafe_decision_first"
    missed = [i for i in fb1["improvements"] if i["code"] == "missed_concept"]
    assert missed and missed[0]["params"]["safetyCritical"] is True
    s2 = record_attempt(conn, settings, u, SAFE)
    fb2 = service.coach_for_session(conn, settings, u, s2)
    assert {"improved_score", "no_repeat_critical"} <= set(codes(fb2["strengths"]))


def test_coach_hints_and_quiz_pending(conn, settings):
    u = uid(conn)
    sid = record_attempt(conn, settings, u, SAFE, mcq_correct=None, hints=4)
    fb = service.coach_for_session(conn, settings, u, sid)
    assert fb["headline"] == "awaiting_quiz"
    assert "many_hints" in codes(fb["improvements"]) and codes(fb["nextSteps"])[0] == "take_quiz"


def test_coach_other_users_session_is_none(conn, settings):
    u = uid(conn)
    sid = record_attempt(conn, settings, u, SAFE)
    assert service.coach_for_session(conn, settings, uid(conn, "trainee.new"), sid) is None


# ---------------------------------------------------------------- cohort insights
def test_cohort_insights(conn, settings):
    u = uid(conn)
    record_attempt(conn, settings, u, UNSAFE)
    record_attempt(conn, settings, u, UNSAFE)
    record_attempt(conn, settings, u, UNSAFE)
    ins = service.cohort_insights(conn, settings)
    n_trainees = conn.execute("SELECT COUNT(*) FROM users WHERE role = 'trainee'").fetchone()[0]
    assert ins["trainees"] == n_trainees and ins["readinessDistribution"]["not_ready"] == 1
    assert ins["readinessDistribution"]["insufficient_evidence"] == n_trainees - 1
    assert ins["atRisk"] == [{"userId": u, "attempts": 3, "score": ins["atRisk"][0]["score"]}]
    assert any(g["concept"] == "stopped_not_safe" for g in ins["conceptGaps"])
    assert any(v["criticalRate"] == 100 for v in ins["variants"])
    rec = codes(ins["recommendations"])
    assert "mentor_at_risk" in rec and "encourage_completion" in rec


# ---------------------------------------------------------------- sign-off storage
def test_store_and_review_assessment(conn, settings):
    u = uid(conn)
    admin = uid(conn, "admin.dev")
    record_attempt(conn, settings, u, SAFE)
    res = service.readiness_for(conn, settings, u)
    aid = service.store_assessment(conn, u, admin, res, None)
    service.review_assessment(conn, aid, admin, "endorsed", res["verdict"], None)
    rev = service.latest_review(conn, u)
    assert rev["finalVerdict"] == "supervised" and rev["reviewerName"] == "Dev Administrator"
    assert rev["fingerprint"] == service.readiness_for(conn, settings, u)["fingerprint"]
    assert service.is_upgrade("supervised", "ready") and not service.is_upgrade("ready", "not_ready")


# ---------------------------------------------------------------- narrator guardrails
class FakeProvider:
    name, model = "fake", "fake-1"

    def __init__(self, reply: str | Exception):
        self.reply = reply
        self.calls: list[tuple[str, str]] = []

    def complete(self, system: str, user: str, max_tokens: int = 900) -> str:
        self.calls.append((system, user))
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


def _ready_result(conn, settings):
    u = uid(conn)
    record_attempt(conn, settings, u, UNSAFE)
    return service.readiness_for(conn, settings, u)


def test_narrator_accepts_valid_reply_in_language(conn, settings):
    res = _ready_result(conn, settings)
    fake = FakeProvider('Sure: {"echo": "not_ready", "summary": "Not ready yet.", "points": ["Redo the mission.", 5, ""]}')
    out = Narrator(fake, REPO_DIR).readiness(res, "ta")
    assert out == {"summary": "Not ready yet.", "points": ["Redo the mission."], "provider": "fake", "model": "fake-1", "language": "ta"}
    system, user = fake.calls[0]
    assert "Tamil" in system
    # Pseudonymous: no names, usernames or session ids are sent.
    assert "trainee.dev" not in user and "Dev Trainee" not in user and "sessionId" not in user
    assert "sessionId" in res["evidence"]["trend"][0]  # original result untouched


def test_narrator_rejects_contradicting_verdict(conn, settings):
    res = _ready_result(conn, settings)
    fake = FakeProvider('{"echo": "ready", "summary": "Good to go to site!", "points": []}')
    assert Narrator(fake, REPO_DIR).readiness(res, "en") is None


def test_narrator_handles_errors_and_garbage(conn, settings):
    res = _ready_result(conn, settings)
    assert Narrator(FakeProvider(LLMError("down")), REPO_DIR).readiness(res, "en") is None
    assert Narrator(FakeProvider("no json here"), REPO_DIR).readiness(res, "en") is None
    assert Narrator(None, REPO_DIR).readiness(res, "en") is None


def test_narrative_cache(conn, settings):
    res = _ready_result(conn, settings)
    fake = FakeProvider('{"echo": "not_ready", "summary": "s", "points": []}')
    n = Narrator(fake, REPO_DIR)
    for _ in range(3):
        out = service.cached_narrative(conn, n, "readiness", res["fingerprint"], "en", lambda: n.readiness(res, "en"))
    assert out["summary"] == "s" and len(fake.calls) == 1


def test_make_provider():
    assert make_provider("none", None, None, None, 5) is None
    assert make_provider("bogus", None, None, None, 5) is None
    p = make_provider("ollama", None, None, None, 5)
    assert p.name == "ollama" and p.model == "llama3.1"
    a = make_provider("anthropic", None, None, None, 5)
    with pytest.raises(LLMError):
        a.complete("s", "u")  # no key configured -> clean error, no network call


def test_attempt_properties():
    a = Attempt(sessionId="x", missionId=MID, variant="A", startedAt=0, completedAt=1, outcome="pass", score=80,
                finalState="COMPLETED", endReason="completed", experience="mid", pathway="standard", hintBudget=3,
                counters={"criticalErrors": 0}, missedConcepts=["a"], criticalCounts={}, completedSteps=[], activeMs=1,
                mcqCorrect=4, mcqTotal=5, mcqPassed=True, mcqWrongConcepts=["b", "a"])
    assert a.criteria_met and a.mcq_pct == 80 and a.all_missed_concepts() == ["a", "b"]


# ---------------------------------------------------------------- built-in demo data
def test_demo_data_covers_every_verdict(tmp_path):
    from app import demo

    s = Settings(db_path=tmp_path / "demo.db", pbkdf2_iterations=1000, seed_demo_data=True)
    initialise(s)
    initialise(s)  # idempotent: a restart must not duplicate demo trainees
    c = db.connect(s.db_path)
    try:
        assert c.execute("SELECT COUNT(*) FROM users WHERE is_demo = 1").fetchone()[0] == len(demo.PERSONAS)
        rows = {r["user"]["username"]: r for r in service.cohort_rows(c, s)}
        verdicts = {u: r["readiness"]["verdict"] for u, r in rows.items() if u.startswith("demo.")}
        assert verdicts["demo.priya"] == "ready" and verdicts["demo.mohammed"] == "ready"
        assert verdicts["demo.anitha"] == "supervised" and verdicts["demo.rahul"] == "supervised"
        assert verdicts["demo.suresh"] == "supervised"  # stale evidence
        assert verdicts["demo.karthik"] == "not_ready" and verdicts["demo.vikram"] == "not_ready" and verdicts["demo.meena"] == "not_ready"
        assert verdicts["demo.lakshmi"] == "insufficient_evidence"
        assert rows["demo.priya"]["reviewCurrent"] is True  # demo sign-off is present and current
        # Demo sessions are real, complete records: coach feedback works on them.
        uid = rows["demo.karthik"]["user"]["id"]
        sid = c.execute("SELECT id FROM mission_sessions WHERE user_id = ? ORDER BY started_at DESC", (uid,)).fetchone()["id"]
        assert service.coach_for_session(c, s, uid, sid)["headline"] == "unsafe_decision"
        assert c.execute("SELECT COUNT(*) FROM mission_events WHERE session_id = ?", (sid,)).fetchone()[0] > 10

        # Reset / remove never touch real trainees.
        real = c.execute("SELECT id FROM users WHERE username = 'trainee.dev'").fetchone()["id"]
        record_attempt(c, s, real, SAFE)
        assert demo.reset_demo(c, s) == len(demo.PERSONAS)
        assert demo.remove_demo(c) == len(demo.PERSONAS)
        assert c.execute("SELECT COUNT(*) FROM users WHERE is_demo = 1").fetchone()[0] == 0
        assert c.execute("SELECT COUNT(*) FROM mission_sessions WHERE user_id = ?", (real,)).fetchone()[0] == 1
        assert c.execute("SELECT COUNT(*) FROM mission_sessions s LEFT JOIN users u ON u.id = s.user_id WHERE u.id IS NULL").fetchone()[0] == 0
    finally:
        c.close()


def test_unsafe_trainee_gets_no_safety_critical_strengths_and_unsafe_reason_first(conn, settings):
    u = uid(conn)
    record_attempt(conn, settings, u, UNSAFE)
    record_attempt(conn, settings, u, UNSAFE)
    r = service.readiness_for(conn, settings, u)
    pol = load_policy(settings.shared_dir)
    assert not set(r["strengths"]) & set(pol.safetyCriticalConcepts)
    assert r["gates"][0]["code"] == "latest_critical_error"  # the most safety-relevant reason leads
    assert r["caps"][0]["code"] == "recent_critical_error"


def test_fixed_gaps_are_marked_resolved(conn, settings):
    u = uid(conn)
    set_profile(conn, u, experience="mid")
    record_attempt(conn, settings, u, UNSAFE)
    record_attempt(conn, settings, u, SAFE)
    r = service.readiness_for(conn, settings, u)
    assert r["gaps"] and all(g["current"] is False for g in r["gaps"])
    assert "review_concepts" not in codes(r["actions"])  # nothing left to review in the latest attempt
