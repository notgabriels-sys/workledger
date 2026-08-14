"""Declared-state assessment and transparent totals for Workledger."""

from dataclasses import dataclass

from workledger.config import WorkLedger


@dataclass(frozen=True)
class Totals:
    """Exact declared time and fee totals in whole minutes and cents."""

    duration_minutes: int
    fee_cents: int
    draft_fee_cents: int
    approved_fee_cents: int
    invoiced_fee_cents: int
    paid_fee_cents: int
    ready_to_invoice_fee_cents: int
    payment_due_fee_cents: int


@dataclass(frozen=True)
class Assessment:
    """Review state derived only from the submitted local declarations."""

    status: str
    unresolved_session_ids: tuple[str, ...]
    totals: Totals


def assess(ledger: WorkLedger) -> Assessment:
    """Calculate separate declared state totals without inferring payment facts."""

    sessions = ledger.sessions
    unresolved_session_ids = tuple(session.id for session in sessions if session.state == "draft")
    state_fees = {
        state: sum(session.fee_cents for session in sessions if session.state == state)
        for state in ("draft", "approved", "invoiced", "paid")
    }
    totals = Totals(
        duration_minutes=sum(session.duration_minutes for session in sessions),
        fee_cents=sum(session.fee_cents for session in sessions),
        draft_fee_cents=state_fees["draft"],
        approved_fee_cents=state_fees["approved"],
        invoiced_fee_cents=state_fees["invoiced"],
        paid_fee_cents=state_fees["paid"],
        ready_to_invoice_fee_cents=state_fees["approved"],
        payment_due_fee_cents=state_fees["invoiced"],
    )
    return Assessment(
        status="declared" if not unresolved_session_ids else "incomplete",
        unresolved_session_ids=unresolved_session_ids,
        totals=totals,
    )
