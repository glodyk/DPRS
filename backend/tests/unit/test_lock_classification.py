"""Classification of duckdb.connect errors, including Windows messages in other languages."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pytest

from app.db import connection
from app.db.connection import is_lock_error, lock_holder

LINUX = (
    'IO Error: Could not set lock on file "/tmp/x/dprs.duckdb": Conflicting lock is held in '
    "/usr/bin/python3.13 (PID 525). See also https://duckdb.org/docs/current/connect/concurrency"
)
# Captured verbatim on windows-latest (DuckDB 2.0.1, English UI) by scripts/diagnose_lock.py.
WINDOWS_EN = (
    'IO Error: Cannot open file "C:\\Temp\\dprs.duckdb": The process cannot access the file '
    "because it is being used by another process.\r\n\nFile is already open in \n"
    "C:\\hostedtoolcache\\windows\\Python\\3.13.17\\x64\\python.exe (PID 8596)"
)
# Localized OS text WITHOUT DuckDB's "File is already open in" suffix (Restart Manager could
# not inspect the holder): only the Windows API check can recognise this.
WINDOWS_ID_NO_HOLDER = (
    'IO Error: Cannot open file "C:\\Temp\\dprs.duckdb": Proses tidak dapat mengakses file '
    "karena sedang digunakan oleh proses lain.\r\n"
)


def io(msg: str) -> duckdb.IOException:
    return duckdb.IOException(msg)


@pytest.mark.parametrize("msg", [LINUX, WINDOWS_EN])
def test_duckdb_lock_messages_are_locks(msg: str, tmp_path: Path) -> None:
    assert is_lock_error(io(msg), tmp_path / "dprs.duckdb", read_only=True)


def test_holder_is_extracted() -> None:
    # Only the program name and PID: the full path is never shown (ARCHITECTURE §6.2).
    assert lock_holder(io(LINUX)) == "python3.13 (PID 525)"
    assert lock_holder(io(WINDOWS_EN)) == "python.exe (PID 8596)"
    assert lock_holder(io(WINDOWS_ID_NO_HOLDER)) is None


def test_localized_windows_message_uses_os_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "dprs.duckdb"
    db_file.write_bytes(b"x")
    calls: list[bool] = []

    def in_use(path: Path, read_only: bool) -> bool:
        calls.append(read_only)
        return True

    monkeypatch.setattr(connection, "_IS_WINDOWS", True)
    monkeypatch.setattr(connection, "_windows_file_in_use", in_use)
    assert is_lock_error(io(WINDOWS_ID_NO_HOLDER), db_file, read_only=False)
    assert calls == [False]


def test_localized_windows_message_not_in_use_is_not_lock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "dprs.duckdb"
    db_file.write_bytes(b"x")
    monkeypatch.setattr(connection, "_IS_WINDOWS", True)
    monkeypatch.setattr(connection, "_windows_file_in_use", lambda path, read_only: False)
    assert not is_lock_error(io(WINDOWS_ID_NO_HOLDER), db_file, read_only=True)


@pytest.mark.parametrize(
    "exc",
    [
        duckdb.IOException('IO Error: Corrupt database file: invalid block header "lock"'),
        duckdb.IOException("IO Error: Cannot open file: No such file or directory"),
        duckdb.SerializationException("Serialization Error: version mismatch"),
    ],
)
def test_other_errors_are_not_locks(exc: duckdb.Error, tmp_path: Path) -> None:
    assert not is_lock_error(exc, tmp_path / "missing.duckdb", read_only=True)
