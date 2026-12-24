import sqlite3
import unittest

from fin.db import (
    connect_db,
    init_db,
    record_ingest_check,
    register_source_file,
    DuplicateSourceFileError,
)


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


if __name__ == "__main__":
    unittest.main()
