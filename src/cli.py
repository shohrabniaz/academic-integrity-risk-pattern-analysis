"""Command-line interface.

Subcommands
-----------
generate-data   Write a reproducible synthetic submissions CSV.
run / analyze   Validate data, run the analysis, write JSON + HTML reports.
serve           Launch the FastAPI dashboard with uvicorn.
version         Print the package name and version.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import PROJECT_SLUG, __version__
from .config import RiskConfig
from .datagen import generate, write_csv
from .engine import analyse_file
from .report import write_reports
from .schema import DataValidationError

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA = ROOT / "data" / "submissions.csv"
DEFAULT_OUT = ROOT / "output"


def _load_config(args: argparse.Namespace) -> RiskConfig:
    if getattr(args, "config", None):
        return RiskConfig.from_yaml(args.config)
    return RiskConfig.from_env()


def _cmd_generate_data(args: argparse.Namespace) -> int:
    rows = generate(
        num_students=args.students,
        num_assessments=args.assessments,
        seed=args.seed,
    )
    path = write_csv(rows, args.out)
    print(f"Wrote {len(rows)} synthetic rows to {path}")
    return 0


def _cmd_analyze(args: argparse.Namespace) -> int:
    data_path = Path(args.data)
    if not data_path.is_file():
        if args.autogen:
            print(f"No data at {data_path}; generating synthetic sample...", file=sys.stderr)
            write_csv(generate(), data_path)
        else:
            print(f"ERROR: data file not found: {data_path}", file=sys.stderr)
            return 2
    try:
        cfg = _load_config(args)
        result = analyse_file(data_path, cfg)
    except (DataValidationError, ValueError, FileNotFoundError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    paths = write_reports(result, args.out)
    summary = result.to_dict(include_findings=False)["summary"]
    print(json.dumps(summary, indent=2))
    print(f"\nReports written:\n  JSON: {paths['json']}\n  HTML: {paths['html']}")
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    try:
        import uvicorn
    except ImportError:  # pragma: no cover - exercised only without the extra
        print(
            "ERROR: uvicorn is not installed. Run: pip install -r requirements.txt", file=sys.stderr
        )
        return 2
    uvicorn.run("src.api:app", host=args.host, port=args.port, reload=args.reload)
    return 0


def _cmd_version(_: argparse.Namespace) -> int:
    print(PROJECT_SLUG, __version__)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="academic-integrity-risk",
        description="Academic Integrity Risk Pattern Analysis (synthetic decision-support).",
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    gd = sub.add_parser("generate-data", help="Write a synthetic submissions CSV.")
    gd.add_argument("--out", type=Path, default=DEFAULT_DATA)
    gd.add_argument("--students", type=int, default=60)
    gd.add_argument("--assessments", type=int, default=4)
    gd.add_argument("--seed", type=int, default=42)
    gd.set_defaults(func=_cmd_generate_data)

    for name, help_text in (
        ("run", "Analyse data and write reports."),
        ("analyze", "Analyse data and write reports."),
    ):
        an = sub.add_parser(name, help=help_text)
        an.add_argument("--data", type=Path, default=DEFAULT_DATA)
        an.add_argument("--out", type=Path, default=DEFAULT_OUT)
        an.add_argument(
            "--config", type=Path, default=None, help="Optional YAML risk-config override."
        )
        an.add_argument(
            "--no-autogen",
            dest="autogen",
            action="store_false",
            help="Fail instead of generating sample data when --data is missing.",
        )
        an.set_defaults(func=_cmd_analyze, autogen=True)

    sv = sub.add_parser("serve", help="Launch the FastAPI dashboard.")
    sv.add_argument("--host", default="127.0.0.1")
    sv.add_argument("--port", type=int, default=8000)
    sv.add_argument("--reload", action="store_true")
    sv.set_defaults(func=_cmd_serve)

    ver = sub.add_parser("version", help="Show package version.")
    ver.set_defaults(func=_cmd_version)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
