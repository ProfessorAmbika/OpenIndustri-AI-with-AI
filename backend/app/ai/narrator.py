"""Narrator: asks an (optional) language model to explain an agent's structured
result in plain language. Guardrails:

* The model receives only pseudonymous, system-generated data (codes + numbers).
* The model must echo the decided verdict/headline; if it does not, the
  narrative is discarded, so a model can never contradict or upgrade a verdict.
* Output is strictly validated (JSON shape, types, lengths) before use.
* Any failure returns ``None``; the deterministic result is always shown.
"""
from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path
from typing import Any

from .llm import LLMError, Provider

log = logging.getLogger("openindustri.ai")

LANGUAGE_NAMES = {"en": "English", "ta": "Tamil (தமிழ்)", "hi": "Hindi (हिन्दी)"}
MAX_SUMMARY = 700
MAX_POINT = 320
MAX_POINTS = 6

CODE_GLOSSARY = {
    # readiness gates
    "no_required_missions": "trainee profile incomplete or no training content for the role",
    "no_completed_attempt": "no completed training mission yet",
    "required_mission_not_passed": "a required mission has not been passed together with its knowledge check",
    "latest_critical_error": "the most recent attempt contained an unsafe go-ahead (critical safety error)",
    "latest_not_completed": "the most recent attempt was not completed",
    "latest_mcq_missing": "knowledge check not taken for the latest attempt",
    "latest_mcq_failed": "knowledge check failed on the latest attempt",
    "latest_below_pass": "latest mission score is below the pass mark",
    "critical_concept_missed": "a safety-critical concept was missed in the latest attempt",
    "score_below_threshold": "overall readiness score is below the minimum",
    # caps
    "recent_critical_error": "an unsafe decision occurred in a recent earlier attempt",
    "few_passing_attempts": "not enough passing attempts to show consistency",
    "few_variants": "has not yet passed enough different scenario variants",
    "fresher_supervision": "policy: freshers go to site only under close supervision",
    "stale_evidence": "training evidence is old and should be refreshed",
    "score_below_ready": "score is in the supervised band, below the ready threshold",
}


@lru_cache(maxsize=2)
def _concept_labels(repo_dir: Path) -> dict[str, str]:
    try:
        en = json.loads((repo_dir / "frontend" / "src" / "i18n" / "locales" / "en.json").read_text(encoding="utf-8"))
        return dict(en.get("concept", {}))
    except (OSError, json.JSONDecodeError):
        return {}


SYSTEM_PROMPT = """You are an industrial-safety training assessor's assistant for a petrochemical / heavy-industry training simulator.
You explain a decision that has ALREADY been made by an auditable rules engine. You must not change, soften or upgrade it.
Rules:
- Use only the facts in the JSON input. Never invent scores, incidents, people or regulations.
- Be direct, respectful and practical. Safety first: never encourage site entry when the verdict is not "ready" or "supervised".
- The result is a training recommendation only; a supervisor must sign off. It is not a professional certification.
- Write in {language}. Keep technical terms (LOTO, isolation, permit) understandable.
- Reply with ONE JSON object and nothing else, exactly this shape:
  {{"echo": "<copy of the input 'decision' field>", "summary": "<2-4 sentences>", "points": ["<short reason or tip>", "..."]}}
- At most {max_points} points, each one sentence."""


def _validate(raw: str, expected_echo: str) -> dict[str, Any] | None:
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        data = json.loads(raw[start:end + 1])
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict) or str(data.get("echo", "")).strip() != expected_echo:
        return None
    summary = data.get("summary")
    points = data.get("points", [])
    if not isinstance(summary, str) or not summary.strip() or not isinstance(points, list):
        return None
    clean_points = [p.strip()[:MAX_POINT] for p in points if isinstance(p, str) and p.strip()][:MAX_POINTS]
    return {"summary": summary.strip()[:MAX_SUMMARY], "points": clean_points}


class Narrator:
    def __init__(self, provider: Provider | None, repo_dir: Path):
        self.provider = provider
        self.repo_dir = repo_dir

    @property
    def enabled(self) -> bool:
        return self.provider is not None

    def _run(self, task: str, decision: str, data: dict[str, Any], lang: str) -> dict[str, Any] | None:
        if self.provider is None:
            return None
        concepts = _concept_labels(self.repo_dir)
        payload = {"task": task, "decision": decision, "data": data,
                   "glossary": {"concepts": concepts, "codes": CODE_GLOSSARY}}
        system = SYSTEM_PROMPT.format(language=LANGUAGE_NAMES.get(lang, "English"), max_points=MAX_POINTS)
        try:
            raw = self.provider.complete(system, json.dumps(payload, ensure_ascii=False))
        except LLMError as e:
            log.warning("AI narrative unavailable: %s", e)
            return None
        out = _validate(raw, decision)
        if out is None:
            log.warning("AI narrative rejected by validation (task=%s)", task)
            return None
        return {**out, "provider": self.provider.name, "model": self.provider.model, "language": lang}

    # ------------------------------------------------------------------ tasks
    def readiness(self, result: dict[str, Any], lang: str) -> dict[str, Any] | None:
        data = {k: result.get(k) for k in ("score", "confidence", "factors", "gates", "caps", "gaps", "strengths", "actions", "profile", "thresholds")}
        data["evidence"] = {k: result["evidence"].get(k) for k in ("totalAttempts", "completedAttempts", "knowledgeChecks")}
        # Copy the trend without session ids (keeps the payload pseudonymous and leaves `result` untouched).
        data["evidence"]["trend"] = [{k: v for k, v in t.items() if k != "sessionId"} for t in result["evidence"].get("trend", [])]
        return self._run(
            "Explain to a site supervisor why this trainee received this site-readiness recommendation "
            "(ready / supervised / not_ready / insufficient_evidence) and what should happen next.",
            result["verdict"], data, lang)

    def coach(self, result: dict[str, Any], lang: str) -> dict[str, Any] | None:
        data = {k: result.get(k) for k in ("strengths", "improvements", "nextSteps", "trend")}
        return self._run(
            "Coach the trainee directly (second person, encouraging but honest) on this training attempt: "
            "what they did well, what to fix, and exactly what to do next.",
            result["headline"], data, lang)

    def insights(self, result: dict[str, Any], lang: str) -> dict[str, Any] | None:
        data = {k: result.get(k) for k in ("trainees", "readinessDistribution", "conceptGaps", "variants", "byExperience", "recommendations")}
        data["atRiskCount"] = len(result.get("atRisk", []))
        data["awaitingSignoffCount"] = len(result.get("awaitingSignoff", []))
        return self._run(
            "Brief the training manager on the cohort: the biggest training gaps, safety hot-spots and the top actions.",
            "cohort", data, lang)
