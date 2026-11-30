"""Per-submission risk indicators.

Each function returns a boolean flag (or small numeric signal) that is
explainable to a human reviewer. Indicators are intentionally simple and
transparent: an academic-integrity decision-support tool must be auditable, and
a reviewer has to be able to understand exactly why a submission was surfaced.

None of these indicators proves misconduct. They prioritise which submissions a
trained reviewer should look at.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .config import RiskConfig
from .schema import SubmissionRecord


@dataclass
class SubmissionFinding:
    """Indicator flags computed for a single submission."""

    student_id: str
    assessment_id: str
    course_id: str
    minutes_before_deadline: float
    similarity_score: float
    words_per_active_minute: float

    high_similarity: bool = False
    late_submission: bool = False
    last_minute: bool = False
    implausible_pace: bool = False
    low_engagement: bool = False
    few_revisions: bool = False

    reasons: list[str] = field(default_factory=list)

    def active_flags(self) -> list[str]:
        names = [
            "high_similarity",
            "late_submission",
            "last_minute",
            "implausible_pace",
            "low_engagement",
            "few_revisions",
        ]
        return [n for n in names if getattr(self, n)]


def evaluate_submission(rec: SubmissionRecord, cfg: RiskConfig) -> SubmissionFinding:
    """Compute indicator flags for one submission."""
    mbd = rec.minutes_before_deadline
    wpm = rec.words_per_active_minute

    finding = SubmissionFinding(
        student_id=rec.student_id,
        assessment_id=rec.assessment_id,
        course_id=rec.course_id,
        minutes_before_deadline=mbd,
        similarity_score=rec.similarity_score,
        words_per_active_minute=(wpm if wpm != float("inf") else -1.0),
    )

    if rec.similarity_score >= cfg.similarity_threshold:
        finding.high_similarity = True
        finding.reasons.append(
            f"Text similarity {rec.similarity_score:.0f}% "
            f">= threshold {cfg.similarity_threshold:.0f}%"
        )

    if mbd < 0:
        finding.late_submission = True
        finding.last_minute = True
        finding.reasons.append(f"Submitted {abs(mbd):.0f} min after the deadline")
    elif mbd <= cfg.last_minute_window_minutes:
        finding.last_minute = True
        finding.reasons.append(
            f"Submitted {mbd:.0f} min before deadline "
            f"(within {cfg.last_minute_window_minutes}-min window)"
        )

    if rec.word_count >= cfg.substantive_word_count and (
        wpm == float("inf") or wpm > cfg.implausible_wpm
    ):
        finding.implausible_pace = True
        pace = "no recorded editing time" if wpm == float("inf") else f"{wpm:.0f} words/min"
        finding.reasons.append(f"Implausible writing pace ({pace}) for {rec.word_count} words")

    if (
        rec.word_count >= cfg.substantive_word_count
        and rec.active_minutes < cfg.low_engagement_minutes
    ):
        finding.low_engagement = True
        finding.reasons.append(
            f"Only {rec.active_minutes:.0f} min active editing for {rec.word_count} words"
        )

    if rec.word_count >= cfg.substantive_word_count and rec.revisions <= cfg.few_revisions_max:
        finding.few_revisions = True
        finding.reasons.append(
            f"{rec.revisions} saved revision(s) for {rec.word_count} words (possible single paste)"
        )

    return finding
