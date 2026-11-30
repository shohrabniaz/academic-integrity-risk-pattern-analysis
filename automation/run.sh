#!/usr/bin/env bash
# Linux/macOS convenience runner: set up a venv, generate synthetic data, analyse, test.
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
pip install -q -r requirements-dev.txt
python -m src.cli generate-data --out data/submissions.csv
python -m src.cli run --data data/submissions.csv --out output
pytest
echo "OK: academic-integrity-risk-pattern-analysis"
