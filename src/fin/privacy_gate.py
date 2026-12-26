"""Fail-closed pre-flight privacy gate for Antigravity/AI handoffs."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from fin.scrubber import (
    _ACCOUNT_NUM_RE,
    _CARD_PAN_RE,
    _EMAIL_RE,
    _GOV_ID_RE,
    _IBAN_RE,
    _NI_NUMBER_RE,
    _PHONE_RE,
    _SORT_CODE_RE,
    _UK_POSTCODE_RE,
    _luhn_valid,
)


class PrivacyLeakError(ValueError):
    """Raised when residual PII is detected in text destined for an AI assistant."""


@dataclass(frozen=True)
class AuditFinding:
    """Single redacted finding reported by the privacy gate (never stores raw PII)."""

    category: str
    line_number: int
    redacted_preview: str


_SIMPLE_DETECTORS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("email", _EMAIL_RE),
    ("iban", _IBAN_RE),
    ("ni_number", _NI_NUMBER_RE),
    ("gov_id", _GOV_ID_RE),
    ("phone", _PHONE_RE),
    ("sort_code", _SORT_CODE_RE),
    ("account_num", _ACCOUNT_NUM_RE),
    ("postcode", _UK_POSTCODE_RE),
)


def audit_text(
    text: str,
    forbidden_terms: Iterable[str] | None = None,
) -> list[AuditFinding]:
    """Scan text line-by-line for residual PII without returning raw secret values."""
    findings: list[AuditFinding] = []
    terms = [t.strip() for t in (forbidden_terms or ()) if t.strip()]

    for line_no, line in enumerate(text.splitlines(), start=1):
        for category, pattern in _SIMPLE_DETECTORS:
            if pattern.search(line):
                findings.append(
                    AuditFinding(
                        category=category,
                        line_number=line_no,
                        redacted_preview=f"[{category.upper()}_DETECTED]",
                    )
                )

        for match in _CARD_PAN_RE.finditer(line):
            digits = re.sub(r"[ -]", "", match.group(0))
            if _luhn_valid(digits):
                findings.append(
                    AuditFinding(
                        category="card_pan",
                        line_number=line_no,
                        redacted_preview="[CARD_PAN_DETECTED]",
                    )
                )
                break

        for term in terms:
            if re.search(re.escape(term), line, flags=re.IGNORECASE):
                findings.append(
                    AuditFinding(
                        category="forbidden_term",
                        line_number=line_no,
                        redacted_preview="[FORBIDDEN_TERM_DETECTED]",
                    )
                )

    return findings


def assert_safe_for_ai(
    text: str,
    forbidden_terms: Iterable[str] | None = None,
) -> None:
    """Fail closed by raising PrivacyLeakError if any residual PII is found."""
    findings = audit_text(text, forbidden_terms=forbidden_terms)
    if findings:
        summary = ", ".join(sorted({f"{f.category}@L{f.line_number}" for f in findings}))
        raise PrivacyLeakError(
            f"Privacy Gate blocked AI export ({len(findings)} finding(s)): {summary}"
        )
