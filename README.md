# Academic Integrity Risk Pattern Analysis

**Author:** Md Shohrab Hossen Niaz
**Project:** MICT Academic — Academic Project 39

A defensive, decision-support analytics tool that scans **synthetic** assessment
submission data for academic-integrity **risk indicators** — unusual submission
patterns, repeated similarity issues, late clustering and assessment-behaviour
anomalies — and presents them in a reviewable dashboard and report.

> ⚠️ **Signals, not verdicts.** Every indicator here prioritises which
> submissions a *trained human reviewer* should look at. Nothing in this tool
> proves academic misconduct, and it must never drive an automated penalty. See
> [`docs/ETHICS.md`](docs/ETHICS.md) for the review process, evidence handling
> and student-support safeguards that are part of the deliverable.

## What it does

Given a CSV of assessment submissions, the tool:

1. **Validates** every row (types, ranges, timestamp sanity) and fails loudly
   with a row-numbered error on bad data.
2. Computes transparent, explainable **per-submission indicators**:
   - **High similarity** — text-similarity score at/above a threshold.
   - **Late / last-minute** — submitted after, or within a short window before,
     the deadline.
   - **Implausible pace** — words per active editing minute above a guard rail.
   - **Low engagement** — very little active editing time for substantive work.
   - **Few revisions** — substantive work saved in one go (possible single paste).
3. Aggregates to a **per-student composite risk score** (0–100, weighted and
   configurable) and a **risk tier** (low / medium / high), plus a
   **repeated-similarity** flag across a student's assessments.
4. Summarises the **cohort**: tier counts, indicator prevalence, and
   **late-clustering** per assessment.
5. Produces a **JSON report** and an **HTML dashboard**, and serves them via a
   **FastAPI** web app with a JSON API.

Every surfaced student comes with plain-language **reasons**, so a reviewer can
see exactly why a submission was flagged.

## Mapping to the brief

| Brief requirement | Where it lives |
| --- | --- |
| Use synthetic assessment data | `src/datagen.py`, `data/submissions.csv` |
| Define risk indicators | `src/indicators.py`, `src/config.py` |
| Build a dashboard / reporting framework | `src/report.py`, `src/api.py`, `src/templates/` |
| Ethical review, evidence handling, student-support safeguards | [`docs/ETHICS.md`](docs/ETHICS.md) |

## Architecture

```
src/
  config.py      Thresholds, weights, tiers (pydantic; env/YAML overridable)
  schema.py      Input validation + CSV loader (SubmissionRecord)
  indicators.py  Per-submission risk indicators (pure, explainable)
  engine.py      Orchestration: findings -> per-student -> cohort summary
  datagen.py     Reproducible synthetic data generator
  report.py      JSON + HTML (Jinja2) rendering
  api.py         FastAPI app (dashboard + JSON API)
  cli.py         Command-line interface
  templates/     Dashboard HTML template
tests/           pytest suite (validation, indicators, engine, api, cli, ...)
docs/ETHICS.md   Governance: review process, evidence, safeguards
```

Data flow: **CSV → validate (`schema`) → score (`indicators`) → aggregate
(`engine`) → present (`report` / `api`)**. The scoring model is deliberately
simple and transparent because an integrity tool must be auditable; thresholds
and weights are version-controlled and overridable without code changes.

**Stack:** Python 3.10+, pydantic (validation/config), pandas (aggregation),
FastAPI + Jinja2 (dashboard/API), uvicorn (server), pytest + ruff (test/lint).

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate            # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt  # runtime + dev (pytest, ruff); use requirements.txt for runtime only
cp .env.example .env                 # optional; the tool runs with zero config
```

## Run

```bash
# 1) Generate a reproducible synthetic dataset (already shipped at data/submissions.csv)
python -m src.cli generate-data --out data/submissions.csv

# 2) Analyse and write reports to ./output (risk_report.json + dashboard.html)
python -m src.cli run --data data/submissions.csv --out output

# 3) Serve the interactive dashboard + API
python -m src.cli serve --host 127.0.0.1 --port 8000
#   GET /                      HTML dashboard
#   GET /api/health            liveness/version
#   GET /api/report            full analysis (JSON)
#   GET /api/students/{id}     per-student detail
#   POST /api/analyze          validate + analyse an uploaded CSV
```

One-shot convenience runners: `automation/run.sh` (Linux/macOS) or
`automation/run.ps1` (Windows).

### Configuration

All thresholds/weights are optional overrides (defaults in `src/config.py`):

- Environment variables, prefix `AIRPA_` (see [`.env.example`](.env.example)).
- A YAML file: `python -m src.cli run --config config.example.yaml`.

### Input data format

CSV with columns: `student_id, assessment_id, course_id, submitted_at,
deadline, similarity_score, word_count, active_minutes, revisions`. Timestamps
are ISO-8601 (trailing `Z` accepted); both timestamps must be tz-aware or both
naive. See `data/submissions.csv` for a worked example.

## Test & lint

```bash
ruff check .            # lint
ruff format --check .   # formatting
pytest                  # 69 tests
```

CI runs all of the above on Python 3.10–3.12 via GitHub Actions
([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) on every push and PR.

## Deploy

**Docker:**

```bash
docker build -t academic-integrity-risk .
docker run --rm -p 8000:8000 academic-integrity-risk
# open http://localhost:8000
```

**docker compose:** `docker compose up --build`

The image installs runtime deps, generates the synthetic dataset at build time,
exposes port 8000, runs uvicorn, and includes an HTTP healthcheck against
`/api/health`. (Docker is not available in this build environment, so the image
has not been built here; the Dockerfile is standard and exercised via the
documented commands.)

## Data & honesty note

All data in this repository is **synthetic**, generated by `src/datagen.py` with
a fixed seed for reproducibility. The generator injects a minority of records
that exhibit risk patterns so the pipeline has something to surface. **No real
student data is used, and no figure produced from synthetic data represents a
real-world detection rate or accuracy.** Dashboard totals (e.g. tier counts) are
illustrations computed from synthetic input only.

## Limitations

- The indicators are **heuristics**, not a validated detector; thresholds are
  reasonable defaults, not empirically calibrated against real misconduct.
- "Similarity score" is assumed to come from an upstream tool (e.g. a
  text-matching service); this project does **not** compute text similarity or
  detect AI-generated text.
- There is a real risk of **false positives** (fast writers, quotation-heavy or
  offline-then-pasted work). Human review and the safeguards in
  [`docs/ETHICS.md`](docs/ETHICS.md) are mandatory, not optional.
- No authentication/authorisation on the API — it is intended to run in a
  trusted, access-controlled environment, not exposed publicly with real data.
- Analysis is in-memory and recomputed per request; it targets course/cohort
  scale, not institution-wide streaming.

## License

MIT — see `pyproject.toml`.

---

Supporting portfolio artefacts (design notes, evaluation scorecard, report and
slides) remain under `01_Design/`, `02_Evaluation/`, `evidence/` and
`Final_Submission/`.
