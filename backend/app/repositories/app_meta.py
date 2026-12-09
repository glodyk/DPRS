"""Repository for ``app_meta`` (installation facts). Plain SQL, typed functions."""

from __future__ import annotations

import duckdb


def get(con: duckdb.DuckDBPyConnection, key: str) -> str | None:
    row = con.execute("SELECT value FROM app_meta WHERE key = ?", [key]).fetchone()
    return None if row is None else str(row[0])


def upsert(con: duckdb.DuckDBPyConnection, key: str, value: str) -> None:
    """Write path only: call from the DatabaseWriter."""
    con.execute(
        "INSERT INTO app_meta (key, value) VALUES (?, ?) "
        "ON CONFLICT (key) DO UPDATE SET value = excluded.value, updated_at = now()",
        [key, value],
    )
