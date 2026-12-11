"""Repository for ``segment_assignments`` (DATABASE.md §2.10, ADR-50).

Append-only. ``append_assignment`` is the ONLY insert path. It guarantees, inside the
writer transaction that also inserts the row, that every (segment_id, submission_id) pair
has exactly one linear chain and therefore exactly one active assignment:

1. single write path (this function, ``@writer_only``);
2. read the pair's rows and insert in the same writer transaction (one writer thread, so
   nothing can interleave);
3. an initial row (``replaces_assignment_id`` NULL) only if the pair has no row at all;
4. a replacement must reference the pair's current head;
5. UNIQUE(replaces_assignment_id) in the schema as the last guard against branching.

It also checks that a claim belongs to the same submission and that the segment's
document has a location in one of the submission's sources, and refuses closed
submissions (§2.8).
"""

from __future__ import annotations

from dataclasses import dataclass

import duckdb

from app.core.errors import DecisionInvalidError, StaleBasisError, SubmissionClosedError
from app.db.writer import writer_only

STATUSES = frozenset({"proposed", "confirmed", "unassigned"})

_ACTIVE_FOR_PAIR = (
    "SELECT a.assignment_id FROM segment_assignments a "
    "WHERE a.segment_id = ? AND a.submission_id = ? AND NOT EXISTS ("
    "SELECT 1 FROM segment_assignments n WHERE n.replaces_assignment_id = a.assignment_id)"
)


@dataclass(frozen=True)
class Assignment:
    assignment_id: str
    segment_id: str
    submission_id: str
    claim_id: str | None
    status: str
    replaces_assignment_id: str | None


def active_assignment(
    con: duckdb.DuckDBPyConnection, segment_id: str, submission_id: str
) -> Assignment | None:
    """The pair's active assignment: the row no other row replaces."""
    rows = con.execute(
        "SELECT assignment_id, segment_id, submission_id, claim_id, status, "
        "replaces_assignment_id FROM segment_assignments a "
        "WHERE a.segment_id = ? AND a.submission_id = ? AND NOT EXISTS ("
        "SELECT 1 FROM segment_assignments n WHERE n.replaces_assignment_id = a.assignment_id)",
        [segment_id, submission_id],
    ).fetchall()
    if not rows:
        return None
    if len(rows) > 1:  # pragma: no cover - prevented by append_assignment
        raise RuntimeError("segment assignment invariant violated: several active rows")
    r = rows[0]
    return Assignment(
        str(r[0]),
        str(r[1]),
        str(r[2]),
        None if r[3] is None else str(r[3]),
        str(r[4]),
        None if r[5] is None else str(r[5]),
    )


def invariant_violations(con: duckdb.DuckDBPyConnection) -> list[tuple[str, str, int, int]]:
    """Pairs that break "one chain, one active row": (segment, submission, active, initial).

    Used by tests and available for diagnostics. Empty means the invariant holds.
    """
    rows = con.execute(
        "WITH pairs AS (SELECT DISTINCT segment_id, submission_id FROM segment_assignments), "
        "active AS (SELECT a.segment_id, a.submission_id, count(*) AS n "
        "  FROM segment_assignments a WHERE NOT EXISTS (SELECT 1 FROM segment_assignments r "
        "  WHERE r.replaces_assignment_id = a.assignment_id) GROUP BY ALL), "
        "initial AS (SELECT segment_id, submission_id, count(*) AS n FROM segment_assignments "
        "  WHERE replaces_assignment_id IS NULL GROUP BY ALL) "
        "SELECT p.segment_id, p.submission_id, coalesce(a.n, 0), coalesce(i.n, 0) FROM pairs p "
        "LEFT JOIN active a USING (segment_id, submission_id) "
        "LEFT JOIN initial i USING (segment_id, submission_id) "
        "WHERE coalesce(a.n, 0) <> 1 OR coalesce(i.n, 0) <> 1"
    ).fetchall()
    return [(str(r[0]), str(r[1]), int(r[2]), int(r[3])) for r in rows]


def broken_references(con: duckdb.DuckDBPyConnection) -> list[tuple[str, str]]:
    """Rows whose ``replaces_assignment_id`` points to no row or to another pair's row.

    The column has no FOREIGN KEY: DuckDB 2.0.1 cannot snapshot a table with a
    self-referencing FK (DATABASE.md §2.15, spike 4). ``append_assignment`` refuses such
    references; this check proves it over the stored data. Empty means every link is valid.
    Returns ``(assignment_id, "missing" | "other_pair")``.
    """
    rows = con.execute(
        "SELECT a.assignment_id, CASE WHEN r.assignment_id IS NULL THEN 'missing' "
        "  ELSE 'other_pair' END FROM segment_assignments a "
        "LEFT JOIN segment_assignments r ON r.assignment_id = a.replaces_assignment_id "
        "WHERE a.replaces_assignment_id IS NOT NULL AND (r.assignment_id IS NULL "
        "  OR r.segment_id <> a.segment_id OR r.submission_id <> a.submission_id) "
        "ORDER BY a.assignment_id"
    ).fetchall()
    return [(str(r[0]), str(r[1])) for r in rows]


def _submission_status(con: duckdb.DuckDBPyConnection, submission_id: str) -> str | None:
    row = con.execute(
        "SELECT status FROM claim_submissions WHERE submission_id = ?", [submission_id]
    ).fetchone()
    return None if row is None else str(row[0])


@writer_only
def append_assignment(
    con: duckdb.DuckDBPyConnection,
    *,
    assignment_id: str,
    segment_id: str,
    submission_id: str,
    status: str,
    claim_id: str | None = None,
    origin: str | None = None,
    confidence: float | None = None,
    run_id: str | None = None,
    decision_id: str | None = None,
    replaces_assignment_id: str | None = None,
) -> Assignment:
    """Append one assignment row, enforcing the chain invariant (see module docstring).

    Raises ``StaleBasisError`` when the pair already has a chain (initial row) or when
    ``replaces_assignment_id`` is no longer the active row; ``DecisionInvalidError`` when
    the replaced row belongs to another pair, the claim to another submission, or the
    segment is not part of the submission; ``SubmissionClosedError`` for closed
    submissions. Raising inside the writer task rolls the whole transaction back.
    """
    if status not in STATUSES:
        raise DecisionInvalidError()
    if (status == "unassigned") != (claim_id is None):
        raise DecisionInvalidError()
    if (run_id is None) == (decision_id is None):
        raise DecisionInvalidError()

    sub_status = _submission_status(con, submission_id)
    if sub_status is None:
        raise DecisionInvalidError()
    if sub_status == "closed":
        raise SubmissionClosedError(submission_id)

    in_submission = con.execute(
        "SELECT 1 FROM document_segments s "
        "JOIN document_locations l ON l.document_id = s.document_id "
        "JOIN sources src ON src.source_id = l.source_id "
        "WHERE s.segment_id = ? AND src.submission_id = ? LIMIT 1",
        [segment_id, submission_id],
    ).fetchone()
    if in_submission is None:
        raise DecisionInvalidError()

    if claim_id is not None:
        claim = con.execute(
            "SELECT submission_id FROM claims WHERE claim_id = ?", [claim_id]
        ).fetchone()
        if claim is None or str(claim[0]) != submission_id:
            raise DecisionInvalidError()

    active = con.execute(_ACTIVE_FOR_PAIR, [segment_id, submission_id]).fetchall()
    current = str(active[0][0]) if active else None

    if replaces_assignment_id is None:
        if current is not None:
            # The pair already has a chain: a second initial row would create a second
            # active assignment. Re-scans therefore never add proposals.
            raise StaleBasisError(current)
    else:
        replaced = con.execute(
            "SELECT segment_id, submission_id FROM segment_assignments WHERE assignment_id = ?",
            [replaces_assignment_id],
        ).fetchone()
        if replaced is None or (str(replaced[0]), str(replaced[1])) != (
            segment_id,
            submission_id,
        ):
            raise DecisionInvalidError()
        if replaces_assignment_id != current:
            raise StaleBasisError(current)

    con.execute(
        "INSERT INTO segment_assignments (assignment_id, segment_id, submission_id, claim_id, "
        "status, origin, confidence, run_id, decision_id, replaces_assignment_id) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            assignment_id,
            segment_id,
            submission_id,
            claim_id,
            status,
            origin,
            confidence,
            run_id,
            decision_id,
            replaces_assignment_id,
        ],
    )
    return Assignment(
        assignment_id, segment_id, submission_id, claim_id, status, replaces_assignment_id
    )
