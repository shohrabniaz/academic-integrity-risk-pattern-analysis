from __future__ import annotations

from src.config import RiskConfig
from src.indicators import evaluate_submission
from src.schema import SubmissionRecord

CFG = RiskConfig()


def _rec(**over):
    base = {
        "student_id": "STU1",
        "assessment_id": "A1",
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


def test_clean_submission_has_no_flags():
    f = evaluate_submission(_rec(), CFG)
    assert f.active_flags() == []
    assert f.reasons == []


def test_high_similarity_flag():
    f = evaluate_submission(_rec(similarity_score=80), CFG)
    assert f.high_similarity is True
    assert any("similarity" in r.lower() for r in f.reasons)


def test_late_submission_flagged_as_last_minute_and_late():
    f = evaluate_submission(
        _rec(submitted_at="2026-02-03T00:30:00+00:00"), CFG
    )  # 31 min after deadline
    assert f.late_submission is True
    assert f.last_minute is True


def test_last_minute_window():
    f = evaluate_submission(
        _rec(submitted_at="2026-02-02T23:40:00+00:00"), CFG
    )  # 19 min before deadline
    assert f.last_minute is True
    assert f.late_submission is False


def test_implausible_pace_zero_active_minutes():
    f = evaluate_submission(_rec(word_count=1000, active_minutes=0), CFG)
    assert f.implausible_pace is True


def test_implausible_pace_requires_substantive_words():
    # 100 words in 0 minutes is below the substantive threshold -> not flagged.
    f = evaluate_submission(_rec(word_count=100, active_minutes=0), CFG)
    assert f.implausible_pace is False


def test_low_engagement_flag():
    f = evaluate_submission(_rec(word_count=900, active_minutes=5), CFG)
    assert f.low_engagement is True


def test_few_revisions_flag():
    f = evaluate_submission(_rec(word_count=900, revisions=1, active_minutes=200), CFG)
    assert f.few_revisions is True


def test_config_threshold_changes_outcome():
    strict = RiskConfig(similarity_threshold=5)
    f = evaluate_submission(_rec(similarity_score=10), strict)
    assert f.high_similarity is True
