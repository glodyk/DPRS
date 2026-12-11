"""Shared helpers for M3 tests: a migrated database with a running writer and synthetic rows.

All values are synthetic. Seed rows are inserted with plain SQL inside writer tasks: the
static write-rule test scans ``app/`` only, tests may set up any state.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import duckdb

from app.core.ids import new_id
from app.db import migrations
from app.db.connection import Database
from app.db.writer import DatabaseWriter

MEM, THREADS = "256MB", 1


@contextmanager
def migrated(tmp_path: Path) -> Iterator[tuple[Database, DatabaseWriter]]:
    db = Database(tmp_path / "dprs.duckdb", memory_limit=MEM, threads=THREADS)
    db.open()
    migrations.migrate(db, tmp_path / "backups")
    writer = DatabaseWriter(db, max_delay_s=0.01)
    writer.start()
    try:
        yield db, writer
    finally:
        writer.stop()
        db.close()


@dataclass
class World:
    facility_id: str
    submission_id: str
    source_id: str
    run_id: str
    profile_id: str


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def seed_world(writer: DatabaseWriter, *, status: str = "open") -> World:
    w = World(new_id(), new_id(), new_id(), new_id(), new_id())

    def tx(c: duckdb.DuckDBPyConnection) -> None:
        c.execute(
            "INSERT INTO facilities (facility_id, code, name) VALUES (?, ?, 'Faskes Fiktif')",
            [w.facility_id, "F" + w.facility_id[-8:]],
        )
        c.execute(
            "INSERT INTO reviewer_profiles (profile_id, display_name) VALUES (?, 'Petugas A')",
            [w.profile_id],
        )
        add_submission(c, w.submission_id, w.facility_id, status, w.profile_id)
        c.execute(
            "INSERT INTO sources (source_id, submission_id, root_path) VALUES (?, ?, ?)",
            [w.source_id, w.submission_id, "/synthetic/source"],
        )
        c.execute(
            "INSERT INTO processing_runs (run_id, component, component_version) "
            "VALUES (?, 'm3_scanner', 'test')",
            [w.run_id],
        )

    writer.write(tx)
    return w


def add_submission(
    c: duckdb.DuckDBPyConnection,
    submission_id: str,
    facility_id: str,
    status: str = "open",
    profile_id: str | None = None,
) -> None:
    closed = status == "closed"
    c.execute(
        "INSERT INTO claim_submissions (submission_id, facility_id, period, claim_type, kind, "
        "status, closed_at, closed_by_profile_id) VALUES (?, ?, '2026-11', 'RJ', 'initial', ?, "
        "CASE WHEN ? THEN now() END, ?)",
        [submission_id, facility_id, status, closed, profile_id if closed else None],
    )


def add_source(writer: DatabaseWriter, submission_id: str) -> str:
    source_id = new_id()
    writer.write(
        lambda c: c.execute(
            "INSERT INTO sources (source_id, submission_id, root_path) VALUES (?, ?, ?)",
            [source_id, submission_id, "/synthetic/other"],
        )
    )
    return source_id


def add_document(writer: DatabaseWriter, content: str) -> str:
    document_id = new_id()
    writer.write(
        lambda c: c.execute(
            "INSERT INTO documents (document_id, sha256, size_bytes) VALUES (?, ?, 10)",
            [document_id, sha(content)],
        )
    )
    return document_id


def add_segment(writer: DatabaseWriter, document_id: str, run_id: str) -> str:
    segment_id = new_id()
    writer.write(
        lambda c: c.execute(
            "INSERT INTO document_segments (segment_id, document_id, page_from, page_to, origin, "
            "run_id) VALUES (?, ?, 1, 1, 'm3_whole_file', ?)",
            [segment_id, document_id, run_id],
        )
    )
    return segment_id


def add_claim(writer: DatabaseWriter, submission_id: str) -> str:
    episode_id, claim_id = new_id(), new_id()

    def tx(c: duckdb.DuckDBPyConnection) -> None:
        c.execute("INSERT INTO episodes (episode_id, sep_status) VALUES (?, 'none')", [episode_id])
        c.execute(
            "INSERT INTO claims (claim_id, submission_id, episode_id) VALUES (?, ?, ?)",
            [claim_id, submission_id, episode_id],
        )

    writer.write(tx)
    return claim_id


def add_decision(writer: DatabaseWriter, w: World, target_id: str) -> str:
    decision_id = new_id()
    writer.write(
        lambda c: c.execute(
            "INSERT INTO review_decisions (decision_id, target_type, target_id, action, "
            "profile_id, profile_name_at_decision, submission_id) "
            "VALUES (?, 'segment_assignment', ?, 'assign', ?, 'Petugas A', ?)",
            [decision_id, target_id, w.profile_id, w.submission_id],
        )
    )
    return decision_id
