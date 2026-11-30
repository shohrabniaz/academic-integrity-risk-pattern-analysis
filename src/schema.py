"""Input schema and validation for assessment-submission records.

Every row of input data is validated before it reaches the analysis engine so
that malformed, missing or out-of-range values fail loudly with a clear,
row-numbered error instead of silently corrupting a risk report.
"""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator

REQUIRED_COLUMNS = [
    "student_id",
    "assessment_id",
    "course_id",
    "submitted_at",
    "deadline",
    "similarity_score",
    "word_count",
    "active_minutes",
    "revisions",
]


class DataValidationError(ValueError):
    """Raised when input data cannot be parsed or fails validation."""


def _parse_dt(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value
    text = str(value).strip()
    if not text:
        raise ValueError("empty datetime")
    # Accept a trailing 'Z' (UTC) and plain ISO-8601 strings.
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    return datetime.fromisoformat(text)


class SubmissionRecord(BaseModel):
    """One validated assessment submission.

    All fields are synthetic and pseudonymous in the shipped sample data.
    """

    model_config = {"extra": "ignore"}

    student_id: str = Field(min_length=1)
    assessment_id: str = Field(min_length=1)
    course_id: str = Field(min_length=1)
    submitted_at: datetime
    deadline: datetime
    similarity_score: float = Field(ge=0.0, le=100.0)
    word_count: int = Field(ge=0)
    active_minutes: float = Field(ge=0.0)
    revisions: int = Field(ge=0)

    @field_validator("submitted_at", "deadline", mode="before")
    @classmethod
    def _coerce_dt(cls, v: Any) -> datetime:
        return _parse_dt(v)

    @field_validator("student_id", "assessment_id", "course_id", mode="before")
    @classmethod
    def _strip_str(cls, v: Any) -> str:
        return str(v).strip()

    @model_validator(mode="after")
    def _deadline_sane(self) -> SubmissionRecord:
        # Submissions are allowed before or after the deadline, but the two
        # timestamps must be comparable (both tz-aware or both naive).
        if (self.submitted_at.tzinfo is None) != (self.deadline.tzinfo is None):
            raise ValueError("submitted_at and deadline must both be timezone-aware or both naive.")
        return self

    @property
    def minutes_before_deadline(self) -> float:
        """Minutes between submission and deadline (negative if submitted late)."""
        return (self.deadline - self.submitted_at).total_seconds() / 60.0

    @property
    def words_per_active_minute(self) -> float:
        if self.active_minutes <= 0:
            # No recorded editing time but words exist -> treat as very high pace.
            return float("inf") if self.word_count > 0 else 0.0
        return self.word_count / self.active_minutes


def _validate_header(fieldnames: list[str] | None) -> None:
    if not fieldnames:
        raise DataValidationError("Input CSV has no header row.")
    missing = [c for c in REQUIRED_COLUMNS if c not in fieldnames]
    if missing:
        raise DataValidationError("Input CSV is missing required columns: " + ", ".join(missing))


def load_submissions(path: str | Path) -> list[SubmissionRecord]:
    """Load and validate submission records from a CSV file.

    Raises ``DataValidationError`` (with the offending row number) on any
    structural or value error.
    """
    p = Path(path)
    if not p.is_file():
        raise DataValidationError(f"Data file not found: {p}")

    records: list[SubmissionRecord] = []
    with p.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        _validate_header(reader.fieldnames)
        for line_no, raw in enumerate(reader, start=2):  # row 1 is the header
            try:
                records.append(SubmissionRecord.model_validate(raw))
            except Exception as exc:  # noqa: BLE001 - re-raised with context
                raise DataValidationError(f"Row {line_no}: {exc}") from exc

    if not records:
        raise DataValidationError("Input CSV contains a header but no data rows.")
    return records
