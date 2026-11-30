from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.datagen import generate, write_csv  # noqa: E402


@pytest.fixture()
def sample_rows():
    return generate(num_students=40, num_assessments=4, seed=7)


@pytest.fixture()
def sample_csv(tmp_path):
    rows = generate(num_students=40, num_assessments=4, seed=7)
    path = tmp_path / "submissions.csv"
    write_csv(rows, path)
    return path
