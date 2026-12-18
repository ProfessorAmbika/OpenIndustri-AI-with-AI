"""Every code an AI agent can emit must have a UI translation in en, ta and hi."""
from __future__ import annotations

import json
import re

import pytest

from app.ai.policy import FACTORS
from app.ai.readiness import VERDICTS
from app.config import BACKEND_DIR, REPO_DIR

AI_DIR = BACKEND_DIR / "app" / "ai"
LOCALES = REPO_DIR / "frontend" / "src" / "i18n" / "locales"


def _codes(filename: str, pattern: str) -> set[str]:
    return set(re.findall(pattern, (AI_DIR / filename).read_text(encoding="utf-8")))


READINESS_CODES = _codes("readiness.py", r'_item\("([a-z_]+)"')
COACH_ITEM_CODES = _codes("coach.py", r'_item\("([a-z_]+)"')
COACH_HEADLINES = _codes("coach.py", r'headline = "([a-z_]+)"')
INSIGHT_CODES = _codes("insights.py", r'"code": "([a-z_]+)"')


@pytest.mark.parametrize("lang", ["en", "ta", "hi"])
def test_agent_codes_are_translated(lang):
    ai = json.loads((LOCALES / f"{lang}.json").read_text(encoding="utf-8"))["ai"]
    readiness_keys = set(ai["gate"]) | set(ai["cap"]) | set(ai["action"])
    assert READINESS_CODES and READINESS_CODES <= readiness_keys, READINESS_CODES - readiness_keys
    coach_keys = set(ai["coach"]["strength"]) | set(ai["coach"]["improve"]) | set(ai["coach"]["next"])
    assert COACH_ITEM_CODES <= coach_keys, COACH_ITEM_CODES - coach_keys
    assert COACH_HEADLINES <= set(ai["coach"]["headline"]), COACH_HEADLINES - set(ai["coach"]["headline"])
    assert INSIGHT_CODES <= set(ai["insight"]), INSIGHT_CODES - set(ai["insight"])
    assert set(VERDICTS) == set(ai["verdict"]) == set(ai["verdictDesc"])
    assert set(FACTORS) == set(ai["factor"]) == set(ai["factorHelp"])
