"""Analysis engine.

Pipeline: validated submissions -> per-submission indicator findings ->
per-student composite risk -> cohort summary. The result is a plain
dictionary-friendly structure that the reporting layer and API serialise to
JSON or HTML.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

from .config import RiskConfig
from .indicators import SubmissionFinding, evaluate_submission
from .schema import SubmissionRecord, load_submissions

_FLAG_TO_WEIGHT = {
    "high_similarity": "high_similarity",
    "last_minute": "late_or_last_minute",
    "implausible_pace": "implausible_pace",
    "low_engagement": "low_engagement",
    "few_revisions": "few_revisions",
}


@dataclass
class StudentRisk:
    student_id: str
    submission_count: int
    composite_score: float
    tier: str
    indicator_rates: dict[str, float]
    repeated_similarity: bool
    high_similarity_count: int
    reasons: list[str] = field(default_factory=list)


@dataclass
class AssessmentClustering:
    assessment_id: str
    submission_count: int
    last_minute_count: int
    last_minute_rate: float
    late_count: int


@dataclass
class AnalysisResult:
    config: dict[str, Any]
    generated_from_synthetic_data: bool
    total_students: int
    total_submissions: int
    tier_counts: dict[str, int]
    indicator_prevalence: dict[str, float]
    late_clustering: dict[str, Any]
    students: list[StudentRisk]
    findings: list[SubmissionFinding]

    def to_dict(self, include_findings: bool = True) -> dict[str, Any]:
        data: dict[str, Any] = {
            "disclaimer": (
                "Indicators are decision-support signals for trained human "
                "reviewers, computed from SYNTHETIC data. They do not prove "
                "academic misconduct."
            ),
            "config": self.config,
            "generated_from_synthetic_data": self.generated_from_synthetic_data,
            "summary": {
                "total_students": self.total_students,
                "total_submissions": self.total_submissions,
                "tier_counts": self.tier_counts,
                "indicator_prevalence": self.indicator_prevalence,
                "late_clustering": self.late_clustering,
            },
            "students": [asdict(s) for s in self.students],
        }
        if include_findings:
            data["findings"] = [asdict(f) for f in self.findings]
        return data


def _score_student(
    student_id: str,
    findings: list[SubmissionFinding],
    cfg: RiskConfig,
) -> StudentRisk:
    n = len(findings)
    weights = cfg.weights.as_dict()

    rates = {
        flag: sum(1 for f in findings if getattr(f, flag)) / n
        for flag in (
            "high_similarity",
            "late_submission",
            "last_minute",
            "implausible_pace",
            "low_engagement",
            "few_revisions",
        )
    }
    high_sim_count = sum(1 for f in findings if f.high_similarity)
    repeated = high_sim_count >= cfg.repeated_similarity_min_count

    features = {
        "high_similarity": rates["high_similarity"],
        "repeated_similarity": (
            min(1.0, high_sim_count / cfg.repeated_similarity_min_count)
            if cfg.repeated_similarity_min_count
            else 0.0
        ),
        "late_or_last_minute": rates["last_minute"],
        "implausible_pace": rates["implausible_pace"],
        "low_engagement": rates["low_engagement"],
        "few_revisions": rates["few_revisions"],
    }
    weight_total = sum(weights.values())
    weighted = sum(weights[k] * features[k] for k in weights)
    composite = round(100.0 * weighted / weight_total, 2) if weight_total else 0.0

    reasons: list[str] = []
    for f in findings:
        for r in f.reasons:
            tag = f"[{f.assessment_id}] {r}"
            if tag not in reasons:
                reasons.append(tag)
    if repeated:
        reasons.insert(
            0,
            f"Repeated similarity: {high_sim_count} assessments at/above the similarity threshold",
        )

    return StudentRisk(
        student_id=student_id,
        submission_count=n,
        composite_score=composite,
        tier=cfg.tier_for(composite),
        indicator_rates={k: round(v, 3) for k, v in rates.items()},
        repeated_similarity=repeated,
        high_similarity_count=high_sim_count,
        reasons=reasons,
    )


def _cohort_clustering(findings: list[SubmissionFinding]) -> dict[str, Any]:
    """Describe how submissions cluster near/after deadlines, per assessment."""
    df = pd.DataFrame(
        {
            "assessment_id": [f.assessment_id for f in findings],
            "last_minute": [f.last_minute for f in findings],
            "late": [f.late_submission for f in findings],
        }
    )
    per_assessment: list[AssessmentClustering] = []
    for assessment_id, grp in df.groupby("assessment_id"):
        count = int(len(grp))
        lm = int(grp["last_minute"].sum())
        late = int(grp["late"].sum())
        per_assessment.append(
            AssessmentClustering(
                assessment_id=str(assessment_id),
                submission_count=count,
                last_minute_count=lm,
                last_minute_rate=round(lm / count, 3) if count else 0.0,
                late_count=late,
            )
        )
    per_assessment.sort(key=lambda a: a.last_minute_rate, reverse=True)
    total = len(findings)
    overall_last_minute = sum(1 for f in findings if f.last_minute)
    return {
        "overall_last_minute_rate": round(overall_last_minute / total, 3) if total else 0.0,
        "per_assessment": [asdict(a) for a in per_assessment],
    }


def analyse(records: list[SubmissionRecord], cfg: RiskConfig | None = None) -> AnalysisResult:
    """Run the full analysis over validated records."""
    cfg = cfg or RiskConfig()
    if not records:
        raise ValueError("No submission records to analyse.")

    findings = [evaluate_submission(r, cfg) for r in records]

    by_student: dict[str, list[SubmissionFinding]] = {}
    for f in findings:
        by_student.setdefault(f.student_id, []).append(f)

    students = [_score_student(sid, fs, cfg) for sid, fs in by_student.items()]
    students.sort(key=lambda s: s.composite_score, reverse=True)

    tier_counts = Counter(s.tier for s in students)
    total = len(findings)
    prevalence = {
        flag: round(sum(1 for f in findings if getattr(f, flag)) / total, 3)
        for flag in (
            "high_similarity",
            "late_submission",
            "last_minute",
            "implausible_pace",
            "low_engagement",
            "few_revisions",
        )
    }

    return AnalysisResult(
        config=cfg.model_dump(),
        generated_from_synthetic_data=True,
        total_students=len(students),
        total_submissions=total,
        tier_counts={t: int(tier_counts.get(t, 0)) for t in ("high", "medium", "low")},
        indicator_prevalence=prevalence,
        late_clustering=_cohort_clustering(findings),
        students=students,
        findings=findings,
    )


def analyse_file(data_path: str | Path, cfg: RiskConfig | None = None) -> AnalysisResult:
    """Load, validate and analyse a submissions CSV file."""
    records = load_submissions(data_path)
    return analyse(records, cfg)
