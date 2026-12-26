"""Command-line interface for openmausbot-fin (strict JSON output)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from fin.config import resolve_data_dir
from fin.db import commit_reconciled_draft, connect_db, init_db
from fin.handoff import (
    build_handoff_payload,
    export_handoff_file,
    import_ai_json,
    import_gemma_json,
    result_to_dict,
)
from fin.market_data import fetch_fx_rates
from fin.math_engine import amortization_payment_minor, deterministic_forecast
from fin.privacy_gate import audit_text


def _emit(payload: dict[str, object]) -> None:
    print(json.dumps(payload, indent=2))


def _load_redact_terms(data_dir: Path) -> list[str]:
    terms: list[str] = []
    for filename in ("redact_names.txt", "redact_terms.txt"):
        path = data_dir / filename
        if path.exists():
            terms.extend(line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip())
    return terms


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="fin",
        description="Local-only OpenMausBot Finance CLI v2 with Fail-Closed Privacy Gate and exact Decimal math.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="Initialize FIN_DATA_DIR and SQLite schema.")

    p_ai = sub.add_parser("prepare-ai", help="Scrub a file, run the Fail-Closed Privacy Gate, and prepare a safe prompt for Antigravity.")
    p_ai.add_argument("input_file", type=Path)
    p_ai.add_argument("--mode", choices=("extract_transactions", "explain_summary"), default="extract_transactions")
    p_ai.add_argument("--out", type=Path, default=None)
    p_ai.add_argument("--dry-run", action="store_true", help="Preview redaction counts and scrubbed text without writing a file.")

    a_pii = sub.add_parser("audit-pii", help="Audit any file for residual PII using the Fail-Closed Privacy Gate.")
    a_pii.add_argument("input_file", type=Path)

    i_ai = sub.add_parser("import-ai", help="Import Antigravity/AI JSON output, verify penny-exact reconciliation, and optionally commit to fin.db.")
    i_ai.add_argument("json_file", type=Path)
    i_ai.add_argument("--commit", action="store_true", help="Persist reconciled draft atomically into FIN_DATA_DIR/fin.db.")
    i_ai.add_argument("--account", default="default", help="Account name to associate with committed cashflows.")
    i_ai.add_argument("--account-type", choices=("asset", "liability", "cash", "investment"), default="cash")

    h_export = sub.add_parser("handoff-export", help="v1 alias: Scrub a text file and export a prompt for iPhone 15 Edge Gallery.")
    h_export.add_argument("input_file", type=Path)
    h_export.add_argument("--mode", choices=("extract_transactions", "explain_summary"), default="extract_transactions")
    h_export.add_argument("--out", type=Path, default=None)

    h_import = sub.add_parser("handoff-import", help="v1 alias: Import Gemma JSON response and verify penny-exact reconciliation.")
    h_import.add_argument("json_file", type=Path)

    amort = sub.add_parser("amortization", help="Compute exact monthly loan payment in minor units.")
    amort.add_argument("--principal-minor", type=int, required=True)
    amort.add_argument("--apr", required=True)
    amort.add_argument("--months", type=int, required=True)

    fc = sub.add_parser("forecast", help="Run deterministic low/base/high compound growth forecast.")
    fc.add_argument("--starting-minor", type=int, required=True)
    fc.add_argument("--monthly-minor", type=int, required=True)
    fc.add_argument("--annual-return", required=True)
    fc.add_argument("--months", type=int, required=True)

    sub.add_parser("rates-fx", help="Fetch and cache GBP FX rates from Frankfurter (no API key).")

    args = parser.parse_args(argv)

    if args.command == "init":
        data_dir = resolve_data_dir()
        data_dir.mkdir(parents=True, exist_ok=True)
        db_path = data_dir / "fin.db"
        conn = connect_db(db_path)
        init_db(conn)
        conn.close()
        _emit({"status": "ok", "data_dir": str(data_dir), "db_path": str(db_path)})
        return 0

    if args.command == "prepare-ai":
        data_dir = resolve_data_dir()
        raw_text = args.input_file.read_text(encoding="utf-8")
        terms = _load_redact_terms(data_dir)
        payload = build_handoff_payload(raw_text, mode=args.mode, names=terms or None)
        if args.dry_run:
            _emit({
                "status": "dry_run",
                "mode": args.mode,
                "scrubbed_sha256": payload["scrubbed_sha256"],
                "redaction_counts": payload["redaction_counts"],
                "preview": payload["prompt"],
            })
            return 0
        out_path = args.out or (data_dir / "safe_for_ai" / f"{args.input_file.stem}.safe.txt")
        export_handoff_file(payload, out_path)
        _emit({
            "status": "ok",
            "mode": args.mode,
            "prompt_file": str(out_path),
            "scrubbed_sha256": payload["scrubbed_sha256"],
            "redaction_counts": payload["redaction_counts"],
        })
        return 0

    if args.command == "audit-pii":
        data_dir = resolve_data_dir()
        text = args.input_file.read_text(encoding="utf-8")
        terms = _load_redact_terms(data_dir)
        findings = audit_text(text, forbidden_terms=terms or None)
        _emit({
            "status": "clean" if not findings else "blocked",
            "finding_count": len(findings),
            "findings": [
                {
                    "category": f.category,
                    "line_number": f.line_number,
                    "redacted_preview": f.redacted_preview,
                }
                for f in findings
            ],
        })
        return 0 if not findings else 2

    if args.command == "import-ai":
        json_text = args.json_file.read_text(encoding="utf-8")
        draft, result = import_ai_json(json_text, filename=args.json_file.name)
        if not result.passed:
            _emit({"status": "rejected", "parser": draft.parser, "reconciliation": result_to_dict(result)})
            return 2
        if args.commit:
            data_dir = resolve_data_dir()
            conn = connect_db(data_dir / "fin.db")
            init_db(conn)
            try:
                db_summary = commit_reconciled_draft(
                    conn,
                    draft=draft,
                    result=result,
                    account_name=args.account,
                    account_type=args.account_type,
                )
            finally:
                conn.close()
            _emit({"status": "committed", "parser": draft.parser, "reconciliation": result_to_dict(result), "db": db_summary})
            return 0
        _emit({"status": "ok", "parser": draft.parser, "reconciliation": result_to_dict(result)})
        return 0

    if args.command == "handoff-export":
        data_dir = resolve_data_dir()
        raw_text = args.input_file.read_text(encoding="utf-8")
        terms = _load_redact_terms(data_dir)
        payload = build_handoff_payload(raw_text, mode=args.mode, names=terms or None)
        out_path = args.out or (data_dir / "handoff" / f"{args.input_file.stem}.prompt.txt")
        export_handoff_file(payload, out_path)
        _emit({"status": "ok", "mode": args.mode, "prompt_file": str(out_path), "scrubbed_sha256": payload["scrubbed_sha256"]})
        return 0

    if args.command == "handoff-import":
        json_text = args.json_file.read_text(encoding="utf-8")
        draft, result = import_gemma_json(json_text, filename=args.json_file.name)
        _emit({"status": "ok" if result.passed else "rejected", "parser": draft.parser, "reconciliation": result_to_dict(result)})
        return 0 if result.passed else 2

    if args.command == "amortization":
        pmt = amortization_payment_minor(args.principal_minor, args.apr, args.months)
        _emit({"principal_minor": args.principal_minor, "apr_pct": args.apr, "term_months": args.months, "monthly_payment_minor": pmt})
        return 0

    if args.command == "forecast":
        _emit(
            deterministic_forecast(
                starting_minor=args.starting_minor,
                monthly_contrib_minor=args.monthly_minor,
                annual_return_pct=args.annual_return,
                horizon_months=args.months,
            )
        )
        return 0

    if args.command == "rates-fx":
        data_dir = resolve_data_dir()
        cache = data_dir / "cache" / "fx_gbp.json"
        _emit(fetch_fx_rates(cache_path=cache))
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
