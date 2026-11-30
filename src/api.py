"""FastAPI service: interactive dashboard + JSON API.

Routes
------
GET  /                       HTML risk dashboard (reads the configured data file)
GET  /api/health             Liveness/version probe
GET  /api/report             Full analysis as JSON
GET  /api/students/{id}      Per-student risk detail
POST /api/analyze            Validate + analyse an uploaded submissions CSV
"""

from __future__ import annotations

import io
import os
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse

from . import PROJECT_SLUG, __version__
from .config import RiskConfig
from .engine import analyse, analyse_file
from .report import render_dashboard_html
from .schema import DataValidationError, SubmissionRecord, _validate_header

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA_FILE = ROOT / "data" / "submissions.csv"


def _load_records_from_csv_bytes(raw: bytes) -> list[SubmissionRecord]:
    import csv

    text = raw.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    _validate_header(reader.fieldnames)
    records: list[SubmissionRecord] = []
    for line_no, row in enumerate(reader, start=2):
        try:
            records.append(SubmissionRecord.model_validate(row))
        except Exception as exc:  # noqa: BLE001
            raise DataValidationError(f"Row {line_no}: {exc}") from exc
    if not records:
        raise DataValidationError("Uploaded CSV contains a header but no data rows.")
    return records


def create_app(
    data_file: str | Path | None = None,
    config: RiskConfig | None = None,
) -> FastAPI:
    data_path = Path(data_file or os.environ.get("AIRPA_DATA_FILE") or DEFAULT_DATA_FILE)
    cfg = config or RiskConfig.from_env()

    app = FastAPI(
        title="Academic Integrity Risk Pattern Analysis",
        version=__version__,
        description=(
            "Defensive decision-support API over SYNTHETIC assessment data. "
            "Indicators prioritise human review; they do not prove misconduct."
        ),
    )
    app.state.data_path = data_path
    app.state.config = cfg

    @app.get("/", response_class=HTMLResponse)
    def dashboard() -> HTMLResponse:
        if not app.state.data_path.is_file():
            return HTMLResponse(
                "<h1>No data file</h1><p>Generate data with "
                "<code>python -m src.cli generate-data</code>.</p>",
                status_code=404,
            )
        result = analyse_file(app.state.data_path, app.state.config)
        return HTMLResponse(render_dashboard_html(result))

    @app.get("/api/health")
    def health() -> dict:
        return {
            "status": "ok",
            "project": PROJECT_SLUG,
            "version": __version__,
            "data_file_present": app.state.data_path.is_file(),
        }

    @app.get("/api/report")
    def report() -> JSONResponse:
        if not app.state.data_path.is_file():
            raise HTTPException(status_code=404, detail="Configured data file not found.")
        try:
            result = analyse_file(app.state.data_path, app.state.config)
        except DataValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return JSONResponse(result.to_dict(include_findings=True))

    @app.get("/api/students/{student_id}")
    def student_detail(student_id: str) -> JSONResponse:
        if not app.state.data_path.is_file():
            raise HTTPException(status_code=404, detail="Configured data file not found.")
        result = analyse_file(app.state.data_path, app.state.config)
        for s in result.students:
            if s.student_id == student_id:
                from dataclasses import asdict

                return JSONResponse(asdict(s))
        raise HTTPException(status_code=404, detail=f"Unknown student_id: {student_id}")

    @app.post("/api/analyze")
    async def analyze_upload(file: UploadFile = File(...)) -> JSONResponse:
        raw = await file.read()
        try:
            records = _load_records_from_csv_bytes(raw)
            result = analyse(records, app.state.config)
        except DataValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except UnicodeDecodeError as exc:
            raise HTTPException(status_code=400, detail="File must be UTF-8 CSV.") from exc
        return JSONResponse(result.to_dict(include_findings=False))

    return app


app = create_app()
