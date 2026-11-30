"""Thin convenience facade over the analysis pipeline.

Kept for programmatic use and backwards compatibility with the original
package layout. Prefer :func:`src.engine.analyse_file` for new code.
"""

from __future__ import annotations

from pathlib import Path

from .config import RiskConfig
from .engine import AnalysisResult, analyse_file
from .report import write_reports


def build_report(
    data_file: str | Path,
    out_dir: str | Path,
    config: RiskConfig | None = None,
) -> AnalysisResult:
    """Analyse ``data_file`` and write JSON + HTML reports to ``out_dir``."""
    result = analyse_file(data_file, config or RiskConfig())
    write_reports(result, out_dir)
    return result
