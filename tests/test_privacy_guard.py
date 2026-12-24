import subprocess
import unittest
from pathlib import Path

from fin.config import PrivacyBoundaryError, resolve_data_dir


REPO_ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_SUFFIXES = {".db", ".sqlite", ".sqlite3", ".csv", ".ofx", ".qif", ".pdf", ".env"}


class TestPrivacyGuard(unittest.TestCase):
    def test_rejects_data_dir_inside_repo(self) -> None:
        inside = REPO_ROOT / "data"
        with self.assertRaises(PrivacyBoundaryError):
            resolve_data_dir(env={"FIN_DATA_DIR": str(inside)}, repo_root=REPO_ROOT)

    def test_rejects_data_dir_inside_icloud_drive(self) -> None:
        icloud = Path.home() / "Library" / "Mobile Documents" / "com~apple~CloudDocs" / "fin"
        with self.assertRaises(PrivacyBoundaryError):
            resolve_data_dir(env={"FIN_DATA_DIR": str(icloud)}, repo_root=REPO_ROOT)

    def test_accepts_safe_external_dir(self) -> None:
        safe = Path.home() / "FinancePrivate"
        resolved = resolve_data_dir(env={"FIN_DATA_DIR": str(safe)}, repo_root=REPO_ROOT)
        self.assertEqual(resolved, safe.resolve())

    def test_no_sensitive_files_tracked_by_git(self) -> None:
        result = subprocess.run(
            ["git", "ls-files"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
        tracked = [line.strip() for line in result.stdout.splitlines() if line.strip()]
        bad = [f for f in tracked if Path(f).suffix.lower() in FORBIDDEN_SUFFIXES]
        self.assertEqual(bad, [], f"Sensitive files tracked in git: {bad}")


if __name__ == "__main__":
    unittest.main()
