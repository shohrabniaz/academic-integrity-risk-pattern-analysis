from __future__ import annotations

import json

from src.cli import main


def test_version(capsys):
    assert main(["version"]) == 0
    out = capsys.readouterr().out
    assert "academic-integrity-risk-pattern-analysis" in out


def test_generate_data(tmp_path, capsys):
    out = tmp_path / "gen.csv"
    assert main(["generate-data", "--out", str(out), "--students", "10"]) == 0
    assert out.is_file()
    assert "synthetic" in capsys.readouterr().out.lower()


def test_run_pipeline(tmp_path, sample_csv, capsys):
    out_dir = tmp_path / "out"
    rc = main(["run", "--data", str(sample_csv), "--out", str(out_dir)])
    assert rc == 0
    assert (out_dir / "risk_report.json").is_file()
    assert (out_dir / "dashboard.html").is_file()
    printed = capsys.readouterr().out
    assert "total_students" in printed


def test_run_missing_data_no_autogen(tmp_path, capsys):
    rc = main(
        ["run", "--data", str(tmp_path / "nope.csv"), "--out", str(tmp_path / "o"), "--no-autogen"]
    )
    assert rc == 2
    assert "not found" in capsys.readouterr().err


def test_run_autogenerates_when_missing(tmp_path):
    data = tmp_path / "auto.csv"
    out_dir = tmp_path / "o"
    assert main(["run", "--data", str(data), "--out", str(out_dir)]) == 0
    assert data.is_file()


def test_run_with_config_override(tmp_path, sample_csv):
    cfg = tmp_path / "cfg.yaml"
    cfg.write_text("similarity_threshold: 5\n", encoding="utf-8")
    out_dir = tmp_path / "out"
    assert (
        main(["run", "--data", str(sample_csv), "--out", str(out_dir), "--config", str(cfg)]) == 0
    )
    report = json.loads((out_dir / "risk_report.json").read_text(encoding="utf-8"))
    assert report["config"]["similarity_threshold"] == 5
