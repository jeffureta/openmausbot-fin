# `openmausbot-fin` (v2.0.0)

Local-only, zero-external-dependency personal finance engine designed for an **8GB RAM MacBook Air M1 + Antigravity** workflow.

## Why Antigravity + Fail-Closed Privacy Gate (v2)?
No more AirDropping statements to iPhone 15:
- **Mac (Python `<100 MB` RAM)**: Deterministic parsing, irreversible multi-layer PII scrubbing (names, emails, phones, gov IDs, IBANs, Luhn-valid card PANs, UK sort codes, account numbers, postcodes), a **Fail-Closed Privacy Gate**, penny-exact reconciliation, SQLite storage, and exact `Decimal` financial math.
- **Antigravity (Paid Gemini)**: Reads **only** verified `.safe.txt` files from `~/FinancePrivate/safe_for_ai/`. Its JSON output is **always** verified mathematically on the Mac before anything touches `fin.db`.

## Privacy Boundary
All private files live strictly **outside** this repository and **outside** iCloud Drive in `FIN_DATA_DIR` (default: `~/FinancePrivate/`).

```bash
export FIN_DATA_DIR="$HOME/FinancePrivate"
PYTHONPATH=src python3 -m fin.cli init
```

## Quick Start (v2)

```bash
# Run the full test suite (stdlib unittest, zero external deps)
PYTHONPATH=src python3 -m unittest discover -s tests -q

# Preview PII redaction without writing a file
PYTHONPATH=src python3 -m fin.cli prepare-ai ~/FinancePrivate/sample.txt --dry-run

# Scrub + run Fail-Closed Privacy Gate + emit verified .safe.txt for Antigravity
PYTHONPATH=src python3 -m fin.cli prepare-ai ~/FinancePrivate/sample.txt

# Audit any file for residual PII (exit 0 = clean, exit 2 = blocked)
PYTHONPATH=src python3 -m fin.cli audit-pii ~/FinancePrivate/safe_for_ai/sample.safe.txt

# Import Antigravity JSON output, reconcile to the exact penny, and commit to fin.db
PYTHONPATH=src python3 -m fin.cli import-ai ~/FinancePrivate/ai_out.json --commit --account Monzo
```

Legacy v1 aliases (`handoff-export`, `handoff-import`) remain available for backward compatibility.

# Exact Decimal mortgage payment (£200,000 at 5.0% APR for 360 months)
PYTHONPATH=src python3 -m fin.cli amortization --principal-minor 20000000 --apr 5.0 --months 360

# Deterministic low / base / high forecast
PYTHONPATH=src python3 -m fin.cli forecast --starting-minor 1000000 --monthly-minor 50000 --annual-return 6.0 --months 120

# Fetch & cache free no-key GBP FX rates (Frankfurter)
PYTHONPATH=src python3 -m fin.cli rates-fx
```

See [docs/openmausbot.md](docs/openmausbot.md) for the OpenMausBot system prompt and DuckDB read-only `ATTACH` charting snippet.
