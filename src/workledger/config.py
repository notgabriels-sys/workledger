"""TOML parsing and validation for declared freelance work ledgers."""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from datetime import date
from pathlib import Path

VALID_BILLING = {"hourly", "fixed"}
VALID_STATES = {"draft", "approved", "invoiced", "paid"}


@dataclass(frozen=True)
class Ledger:
    """Declared header fields for one local work ledger."""

    title: str
    client: str
    currency: str
    reference: str
    terms_basis: str


@dataclass(frozen=True)
class WorkSession:
    """One declared session and its exact, local fee amount in cents."""

    id: str
    position: int
    date: str
    label: str
    role: str
    billing: str
    duration_minutes: int
    rate_cents_per_hour: int | None
    fee_cents: int
    state: str
    invoice_reference: str


@dataclass(frozen=True)
class WorkLedger:
    """A validated collection of declared freelance work sessions."""

    ledger: Ledger
    sessions: tuple[WorkSession, ...]


def required_text(value: object, field: str) -> str:
    """Return a stripped, nonempty string or raise a concise input error."""

    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a nonempty string")
    return value.strip()


def optional_text(value: object, field: str) -> str:
    """Return an empty string for absent values and validate supplied strings."""

    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError(f"{field} must be a string")
    return value.strip()


def positive_integer(value: object, field: str) -> int:
    """Validate an integer greater than zero while rejecting boolean values."""

    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{field} must be a positive integer")
    return value


def nonnegative_integer(value: object, field: str) -> int:
    """Validate an integer amount in cents while rejecting boolean values."""

    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{field} must be a nonnegative integer")
    return value


def iso_date(value: object, field: str) -> str:
    """Validate an ISO 8601 calendar date without converting user input."""

    text = required_text(value, field)
    try:
        date.fromisoformat(text)
    except ValueError as error:
        raise ValueError(f"{field} must be an ISO date (YYYY-MM-DD)") from error
    return text


def ordered_sessions(sessions: tuple[WorkSession, ...]) -> tuple[WorkSession, ...]:
    """Ensure session positions form a deterministic, contiguous sequence."""

    if not sessions:
        raise ValueError("at least one session is required")
    ordered = tuple(sorted(sessions, key=lambda session: session.position))
    positions = [session.position for session in ordered]
    if positions != list(range(1, len(ordered) + 1)):
        raise ValueError("session positions must be contiguous starting at 1")
    return ordered


def validate_unique_ids(sessions: tuple[WorkSession, ...]) -> None:
    """Reject case-insensitively duplicated declared session identifiers."""

    ids = [session.id.casefold() for session in sessions]
    if len(ids) != len(set(ids)):
        raise ValueError("session ids must be unique (case-insensitive)")


def load_ledger(path: Path) -> WorkLedger:
    """Load a declared work ledger from TOML without inspecting external systems."""

    with path.open("rb") as stream:
        document = tomllib.load(stream)

    header = document.get("ledger")
    if not isinstance(header, dict):
        raise ValueError("[ledger] table is required")
    currency = required_text(header.get("currency"), "ledger.currency")
    if not re.fullmatch(r"[A-Z]{3}", currency):
        raise ValueError("ledger.currency must be a three-letter uppercase code")
    ledger = Ledger(
        title=required_text(header.get("title"), "ledger.title"),
        client=required_text(header.get("client"), "ledger.client"),
        currency=currency,
        reference=required_text(header.get("reference"), "ledger.reference"),
        terms_basis=required_text(header.get("terms_basis"), "ledger.terms_basis"),
    )

    raw_sessions = document.get("sessions")
    if not isinstance(raw_sessions, list):
        raise ValueError("[[sessions]] entries are required")

    sessions: list[WorkSession] = []
    for raw in raw_sessions:
        if not isinstance(raw, dict):
            raise ValueError("each [[sessions]] entry must be a TOML table")
        billing = required_text(raw.get("billing"), "session.billing")
        if billing not in VALID_BILLING:
            raise ValueError("session.billing must be hourly or fixed")
        state = required_text(raw.get("state"), "session.state")
        if state not in VALID_STATES:
            raise ValueError("session.state must be draft, approved, invoiced, or paid")

        duration_minutes = positive_integer(raw.get("duration_minutes"), "session.duration_minutes")
        rate_cents_per_hour: int | None = None
        if billing == "hourly":
            if "fee_cents" in raw:
                raise ValueError("session.fee_cents is only valid for fixed billing")
            rate_cents_per_hour = nonnegative_integer(
                raw.get("rate_cents_per_hour"), "session.rate_cents_per_hour"
            )
            subtotal = rate_cents_per_hour * duration_minutes
            if subtotal % 60:
                raise ValueError(
                    "hourly fee creates fractional cents; declare a fixed fee "
                    "instead of implicit rounding"
                )
            fee_cents = subtotal // 60
        else:
            if "rate_cents_per_hour" in raw:
                raise ValueError("session.rate_cents_per_hour is only valid for hourly billing")
            fee_cents = nonnegative_integer(raw.get("fee_cents"), "session.fee_cents")

        invoice_reference = optional_text(raw.get("invoice_reference"), "session.invoice_reference")
        if state in {"invoiced", "paid"} and not invoice_reference:
            raise ValueError("session.invoice_reference is required for invoiced or paid rows")

        sessions.append(
            WorkSession(
                id=required_text(raw.get("id"), "session.id"),
                position=positive_integer(raw.get("position"), "session.position"),
                date=iso_date(raw.get("date"), "session.date"),
                label=required_text(raw.get("label"), "session.label"),
                role=required_text(raw.get("role"), "session.role"),
                billing=billing,
                duration_minutes=duration_minutes,
                rate_cents_per_hour=rate_cents_per_hour,
                fee_cents=fee_cents,
                state=state,
                invoice_reference=invoice_reference,
            )
        )

    ordered = ordered_sessions(tuple(sessions))
    validate_unique_ids(ordered)
    return WorkLedger(ledger=ledger, sessions=ordered)
