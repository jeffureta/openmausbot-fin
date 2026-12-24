"""Deterministic statement parsers (CSV, OFX, QIF, optional PDF via pdfplumber)."""

from __future__ import annotations

import csv
import hashlib
import io
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path


@dataclass(frozen=True)
class TransactionRow:
    posted_at: str
    amount_minor: int
    currency: str
    description: str = ""
    category: str = ""


@dataclass(frozen=True)
class StatementDraft:
    sha256: str
    filename: str
    parser: str
    currency: str
    opening_minor: int
    closing_minor: int
    transactions: list[TransactionRow]
    needs_handoff: bool = False
    raw_text: str = ""


def decimal_to_minor(value: str | Decimal | int) -> int:
    """Convert a decimal monetary value (e.g. '12.34' or '-5.00') to integer minor units."""
    if isinstance(value, bool):
        raise ValueError("Boolean is not a valid monetary value.")
    if isinstance(value, int):
        return value * 100
    try:
        dec = Decimal(str(value).strip().replace(",", ""))
    except InvalidOperation as exc:
        raise ValueError(f"Invalid monetary value: {value!r}") from exc
    return int((dec * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def sha256_bytes(data: bytes) -> str:
    """Return hex SHA-256 fingerprint for idempotent statement imports."""
    return hashlib.sha256(data).hexdigest()


def parse_csv_text(
    text: str,
    *,
    filename: str = "statement.csv",
    currency: str = "GBP",
    opening_minor: int,
    closing_minor: int,
) -> StatementDraft:
    """Parse a normalized bank CSV with columns: posted_at, amount, description, [category]."""
    reader = csv.DictReader(io.StringIO(text))
    transactions: list[TransactionRow] = []
    for row in reader:
        transactions.append(
            TransactionRow(
                posted_at=row["posted_at"].strip(),
                amount_minor=decimal_to_minor(row["amount"]),
                currency=row.get("currency", currency).strip() or currency,
                description=row.get("description", "").strip(),
                category=row.get("category", "").strip(),
            )
        )
    return StatementDraft(
        sha256=sha256_bytes(text.encode("utf-8")),
        filename=filename,
        parser="csv",
        currency=currency,
        opening_minor=opening_minor,
        closing_minor=closing_minor,
        transactions=transactions,
    )


def extract_pdf_text(path: Path) -> str:
    """Extract text from a PDF using optional pdfplumber dependency."""
    try:
        import pdfplumber  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "pdfplumber is required for PDF extraction. Install with: pip install 'openmausbot-fin[pdf]'"
        ) from exc

    pages: list[str] = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            pages.append(page.extract_text() or "")
    return "\n".join(pages)
