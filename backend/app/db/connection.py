"""DuckDB connection management (ADR-04 revised: DuckDB is the only database).

One ``Database`` per backend process owns the single DuckDB connection. Readers get their
own cursor (one per request/thread); all writes go through ``DatabaseWriter``.

DuckDB locks the database file for the whole process: no other process (DuckDB CLI,
DBeaver, a second DPRS) can open it, not even read-only, while DPRS runs. Use snapshots
(app/db/snapshot.py) for analysis outside DPRS.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import duckdb

logger = logging.getLogger(__name__)

DUCKDB_VERSION = duckdb.__version__


class DatabaseError(Exception):
    """Base class for database problems that should stop startup with a clear message."""


class DatabaseLockedError(DatabaseError):
    pass


class DatabaseOpenError(DatabaseError):
    pass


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
        if "lock" in str(exc).lower():
            raise DatabaseLockedError(
                "Database sedang dipakai proses lain (DPRS lain yang masih berjalan, DuckDB "
                "CLI, atau DBeaver). Tutup proses tersebut, atau gunakan snapshot untuk "
                "analisis saat DPRS berjalan."
            ) from exc
        raise DatabaseOpenError(f"Database tidak dapat dibuka: {exc}") from exc
    except duckdb.Error as exc:
        raise DatabaseOpenError(
            "Database tidak dapat dibuka. Bila file dibuat oleh versi DuckDB lain, pulihkan "
            f"dari data/backups (lihat docs/DATABASE.md). Detail: {exc}"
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
