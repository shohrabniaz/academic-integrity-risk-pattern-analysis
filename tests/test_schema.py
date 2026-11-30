from __future__ import annotations

import pytest

from src.schema import DataValidationError, SubmissionRecord, load_submissions

VALID = {
    "student_id": "STU0001",
    "assessment_id": "A1",
    "course_id": "SYN-COURSE-101",
    "submitted_at": "2026-02-02T23:00:00+00:00",
    "deadline": "2026-02-02T23:59:00+00:00",
    "similarity_score": "12.5",
    "word_count": "800",
    "active_minutes": "120",
    "revisions": "6",
}


def test_valid_record_parses_and_derives():
    rec = SubmissionRecord.model_validate(VALID)
    assert rec.student_id == "STU0001"
    assert rec.minutes_before_deadline == pytest.approx(59.0)
    assert rec.words_per_active_minute == pytest.approx(800 / 120)


def test_trailing_z_datetime_accepted():
    row = {**VALID, "submitted_at": "2026-02-02T23:00:00Z"}
    rec = SubmissionRecord.model_validate(row)
    assert rec.submitted_at.tzinfo is not None


def test_zero_active_minutes_is_infinite_pace():
    rec = SubmissionRecord.model_validate({**VALID, "active_minutes": "0"})
    assert rec.words_per_active_minute == float("inf")


@pytest.mark.parametrize(
    "field,bad",
    [
        ("similarity_score", "150"),  # > 100
        ("similarity_score", "-1"),  # < 0
        ("word_count", "-5"),  # negative
        ("revisions", "-1"),  # negative
        ("student_id", ""),  # empty
        ("submitted_at", "not-a-date"),
    ],
)
def test_invalid_values_rejected(field, bad):
    with pytest.raises(Exception):
        SubmissionRecord.model_validate({**VALID, field: bad})


def test_mixed_tz_naive_rejected():
    row = {**VALID, "submitted_at": "2026-02-02T23:00:00", "deadline": "2026-02-02T23:59:00+00:00"}
    with pytest.raises(Exception):
        SubmissionRecord.model_validate(row)


def test_load_missing_file(tmp_path):
    with pytest.raises(DataValidationError):
        load_submissions(tmp_path / "nope.csv")


def test_load_missing_columns(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text("student_id,assessment_id\nSTU1,A1\n", encoding="utf-8")
    with pytest.raises(DataValidationError) as exc:
        load_submissions(p)
    assert "missing required columns" in str(exc.value)


def test_load_row_number_in_error(tmp_path):
    header = ",".join(VALID.keys())
    good = ",".join(str(VALID[k]) for k in VALID)
    bad = good.replace("12.5", "999")  # similarity out of range on data row 2
    p = tmp_path / "rows.csv"
    p.write_text(f"{header}\n{good}\n{bad}\n", encoding="utf-8")
    with pytest.raises(DataValidationError) as exc:
        load_submissions(p)
    assert "Row 3" in str(exc.value)


def test_load_header_only_errors(tmp_path):
    p = tmp_path / "empty.csv"
    p.write_text(",".join(VALID.keys()) + "\n", encoding="utf-8")
    with pytest.raises(DataValidationError):
        load_submissions(p)


def test_load_valid_file(sample_csv):
    records = load_submissions(sample_csv)
    assert len(records) > 0
    assert all(isinstance(r, SubmissionRecord) for r in records)
