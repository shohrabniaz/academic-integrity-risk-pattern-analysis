from __future__ import annotations

import pytest

from src.datagen import HEADER, generate, write_csv
from src.engine import analyse
from src.schema import SubmissionRecord


def test_deterministic_with_seed():
    a = generate(num_students=20, seed=1)
    b = generate(num_students=20, seed=1)
    assert a == b


def test_different_seed_differs():
    a = generate(num_students=20, seed=1)
    b = generate(num_students=20, seed=2)
    assert a != b


def test_rows_validate_against_schema():
    rows = generate(num_students=15, num_assessments=3, seed=5)
    recs = [SubmissionRecord.model_validate(r) for r in rows]
    assert len(recs) > 0


def test_generated_cohort_surfaces_some_risk():
    rows = generate(num_students=80, num_assessments=4, seed=3, elevated_fraction=0.2)
    result = analyse([SubmissionRecord.model_validate(r) for r in rows])
    assert result.tier_counts["high"] > 0


def test_no_elevated_cohort_is_all_low():
    rows = generate(num_students=40, seed=9, elevated_fraction=0.0)
    result = analyse([SubmissionRecord.model_validate(r) for r in rows])
    assert result.tier_counts["high"] == 0


@pytest.mark.parametrize(
    "bad", [{"num_students": 0}, {"num_assessments": 0}, {"elevated_fraction": 1.5}]
)
def test_invalid_args_rejected(bad):
    with pytest.raises(ValueError):
        generate(**bad)


def test_write_csv_header(tmp_path):
    rows = generate(num_students=5, seed=1)
    path = write_csv(rows, tmp_path / "out.csv")
    first_line = path.read_text(encoding="utf-8").splitlines()[0]
    assert first_line == ",".join(HEADER)
