from pathlib import Path

from workledger import cli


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
state = "draft"
""".strip()


def write_ledger(tmp_path: Path, content: str) -> Path:
    path = tmp_path / "ledger.toml"
    path.write_text(content, encoding="utf-8")
    return path


def test_check_returns_incomplete_for_a_declared_draft(tmp_path: Path, capsys) -> None:
    result = cli.main(["check", str(write_ledger(tmp_path, example_ledger()))])

    captured = capsys.readouterr()
    assert result == 2
    assert "Declared status: INCOMPLETE" in captured.out
    assert "Draft session IDs: mix-consult" in captured.out
    assert (
        "No invoice, bank, payment provider, tax, accounting, legal, or contractual state"
        in captured.out
    )


def test_build_returns_declared_and_writes_a_local_review_bundle(tmp_path: Path, capsys) -> None:
    path = write_ledger(tmp_path, example_ledger().replace('state = "draft"', 'state = "approved"'))
    output = tmp_path / "review"

    result = cli.main(["build", str(path), "--output", str(output)])

    captured = capsys.readouterr()
    assert result == 0
    assert "Wrote local work review" in captured.out
    assert "Declared status: DECLARED" in captured.out
    assert (output / "WORKLOG.md").is_file()


def test_missing_ledger_path_returns_an_operational_error(tmp_path: Path, capsys) -> None:
    result = cli.main(["check", str(tmp_path / "missing.toml")])

    captured = capsys.readouterr()
    assert result == 1
    assert "workledger:" in captured.err
