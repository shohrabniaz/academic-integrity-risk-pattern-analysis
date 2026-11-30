"""Configuration for the risk-indicator model.

Thresholds and weights live here so the scoring model is transparent and
auditable. Values can be overridden from a dict, a YAML file or environment
variables (prefix ``AIRPA_``) without touching code, which matters for an
ethically governed tool where the scoring logic must be reviewable.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field, field_validator, model_validator


class IndicatorWeights(BaseModel):
    """Relative weights of each risk indicator in the composite score.

    Weights are normalised at scoring time, so only their ratios matter.
    """

    model_config = {"extra": "forbid"}

    high_similarity: float = Field(default=0.30, ge=0.0)
    repeated_similarity: float = Field(default=0.20, ge=0.0)
    late_or_last_minute: float = Field(default=0.15, ge=0.0)
    implausible_pace: float = Field(default=0.20, ge=0.0)
    low_engagement: float = Field(default=0.10, ge=0.0)
    few_revisions: float = Field(default=0.05, ge=0.0)

    @model_validator(mode="after")
    def _at_least_one_positive(self) -> IndicatorWeights:
        if sum(self.as_dict().values()) <= 0:
            raise ValueError("At least one indicator weight must be positive.")
        return self

    def as_dict(self) -> dict[str, float]:
        return self.model_dump()


class RiskConfig(BaseModel):
    """Thresholds and tiers for the risk model."""

    model_config = {"extra": "forbid"}

    # Text-similarity score (0-100) at/above which a submission is "high similarity".
    similarity_threshold: float = Field(default=35.0, ge=0.0, le=100.0)
    # Number of high-similarity assessments for a student to count as "repeated".
    repeated_similarity_min_count: int = Field(default=2, ge=1)
    # Submitted within this many minutes of the deadline counts as "last minute".
    last_minute_window_minutes: int = Field(default=30, ge=0)
    # Sustained writing pace (words / active editing minute) above which pace is
    # "implausible". ~20 wpm is brisk sustained academic writing; 60 is a guard rail.
    implausible_wpm: float = Field(default=60.0, gt=0.0)
    # Active editing minutes below this (with a non-trivial word count) is "low engagement".
    low_engagement_minutes: int = Field(default=10, ge=0)
    # Word count above which low engagement / few revisions become meaningful.
    substantive_word_count: int = Field(default=250, ge=0)
    # Revisions at/below this (for substantive work) count as "few revisions".
    few_revisions_max: int = Field(default=1, ge=0)

    # Composite-score tier boundaries (score is 0-100).
    medium_tier_min: float = Field(default=25.0, ge=0.0, le=100.0)
    high_tier_min: float = Field(default=55.0, ge=0.0, le=100.0)

    weights: IndicatorWeights = Field(default_factory=IndicatorWeights)

    @field_validator("implausible_wpm")
    @classmethod
    def _wpm_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("implausible_wpm must be greater than 0.")
        return v

    @model_validator(mode="after")
    def _tiers_ordered(self) -> RiskConfig:
        if self.high_tier_min <= self.medium_tier_min:
            raise ValueError("high_tier_min must be greater than medium_tier_min.")
        return self

    def tier_for(self, score: float) -> str:
        if score >= self.high_tier_min:
            return "high"
        if score >= self.medium_tier_min:
            return "medium"
        return "low"

    # ----- loaders -------------------------------------------------------
    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> RiskConfig:
        return cls.model_validate(data or {})

    @classmethod
    def from_yaml(cls, path: str | Path) -> RiskConfig:
        p = Path(path)
        if not p.is_file():
            raise FileNotFoundError(f"Config file not found: {p}")
        raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        if not isinstance(raw, dict):
            raise ValueError("Config YAML must define a mapping at the top level.")
        return cls.from_dict(raw)

    @classmethod
    def from_env(cls, environ: dict[str, str] | None = None) -> RiskConfig:
        """Build config from ``AIRPA_*`` environment variables (optional overrides)."""
        env = environ if environ is not None else dict(os.environ)
        overrides: dict[str, Any] = {}
        mapping = {
            "AIRPA_SIMILARITY_THRESHOLD": ("similarity_threshold", float),
            "AIRPA_REPEATED_SIMILARITY_MIN_COUNT": ("repeated_similarity_min_count", int),
            "AIRPA_LAST_MINUTE_WINDOW_MINUTES": ("last_minute_window_minutes", int),
            "AIRPA_IMPLAUSIBLE_WPM": ("implausible_wpm", float),
            "AIRPA_LOW_ENGAGEMENT_MINUTES": ("low_engagement_minutes", int),
            "AIRPA_SUBSTANTIVE_WORD_COUNT": ("substantive_word_count", int),
            "AIRPA_FEW_REVISIONS_MAX": ("few_revisions_max", int),
            "AIRPA_MEDIUM_TIER_MIN": ("medium_tier_min", float),
            "AIRPA_HIGH_TIER_MIN": ("high_tier_min", float),
        }
        for env_key, (field, caster) in mapping.items():
            if env_key in env and env[env_key] != "":
                try:
                    overrides[field] = caster(env[env_key])
                except ValueError as exc:
                    raise ValueError(f"Invalid value for {env_key}: {env[env_key]!r}") from exc
        return cls.from_dict(overrides)
