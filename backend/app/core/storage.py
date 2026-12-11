"""Local storage layout and path resolution (ADR-20).

This module is the only place that builds paths inside ``DPRS_DATA_DIR``. Other modules ask
for paths by ``document_id`` and never concatenate strings themselves.

Layout::

    <data_dir>/
        dprs.duckdb
        backups/            automatic copies taken before schema migrations
        snapshots/          consistent copies for analysis outside DPRS
        documents/<document_id>/document.md
        documents/<document_id>/meta.json
        documents/<document_id>/pages/0001.txt
        exports/
        temp/
        logs/
        keys/               audit HMAC keys (ARCHITECTURE §6.1); never in DB, backups,
                            snapshots or logs; access restricted to the running user
"""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path, PureWindowsPath

from app.core.errors import InvalidIdError, PathOutsideRootError
from app.core.ids import is_uuid7


def resolve_within(root: Path, relative: str | Path) -> Path:
    """Resolve ``relative`` under ``root``; reject absolute paths and ``..`` escapes.

    Symlinks are resolved before the check, so a link pointing outside ``root`` is rejected.
    """
    rel = Path(relative)
    # Check with Windows rules too, so "C:/x", "\\\\server\\share" and "\\x" are rejected the same
    # way on every OS (relative paths may come from API clients on another platform).
    win = PureWindowsPath(str(relative))
    if rel.is_absolute() or rel.anchor or win.drive or win.anchor:
        raise PathOutsideRootError("Absolute paths are not allowed")
    root_resolved = root.resolve()
    candidate = (root_resolved / rel).resolve()
    if not candidate.is_relative_to(root_resolved):
        raise PathOutsideRootError("Path escapes the allowed directory")
    return candidate


def atomic_write_bytes(path: Path, data: bytes) -> None:
    """Write ``data`` to ``path`` atomically (temp file in the same dir, then replace)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise


def atomic_write_text(path: Path, text: str) -> None:
    atomic_write_bytes(path, text.encode("utf-8"))


class Storage:
    """Path resolver for the DPRS data directory."""

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir

    # Top-level directories -------------------------------------------------------------
    @property
    def database_path(self) -> Path:
        return self.data_dir / "dprs.duckdb"

    @property
    def backups_dir(self) -> Path:
        return self.data_dir / "backups"

    @property
    def snapshots_dir(self) -> Path:
        return self.data_dir / "snapshots"

    @property
    def documents_dir(self) -> Path:
        return self.data_dir / "documents"

    @property
    def exports_dir(self) -> Path:
        return self.data_dir / "exports"

    @property
    def temp_dir(self) -> Path:
        return self.data_dir / "temp"

    @property
    def logs_dir(self) -> Path:
        return self.data_dir / "logs"

    @property
    def keys_dir(self) -> Path:
        """Audit HMAC keys. Created and permission-restricted by ``app.services.audit_key``."""
        return self.data_dir / "keys"

    def audit_key_path(self, version: int) -> Path:
        if version < 1:
            raise ValueError("audit key versions start at 1")
        return self.keys_dir / f"audit-hmac-v{version}.key"

    def ensure_layout(self) -> None:
        for directory in (
            self.data_dir,
            self.backups_dir,
            self.snapshots_dir,
            self.documents_dir,
            self.exports_dir,
            self.temp_dir,
            self.logs_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)

    def clean_temp(self) -> None:
        """Remove leftovers from an interrupted run. Only touches ``temp/``."""
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir)
        self.temp_dir.mkdir(parents=True, exist_ok=True)

    # Per-document paths ----------------------------------------------------------------
    def document_dir(self, document_id: str) -> Path:
        if not is_uuid7(document_id):
            raise InvalidIdError("document_id must be a canonical UUIDv7 string")
        return self.documents_dir / document_id

    def document_markdown_path(self, document_id: str) -> Path:
        return self.document_dir(document_id) / "document.md"

    def document_meta_path(self, document_id: str) -> Path:
        return self.document_dir(document_id) / "meta.json"

    def page_text_path(self, document_id: str, page_no: int) -> Path:
        if page_no < 1:
            raise ValueError("page_no starts at 1")
        return self.document_dir(document_id) / "pages" / f"{page_no:04d}.txt"

    def export_path(self, file_name: str) -> Path:
        return resolve_within(self.exports_dir, file_name)
