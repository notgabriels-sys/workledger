"""Command-line interface for local Workledger checks and review bundles."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from workledger import config, report, service


def build_parser() -> argparse.ArgumentParser:
    """Build the small, explicit Workledger command-line interface."""

    parser = argparse.ArgumentParser(
        prog="workledger",
        description="Check declared freelance session time, fees, and payment state locally.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    check = commands.add_parser(
        "check", help="Validate a declared work ledger without writing output."
    )
    check.add_argument("ledger", type=Path, help="Path to a TOML work ledger.")

    build = commands.add_parser("build", help="Write a new local work review bundle.")
    build.add_argument("ledger", type=Path, help="Path to a TOML work ledger.")
    build.add_argument(
        "--output", required=True, type=Path, help="New output directory for the review."
    )
    return parser


def print_assessment(ledger: config.WorkLedger, assessment: service.Assessment) -> None:
    """Print declared review state and scope boundaries for any successful command."""

    totals = assessment.totals
    unresolved = ", ".join(assessment.unresolved_session_ids) or "None"
    print(f"Work ledger: {ledger.ledger.title}")
    print(f"Declared status: {assessment.status.upper()}")
    print(f"Declared fee total: {report.format_money(totals.fee_cents, ledger.ledger.currency)}")
    print(f"Declared time total: {report.format_duration(totals.duration_minutes)}")
    print(f"Draft session IDs: {unresolved}")
    print(
        "No invoice, bank, payment provider, tax, accounting, legal, "
        "or contractual state was inspected."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Run a check or non-overwriting local review-bundle build."""

    args = build_parser().parse_args(argv)
    try:
        ledger = config.load_ledger(args.ledger)
        assessment = service.assess(ledger)
        if args.command == "build":
            bundle = report.write_bundle(ledger, assessment, args.output)
            print(f"Wrote local work review: {bundle.output_path}")
        print_assessment(ledger, assessment)
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as error:
        print(f"workledger: {error}", file=sys.stderr)
        return 1
    return 0 if assessment.status == "declared" else 2


if __name__ == "__main__":
    raise SystemExit(main())
