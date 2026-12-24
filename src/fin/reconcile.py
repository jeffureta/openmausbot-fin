"""Penny-exact reconciliation gate for statement drafts and Gemma handoff JSON."""

from __future__ import annotations

from dataclasses import dataclass

from fin.parsers import StatementDraft


@dataclass(frozen=True)
class ReconciliationResult:
    passed: bool
    opening_minor: int
    tx_sum_minor: int
    expected_closing_minor: int
    closing_minor: int
    diff_minor: int
    transaction_count: int
    message: str


def reconcile(draft: StatementDraft) -> ReconciliationResult:
    """Verify opening_minor + sum(transactions) == closing_minor to the exact penny."""
    tx_sum = sum(tx.amount_minor for tx in draft.transactions)
    expected = draft.opening_minor + tx_sum
    diff = draft.closing_minor - expected
    passed = diff == 0
    if passed:
        message = "OK: Statement reconciles to the exact penny."
    else:
        message = (
            f"REJECTED: Reconciliation mismatch of {diff} minor units "
            f"(expected closing {expected}, got {draft.closing_minor})."
        )
    return ReconciliationResult(
        passed=passed,
        opening_minor=draft.opening_minor,
        tx_sum_minor=tx_sum,
        expected_closing_minor=expected,
        closing_minor=draft.closing_minor,
        diff_minor=diff,
        transaction_count=len(draft.transactions),
        message=message,
    )
