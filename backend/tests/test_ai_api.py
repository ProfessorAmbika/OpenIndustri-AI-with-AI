from __future__ import annotations

import json

from app.config import SHARED_DIR

from .conftest import login
from .test_sessions import HAPPY, MID, seqd

UNSAFE = HAPPY[:12] + [
    {"type": "decision_made", "value": "go"},
    {"type": "block_acknowledged"},
    {"type": "object_inspected", "target": "work_docs"},
    {"type": "decision_made", "value": "no_go"},
]
ALL_RIGHT = {q["id"]: q["correct"] for q in json.loads((SHARED_DIR / "content" / "questions.json").read_text(encoding="utf-8"))["questions"]
             if MID in q["missionIds"]}


def play(c, events, answers=None):
    r = c.post("/api/sessions", json={"missionId": MID})
    assert r.status_code == 201, r.json()
    sid = r.json()["id"]
    assert c.post(f"/api/sessions/{sid}/events", json={"events": seqd(events)}).status_code == 200
    if answers is not None:
        assert c.post(f"/api/sessions/{sid}/mcq", json={"answers": answers}).status_code == 200
    return sid


def admin_client(make_client):
    a = make_client()
    assert login(a, "admin.dev", "Admin#2026", "admin").status_code == 200
    return a


class FakeProvider:
    name, model = "fake", "fake-1"

    def __init__(self, reply):
        self.reply = reply
        self.calls = 0

    def complete(self, system, user, max_tokens=900):
        self.calls += 1
        return self.reply


def test_status_and_auth(client, trainee):
    s = trainee.get("/api/ai/status").json()
    assert s["narrativeEnabled"] is False and "readiness" in s["agents"]
    client.post("/api/auth/logout")
    assert client.get("/api/ai/status").status_code == 401


def test_trainee_readiness_flow(trainee):
    r = trainee.get("/api/ai/readiness/me").json()
    assert r["assessment"]["verdict"] == "insufficient_evidence" and r["review"] is None
    play(trainee, UNSAFE)
    r = trainee.get("/api/ai/readiness/me").json()
    assert r["assessment"]["verdict"] == "not_ready"
    assert any(g["code"] == "latest_critical_error" for g in r["assessment"]["gates"])


def test_coach_endpoint(trainee, make_client):
    sid = play(trainee, HAPPY)
    fb = trainee.get(f"/api/ai/coach/{sid}").json()
    assert fb["headline"] == "awaiting_quiz" and fb["narrative"] is None
    trainee.post(f"/api/sessions/{sid}/mcq", json={"answers": ALL_RIGHT})
    fb = trainee.get(f"/api/ai/coach/{sid}?lang=hi").json()
    assert fb["headline"] == "excellent"
    # Another trainee cannot read it.
    other = make_client()
    other.post("/api/auth/register", json={"username": "other.user", "password": "Passw0rd!", "display_name": "Other"})
    assert login(other, "other.user", "Passw0rd!").status_code == 200
    assert other.get(f"/api/ai/coach/{sid}").status_code == 404


def test_admin_only_endpoints(trainee):
    assert trainee.get("/api/admin/readiness").status_code == 403
    assert trainee.get("/api/admin/insights").status_code == 403


def test_admin_assess_and_signoff(trainee, make_client):
    play(trainee, HAPPY, ALL_RIGHT)
    admin = admin_client(make_client)
    rows = admin.get("/api/admin/readiness").json()
    dev = next(r for r in rows if r["username"] == "trainee.dev")
    assert dev["verdict"] in ("supervised", "not_ready") and dev["review"] is None and dev["reviewCurrent"] is False

    detail = admin.get(f"/api/admin/readiness/{dev['userId']}").json()
    assert detail["assessment"]["verdict"] == dev["verdict"] and detail["history"] == []

    a = admin.post(f"/api/admin/readiness/{dev['userId']}/assess", json={"language": "en"})
    assert a.status_code == 201
    aid = a.json()["id"]
    assert a.json()["narrative"] is None  # no provider configured

    # Override without justification is refused.
    r = admin.post(f"/api/admin/readiness/assessments/{aid}/review", json={"decision": "overridden", "finalVerdict": "ready"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "OVERRIDE_NOTE_REQUIRED"
    r = admin.post(f"/api/admin/readiness/assessments/{aid}/review", json={"decision": "overridden", "finalVerdict": dev["verdict"], "note": "x" * 20})
    assert r.json()["error"]["code"] == "OVERRIDE_VERDICT_REQUIRED"

    r = admin.post(f"/api/admin/readiness/assessments/{aid}/review", json={"decision": "endorsed"})
    assert r.status_code == 200 and r.json()["finalVerdict"] == dev["verdict"] and r.json()["upgradedByReviewer"] is False
    r = admin.post(f"/api/admin/readiness/assessments/{aid}/review", json={"decision": "endorsed"})
    assert r.status_code == 409

    me = trainee.get("/api/ai/readiness/me").json()
    assert me["review"]["finalVerdict"] == dev["verdict"] and me["reviewCurrent"] is True
    assert "reviewerId" not in me["review"]

    # New evidence makes the sign-off out of date.
    play(trainee, UNSAFE)
    assert trainee.get("/api/ai/readiness/me").json()["reviewCurrent"] is False


def test_superseded_assessment_cannot_be_signed(trainee, make_client):
    admin = admin_client(make_client)
    uid = next(r["userId"] for r in admin.get("/api/admin/readiness").json() if r["username"] == "trainee.dev")
    first = admin.post(f"/api/admin/readiness/{uid}/assess", json={}).json()["id"]
    admin.post(f"/api/admin/readiness/{uid}/assess", json={})
    r = admin.post(f"/api/admin/readiness/assessments/{first}/review", json={"decision": "endorsed"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "ASSESSMENT_SUPERSEDED"


def test_override_with_note(trainee, make_client):
    play(trainee, UNSAFE)
    admin = admin_client(make_client)
    uid = next(r["userId"] for r in admin.get("/api/admin/readiness").json() if r["username"] == "trainee.dev")
    aid = admin.post(f"/api/admin/readiness/{uid}/assess", json={}).json()["id"]
    r = admin.post(f"/api/admin/readiness/assessments/{aid}/review",
                   json={"decision": "overridden", "finalVerdict": "supervised", "note": "Verified isolation practice in the field today."})
    assert r.status_code == 200 and r.json()["upgradedByReviewer"] is True and r.json()["finalVerdict"] == "supervised"


def test_unknown_trainee(make_client):
    admin = admin_client(make_client)
    assert admin.get("/api/admin/readiness/9999").status_code == 404
    assert admin.post("/api/admin/readiness/9999/assess", json={}).status_code == 404
    me = admin.get("/api/auth/me").json()["user"]["id"]  # an admin is not a trainee
    assert admin.get(f"/api/admin/readiness/{me}").status_code == 404


def test_insights_and_narrative_with_fake_provider(trainee, make_client):
    play(trainee, UNSAFE)
    admin = admin_client(make_client)
    ins = admin.get("/api/admin/insights").json()
    assert ins["readinessDistribution"]["not_ready"] == 1 and ins["narrative"] is None

    fake = FakeProvider('{"echo": "not_ready", "summary": "Needs more practice.", "points": ["Stop when evidence is missing."]}')
    admin.app.state.ai_narrator.provider = fake
    uid = next(r["userId"] for r in admin.get("/api/admin/readiness").json() if r["username"] == "trainee.dev")
    a = admin.post(f"/api/admin/readiness/{uid}/assess", json={"language": "ta"}).json()
    assert a["narrative"]["summary"] == "Needs more practice." and a["narrative"]["language"] == "ta"
    admin.post(f"/api/admin/readiness/{uid}/assess", json={"language": "ta"})
    assert fake.calls == 1  # cached by fingerprint + language
    assert admin.get("/api/ai/status").json()["narrativeEnabled"] is True


def test_demo_endpoints(make_client):
    admin = admin_client(make_client)
    assert admin.get("/api/admin/demo").json()["demoTrainees"] == 0  # tests run with demo seeding off
    r = admin.post("/api/admin/demo/reset")
    from app.demo import PERSONAS

    assert r.status_code == 200 and r.json()["demoTrainees"] == len(PERSONAS)
    rows = admin.get("/api/admin/readiness").json()
    demo_rows = [x for x in rows if x["isDemo"]]
    assert len(demo_rows) == len(PERSONAS)
    assert {x["verdict"] for x in demo_rows} == {"ready", "supervised", "not_ready", "insufficient_evidence"}
    karthik = next(x for x in demo_rows if x["username"] == "demo.karthik")
    assert karthik["topReason"]["group"] == "gate"
    assert next(x for x in demo_rows if x["username"] == "demo.priya")["topReason"] is None
    # A demo trainee can log in and see their own data.
    t = make_client()
    assert login(t, "demo.rahul", "Demo#2026").status_code == 200
    assert t.get("/api/ai/readiness/me").json()["assessment"]["verdict"] == "supervised"
    assert admin.delete("/api/admin/demo").json()["removed"] == len(PERSONAS)
