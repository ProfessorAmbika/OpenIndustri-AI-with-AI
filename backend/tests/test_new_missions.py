"""Construction ("The Unsigned Tag") and heavy-manufacturing ("The Open Guard") missions."""
from __future__ import annotations

import json

import pytest

from app.config import SHARED_DIR
from app.content import load_catalogue, load_missions, load_questions, validate_mission_links

from .conftest import login
from .test_engine_vectors import CASES

NEW = {
    "cn-wah-l1-unsigned-tag": {"user": "trainee.build", "category": "cn_working_at_heights", "zone": "zone_scaffold_bay", "main": "scaffold_sc07",
                               "status": "scaffold_tag", "hazard": "guardrail_gap", "gap": "scaffold_inspection", "world": "construction"},
    "hm-guard-l1-open-guard": {"user": "trainee.factory", "category": "hm_machine_guarding", "zone": "zone_machine_cell", "main": "machine_mc14",
                               "status": "hmi_panel", "hazard": "guard_door", "gap": "interlock_test", "world": "factory"},
}


def happy(cfg):
    return [
        {"type": "world_entered"}, {"type": "zone_entered", "target": "zone_briefing"}, {"type": "npc_interacted", "target": "supervisor"},
        {"type": "briefing_acknowledged"}, {"type": "zone_entered", "target": cfg["zone"]}, {"type": "object_inspected", "target": cfg["main"]},
        {"type": "object_inspected", "target": cfg["status"]}, {"type": "object_inspected", "target": "work_docs"},
        {"type": "object_inspected", "target": cfg["hazard"]}, {"type": "checklist_opened"},
        {"type": "object_inspected", "target": "checklist_station"}, {"type": "evidence_flagged", "target": cfg["gap"]},
        {"type": "decision_made", "value": "no_go"},
    ]


def answers(mission_id):
    bank = load_questions(SHARED_DIR)
    mission = load_missions(SHARED_DIR)[mission_id][0]
    return {qid: bank[qid].correct for qid in mission.mcq.questionIds}


@pytest.mark.parametrize("mission_id", list(NEW))
def test_content_is_valid_and_linked(mission_id):
    cat = load_catalogue(SHARED_DIR)
    assert mission_id in cat.missions
    mission = load_missions(SHARED_DIR)[mission_id][0]
    validate_mission_links(mission, SHARED_DIR)
    assert mission.scene.id == NEW[mission_id]["world"]
    ind = cat.industry(mission.industry)
    for d in mission.designations:
        assert mission.category in next(x for x in ind.designations if x.id == d).categories
    assert any(v["mission"] == mission_id for _, v in CASES)


@pytest.mark.parametrize("mission_id", list(NEW))
def test_full_playthrough_and_knowledge_check(make_client, mission_id):
    cfg = NEW[mission_id]
    c = make_client()
    assert login(c, cfg["user"]).status_code == 200
    grid = c.get("/api/missions").json()["categories"]
    level1 = next(cat for cat in grid if cat["category"] == cfg["category"])["levels"][0]
    assert level1["status"] == "available" and level1["missionId"] == mission_id
    s = c.post("/api/sessions", json={"missionId": mission_id})
    assert s.status_code == 201, s.json()
    sid = s.json()["id"]
    assert c.get(f"/api/sessions/{sid}/mission").json()["activeVariant"] == "A"
    events = [dict(e, seq=i) for i, e in enumerate(happy(cfg), 1)]
    body = c.post(f"/api/sessions/{sid}/events", json={"events": events}).json()
    res = body["session"]["result"]
    assert body["session"]["state"] == "ASSESSED" and res["outcome"] == "mastery" and res["score"] == 100
    mcq = c.post(f"/api/sessions/{sid}/mcq", json={"answers": answers(mission_id)}).json()
    assert mcq["passed"] and mcq["learning"]["criteriaMet"]
    coach = c.get(f"/api/ai/coach/{sid}").json()
    assert coach["headline"] == "excellent"
    readiness = c.get("/api/ai/readiness/me").json()["assessment"]
    assert readiness["verdict"] == "supervised"  # fresher dev account: at most "with supervision"
    assert readiness["evidence"]["requiredMissions"][0]["id"] == mission_id


def test_other_industry_mission_is_refused(trainee):
    # trainee.dev is Oil & Gas; the construction mission belongs to another industry.
    r = trainee.post("/api/sessions", json={"missionId": "cn-wah-l1-unsigned-tag"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "MISSION_INDUSTRY_MISMATCH"


def test_variant_texts_exist_for_world_labels():
    en = json.loads((SHARED_DIR.parent / "frontend" / "src" / "i18n" / "locales" / "en.json").read_text(encoding="utf-8"))
    for k in ("cnTagSafe", "cnTagOld", "cnNoTag"):
        assert k in en["world"]["label"]
    assert "hmInterlockOk" in en["world"]["panel"]
