"""Privacy-enforced configuration for local financial data storage."""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path


class PrivacyBoundaryError(ValueError):
    """Raised when FIN_DATA_DIR points inside a Git repo or cloud-synced folder."""


DEFAULT_DATA_DIR = Path.home() / "FinancePrivate"
REPO_ROOT = Path(__file__).resolve().parents[2]
ICLOUD_MARKERS = (
    "Library/Mobile Documents",
    "com~apple~CloudDocs",
    "iCloud Drive",
)


def resolve_data_dir(
    env: Mapping[str, str] | None = None,
    repo_root: Path | None = None,
) -> Path:
    """Return the validated local data directory outside repo and iCloud Drive."""
    environ = env if env is not None else os.environ
    root = (repo_root if repo_root is not None else REPO_ROOT).resolve()
    raw = environ.get("FIN_DATA_DIR")
    candidate = Path(raw).expanduser().resolve() if raw else DEFAULT_DATA_DIR.resolve()

    if candidate == root or root in candidate.parents:
        raise PrivacyBoundaryError(
            f"FIN_DATA_DIR ({candidate}) must NOT be inside the Git repository ({root})."
        )

    candidate_str = str(candidate)
    for marker in ICLOUD_MARKERS:
        if marker in candidate_str:
            raise PrivacyBoundaryError(
                f"FIN_DATA_DIR ({candidate}) must NOT be inside iCloud Drive ({marker})."
            )

    return candidate
