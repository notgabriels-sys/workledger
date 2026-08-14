from pathlib import Path

import pytest

from workledger import config


def example_ledger() -> str:
    return """
[ledger]
title = "Example freelance work ledger"
client = "Example Client"
currency = "EUR"
reference = "EXAMPLE-2026-001"
terms_basis = "Fictional values for local review only."

[[sessions]]
position = 1
id = "mix-consult"
date = "2026-08-01"
label = "Fictional mix consultation"
role = "mix engineer"
billing = "hourly"
duration_minutes = 90
rate_cents_per_hour = 6500
state = "approved"

[[sessions]]
position = 2
id = "revision-pass"
date = "2026-08-02"
label = "Fictional revision pass"
role = "mix engineer"
billing = "fixed"
duration_minutes = 45
fee_cents = 8500
state = "draft"
""".strip()


def write_ledger(tmp_path: Path, content: str) -> Path:
    path = tmp_path / "ledger.toml"
    path.write_text(content, encoding="utf-8")
    return path


def test_loads_ordered_sessions_with_exact_declared_fees(tmp_path: Path) -> None:
    ledger = config.load_ledger(write_ledger(tmp_path, example_ledger()))

    assert ledger.ledger.title == "Example freelance work ledger"
    assert ledger.ledger.currency == "EUR"
    assert [session.id for session in ledger.sessions] == ["mix-consult", "revision-pass"]
    assert [session.fee_cents for session in ledger.sessions] == [9750, 8500]
    assert ledger.sessions[0].invoice_reference == ""


def test_rejects_hourly_rows_that_would_require_implicit_rounding(tmp_path: Path) -> None:
    content = example_ledger().replace("duration_minutes = 90", "duration_minutes = 1", 1)

    with pytest.raises(ValueError, match="hourly fee creates fractional cents"):
        config.load_ledger(write_ledger(tmp_path, content))


def test_requires_an_invoice_reference_for_invoiced_or_paid_rows(tmp_path: Path) -> None:
    content = example_ledger().replace('state = "approved"', 'state = "invoiced"', 1)

    with pytest.raises(ValueError, match="invoice_reference is required"):
        config.load_ledger(write_ledger(tmp_path, content))


def test_requires_contiguous_session_positions(tmp_path: Path) -> None:
    content = example_ledger().replace("position = 2", "position = 3", 1)

    with pytest.raises(ValueError, match="session positions must be contiguous"):
        config.load_ledger(write_ledger(tmp_path, content))


def test_rejects_fee_fields_that_would_be_silently_ignored(tmp_path: Path) -> None:
    hourly_with_fixed_fee = example_ledger().replace(
        "rate_cents_per_hour = 6500", "rate_cents_per_hour = 6500\nfee_cents = 1", 1
    )
    fixed_with_hourly_rate = example_ledger().replace(
        "fee_cents = 8500", "fee_cents = 8500\nrate_cents_per_hour = 6500", 1
    )

    with pytest.raises(ValueError, match="session.fee_cents is only valid for fixed billing"):
        config.load_ledger(write_ledger(tmp_path, hourly_with_fixed_fee))
    with pytest.raises(
        ValueError, match="session.rate_cents_per_hour is only valid for hourly billing"
    ):
        config.load_ledger(write_ledger(tmp_path, fixed_with_hourly_rate))
