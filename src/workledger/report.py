"""Deterministic local review-bundle generation for Workledger."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from dataclasses import dataclass
from pathlib import Path

from workledger.config import WorkLedger, WorkSession
from workledger.service import Assessment


@dataclass(frozen=True)
class WorkBundle:
    """Paths produced by one non-destructive local review-bundle build."""

    output_path: Path
    files: tuple[Path, ...]
    manifest_path: Path


def format_money(cents: int, currency: str) -> str:
    """Format a nonnegative exact-cent value without adding financial assumptions."""

    return f"{currency} {cents // 100}.{cents % 100:02d}"


def format_duration(minutes: int) -> str:
    """Format declared minutes compactly for human review."""

    hours, remainder = divmod(minutes, 60)
    if hours and remainder:
        return f"{hours}h {remainder}m"
    if hours:
        return f"{hours}h"
    return f"{remainder}m"


def markdown_cell(value: object) -> str:
    """Keep user-declared values inside one predictable Markdown table cell."""

    return str(value).replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def render_markdown(ledger: WorkLedger, assessment: Assessment) -> str:
    """Render a human-readable local work and fee review without invoice claims."""

    header = ledger.ledger
    totals = assessment.totals
    unresolved = ", ".join(f"`{session_id}`" for session_id in assessment.unresolved_session_ids)
    if not unresolved:
        unresolved = "None"

    lines = [
        f"# {header.title}",
        "",
        f"**Client (declared):** {header.client}  ",
        f"**Reference (declared):** {header.reference}  ",
        f"**Declared status:** {assessment.status.upper()}  ",
        f"**Draft session IDs:** {unresolved}",
        "",
        "## Declared totals",
        "",
        f"- Time: {format_duration(totals.duration_minutes)}",
        f"- Fee total: {format_money(totals.fee_cents, header.currency)}",
        f"- Draft fee: {format_money(totals.draft_fee_cents, header.currency)}",
        (
            "- Approved, un-invoiced fee: "
            f"{format_money(totals.ready_to_invoice_fee_cents, header.currency)}"
        ),
        f"- Invoiced, unpaid fee: {format_money(totals.payment_due_fee_cents, header.currency)}",
        f"- Paid (declared): {format_money(totals.paid_fee_cents, header.currency)}",
        "",
        "## Declared sessions",
        "",
        "| # | Date | ID | Role | Time | Billing | Fee | State | Invoice reference |",
        "| --- | --- | --- | --- | --- | --- | ---: | --- | --- |",
    ]
    for session in ledger.sessions:
        rate = "fixed" if session.rate_cents_per_hour is None else "hourly"
        invoice_reference = session.invoice_reference or "—"
        lines.append(
            "| "
            + " | ".join(
                [
                    str(session.position),
                    markdown_cell(session.date),
                    f"`{markdown_cell(session.id)}`",
                    markdown_cell(session.role),
                    format_duration(session.duration_minutes),
                    rate,
                    format_money(session.fee_cents, header.currency),
                    markdown_cell(session.state),
                    markdown_cell(invoice_reference),
                ]
            )
            + " |"
        )

    lines.extend(
        [
            "",
            "## Declaration basis",
            "",
            header.terms_basis,
            "",
            "## Scope boundary",
            "",
            "No invoice is created. No bank, payment-provider, tax, accounting, legal, "
            "or contractual state is inspected. Every amount and state is a human declaration "
            "in a local file.",
            "",
        ]
    )
    return "\n".join(lines)


def sessions_csv(sessions: tuple[WorkSession, ...], currency: str) -> str:
    """Return a full declared-session CSV, preserving cents rather than floating values."""

    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(
        [
            "position",
            "session_id",
            "date",
            "label",
            "role",
            "billing",
            "duration_minutes",
            "rate_cents_per_hour",
            "fee_cents",
            "currency",
            "state",
            "invoice_reference",
        ]
    )
    for session in sessions:
        writer.writerow(
            [
                session.position,
                session.id,
                session.date,
                session.label,
                session.role,
                session.billing,
                session.duration_minutes,
                "" if session.rate_cents_per_hour is None else session.rate_cents_per_hour,
                session.fee_cents,
                currency,
                session.state,
                session.invoice_reference,
            ]
        )
    return stream.getvalue()


def invoice_candidates_csv(sessions: tuple[WorkSession, ...], currency: str) -> str:
    """Return approved, un-invoiced lines as candidates for manual invoice preparation."""

    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(
        [
            "session_id",
            "date",
            "label",
            "role",
            "duration_minutes",
            "fee_cents",
            "currency",
            "state",
            "invoice_reference",
        ]
    )
    for session in sessions:
        if session.state != "approved":
            continue
        writer.writerow(
            [
                session.id,
                session.date,
                session.label,
                session.role,
                session.duration_minutes,
                session.fee_cents,
                currency,
                session.state,
                session.invoice_reference,
            ]
        )
    return stream.getvalue()


def sha256(path: Path) -> str:
    """Return the content hash for a written review artifact."""

    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_bundle(ledger: WorkLedger, assessment: Assessment, output_path: Path) -> WorkBundle:
    """Write a new local review bundle and refuse to overwrite an existing path."""

    if output_path.exists():
        raise FileExistsError(f"output directory already exists: {output_path}")
    output_path.mkdir(parents=True)

    worklog_path = output_path / "WORKLOG.md"
    sessions_path = output_path / "work-sessions.csv"
    invoice_candidates_path = output_path / "invoice-candidates.csv"
    worklog_path.write_text(render_markdown(ledger, assessment), encoding="utf-8")
    sessions_path.write_text(
        sessions_csv(ledger.sessions, ledger.ledger.currency), encoding="utf-8"
    )
    invoice_candidates_path.write_text(
        invoice_candidates_csv(ledger.sessions, ledger.ledger.currency), encoding="utf-8"
    )

    files = (worklog_path, sessions_path, invoice_candidates_path)
    manifest_path = output_path / "manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "title": ledger.ledger.title,
                "client": ledger.ledger.client,
                "reference": ledger.ledger.reference,
                "currency": ledger.ledger.currency,
                "declared_status": assessment.status,
                "unresolved_session_ids": list(assessment.unresolved_session_ids),
                "files": [
                    {"path": path.name, "bytes": path.stat().st_size, "sha256": sha256(path)}
                    for path in files
                ],
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    return WorkBundle(output_path=output_path, files=files, manifest_path=manifest_path)
