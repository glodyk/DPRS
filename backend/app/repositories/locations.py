"""Repository for ``document_locations`` (DATABASE.md §2.7, DOCUMENT_STANDARD §1.3).

One row = one content (``document_id``) at one path (``source_id`` + ``relative_path``).
Per path there is exactly one linear chain and one current row (the head: the row no
other row replaces). ``record_seen_at_path`` is the only insert path and applies the
rules in the writer transaction:

* path has no row          -> initial row (``replaces_location_id`` NULL);
* head has the same content -> head is reactivated (``is_present``, ``last_seen_at``,
  ``mtime_ns``), no new row, even after the file had been missing;
* head has other content   -> head ``is_present=false`` and a new row replacing the head,
  also for A -> B -> A, so the order of events is kept.

``document_id``, ``source_id``, ``relative_path``, ``file_name``, ``replaces_location_id``
and ``run_id`` are never updated. Rows are never deleted.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

import duckdb

from app.core.errors import SubmissionClosedError
from app.db.writer import writer_only


class LocationChainError(RuntimeError):
    """The per-path chain would break. Fails the scan batch (scan completed_with_errors)."""


@dataclass(frozen=True)
class Location:
    location_id: str
    document_id: str
    source_id: str
    relative_path: str
    is_present: bool
    replaces_location_id: str | None
    run_id: str


Outcome = Literal["created", "reactivated", "seen", "replaced"]

_HEADS_FOR_PATH = (
    "SELECT l.location_id, l.document_id, l.source_id, l.relative_path, l.is_present, "
    "l.replaces_location_id, l.run_id FROM document_locations l "
    "WHERE l.source_id = ? AND l.relative_path = ? AND NOT EXISTS ("
    "SELECT 1 FROM document_locations n WHERE n.replaces_location_id = l.location_id)"
)


def _row(r: tuple[Any, ...]) -> Location:
    return Location(
        str(r[0]),
        str(r[1]),
        str(r[2]),
        str(r[3]),
        bool(r[4]),
        None if r[5] is None else str(r[5]),
        str(r[6]),
    )


def current_location(
    con: duckdb.DuckDBPyConnection, source_id: str, relative_path: str
) -> Location | None:
    rows = con.execute(_HEADS_FOR_PATH, [source_id, relative_path]).fetchall()
    if len(rows) > 1:
        raise LocationChainError("several current locations for one path")
    return _row(rows[0]) if rows else None


def invariant_violations(con: duckdb.DuckDBPyConnection) -> list[tuple[str, str, int, int]]:
    """Paths that break "one chain, one current row": (source, path, heads, initial rows)."""
    rows = con.execute(
        "WITH paths AS (SELECT DISTINCT source_id, relative_path FROM document_locations), "
        "heads AS (SELECT l.source_id, l.relative_path, count(*) AS n FROM document_locations l "
        "  WHERE NOT EXISTS (SELECT 1 FROM document_locations r "
        "  WHERE r.replaces_location_id = l.location_id) GROUP BY ALL), "
        "initial AS (SELECT source_id, relative_path, count(*) AS n FROM document_locations "
        "  WHERE replaces_location_id IS NULL GROUP BY ALL) "
        "SELECT p.source_id, p.relative_path, coalesce(h.n, 0), coalesce(i.n, 0) FROM paths p "
        "LEFT JOIN heads h USING (source_id, relative_path) "
        "LEFT JOIN initial i USING (source_id, relative_path) "
        "WHERE coalesce(h.n, 0) <> 1 OR coalesce(i.n, 0) <> 1"
    ).fetchall()
    return [(str(r[0]), str(r[1]), int(r[2]), int(r[3])) for r in rows]


def broken_references(con: duckdb.DuckDBPyConnection) -> list[tuple[str, str]]:
    """Rows whose ``replaces_location_id`` points to no row or to another path's row.

    No FOREIGN KEY on that column (DuckDB 2.0.1 snapshots fail on a self-referencing FK,
    DATABASE.md §2.15, spike 4). ``record_seen_at_path`` computes the replaced row itself
    from the same (source_id, relative_path); this check proves it over the stored data.
    Returns ``(location_id, "missing" | "other_path")``.
    """
    rows = con.execute(
        "SELECT l.location_id, CASE WHEN r.location_id IS NULL THEN 'missing' "
        "  ELSE 'other_path' END FROM document_locations l "
        "LEFT JOIN document_locations r ON r.location_id = l.replaces_location_id "
        "WHERE l.replaces_location_id IS NOT NULL AND (r.location_id IS NULL "
        "  OR r.source_id <> l.source_id OR r.relative_path <> l.relative_path) "
        "ORDER BY l.location_id"
    ).fetchall()
    return [(str(r[0]), str(r[1])) for r in rows]


def _check_open(con: duckdb.DuckDBPyConnection, source_id: str) -> None:
    row = con.execute(
        "SELECT s.submission_id, s.status FROM sources src "
        "JOIN claim_submissions s ON s.submission_id = src.submission_id "
        "WHERE src.source_id = ?",
        [source_id],
    ).fetchone()
    if row is None:
        raise LocationChainError("unknown source")
    if row[1] == "closed":
        raise SubmissionClosedError(str(row[0]))


@writer_only
def record_seen_at_path(
    con: duckdb.DuckDBPyConnection,
    *,
    new_location_id: str,
    document_id: str,
    source_id: str,
    relative_path: str,
    file_name: str,
    size_bytes: int,
    mtime_ns: int | None,
    hints: dict[str, Any] | None,
    run_id: str,
    seen_at: datetime,
) -> tuple[Outcome, Location]:
    """Record that ``document_id`` is at the path now (see module docstring).

    ``new_location_id`` is assigned by the caller before the task is submitted, so a
    writer retry after a group rollback produces the same row (M3_SPECIFICATION §6.3).
    """
    _check_open(con, source_id)
    head = current_location(con, source_id, relative_path)

    if head is not None and head.document_id == document_id:
        con.execute(
            "UPDATE document_locations SET last_seen_at = ?, is_present = true, mtime_ns = ? "
            "WHERE location_id = ?",
            [seen_at, mtime_ns, head.location_id],
        )
        outcome: Outcome = "seen" if head.is_present else "reactivated"
        return outcome, Location(
            head.location_id,
            head.document_id,
            head.source_id,
            head.relative_path,
            True,
            head.replaces_location_id,
            head.run_id,
        )

    if head is None:
        any_row = con.execute(
            "SELECT 1 FROM document_locations WHERE source_id = ? AND relative_path = ? LIMIT 1",
            [source_id, relative_path],
        ).fetchone()
        if any_row is not None:  # rows without a head would mean a cycle
            raise LocationChainError("path has rows but no current location")
        replaces = None
    else:
        if head.is_present:
            con.execute(
                "UPDATE document_locations SET is_present = false WHERE location_id = ?",
                [head.location_id],
            )
        replaces = head.location_id

    con.execute(
        "INSERT INTO document_locations (location_id, document_id, source_id, relative_path, "
        "file_name, size_bytes, mtime_ns, first_seen_at, last_seen_at, is_present, hints, "
        "replaces_location_id, run_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, true, ?, ?, ?)",
        [
            new_location_id,
            document_id,
            source_id,
            relative_path,
            file_name,
            size_bytes,
            mtime_ns,
            seen_at,
            seen_at,
            None if hints is None else json.dumps(hints),
            replaces,
            run_id,
        ],
    )
    return ("created" if replaces is None else "replaced"), Location(
        new_location_id, document_id, source_id, relative_path, True, replaces, run_id
    )


@writer_only
def mark_missing(con: duckdb.DuckDBPyConnection, location_id: str) -> None:
    """Mark a current location as not present (only after a complete traversal, §2.13)."""
    row = con.execute(
        "SELECT source_id FROM document_locations WHERE location_id = ?", [location_id]
    ).fetchone()
    if row is None:
        raise LocationChainError("unknown location")
    _check_open(con, str(row[0]))
    con.execute(
        "UPDATE document_locations SET is_present = false WHERE location_id = ?", [location_id]
    )
