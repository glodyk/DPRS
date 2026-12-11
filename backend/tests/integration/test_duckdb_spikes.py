"""DuckDB 2.0.1 technical spikes for the M3 schema (M3_SPECIFICATION §6.4, M3.2).

Each test is a self-contained experiment on a temporary database file, so the facts the
schema relies on are re-proved on every CI run (Ubuntu and Windows) and after any DuckDB
upgrade. Results and design implications are recorded in docs/DATABASE.md §2.15.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import duckdb
import pytest

from app.db.connection import DUCKDB_VERSION


@pytest.fixture
def con(tmp_path: Path) -> Iterator[duckdb.DuckDBPyConnection]:
    connection = duckdb.connect(str(tmp_path / "spike.duckdb"))
    yield connection
    connection.close()


def reopen(con: duckdb.DuckDBPyConnection, path: Path) -> duckdb.DuckDBPyConnection:
    con.execute("CHECKPOINT")
    con.close()
    return duckdb.connect(str(path))


def test_pinned_version() -> None:
    assert DUCKDB_VERSION == "2.0.1"


# Spike 1: UPDATE of unindexed columns ------------------------------------------------------
def _locations(con: duckdb.DuckDBPyConnection) -> str:
    con.execute("CREATE TABLE src (source_id UUID PRIMARY KEY)")
    con.execute(
        "CREATE TABLE loc (location_id UUID PRIMARY KEY, "
        "source_id UUID NOT NULL REFERENCES src (source_id), relative_path VARCHAR NOT NULL, "
        "replaces_location_id UUID UNIQUE, is_present BOOLEAN NOT NULL, "
        "last_seen_at TIMESTAMPTZ, mtime_ns BIGINT)"
    )
    con.execute("CREATE INDEX loc_path ON loc (source_id, relative_path)")
    source = str(con.execute("SELECT uuid()").fetchone()[0])  # type: ignore[index]
    con.execute("INSERT INTO src VALUES (?)", [source])
    con.execute(
        "INSERT INTO loc SELECT uuid(), ?, 'p' || i, NULL, true, now(), i FROM range(5000) t(i)",
        [source],
    )
    return source


def test_spike1_update_unindexed_columns(con: duckdb.DuckDBPyConnection, tmp_path: Path) -> None:
    source = _locations(con)
    con.execute(
        "UPDATE loc SET is_present = false, last_seen_at = now(), mtime_ns = mtime_ns + 1 "
        "WHERE relative_path = 'p1'"
    )
    # Twice in one transaction, then an insert that replaces the updated row.
    con.execute("BEGIN")
    con.execute("UPDATE loc SET is_present = true WHERE relative_path = 'p2'")
    con.execute("UPDATE loc SET is_present = false WHERE relative_path = 'p2'")
    con.execute(
        "INSERT INTO loc VALUES (uuid(), ?, 'p2', "
        "(SELECT location_id FROM loc WHERE relative_path = 'p2'), true, now(), 0)",
        [source],
    )
    con.execute("COMMIT")
    con.execute("UPDATE loc SET is_present = NOT is_present")  # bulk, all 5001 rows
    con = reopen(con, tmp_path / "spike.duckdb")
    rows = con.execute("SELECT count(*), count(DISTINCT location_id) FROM loc").fetchone()
    assert rows == (5001, 5001)
    p2 = con.execute(
        "SELECT count(*) FROM loc WHERE relative_path = 'p2' AND replaces_location_id IS NOT NULL"
    ).fetchone()
    assert p2 == (1,)
    con.close()


def test_spike1_update_parent_row_with_fk_children_in_same_transaction(
    con: duckdb.DuckDBPyConnection,
) -> None:
    # claim_submissions.status / processing_runs.finished_at are updated while child rows
    # reference the parent, also inside the transaction that inserts the children.
    con.execute("CREATE TABLE sub (id UUID PRIMARY KEY, status VARCHAR NOT NULL)")
    con.execute("CREATE TABLE dec (id UUID PRIMARY KEY, sub_id UUID NOT NULL REFERENCES sub (id))")
    sub = str(con.execute("SELECT uuid()").fetchone()[0])  # type: ignore[index]
    con.execute("INSERT INTO sub VALUES (?, 'open')", [sub])
    con.execute("BEGIN")
    con.execute("INSERT INTO dec VALUES (uuid(), ?)", [sub])
    con.execute("UPDATE sub SET status = 'in_review' WHERE id = ?", [sub])
    con.execute("COMMIT")
    con.execute("BEGIN")
    con.execute("UPDATE sub SET status = 'closed' WHERE id = ?", [sub])
    con.execute("INSERT INTO dec VALUES (uuid(), ?)", [sub])
    con.execute("COMMIT")
    assert con.execute("SELECT status FROM sub").fetchone() == ("closed",)
    assert con.execute("SELECT count(*) FROM dec").fetchone() == (2,)


def test_spike1_readers_keep_their_snapshot_during_updates(
    con: duckdb.DuckDBPyConnection,
) -> None:
    _locations(con)
    reader = con.cursor()
    reader.execute("BEGIN")
    before = reader.execute("SELECT count(*) FROM loc WHERE is_present").fetchone()
    con.execute("UPDATE loc SET is_present = false WHERE relative_path = 'p10'")
    during = reader.execute("SELECT count(*) FROM loc WHERE is_present").fetchone()
    reader.execute("COMMIT")
    after = reader.execute("SELECT count(*) FROM loc WHERE is_present").fetchone()
    assert before == during and after == (before[0] - 1,)  # type: ignore[index]


# Spike 2: UNIQUE with many NULLs -----------------------------------------------------------
def test_spike2_unique_allows_many_nulls_and_rejects_duplicates(
    con: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    con.execute(
        "CREATE TABLE a (id UUID PRIMARY KEY, segment_id UUID NOT NULL, "
        "submission_id UUID NOT NULL, replaces UUID UNIQUE)"
    )
    con.execute("INSERT INTO a SELECT uuid(), uuid(), uuid(), NULL FROM range(1000)")
    assert con.execute("SELECT count(*) FROM a WHERE replaces IS NULL").fetchone() == (1000,)
    first, seg, sub = con.execute("SELECT id, segment_id, submission_id FROM a LIMIT 1").fetchone()  # type: ignore[misc]
    con.execute("INSERT INTO a VALUES (uuid(), ?, ?, ?)", [seg, sub, first])
    with pytest.raises(duckdb.ConstraintException):
        con.execute("INSERT INTO a VALUES (uuid(), ?, ?, ?)", [seg, sub, first])
    con.execute("BEGIN")
    with pytest.raises(duckdb.ConstraintException):
        con.execute("INSERT INTO a VALUES (uuid(), ?, ?, ?)", [seg, sub, first])
    con.execute("ROLLBACK")
    # The implication for the design: UNIQUE does NOT stop a second initial row for the
    # same pair. The writer must (DATABASE.md §2.7, §2.10).
    con.execute("INSERT INTO a VALUES (uuid(), ?, ?, NULL)", [seg, sub])
    initial = con.execute(
        "SELECT count(*) FROM a WHERE segment_id = ? AND submission_id = ? AND replaces IS NULL",
        [seg, sub],
    ).fetchone()
    assert initial == (2,)
    con = reopen(con, tmp_path / "spike.duckdb")
    with pytest.raises(duckdb.ConstraintException):
        con.execute("INSERT INTO a VALUES (uuid(), ?, ?, ?)", [seg, sub, first])
    con.close()


def test_spike2_composite_unique_with_null_component(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("CREATE TABLE u (x INTEGER, y INTEGER, UNIQUE (x, y))")
    con.execute("INSERT INTO u VALUES (1, NULL), (1, NULL)")  # NULLs are distinct
    with pytest.raises(duckdb.ConstraintException):
        con.execute("INSERT INTO u VALUES (1, 2), (1, 2)")


# Spike 3: composite FK with a nullable column ----------------------------------------------
def test_spike3_composite_fk_with_nullable_claim(
    con: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    con.execute(
        "CREATE TABLE claims (claim_id UUID PRIMARY KEY, submission_id UUID NOT NULL, "
        "UNIQUE (claim_id, submission_id))"
    )
    con.execute(
        "CREATE TABLE sa (id UUID PRIMARY KEY, submission_id UUID NOT NULL, claim_id UUID, "
        "FOREIGN KEY (claim_id, submission_id) REFERENCES claims (claim_id, submission_id))"
    )
    claim, sub1, sub2 = con.execute("SELECT uuid(), uuid(), uuid()").fetchone()  # type: ignore[misc]
    con.execute("INSERT INTO claims VALUES (?, ?)", [claim, sub1])
    con.execute("INSERT INTO sa VALUES (uuid(), ?, NULL)", [sub2])  # unassigned: allowed
    con.execute("INSERT INTO sa VALUES (uuid(), ?, ?)", [sub1, claim])  # same submission
    with pytest.raises(duckdb.ConstraintException):  # claim of another submission
        con.execute("INSERT INTO sa VALUES (uuid(), ?, ?)", [sub2, claim])
    with pytest.raises(duckdb.ConstraintException):  # unknown claim
        con.execute("INSERT INTO sa VALUES (uuid(), ?, uuid())", [sub1])
    con.execute("BEGIN")  # claim and assignment created in one transaction
    new_claim = str(con.execute("SELECT uuid()").fetchone()[0])  # type: ignore[index]
    con.execute("INSERT INTO claims VALUES (?, ?)", [new_claim, sub2])
    con.execute("INSERT INTO sa VALUES (uuid(), ?, ?)", [sub2, new_claim])
    con.execute("COMMIT")
    with pytest.raises(duckdb.ConstraintException):  # referenced parent cannot be deleted
        con.execute("DELETE FROM claims WHERE claim_id = ?", [claim])
    con = reopen(con, tmp_path / "spike.duckdb")
    with pytest.raises(duckdb.ConstraintException):
        con.execute("INSERT INTO sa VALUES (uuid(), ?, ?)", [sub2, claim])
    con.close()


# Spike 4: self-referencing FK for history chains (review PR #5) -----------------------------
def _self_ref_table(con: duckdb.DuckDBPyConnection) -> tuple[str, str]:
    con.execute(
        "CREATE TABLE chain (id UUID PRIMARY KEY, "
        "replaces_id UUID UNIQUE REFERENCES chain (id), note VARCHAR)"
    )
    first, second = (str(con.execute("SELECT uuid()").fetchone()[0]) for _ in range(2))  # type: ignore[index]
    con.execute("INSERT INTO chain VALUES (?, NULL, 'a')", [first])
    con.execute("INSERT INTO chain VALUES (?, ?, 'b')", [second, first])
    return first, second


def test_spike4_self_referencing_fk_accepts_inserts_and_updates(
    con: duckdb.DuckDBPyConnection,
) -> None:
    """What would work: the replacement insert pattern and updates of the referenced row."""
    first, _ = _self_ref_table(con)
    with pytest.raises(duckdb.ConstraintException):  # dangling link refused
        con.execute("INSERT INTO chain VALUES (uuid(), uuid(), 'x')")
    con.execute("UPDATE chain SET note = 'changed' WHERE id = ?", [first])
    con.execute("BEGIN")  # replacement of a row inserted earlier in the same transaction
    third = str(con.execute("SELECT uuid()").fetchone()[0])  # type: ignore[index]
    con.execute("INSERT INTO chain VALUES (?, NULL, 'c')", [third])
    con.execute("INSERT INTO chain VALUES (uuid(), ?, 'd')", [third])
    con.execute("COMMIT")


def test_spike4_self_referencing_fk_breaks_both_snapshot_formats(
    con: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    """Why the M3 chains have no self-referencing FK: DPRS snapshots (app/db/snapshot.py)
    use COPY FROM DATABASE and EXPORT DATABASE, and DuckDB 2.0.1 fails on both."""
    _self_ref_table(con)
    with pytest.raises(duckdb.Error):  # BinderException: not supported for exporting
        con.execute(f"EXPORT DATABASE '{(tmp_path / 'exp').as_posix()}' (FORMAT parquet)")
    con.execute(f"ATTACH '{(tmp_path / 'copy.duckdb').as_posix()}' AS snap")
    try:
        with pytest.raises(duckdb.Error):  # FK violation while copying rows in bulk
            con.execute("COPY FROM DATABASE spike TO snap")
    finally:
        con.execute("DETACH snap")


def test_spike4_without_fk_both_snapshot_formats_work(
    con: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    con.execute("CREATE TABLE chain (id UUID PRIMARY KEY, replaces_id UUID UNIQUE)")
    con.execute("INSERT INTO chain SELECT uuid(), NULL")
    con.execute(f"EXPORT DATABASE '{(tmp_path / 'exp').as_posix()}' (FORMAT parquet)")
    con.execute(f"ATTACH '{(tmp_path / 'copy.duckdb').as_posix()}' AS snap")
    try:
        con.execute("COPY FROM DATABASE spike TO snap")
    finally:
        con.execute("DETACH snap")


# Spike 5: composite FK source_scans (source_id, submission_id) -> sources ------------------
def test_spike5_scan_pair_fk_with_updatable_counters(
    con: duckdb.DuckDBPyConnection, tmp_path: Path
) -> None:
    con.execute(
        "CREATE TABLE sources (source_id UUID PRIMARY KEY, submission_id UUID NOT NULL, "
        "UNIQUE (source_id, submission_id))"
    )
    con.execute(
        "CREATE TABLE scans (scan_id UUID PRIMARY KEY, source_id UUID NOT NULL, "
        "submission_id UUID NOT NULL, status VARCHAR, files_seen INTEGER DEFAULT 0, "
        "FOREIGN KEY (source_id, submission_id) REFERENCES sources (source_id, submission_id))"
    )
    src, sub, other = con.execute("SELECT uuid(), uuid(), uuid()").fetchone()  # type: ignore[misc]
    con.execute("INSERT INTO sources VALUES (?, ?)", [src, sub])
    scan = str(con.execute("SELECT uuid()").fetchone()[0])  # type: ignore[index]
    con.execute("INSERT INTO scans VALUES (?, ?, ?, 'queued', 0)", [scan, src, sub])
    with pytest.raises(duckdb.ConstraintException):  # source of another submission
        con.execute("INSERT INTO scans VALUES (uuid(), ?, ?, 'queued', 0)", [src, other])
    for n in range(50):  # status and counters change many times during a scan
        con.execute(
            "UPDATE scans SET status = 'running', files_seen = ? WHERE scan_id = ?", [n, scan]
        )
    con = reopen(con, tmp_path / "spike.duckdb")
    con.execute("UPDATE scans SET status = 'completed' WHERE scan_id = ?", [scan])
    con.execute(f"EXPORT DATABASE '{(tmp_path / 'exp').as_posix()}' (FORMAT parquet)")
    con.close()
