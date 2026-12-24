"""Deterministic regex PII scrubber for pre-LLM / pre-handoff sanitization."""

from __future__ import annotations

import re
from collections.abc import Iterable


_IBAN_RE = re.compile(r"\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]{4}){2,7}(?:[ ]?[A-Z0-9]{1,4})?\b")
_CARD_PAN_RE = re.compile(r"\b(?:\d[ -]?){13,19}\b")
_SORT_CODE_RE = re.compile(r"\b\d{2}[- ]\d{2}[- ]\d{2}\b")
_ACCOUNT_NUM_RE = re.compile(r"\b\d{8}\b")
_UK_POSTCODE_RE = re.compile(
    r"\b(?:[A-Z]{1,2}\d[A-Z\d]? ?\d[A-Z]{2}|GIR ?0AA)\b",
    re.IGNORECASE,
)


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


def _replace_card_pan(match: re.Match[str]) -> str:
    raw = match.group(0)
    digits = re.sub(r"[ -]", "", raw)
    if _luhn_valid(digits):
        return "[CARD_PAN]"
    return raw


def scrub_pii(text: str, names: Iterable[str] | None = None) -> str:
    """Redact UK sort codes, account numbers, IBANs, card PANs, postcodes, and names."""
    out = text
    if names:
        for name in sorted((n.strip() for n in names if n.strip()), key=len, reverse=True):
            out = re.sub(re.escape(name), "[REDACTED_NAME]", out, flags=re.IGNORECASE)

    out = _IBAN_RE.sub("[IBAN]", out)
    out = _CARD_PAN_RE.sub(_replace_card_pan, out)
    out = _SORT_CODE_RE.sub("[SORT_CODE]", out)
    out = _ACCOUNT_NUM_RE.sub("[ACCOUNT_NUM]", out)
    out = _UK_POSTCODE_RE.sub("[POSTCODE]", out)
    return out
