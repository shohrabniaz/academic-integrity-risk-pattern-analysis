from __future__ import annotations

import pytest

from src.config import IndicatorWeights, RiskConfig


def test_defaults_valid():
    cfg = RiskConfig()
    assert cfg.tier_for(0) == "low"
    assert cfg.tier_for(30) == "medium"
    assert cfg.tier_for(90) == "high"


def test_tiers_must_be_ordered():
    with pytest.raises(Exception):
        RiskConfig(medium_tier_min=60, high_tier_min=50)


def test_similarity_threshold_bounds():
    with pytest.raises(Exception):
        RiskConfig(similarity_threshold=150)


def test_weights_all_zero_rejected():
    with pytest.raises(Exception):
        IndicatorWeights(
            high_similarity=0,
            repeated_similarity=0,
            late_or_last_minute=0,
            implausible_pace=0,
            low_engagement=0,
            few_revisions=0,
        )


def test_negative_weight_rejected():
    with pytest.raises(Exception):
        IndicatorWeights(high_similarity=-1)


def test_extra_field_rejected():
    with pytest.raises(Exception):
        RiskConfig.from_dict({"not_a_field": 1})


def test_from_env_overrides():
    cfg = RiskConfig.from_env({"AIRPA_SIMILARITY_THRESHOLD": "50"})
    assert cfg.similarity_threshold == 50.0


def test_from_env_bad_value():
    with pytest.raises(ValueError):
        RiskConfig.from_env({"AIRPA_SIMILARITY_THRESHOLD": "abc"})


def test_from_env_empty_ignored():
    cfg = RiskConfig.from_env({"AIRPA_SIMILARITY_THRESHOLD": ""})
    assert cfg.similarity_threshold == RiskConfig().similarity_threshold


def test_from_yaml(tmp_path):
    p = tmp_path / "cfg.yaml"
    p.write_text("similarity_threshold: 40\nhigh_tier_min: 70\n", encoding="utf-8")
    cfg = RiskConfig.from_yaml(p)
    assert cfg.similarity_threshold == 40
    assert cfg.high_tier_min == 70


def test_from_yaml_missing(tmp_path):
    with pytest.raises(FileNotFoundError):
        RiskConfig.from_yaml(tmp_path / "nope.yaml")
