"""iPhone 15 Gemma (Google AI Edge Gallery) handoff bridge.

Prepares pre-scrubbed prompts for Gemma running on-device in Google AI Edge Gallery
and validates returned JSON through the penny-exact reconciler.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from fin.parsers import StatementDraft, TransactionRow, decimal_to_minor, sha256_bytes
from fin.reconcile import ReconciliationResult, reconcile
from fin.scrubber import scrub_pii


EXTRACT_PROMPT_HEADER = """You are a strict financial statement extractor.
The text below has ALREADY been scrubbed of personal identifiers.
Extract every transaction and return ONLY valid JSON matching this schema:
{
  "currency": "GBP",
  "opening_balance": "1000.00",
  "closing_balance": "950.00",
  "transactions": [
    {"posted_at": "2026-12-01", "amount": "-50.00", "description": "Merchant", "category": ""}
  ]
}
Use negative strings for outflows and positive strings for inflows. Do NOT add commentary.

--- STATEMENT TEXT ---
"""


def build_handoff_payload(
    raw_text: str,
    *,
    mode: str = "extract_transactions",
    names: list[str] | None = None,
) -> dict[str, str]:
    """Scrub PII and build a self-contained prompt payload for iPhone 15 Edge Gallery."""
    scrubbed = scrub_pii(raw_text, names=names)
    if mode == "extract_transactions":
        prompt = f"{EXTRACT_PROMPT_HEADER}{scrubbed}\n"
    elif mode == "explain_summary":
        prompt = (
            "Explain the following anonymized financial summary in plain English. "
            "Do NOT calculate or alter any numbers.\n\n"
            f"{scrubbed}\n"
        )
    else:
        raise ValueError(f"Unsupported handoff mode: {mode!r}")

    return {
        "mode": mode,
        "scrubbed_sha256": sha256_bytes(scrubbed.encode("utf-8")),
        "prompt": prompt,
    }


def export_handoff_file(payload: dict[str, str], output_path: Path) -> Path:
    """Write the pre-scrubbed handoff prompt to disk (ready to AirDrop to iPhone 15)."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(payload["prompt"], encoding="utf-8")
    return output_path


def import_gemma_json(
    json_text: str,
    *,
    filename: str = "edge_gallery_handoff.json",
) -> tuple[StatementDraft, ReconciliationResult]:
    """Parse Gemma's JSON response and verify it to the exact penny."""
    data = json.loads(json_text)
    currency = str(data.get("currency", "GBP")).upper()
    opening_minor = decimal_to_minor(data["opening_balance"])
    closing_minor = decimal_to_minor(data["closing_balance"])
    transactions = [
        TransactionRow(
            posted_at=str(tx["posted_at"]),
            amount_minor=decimal_to_minor(tx["amount"]),
            currency=str(tx.get("currency", currency)).upper(),
            description=str(tx.get("description", "")),
            category=str(tx.get("category", "")),
        )
        for tx in data["transactions"]
    ]
    draft = StatementDraft(
        sha256=sha256_bytes(json_text.encode("utf-8")),
        filename=filename,
        parser="edge_gallery_gemma",
        currency=currency,
        opening_minor=opening_minor,
        closing_minor=closing_minor,
        transactions=transactions,
    )
    result = reconcile(draft)
    return draft, result


def result_to_dict(result: ReconciliationResult) -> dict[str, object]:
    """Serialize ReconciliationResult to a JSON-friendly dictionary."""
    return asdict(result)
