"""Readiness policy (thresholds, weights, safety-critical concepts) loaded from
``shared/content/readiness_policy.json`` so that it can be reviewed like any
other training content."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, model_validator

FACTORS = ("scenario_performance", "safety_behaviour", "knowledge", "hazard_recognition", "independence", "consistency")


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Thresholds(_Strict):
    ready: int = Field(ge=0, le=100)
    supervised: int = Field(ge=0, le=100)


class Penalties(_Strict):
    criticalLatest: int = Field(ge=0, le=100)
    criticalPrior: int = Field(ge=0, le=100)
    incorrectDecision: int = Field(ge=0, le=100)
    hint: int = Field(ge=0, le=100)
    mistake: int = Field(ge=0, le=100)
    invalidAction: int = Field(ge=0, le=100)


class ReadinessPolicy(_Strict):
    schemaVersion: int
    version: int
    reviewStatus: str
    note: str
    requiredMaxLevel: int = Field(ge=1, le=5)
    recentWindow: int = Field(ge=1, le=20)
    weights: dict[str, float]
    thresholds: Thresholds
    safetyCriticalConcepts: list[str]
    minPassingAttemptsForReady: int = Field(ge=1, le=10)
    minVariantsForReady: int = Field(ge=1, le=10)
    fresherRequiresSupervision: bool
    maxEvidenceAgeDays: int = Field(ge=1, le=3650)
    penalties: Penalties

    @model_validator(mode="after")
    def _check(self) -> "ReadinessPolicy":
        if set(self.weights) != set(FACTORS):
            raise ValueError(f"weights must define exactly {FACTORS}")
        if abs(sum(self.weights.values()) - 1.0) > 1e-6:
            raise ValueError("weights must sum to 1.0")
        if self.thresholds.supervised > self.thresholds.ready:
            raise ValueError("supervised threshold must not exceed ready threshold")
        return self


@lru_cache(maxsize=4)
def load_policy(shared_dir: Path) -> ReadinessPolicy:
    raw = json.loads((shared_dir / "content" / "readiness_policy.json").read_text(encoding="utf-8"))
    return ReadinessPolicy.model_validate(raw)
