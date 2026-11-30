# Windows convenience runner: set up a venv, generate synthetic data, analyse, test.
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
if (-not (Test-Path .venv)) { python -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -q -r requirements-dev.txt
.\.venv\Scripts\python.exe -m src.cli generate-data --out data\submissions.csv
.\.venv\Scripts\python.exe -m src.cli run --data data\submissions.csv --out output
.\.venv\Scripts\python.exe -m pytest
Write-Host 'OK: academic-integrity-risk-pattern-analysis'
