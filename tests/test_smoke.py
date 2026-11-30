"""Backwards-compatible smoke test for the ``python tests/test_smoke.py`` entry.

Also runnable under pytest.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.datagen import generate, write_csv  # noqa: E402
from src.service import build_report  # noqa: E402


def test_smoke_build_report(tmp_path):
    data = tmp_path / "submissions.csv"
    write_csv(generate(num_students=15, seed=11), data)
    out = tmp_path / "out"
    result = build_report(data, out)
    assert result.total_submissions > 0
    assert (out / "risk_report.json").is_file()
    assert (out / "dashboard.html").is_file()


if __name__ == "__main__":
    import tempfile

    with tempfile.TemporaryDirectory() as d:
        test_smoke_build_report(Path(d))
    print("smoke_ok")
