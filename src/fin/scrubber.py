"""Deterministic regex PII scrubber for pre-LLM / pre-handoff sanitization."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass


_EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
_PHONE_RE = re.compile(
    r"(?<!\w)(?:\+\d{1,3}[\s-]?\d{3,4}[\s-]?\d{3}[\s-]?\d{3,4}|\b0[79]\d{2}[\s-]?\d{3}[\s-]?\d{3,4}\b)"
)
_NI_NUMBER_RE = re.compile(
    r"\b[A-CEGHJ-PR-TW-Z]{2}\s?\d{2}\s?\d{2}\s?\d{2}\s?[A-D]\b",
    re.IGNORECASE,
)
_GOV_ID_RE = re.compile(
    r"\b(?:\d{3}-\d{3}-\d{3}(?:-\d{3})?|\d{2}-\d{7}-\d|\d{3}-\d{2}-\d{4})\b"
)
_IBAN_RE = re.compile(r"\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]{4}){2,7}(?:[ ]?[A-Z0-9]{1,4})?\b")
_CARD_PAN_RE = re.compile(r"\b(?:\d[ -]?){13,19}\b")
_SORT_CODE_RE = re.compile(r"\b\d{2}[- ]\d{2}[- ]\d{2}\b")
_ACCOUNT_NUM_RE = re.compile(r"\b\d{8}\b")
_UK_POSTCODE_RE = re.compile(
    r"\b(?:[A-Z]{1,2}\d[A-Z\d]? ?\d[A-Z]{2}|GIR ?0AA)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ScrubReport:
    """Result of PII scrubbing containing sanitized text and category counts."""

    scrubbed_text: str
    counts: dict[str, int]


def _luhn_valid(digits: str) -> bool:
    if not (13 <= len(digits) <= 19) or not digits.isdigit():
        return False
    total = 0
    reverse = digits[::-1]
    for idx, ch in enumerate(reverse):
        n = int(ch)
        if idx % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def scrub_with_report(text: str, names: Iterable[str] | None = None) -> ScrubReport:
    """Redact personal identifiers irreversibly and return counts by category."""
    out = text
    counts: dict[str, int] = {}

    def _record(category: str, n: int) -> None:
        if n > 0:
            counts[category] = counts.get(category, 0) + n

    if names:
        for name in sorted((n.strip() for n in names if n.strip()), key=len, reverse=True):
            out, n = re.subn(re.escape(name), "[REDACTED_NAME]", out, flags=re.IGNORECASE)
            _record("name", n)

    out, n = _EMAIL_RE.subn("[EMAIL]", out)
    _record("email", n)

    out, n = _IBAN_RE.subn("[IBAN]", out)
    _record("iban", n)

    card_hits = 0

    def _replace_card_pan(match: re.Match[str]) -> str:
        nonlocal card_hits
        raw = match.group(0)
        digits = re.sub(r"[ -]", "", raw)
        if _luhn_valid(digits):
            card_hits += 1
            return "[CARD_PAN]"
        return raw

    out = _CARD_PAN_RE.sub(_replace_card_pan, out)
    _record("card_pan", card_hits)

    out, n = _NI_NUMBER_RE.subn("[NI_NUMBER]", out)
    _record("ni_number", n)

    out, n = _GOV_ID_RE.subn("[GOV_ID]", out)
    _record("gov_id", n)

    out, n = _PHONE_RE.subn("[PHONE]", out)
    _record("phone", n)

    out, n = _SORT_CODE_RE.subn("[SORT_CODE]", out)
    _record("sort_code", n)

    out, n = _ACCOUNT_NUM_RE.subn("[ACCOUNT_NUM]", out)
    _record("account_num", n)

    out, n = _UK_POSTCODE_RE.subn("[POSTCODE]", out)
    _record("postcode", n)

    return ScrubReport(scrubbed_text=out, counts=counts)


def scrub_pii(text: str, names: Iterable[str] | None = None) -> str:
    """Redact emails, phones, gov IDs, IBANs, card PANs, sort codes, account numbers, postcodes, and names."""
    return scrub_with_report(text, names=names).scrubbed_text
