from __future__ import annotations

import pytest

from src.config import RiskConfig
from src.engine import analyse, analyse_file
from src.schema import SubmissionRecord


def _rec(sid, **over):
    base = {
        "student_id": sid,
        "assessment_id": over.pop("assessment_id", "A1"),
        "course_id": "C1",
        "submitted_at": "2026-02-02T12:00:00+00:00",
        "deadline": "2026-02-02T23:59:00+00:00",
        "similarity_score": 10.0,
        "word_count": 800,
        "active_minutes": 120.0,
        "revisions": 6,
    }
    base.update(over)
    return SubmissionRecord.model_validate(base)


def test_empty_raises():
    with pytest.raises(ValueError):
        analyse([])


def test_clean_cohort_is_low_risk():
    recs = [_rec(f"STU{i}") for i in range(10)]
    result = analyse(recs)
    assert result.total_students == 10
    assert result.tier_counts["high"] == 0
    assert all(s.tier == "low" for s in result.students)


def test_risky_student_scored_high_and_ranked_first():
    clean = [_rec(f"CLEAN{i}") for i in range(10)]
    risky = [
        _rec(
            "RISKY",
            assessment_id="A1",
            similarity_score=90,
            word_count=1200,
            active_minutes=2,
            revisions=0,
            submitted_at="2026-02-03T00:10:00+00:00",
        ),
        _rec(
            "RISKY",
            assessment_id="A2",
            similarity_score=85,
            word_count=1000,
            active_minutes=3,
            revisions=1,
            submitted_at="2026-02-02T23:55:00+00:00",
        ),
    ]
    result = analyse(clean + risky)
    top = result.students[0]
    assert top.student_id == "RISKY"
    assert top.tier == "high"
    assert top.repeated_similarity is True
    assert top.high_similarity_count == 2
    assert top.reasons


def test_repeated_similarity_requires_min_count():
    cfg = RiskConfig(repeated_similarity_min_count=2)
    recs = [
        _rec("S", assessment_id="A1", similarity_score=90),
        _rec("S", assessment_id="A2", similarity_score=10),
    ]
    result = analyse(recs, cfg)
    assert result.students[0].repeated_similarity is False
    assert result.students[0].high_similarity_count == 1


def test_late_clustering_per_assessment(sample_csv):
    result = analyse_file(sample_csv)
    lc = result.late_clustering
    assert "overall_last_minute_rate" in lc
    assert len(lc["per_assessment"]) == 4
    rates = [a["last_minute_rate"] for a in lc["per_assessment"]]
    assert rates == sorted(rates, reverse=True)  # sorted descending


def test_to_dict_has_disclaimer_and_synthetic_flag(sample_csv):
    data = analyse_file(sample_csv).to_dict()
    assert data["generated_from_synthetic_data"] is True
    assert "synthetic" in data["disclaimer"].lower()
    assert "do not prove" in data["disclaimer"].lower()


def test_composite_score_bounds(sample_csv):
    result = analyse_file(sample_csv)
    for s in result.students:
        assert 0.0 <= s.composite_score <= 100.0
