import sqlite3
import unittest

from fin.db import (
    connect_db,
    init_db,
    record_ingest_check,
    register_source_file,
    get_or_create_account,
    commit_reconciled_draft,
    DuplicateSourceFileError,
)
from fin.parsers import StatementDraft, TransactionRow
from fin.reconcile import reconcile


class TestDb(unittest.TestCase):
    def setUp(self) -> None:
        self.conn = connect_db(":memory:")
        init_db(self.conn)

    def tearDown(self) -> None:
        self.conn.close()

    def test_schema_creates_all_core_and_audit_tables(self) -> None:
        rows = self.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
        tables = {row[0] for row in rows}
        expected = {
            "accounts",
            "balance_snapshots",
            "cashflows",
            "forecast_runs",
            "source_files",
            "ingest_checks",
        }
        self.assertTrue(expected.issubset(tables), f"Missing tables: {expected - tables}")

    def test_init_db_is_idempotent(self) -> None:
        init_db(self.conn)
        count = self.conn.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='accounts'"
        ).fetchone()[0]
        self.assertEqual(count, 1)

    def test_register_source_file_rejects_duplicate_sha256(self) -> None:
        file_id = register_source_file(
            self.conn, sha256="abc123", filename="jan.csv", parser="csv"
        )
        self.assertIsInstance(file_id, int)
        with self.assertRaises(DuplicateSourceFileError):
            register_source_file(
                self.conn, sha256="abc123", filename="jan_copy.csv", parser="csv"
            )

    def test_record_ingest_check_persists_audit_row(self) -> None:
        file_id = register_source_file(
            self.conn, sha256="def456", filename="feb.csv", parser="csv"
        )
        check_id = record_ingest_check(
            self.conn,
            source_file_id=file_id,
            opening_minor=10000,
            tx_sum_minor=-2500,
            closing_minor=7500,
            passed=True,
            diff_minor=0,
            notes="exact match",
        )
        row = self.conn.execute(
            "SELECT opening_minor, tx_sum_minor, closing_minor, passed, diff_minor "
            "FROM ingest_checks WHERE id = ?",
            (check_id,),
        ).fetchone()
        self.assertEqual(tuple(row), (10000, -2500, 7500, 1, 0))

    def test_get_or_create_account_is_idempotent(self) -> None:
        id1 = get_or_create_account(self.conn, name="Monzo", account_type="cash", currency="GBP")
        id2 = get_or_create_account(self.conn, name="Monzo", account_type="cash", currency="GBP")
        self.assertEqual(id1, id2)

    def test_commit_reconciled_draft_persists_all_tables_atomically(self) -> None:
        draft = StatementDraft(
            sha256="sha-commit-1",
            filename="stmt.json",
            parser="antigravity_gemini",
            currency="GBP",
            opening_minor=10000,
            closing_minor=7500,
            transactions=[
                TransactionRow("2026-12-01", -2500, "GBP", "Tesco", "Groceries"),
            ],
        )
        result = reconcile(draft)
        self.assertTrue(result.passed)

        summary = commit_reconciled_draft(
            self.conn,
            draft=draft,
            result=result,
            account_name="Monzo",
            account_type="cash",
        )
        self.assertEqual(summary["cashflows_inserted"], 1)
        cf_count = self.conn.execute("SELECT COUNT(*) FROM cashflows").fetchone()[0]
        self.assertEqual(cf_count, 1)

        with self.assertRaises(DuplicateSourceFileError):
            commit_reconciled_draft(
                self.conn,
                draft=draft,
                result=result,
                account_name="Monzo",
                account_type="cash",
            )

    def test_commit_reconciled_draft_rejects_failed_reconciliation(self) -> None:
        bad_draft = StatementDraft(
            sha256="sha-bad-1",
            filename="bad.json",
            parser="antigravity_gemini",
            currency="GBP",
            opening_minor=10000,
            closing_minor=9999,
            transactions=[
                TransactionRow("2026-12-01", -2500, "GBP", "Tesco", "Groceries"),
            ],
        )
        result = reconcile(bad_draft)
        self.assertFalse(result.passed)
        with self.assertRaises(ValueError):
            commit_reconciled_draft(
                self.conn,
                draft=bad_draft,
                result=result,
                account_name="Monzo",
                account_type="cash",
            )
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM source_files").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
