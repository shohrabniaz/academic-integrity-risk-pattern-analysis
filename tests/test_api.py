from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.api import create_app


@pytest.fixture()
def client(sample_csv):
    return TestClient(create_app(sample_csv))


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["data_file_present"] is True


def test_dashboard_html(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    assert "Risk Pattern Analysis" in r.text


def test_report_json(client):
    r = client.get("/api/report")
    assert r.status_code == 200
    body = r.json()
    assert body["summary"]["total_students"] > 0
    assert "disclaimer" in body


def test_student_detail_and_404(client):
    report = client.get("/api/report").json()
    sid = report["students"][0]["student_id"]
    assert client.get(f"/api/students/{sid}").status_code == 200
    assert client.get("/api/students/DOES-NOT-EXIST").status_code == 404


def test_missing_data_file_dashboard(tmp_path):
    c = TestClient(create_app(tmp_path / "missing.csv"))
    assert c.get("/").status_code == 404
    assert c.get("/api/report").status_code == 404
    assert c.get("/api/health").json()["data_file_present"] is False


def test_analyze_upload_ok(client, sample_csv):
    with open(sample_csv, "rb") as fh:
        r = client.post("/api/analyze", files={"file": ("s.csv", fh, "text/csv")})
    assert r.status_code == 200
    assert r.json()["summary"]["total_students"] > 0


def test_analyze_upload_bad_columns(client):
    r = client.post(
        "/api/analyze",
        files={"file": ("b.csv", b"wrong,header\n1,2\n", "text/csv")},
    )
    assert r.status_code == 422
    assert "missing required columns" in r.json()["detail"]


def test_analyze_upload_bad_value(client):
    header = (
        "student_id,assessment_id,course_id,submitted_at,deadline,"
        "similarity_score,word_count,active_minutes,revisions"
    )
    row = "STU1,A1,C1,2026-02-02T12:00:00+00:00,2026-02-02T23:59:00+00:00,999,800,120,6"
    payload = f"{header}\n{row}\n".encode()
    r = client.post("/api/analyze", files={"file": ("b.csv", payload, "text/csv")})
    assert r.status_code == 422
    assert "Row 2" in r.json()["detail"]
