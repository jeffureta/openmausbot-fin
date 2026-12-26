"""SQLite schema and auditable storage helpers for openmausbot-fin."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from fin.parsers import StatementDraft
    from fin.reconcile import ReconciliationResult


class DuplicateSourceFileError(ValueError):
    """Raised when attempting to import a file whose SHA-256 already exists."""


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    type TEXT NOT NULL CHECK (type IN ('asset', 'liability', 'cash', 'investment')),
    currency TEXT NOT NULL,
    institution TEXT,
    apr TEXT,
    term_end TEXT,
    min_payment_minor INTEGER
);

CREATE TABLE IF NOT EXISTS source_files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sha256 TEXT NOT NULL UNIQUE,
    filename TEXT NOT NULL,
    imported_at TEXT NOT NULL,
    parser TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS balance_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL,
    as_of TEXT NOT NULL,
    balance_minor INTEGER NOT NULL,
    currency TEXT NOT NULL,
    fx_rate_to_gbp TEXT NOT NULL,
    FOREIGN KEY (account_id) REFERENCES accounts(id)
);

CREATE TABLE IF NOT EXISTS cashflows (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL,
    posted_at TEXT NOT NULL,
    amount_minor INTEGER NOT NULL,
    currency TEXT NOT NULL,
    category TEXT,
    description TEXT,
    source_file_id INTEGER,
    FOREIGN KEY (account_id) REFERENCES accounts(id),
    FOREIGN KEY (source_file_id) REFERENCES source_files(id)
);

CREATE TABLE IF NOT EXISTS forecast_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    horizon_months INTEGER NOT NULL,
    assumptions_json TEXT NOT NULL,
    results_json TEXT NOT NULL,
    code_version TEXT NOT NULL,
    random_seed INTEGER
);

CREATE TABLE IF NOT EXISTS ingest_checks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_file_id INTEGER NOT NULL,
    checked_at TEXT NOT NULL,
    opening_minor INTEGER NOT NULL,
    tx_sum_minor INTEGER NOT NULL,
    closing_minor INTEGER NOT NULL,
    passed INTEGER NOT NULL CHECK (passed IN (0, 1)),
    diff_minor INTEGER NOT NULL,
    notes TEXT,
    FOREIGN KEY (source_file_id) REFERENCES source_files(id)
);
"""


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def connect_db(db_path: str | Path) -> sqlite3.Connection:
    """Open a SQLite connection with foreign keys enabled."""
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    """Idempotently create all core and audit tables."""
    conn.executescript(SCHEMA_SQL)
    conn.commit()


def register_source_file(
    conn: sqlite3.Connection,
    *,
    sha256: str,
    filename: str,
    parser: str,
) -> int:
    """Register an imported source file by SHA-256 fingerprint."""
    try:
        cur = conn.execute(
            "INSERT INTO source_files (sha256, filename, imported_at, parser) "
            "VALUES (?, ?, ?, ?)",
            (sha256, filename, _utc_now_iso(), parser),
        )
        conn.commit()
    except sqlite3.IntegrityError as exc:
        raise DuplicateSourceFileError(
            f"Source file with sha256={sha256} has already been imported."
        ) from exc
    assert cur.lastrowid is not None
    return int(cur.lastrowid)


def record_ingest_check(
    conn: sqlite3.Connection,
    *,
    source_file_id: int,
    opening_minor: int,
    tx_sum_minor: int,
    closing_minor: int,
    passed: bool,
    diff_minor: int,
    notes: str = "",
) -> int:
    """Record a penny-exact reconciliation result in ingest_checks."""
    cur = conn.execute(
        "INSERT INTO ingest_checks "
        "(source_file_id, checked_at, opening_minor, tx_sum_minor, closing_minor, passed, diff_minor, notes) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            source_file_id,
            _utc_now_iso(),
            opening_minor,
            tx_sum_minor,
            closing_minor,
            1 if passed else 0,
            diff_minor,
            notes,
        ),
    )
    conn.commit()
    assert cur.lastrowid is not None
    return int(cur.lastrowid)


def get_or_create_account(
    conn: sqlite3.Connection,
    *,
    name: str,
    account_type: str = "cash",
    currency: str = "GBP",
) -> int:
    """Return existing account id by name, or create a new account row."""
    row = conn.execute("SELECT id FROM accounts WHERE name = ?", (name,)).fetchone()
    if row is not None:
        return int(row[0])
    cur = conn.execute(
        "INSERT INTO accounts (name, type, currency) VALUES (?, ?, ?)",
        (name, account_type, currency.upper()),
    )
    conn.commit()
    assert cur.lastrowid is not None
    return int(cur.lastrowid)


def commit_reconciled_draft(
    conn: sqlite3.Connection,
    *,
    draft: StatementDraft,
    result: ReconciliationResult,
    account_name: str,
    account_type: str = "cash",
) -> dict[str, int]:
    """Atomically persist a reconciled draft to source_files, ingest_checks, and cashflows."""
    if not result.passed:
        raise ValueError(
            f"Refusing to commit unreconciled draft (diff_minor={result.diff_minor})."
        )

    account_id = get_or_create_account(
        conn, name=account_name, account_type=account_type, currency=draft.currency
    )

    try:
        cur = conn.execute(
            "INSERT INTO source_files (sha256, filename, imported_at, parser) "
            "VALUES (?, ?, ?, ?)",
            (draft.sha256, draft.filename, _utc_now_iso(), draft.parser),
        )
        assert cur.lastrowid is not None
        source_file_id = int(cur.lastrowid)

        check_cur = conn.execute(
            "INSERT INTO ingest_checks "
            "(source_file_id, checked_at, opening_minor, tx_sum_minor, closing_minor, passed, diff_minor, notes) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                source_file_id,
                _utc_now_iso(),
                result.opening_minor,
                result.tx_sum_minor,
                result.closing_minor,
                1,
                result.diff_minor,
                "committed via v2 import-ai",
            ),
        )
        assert check_cur.lastrowid is not None
        ingest_check_id = int(check_cur.lastrowid)

        for tx in draft.transactions:
            conn.execute(
                "INSERT INTO cashflows "
                "(account_id, posted_at, amount_minor, currency, category, description, source_file_id) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    account_id,
                    tx.posted_at,
                    tx.amount_minor,
                    tx.currency,
                    tx.category,
                    tx.description,
                    source_file_id,
                ),
            )

        conn.commit()
    except sqlite3.IntegrityError as exc:
        conn.rollback()
        raise DuplicateSourceFileError(
            f"Source file with sha256={draft.sha256} has already been imported."
        ) from exc

    return {
        "account_id": account_id,
        "source_file_id": source_file_id,
        "ingest_check_id": ingest_check_id,
        "cashflows_inserted": len(draft.transactions),
    }
