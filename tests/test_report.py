import csv
import hashlib
import json
from pathlib import Path

import pytest

from workledger import config, report, service


def example_ledger(tmp_path: Path):
    path = tmp_path / "ledger.toml"
    path.write_text(
        """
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

[[sessions]]
position = 3
id = "edit-day"
date = "2026-08-03"
label = "Fictional edit day"
role = "sound editor"
billing = "fixed"
duration_minutes = 60
fee_cents = 5000
state = "invoiced"
invoice_reference = "EXAMPLE-INV-01"
""".strip(),
        encoding="utf-8",
    )
    ledger = config.load_ledger(path)
    return ledger, service.assess(ledger)


def test_rendered_markdown_keeps_declared_money_and_scope_boundary_visible(tmp_path: Path) -> None:
    ledger, assessment = example_ledger(tmp_path)

    markdown = report.render_markdown(ledger, assessment)

    assert "# Example freelance work ledger" in markdown
    assert "**Declared status:** INCOMPLETE" in markdown
    assert "EUR 232.50" in markdown
    assert "`mix-consult`" in markdown
    assert "No invoice is created" in markdown
    assert "bank, payment-provider, tax, accounting, legal, or contractual" in markdown


def test_write_bundle_exports_reviewable_tables_and_content_manifest(tmp_path: Path) -> None:
    ledger, assessment = example_ledger(tmp_path)
    output = tmp_path / "work-review"

    bundle = report.write_bundle(ledger, assessment, output)

    assert {path.name for path in bundle.files} == {
        "WORKLOG.md",
        "work-sessions.csv",
        "invoice-candidates.csv",
    }
    sessions = list(csv.DictReader((output / "work-sessions.csv").open(encoding="utf-8")))
    invoice_candidates = list(
        csv.DictReader((output / "invoice-candidates.csv").open(encoding="utf-8"))
    )
    assert sessions[0]["fee_cents"] == "9750"
    assert [row["session_id"] for row in invoice_candidates] == ["mix-consult"]

    manifest = json.loads(bundle.manifest_path.read_text(encoding="utf-8"))
    assert manifest["declared_status"] == "incomplete"
    assert manifest["currency"] == "EUR"
    assert (
        manifest["files"][0]["sha256"]
        == hashlib.sha256((output / "WORKLOG.md").read_bytes()).hexdigest()
    )
    assert str(tmp_path) not in bundle.manifest_path.read_text(encoding="utf-8")


def test_write_bundle_refuses_to_replace_an_existing_directory(tmp_path: Path) -> None:
    ledger, assessment = example_ledger(tmp_path)
    output = tmp_path / "work-review"

    report.write_bundle(ledger, assessment, output)

    with pytest.raises(FileExistsError, match="output directory already exists"):
        report.write_bundle(ledger, assessment, output)
