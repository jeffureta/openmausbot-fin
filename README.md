# `openmausbot-fin`

Local-only, zero-LLM-on-Mac personal finance engine designed for an **8GB RAM MacBook Air M1 + iPhone 15** workflow.

## Why No Local LLM on Mac?
Running a local LLM directly on an 8GB Mac leaves little memory headroom. Instead:
- **Mac (Python `<100 MB` RAM)**: Deterministic parsing, UK PII regex scrubbing, penny-exact reconciliation, SQLite storage, and exact `Decimal` financial math.
- **iPhone 15 (Google AI Edge Gallery + Gemma)**: On-device LLM handoff for messy PDFs or plain-English explanations. Gemma's JSON output is **always** verified mathematically on the Mac before anything touches your database.

## Privacy Boundary
All private files live strictly **outside** this repository and **outside** iCloud Drive in `FIN_DATA_DIR` (default: `~/FinancePrivate/`).

```bash
export FIN_DATA_DIR="$HOME/FinancePrivate"
PYTHONPATH=src python3 -m fin.cli init
```

## Quick Start

```bash
# Run the full test suite (stdlib unittest, zero external deps)
PYTHONPATH=src python3 -m unittest discover -s tests -q

# Export a pre-scrubbed prompt for Gemma on iPhone 15 Edge Gallery
PYTHONPATH=src python3 -m fin.cli handoff-export ~/FinancePrivate/sample.txt

# Import Gemma's JSON output and verify penny-exact reconciliation
PYTHONPATH=src python3 -m fin.cli handoff-import ~/FinancePrivate/gemma_out.json

# Exact Decimal mortgage payment (£200,000 at 5.0% APR for 360 months)
PYTHONPATH=src python3 -m fin.cli amortization --principal-minor 20000000 --apr 5.0 --months 360

# Deterministic low / base / high forecast
PYTHONPATH=src python3 -m fin.cli forecast --starting-minor 1000000 --monthly-minor 50000 --annual-return 6.0 --months 120

# Fetch & cache free no-key GBP FX rates (Frankfurter)
PYTHONPATH=src python3 -m fin.cli rates-fx
```

See [docs/openmausbot.md](docs/openmausbot.md) for the OpenMausBot system prompt and DuckDB read-only `ATTACH` charting snippet.
