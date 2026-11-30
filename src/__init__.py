"""Academic Integrity Risk Pattern Analysis.

A defensive analytics toolkit that scans synthetic assessment-submission data
for integrity *risk indicators* (unusual submission patterns, repeated
similarity issues, late clustering and assessment-behaviour anomalies) and
produces human-reviewable risk reports and a dashboard.

The indicators in this package are decision-support signals for trained
reviewers. They are NOT determinations of academic misconduct. See
``docs/ETHICS.md`` for the review process, evidence handling and
student-support safeguards.
"""

from __future__ import annotations

__version__ = "1.0.0"
__author__ = "Md Shohrab Hossen Niaz"
PROJECT_SLUG = "academic-integrity-risk-pattern-analysis"
PROJECT_KIND = "analytics"

__all__ = ["__version__", "__author__", "PROJECT_SLUG", "PROJECT_KIND"]
