"""Synthetic assessment-data generator.

Produces a reproducible, clearly-labelled SYNTHETIC cohort of assessment
submissions. No real student data is used anywhere in this project. The
generator deliberately injects a minority of records that exhibit the risk
patterns in the brief (high/repeated similarity, late clustering, implausible
pace) so the analysis pipeline has something to surface.
"""

from __future__ import annotations

import csv
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

HEADER = [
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


def _iso(dt: datetime) -> str:
    return dt.isoformat()


def generate(
    *,
    num_students: int = 60,
    num_assessments: int = 4,
    course_id: str = "SYN-COURSE-101",
    seed: int = 42,
    start_date: datetime | None = None,
    assessment_gap_days: int = 14,
    elevated_fraction: float = 0.12,
) -> list[dict]:
    """Generate synthetic submission rows.

    ``elevated_fraction`` is the share of students assigned an "elevated"
    behaviour profile that triggers one or more risk indicators. This is a
    generation label only; it is never fed back into scoring.
    """
    if num_students < 1:
        raise ValueError("num_students must be >= 1")
    if num_assessments < 1:
        raise ValueError("num_assessments must be >= 1")
    if not 0.0 <= elevated_fraction <= 1.0:
        raise ValueError("elevated_fraction must be between 0 and 1")

    rng = random.Random(seed)
    base = start_date or datetime(2026, 2, 2, 23, 59, tzinfo=timezone.utc)

    student_ids = [f"STU{idx:04d}" for idx in range(1, num_students + 1)]
    num_elevated = int(round(num_students * elevated_fraction))
    elevated = set(rng.sample(student_ids, num_elevated)) if num_elevated else set()

    rows: list[dict] = []
    for a in range(num_assessments):
        deadline = base + timedelta(days=assessment_gap_days * a)
        assessment_id = f"A{a + 1}"
        for sid in student_ids:
            is_elevated = sid in elevated
            # Some elevated students miss a submission to vary record counts.
            if is_elevated and rng.random() < 0.1:
                continue

            if is_elevated:
                # Cluster near/after the deadline.
                offset_min = rng.uniform(-45, 25)
                similarity = rng.uniform(30, 75)
                word_count = rng.randint(400, 1400)
                # Very little active editing relative to words -> high pace.
                active_minutes = rng.uniform(2, 15)
                revisions = rng.randint(0, 2)
            else:
                # Typical students submit comfortably before the deadline.
                offset_min = rng.uniform(60, 60 * 72)
                similarity = rng.uniform(2, 22)
                word_count = rng.randint(300, 1200)
                active_minutes = rng.uniform(45, 420)
                revisions = rng.randint(3, 20)

            submitted_at = deadline - timedelta(minutes=offset_min)
            rows.append(
                {
                    "student_id": sid,
                    "assessment_id": assessment_id,
                    "course_id": course_id,
                    "submitted_at": _iso(submitted_at),
                    "deadline": _iso(deadline),
                    "similarity_score": round(min(max(similarity, 0.0), 100.0), 1),
                    "word_count": word_count,
                    "active_minutes": round(active_minutes, 1),
                    "revisions": revisions,
                }
            )

    rng.shuffle(rows)
    return rows


def write_csv(rows: list[dict], path: str | Path) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=HEADER)
        writer.writeheader()
        writer.writerows(rows)
    return p
