from __future__ import annotations

from src.engine import analyse_file
from src.report import render_dashboard_html, write_reports


def test_render_dashboard_html(sample_csv):
    result = analyse_file(sample_csv)
    html = render_dashboard_html(result)
    assert "<!DOCTYPE html>" in html
    assert "Academic Integrity Risk Pattern Analysis" in html
    assert "Synthetic data" in html  # the ethical banner


def test_write_reports(tmp_path, sample_csv):
    result = analyse_file(sample_csv)
    paths = write_reports(result, tmp_path / "out")
    assert paths["json"].is_file()
    assert paths["html"].is_file()
    assert paths["json"].read_text(encoding="utf-8").strip().startswith("{")
    assert "<html" in paths["html"].read_text(encoding="utf-8")


def test_html_is_escaped(sample_csv):
    # Autoescaping must be on; render should not raise and should be valid-ish.
    html = render_dashboard_html(analyse_file(sample_csv))
    assert "<script>alert" not in html
