# Workledger

Workledger is a small offline CLI for reconciling **declared** freelance session time,
agreed line-item fees, and human-entered payment states. It is designed for a sound
engineer, producer, or other independent creative who wants a clear local review before
manually preparing an invoice or following up on a payment.

It is intentionally not accounting software. Workledger never accesses a bank, payment
provider, accounting system, email account, calendar, contract, tax service, or client
record. It does not create an invoice, infer a rate or payment, calculate tax, or verify
that a payment occurred. Every field is a local human declaration.

## What it checks

- required project, client, currency, reference, and declaration-basis fields
- ordered, case-insensitively unique session identifiers
- ISO dates and positive declared durations in whole minutes
- either exact hourly billing or an explicit fixed fee, always in integer cents
- no implicit rounding: an hourly amount that would create a fraction of a cent is rejected
- declared states: `draft`, `approved`, `invoiced`, and `paid`
- an explicit `invoice_reference` for a row declared as `invoiced` or `paid`
- draft rows that still need review

The currency code is only a display label. Workledger does not perform currency conversion,
tax treatment, legal interpretation, payment reconciliation, or contract validation.

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

## Try the fictional example

The bundled example contains invented names, dates, references, and amounts. It does not
represent any real client, project, session, invoice, or payment.

```bash
workledger check examples/workledger-example.toml
workledger build examples/workledger-example.toml --output ./work-review
```

The example deliberately contains one `draft` row, so both commands return exit code `2`
after producing their normal report. That is an incomplete-declaration signal, not a billing
or payment error.

| Exit code | Meaning |
| --- | --- |
| `0` | All rows are declared beyond `draft`. |
| `2` | The ledger is valid but still contains one or more declared draft rows. |
| `1` | Invalid input, missing file, inaccessible path, or an attempt to overwrite output. |

`check` writes nothing. `build` refuses to reuse an existing output path.

## Review bundle

`build` writes a new directory containing:

- `WORKLOG.md` — a readable declared-time and declared-fee review
- `work-sessions.csv` — every supplied row with integer-cent amounts
- `invoice-candidates.csv` — declared `approved` rows as candidate input for manual invoice preparation
- `manifest.json` — SHA-256 hashes and byte counts for the three content files

`invoice-candidates.csv` deliberately includes only rows declared `approved`, excluding
already invoiced or paid rows. It does not decide what should be billed, paid, written off,
or sent to a client.

## TOML shape

```toml
[ledger]
title = "Example freelance work ledger"
client = "Example Client"
currency = "EUR"
reference = "EXAMPLE-2026-001"
terms_basis = "Fictional local declaration only."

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
```

For `billing = "hourly"`, use `rate_cents_per_hour` and omit `fee_cents`. The product of
`duration_minutes × rate_cents_per_hour` must divide evenly by 60, because Workledger never
chooses a rounding method for you. For `billing = "fixed"`, use `fee_cents` and omit
`rate_cents_per_hour`.

Rows declared as `invoiced` or `paid` must contain an `invoice_reference`, but this is still
only a local label. It is not proof that an invoice exists or that a payment cleared.

## Development

```bash
pytest -q
ruff check .
ruff format --check .
python -m compileall -q src
python -m build
```

Workledger has no runtime dependencies beyond Python 3.11 or newer.

---

---

<!-- funnel-footer -->
Part of the Gabriel Tools + Code catalog — [browse all tools, products, repositories, and services](https://gabriel-tools-and-code.notgabriels960914.chatgpt.site/).

Free and open source: [theme-contrast](https://github.com/notgabriels-sys/theme-contrast) (WCAG contrast checking for colour themes) · [htmlshot](https://github.com/notgabriels-sys/htmlshot) (HTML → exact-size PNG/PDF) · [50 dark themes for Claude Code](https://github.com/notgabriels-sys/claude-code-50-dark-themes).

Hologram People soundware and Gabriel audio/product work are linked from the master catalog above.

Mixing and mastering enquiries — [public preview](https://gabriel-mixing-and-mastering-d1dmyt.v2.appdeploy.ai/).
