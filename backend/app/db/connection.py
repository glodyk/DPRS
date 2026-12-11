"""DuckDB connection management (ADR-04 revised: DuckDB is the only database).

One ``Database`` per backend process owns the single DuckDB connection. Readers get their
own cursor (one per request/thread); all writes go through ``DatabaseWriter``.

DuckDB locks the database file for the whole process: no other process (DuckDB CLI,
DBeaver, a second DPRS) can open it, not even read-only, while DPRS runs. Use snapshots
(app/db/snapshot.py) for analysis outside DPRS.
"""

from __future__ import annotations

import logging
import os
import re
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path, PureWindowsPath

import duckdb

logger = logging.getLogger(__name__)

DUCKDB_VERSION = duckdb.__version__


class DatabaseError(Exception):
    """Base class for database problems that should stop startup with a clear message."""


class DatabaseLockedError(DatabaseError):
    pass


class DatabaseOpenError(DatabaseError):
    pass


# How "another process holds the file" shows up (verified with DuckDB 2.0.1, see
# scripts/diagnose_lock.py and the backend-tests CI on windows-latest):
#
# * Linux/macOS: DuckDB takes an fcntl lock and writes its OWN English text:
#     IO Error: Could not set lock on file "...": Conflicting lock is held in <exe> (PID n)
# * Windows: no "lock" wording at all. The first part is the OS message (localized, e.g.
#   Indonesian on an Indonesian Windows), DuckDB then appends its own English text from the
#   Restart Manager, which can be missing when the holder cannot be inspected:
#     IO Error: Cannot open file "...": The process cannot access the file because it is
#     being used by another process.\r\n\nFile is already open in \n<exe> (PID n)
#
# The old check `"lock" in message` therefore never matched on Windows, and could also
# misclassify unrelated errors that merely contain "lock" (e.g. "block").
_LOCK_MARKERS = (
    "could not set lock on file",
    "conflicting lock is held",
    "file is already open in",
)
_HOLDER_RE = re.compile(r"(?:is held in|is already open in)\s*(?P<holder>[^\r\n]*?\(PID \d+\))")

# Windows error codes for "another process has the file open" (locale independent).
_ERROR_SHARING_VIOLATION = 32
_ERROR_LOCK_VIOLATION = 33
_IS_WINDOWS = os.name == "nt"


def _windows_file_in_use(path: Path, read_only: bool) -> bool:
    """Ask Windows directly whether another process holds ``path`` (no message parsing).

    Opens the file with the same access DuckDB needs and checks for a sharing/lock
    violation. The handle is closed immediately; nothing is read or written.
    """
    import ctypes  # noqa: PLC0415 - Windows only
    from ctypes import wintypes  # noqa: PLC0415

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined,unused-ignore]
    create = kernel32.CreateFileW
    create.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.c_void_p,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.HANDLE,
    ]
    create.restype = wintypes.HANDLE
    generic_read, generic_write = 0x80000000, 0x40000000
    file_share_read, open_existing, normal = 0x1, 3, 0x80
    access = generic_read if read_only else generic_read | generic_write
    handle = create(str(path), access, file_share_read, None, open_existing, normal, None)
    if handle is None or handle == wintypes.HANDLE(-1).value:
        code = ctypes.get_last_error()  # type: ignore[attr-defined,unused-ignore]
        return code in (_ERROR_SHARING_VIOLATION, _ERROR_LOCK_VIOLATION)
    kernel32.CloseHandle(handle)
    return False


def is_lock_error(exc: BaseException, path: Path, *, read_only: bool) -> bool:
    """True if ``exc`` (from duckdb.connect) means another process holds the database."""
    if not isinstance(exc, duckdb.IOException):
        return False
    message = str(exc).lower()
    if any(marker in message for marker in _LOCK_MARKERS):
        return True
    if _IS_WINDOWS and path.exists():
        return _windows_file_in_use(path, read_only)
    return False


def lock_holder(exc: BaseException) -> str | None:
    """The program DuckDB reports as holding the file, e.g. ``python.exe (PID 42)``.

    Only the program's file name and PID are kept: the full path can contain the user name
    or other folders, and console/startup messages never show paths (ARCHITECTURE §6.2).
    """
    match = _HOLDER_RE.search(str(exc))
    if not match:
        return None
    holder = match.group("holder").strip()
    pid = re.search(r"\(PID \d+\)$", holder)
    program = holder[: pid.start()].strip() if pid else holder
    # PureWindowsPath splits on both "\\" and "/", so it handles Linux and Windows paths.
    name = PureWindowsPath(program).name or "proses lain"
    return f"{name} {pid.group(0)}" if pid else name


LOCKED_MESSAGE = (
    "Database sedang dipakai proses lain (DPRS lain yang masih berjalan, DuckDB CLI, atau "
    "DBeaver). Tutup proses tersebut, atau gunakan snapshot untuk analisis saat DPRS berjalan."
)


def connection_config(
    memory_limit: str, threads: int
) -> dict[str, str | bool | int | float | list[str]]:
    return {
        "memory_limit": memory_limit,
        "threads": threads,
        # Local-first: DuckDB must never download extensions from the internet.
        "autoinstall_known_extensions": False,
        "autoload_known_extensions": False,
        "allow_community_extensions": False,
    }


def connect(
    path: Path, *, memory_limit: str, threads: int, read_only: bool = False
) -> duckdb.DuckDBPyConnection:
    """Open ``path`` with DPRS settings, translating lock/version errors into clear ones."""
    try:
        return duckdb.connect(
            str(path), read_only=read_only, config=connection_config(memory_limit, threads)
        )
    except duckdb.IOException as exc:
        if is_lock_error(exc, path, read_only=read_only):
            holder = lock_holder(exc)
            detail = f" Dipegang oleh: {holder}." if holder else ""
            raise DatabaseLockedError(LOCKED_MESSAGE + detail) from exc
        # The DuckDB/OS text may contain paths: only its class is shown (ARCHITECTURE §6.2).
        raise DatabaseOpenError(
            f"Database tidak dapat dibuka ({type(exc).__name__}). Periksa izin folder data "
            "dan ruang disk; jalankan scripts/diagnose_lock.py untuk detail teknis."
        ) from exc
    except duckdb.Error as exc:
        raise DatabaseOpenError(
            "Database tidak dapat dibuka. Bila file dibuat oleh versi DuckDB lain, pulihkan "
            f"dari data/backups (lihat docs/DATABASE.md). Jenis error: {type(exc).__name__}"
        ) from exc


class Database:
    """Owns the process-wide DuckDB connection."""

    def __init__(self, path: Path, *, memory_limit: str, threads: int) -> None:
        self.path = path
        self.memory_limit = memory_limit
        self.threads = threads
        self._con: duckdb.DuckDBPyConnection | None = None

    @property
    def is_open(self) -> bool:
        return self._con is not None

    def open(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._con = connect(self.path, memory_limit=self.memory_limit, threads=self.threads)
        logger.info(
            "DuckDB %s opened (memory_limit=%s, threads=%s)",
            DUCKDB_VERSION,
            self.memory_limit,
            self.threads,
        )

    def close(self) -> None:
        if self._con is not None:
            try:
                self._con.execute("CHECKPOINT")  # fold the WAL into the main file
            except duckdb.Error:
                logger.warning("CHECKPOINT on close failed", exc_info=True)
            self._con.close()
            self._con = None
            logger.info("DuckDB closed")

    @property
    def connection(self) -> duckdb.DuckDBPyConnection:
        if self._con is None:
            raise RuntimeError("Database is not open")
        return self._con

    def cursor(self) -> duckdb.DuckDBPyConnection:
        """A new cursor (own transaction context) on the shared database instance."""
        return self.connection.cursor()

    @contextmanager
    def reader(self) -> Iterator[duckdb.DuckDBPyConnection]:
        """Read-only usage by API handlers. Never write through a reader."""
        cur = self.cursor()
        try:
            yield cur
        finally:
            cur.close()
