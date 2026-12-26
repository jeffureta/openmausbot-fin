import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from fin.cli import main
from fin.db import connect_db


class TestCliV2(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.tmp.name) / "FinancePrivate"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.env_patch = patch.dict(os.environ, {"FIN_DATA_DIR": str(self.data_dir)})
        self.env_patch.start()

    def tearDown(self) -> None:
        self.env_patch.stop()
        self.tmp.cleanup()

    def _run(self, argv: list[str]) -> tuple[int, dict[str, object]]:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(argv)
        return code, json.loads(buf.getvalue())

    def test_prepare_ai_dry_run_does_not_write_file(self) -> None:
        raw = self.data_dir / "raw.txt"
        raw.write_text("Jane Doe alice@example.com 2026-12-01 Tesco -25.00\n", encoding="utf-8")
        (self.data_dir / "redact_names.txt").write_text("Jane Doe\n", encoding="utf-8")

        code, out = self._run(["prepare-ai", str(raw), "--dry-run"])
        self.assertEqual(code, 0)
        self.assertEqual(out["status"], "dry_run")
        self.assertEqual(out["redaction_counts"]["name"], 1)
        self.assertEqual(out["redaction_counts"]["email"], 1)
        self.assertNotIn("Jane Doe", out["preview"])
        self.assertNotIn("alice@example.com", out["preview"])
        self.assertFalse((self.data_dir / "safe_for_ai").exists())

    def test_prepare_ai_writes_safe_file_and_audit_pii_reports_clean(self) -> None:
        raw = self.data_dir / "stmt.txt"
        raw.write_text("2026-12-01 Sort 12-34-56 Acc 87654321 Tesco -10.00\n", encoding="utf-8")

        code, out = self._run(["prepare-ai", str(raw)])
        self.assertEqual(code, 0)
        safe_path = Path(str(out["prompt_file"]))
        self.assertTrue(safe_path.exists())

        audit_code, audit_out = self._run(["audit-pii", str(safe_path)])
        self.assertEqual(audit_code, 0)
        self.assertEqual(audit_out["status"], "clean")
        self.assertEqual(audit_out["finding_count"], 0)

    def test_audit_pii_returns_exit_2_on_dirty_file(self) -> None:
        dirty = self.data_dir / "dirty.txt"
        dirty.write_text("Unscrubbed email bob@private.org\n", encoding="utf-8")

        code, out = self._run(["audit-pii", str(dirty)])
        self.assertEqual(code, 2)
        self.assertEqual(out["status"], "blocked")
        self.assertEqual(out["finding_count"], 1)
        self.assertNotIn("bob@private.org", json.dumps(out))

    def test_import_ai_commit_persists_to_sqlite(self) -> None:
        code, _ = self._run(["init"])
        self.assertEqual(code, 0)

        ai_json = self.data_dir / "ai.json"
        ai_json.write_text(
            json.dumps(
                {
                    "currency": "GBP",
                    "opening_balance": "100.00",
                    "closing_balance": "75.00",
                    "transactions": [
                        {"posted_at": "2026-12-01", "amount": "-25.00", "description": "Tesco", "category": "Food"}
                    ],
                }
            ),
            encoding="utf-8",
        )

        code, out = self._run(["import-ai", str(ai_json), "--commit", "--account", "Monzo"])
        self.assertEqual(code, 0)
        self.assertEqual(out["status"], "committed")
        self.assertEqual(out["db"]["cashflows_inserted"], 1)

        conn = connect_db(self.data_dir / "fin.db")
        try:
            count = conn.execute("SELECT COUNT(*) FROM cashflows").fetchone()[0]
            self.assertEqual(count, 1)
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()
