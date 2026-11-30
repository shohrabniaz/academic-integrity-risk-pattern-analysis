"""Reporting layer: render analysis results to JSON and a static HTML dashboard."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .engine import AnalysisResult

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"


@lru_cache(maxsize=1)
def _env() -> Environment:
    return Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=select_autoescape(["html", "xml"]),
    )


def render_dashboard_html(result: AnalysisResult, generated_at: str | None = None) -> str:
    """Render the analysis result to a self-contained HTML dashboard string."""
    data = result.to_dict(include_findings=False)
    template = _env().get_template("dashboard.html")
    return template.render(
        summary=data["summary"],
        students=data["students"],
        generated_at=generated_at or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    )


def write_reports(result: AnalysisResult, out_dir: str | Path) -> dict[str, Path]:
    """Write ``risk_report.json`` and ``dashboard.html`` into ``out_dir``."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    json_path = out / "risk_report.json"
    json_path.write_text(
        json.dumps(result.to_dict(include_findings=True), indent=2),
        encoding="utf-8",
    )

    html_path = out / "dashboard.html"
    html_path.write_text(render_dashboard_html(result), encoding="utf-8")

    return {"json": json_path, "html": html_path}
