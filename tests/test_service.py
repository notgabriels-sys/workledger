from pathlib import Path

from workledger import config, service


def ledger_with_declared_states() -> str:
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
state = "draft"

[[sessions]]
position = 2
id = "revision-pass"
date = "2026-08-02"
label = "Fictional revision pass"
role = "mix engineer"
billing = "fixed"
duration_minutes = 60
fee_cents = 5000
state = "approved"

[[sessions]]
position = 3
id = "edit-day"
date = "2026-08-03"
label = "Fictional edit day"
role = "sound editor"
billing = "hourly"
duration_minutes = 60
rate_cents_per_hour = 6500
state = "invoiced"
invoice_reference = "EXAMPLE-INV-01"

[[sessions]]
position = 4
id = "delivery-check"
date = "2026-08-04"
label = "Fictional delivery check"
role = "sound editor"
billing = "fixed"
duration_minutes = 120
fee_cents = 8000
state = "paid"
invoice_reference = "EXAMPLE-INV-00"
""".strip()


def load(tmp_path: Path, content: str):
    path = tmp_path / "ledger.toml"
    path.write_text(content, encoding="utf-8")
    return config.load_ledger(path)


def test_assessment_keeps_state_totals_separate_and_marks_drafts_open(tmp_path: Path) -> None:
    assessment = service.assess(load(tmp_path, ledger_with_declared_states()))

    assert assessment.status == "incomplete"
    assert assessment.unresolved_session_ids == ("mix-consult",)
    assert assessment.totals.duration_minutes == 330
    assert assessment.totals.fee_cents == 29250
    assert assessment.totals.draft_fee_cents == 9750
    assert assessment.totals.approved_fee_cents == 5000
    assert assessment.totals.invoiced_fee_cents == 6500
    assert assessment.totals.paid_fee_cents == 8000
    assert assessment.totals.ready_to_invoice_fee_cents == 5000
    assert assessment.totals.payment_due_fee_cents == 6500


def test_assessment_is_declared_when_no_row_remains_a_draft(tmp_path: Path) -> None:
    content = ledger_with_declared_states().replace('state = "draft"', 'state = "approved"', 1)

    assessment = service.assess(load(tmp_path, content))

    assert assessment.status == "declared"
    assert assessment.unresolved_session_ids == ()
    assert assessment.totals.draft_fee_cents == 0
