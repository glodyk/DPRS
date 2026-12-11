"""Migration 0002 (M3 foundation): upgrade paths, rollback, checksums, schema and constraints.

AC-01: 19 M3 tables, backup ``before-0002``, ``instance_id`` unchanged, M1 tables unchanged.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import duckdb
import pytest

from app.core.ids import new_id
from app.db import migrations
from app.db.connection import Database
from app.db.migrations import Migration, MigrationError
from app.db.snapshot import SNAPSHOT_DB_NAME, create_snapshot
from app.repositories.m3_write_rules import APPEND_ONLY, M3_TABLES, UPDATABLE
from tests.integration.m3_fixtures import MEM, THREADS, migrated, seed_world, sha

M1_TABLES = {"schema_migrations", "app_meta", "settings"}


def open_db(path: Path) -> Database:
    db = Database(path, memory_limit=MEM, threads=THREADS)
    db.open()
    return db


def tables(con: duckdb.DuckDBPyConnection) -> set[str]:
    return {
        str(r[0])
        for r in con.execute("SELECT table_name FROM information_schema.tables").fetchall()
    }


def columns(con: duckdb.DuckDBPyConnection, table: str) -> list[tuple[Any, ...]]:
    return con.execute(
        "SELECT column_name, data_type, is_nullable, column_default "
        "FROM information_schema.columns WHERE table_name = ? ORDER BY ordinal_position",
        [table],
    ).fetchall()


def m1_database(tmp_path: Path) -> tuple[Path, str, dict[str, list[tuple[Any, ...]]]]:
    """A database exactly as M1 left it, with data in app_meta and settings."""
    path = tmp_path / "dprs.duckdb"
    db = open_db(path)
    migrations.migrate(db, tmp_path / "backups", migrations.discover()[:1])
    con = db.connection
    con.execute("""INSERT INTO settings (key, value) VALUES ('ui.theme', '"dark"')""")
    instance = str(con.execute("SELECT value FROM app_meta WHERE key='instance_id'").fetchone()[0])  # type: ignore[index]
    shapes = {t: columns(con, t) for t in M1_TABLES}
    db.close()
    return path, instance, shapes


def test_discover_has_0002() -> None:
    found = migrations.discover()
    assert [m.version for m in found][:2] == [1, 2]
    assert found[1].name == "claim_submission_foundation"


def test_fresh_database_gets_all_19_tables(tmp_path: Path) -> None:
    db = open_db(tmp_path / "dprs.duckdb")
    try:
        assert migrations.migrate(db, tmp_path / "backups") == [1, 2]
        with db.reader() as cur:
            assert migrations.current_version(cur) == 2
            assert tables(cur) == M1_TABLES | M3_TABLES
        assert len(M3_TABLES) == 19
        # A fresh database has nothing to back up.
        assert not (tmp_path / "backups").exists() or not any((tmp_path / "backups").iterdir())
    finally:
        db.close()


def test_m1_database_with_data_upgrades_unchanged(tmp_path: Path) -> None:
    path, instance, shapes = m1_database(tmp_path)
    db = open_db(path)
    try:
        assert migrations.migrate(db, tmp_path / "backups") == [2]
        with db.reader() as cur:
            assert migrations.current_version(cur) == 2
            assert tables(cur) == M1_TABLES | M3_TABLES
            assert cur.execute("SELECT value FROM app_meta WHERE key='instance_id'").fetchone() == (
                instance,
            )
            assert cur.execute("SELECT value FROM settings WHERE key='ui.theme'").fetchone() == (
                '"dark"',
            )
            for table, shape in shapes.items():
                assert columns(cur, table) == shape, f"M1 table {table} changed"
            row = cur.execute(
                "SELECT name, duckdb_version FROM schema_migrations WHERE version = 2"
            ).fetchone()
            assert row == ("claim_submission_foundation", "2.0.1")
    finally:
        db.close()
    backups = list((tmp_path / "backups").glob("dprs-*-before-0002.duckdb"))
    assert len(backups) == 1
    old = duckdb.connect(str(backups[0]), read_only=True)
    try:
        assert migrations.current_version(old) == 1
        assert tables(old) == M1_TABLES
    finally:
        old.close()


def test_migration_is_idempotent(tmp_path: Path) -> None:
    path, _, _ = m1_database(tmp_path)
    db = open_db(path)
    try:
        assert migrations.migrate(db, tmp_path / "backups") == [2]
        assert migrations.migrate(db, tmp_path / "backups") == []
    finally:
        db.close()
    db = open_db(path)  # and after a restart
    try:
        assert migrations.migrate(db, tmp_path / "backups") == []
    finally:
        db.close()
    assert len(list((tmp_path / "backups").glob("*.duckdb"))) == 1


def test_failed_0002_rolls_back_to_m1(tmp_path: Path) -> None:
    path, instance, _ = m1_database(tmp_path)
    m1, m2 = migrations.discover()[:2]
    broken = Migration(2, m2.name, m2.sql + "\nSELECT * FROM no_such_table;\n")
    db = open_db(path)
    try:
        with pytest.raises(duckdb.Error):
            migrations.migrate(db, tmp_path / "backups", [m1, broken])
        with db.reader() as cur:
            assert migrations.current_version(cur) == 1
            assert tables(cur) == M1_TABLES  # none of the 19 tables survived
            assert cur.execute("SELECT value FROM app_meta WHERE key='instance_id'").fetchone() == (
                instance,
            )
        # The real migration still applies afterwards.
        assert migrations.migrate(db, tmp_path / "backups") == [2]
    finally:
        db.close()


def test_modified_0002_is_rejected(tmp_path: Path) -> None:
    with migrated(tmp_path) as (db, _):
        m1, m2 = migrations.discover()[:2]
        edited = [m1, Migration(2, m2.name, m2.sql + "\n-- edited\n")]
        with db.reader() as cur, pytest.raises(MigrationError, match="checksum"):
            migrations.pending(cur, edited)


def test_newer_database_is_rejected(tmp_path: Path) -> None:
    db = open_db(tmp_path / "dprs.duckdb")
    try:
        extra = [*migrations.discover(), Migration(3, "future", "SELECT 1;")]
        migrations.migrate(db, tmp_path / "backups", extra)
        with db.reader() as cur, pytest.raises(MigrationError, match="newer"):
            migrations.pending(cur, migrations.discover())
    finally:
        db.close()


# Schema rules ---------------------------------------------------------------------------
def _indexed_columns(con: duckdb.DuckDBPyConnection) -> dict[str, set[str]]:
    found: dict[str, set[str]] = {}
    for table, cols in con.execute(
        "SELECT table_name, constraint_column_names FROM duckdb_constraints() "
        "WHERE constraint_type IN ('PRIMARY KEY', 'UNIQUE', 'FOREIGN KEY')"
    ).fetchall():
        found.setdefault(str(table), set()).update(cols)
    for table, expr in con.execute(
        "SELECT table_name, expressions FROM duckdb_indexes()"
    ).fetchall():
        for col in str(expr).strip("[]").replace("'", "").split(","):
            found.setdefault(str(table), set()).add(col.strip().strip('"'))
    return found


def test_updatable_columns_have_no_index_unique_or_fk(tmp_path: Path) -> None:
    with migrated(tmp_path) as (db, _), db.reader() as cur:
        indexed = _indexed_columns(cur)
        fk_targets = cur.execute(
            "SELECT referenced_table, referenced_column_names FROM duckdb_constraints() "
            "WHERE constraint_type = 'FOREIGN KEY'"
        ).fetchall()
    for table, cols in UPDATABLE.items():
        assert not (cols & indexed.get(table, set())), table
    for table, cols in fk_targets:
        assert not (set(cols) & UPDATABLE.get(str(table), frozenset())), table


def test_expected_indexes_exist(tmp_path: Path) -> None:
    with migrated(tmp_path) as (db, _), db.reader() as cur:
        names = {
            str(r[0]) for r in cur.execute("SELECT index_name FROM duckdb_indexes()").fetchall()
        }
    assert {
        "claim_submissions_facility_period",
        "submission_links_to",
        "sources_submission",
        "source_scans_source",
        "document_locations_path",
        "document_locations_document",
        "document_segments_document",
        "episodes_sep_number",
        "review_decisions_target",
        "segment_assignments_pair",
        "audit_events_entity",
        "audit_events_submission",
    } <= names


def test_composite_fk_declared_on_segment_assignments(tmp_path: Path) -> None:
    with migrated(tmp_path) as (db, _), db.reader() as cur:
        fks = cur.execute(
            "SELECT constraint_column_names, referenced_table FROM duckdb_constraints() "
            "WHERE table_name = 'segment_assignments' AND constraint_type = 'FOREIGN KEY'"
        ).fetchall()
    assert (["claim_id", "submission_id"], "claims") in [(list(c), t) for c, t in fks]


def test_source_scans_composite_fk_to_sources(tmp_path: Path) -> None:
    """A scan's (source_id, submission_id) must be a registered pair (review PR #5)."""
    with migrated(tmp_path) as (db, _), db.reader() as cur:
        fks = cur.execute(
            "SELECT constraint_column_names, referenced_table, referenced_column_names "
            "FROM duckdb_constraints() "
            "WHERE table_name = 'source_scans' AND constraint_type = 'FOREIGN KEY'"
        ).fetchall()
        uniques = cur.execute(
            "SELECT constraint_column_names FROM duckdb_constraints() "
            "WHERE table_name = 'sources' AND constraint_type = 'UNIQUE'"
        ).fetchall()
    assert (["source_id", "submission_id"], "sources", ["source_id", "submission_id"]) in [
        (list(c), t, list(r)) for c, t, r in fks
    ]
    # source_id alone is no longer a separate FK: the pair covers it.
    assert ["source_id"] not in [list(c) for c, _, _ in fks]
    assert ["source_id", "submission_id"] in [list(u[0]) for u in uniques]


def test_history_chains_have_no_self_referencing_fk(tmp_path: Path) -> None:
    """Deliberate (DATABASE.md §2.15 spike 4): snapshots fail on a self-referencing FK.
    The repositories enforce the links instead (test_m3_chains.py)."""
    with migrated(tmp_path) as (db, _), db.reader() as cur:
        self_refs = cur.execute(
            "SELECT table_name, constraint_column_names FROM duckdb_constraints() "
            "WHERE constraint_type = 'FOREIGN KEY' AND referenced_table = table_name"
        ).fetchall()
        uniques = cur.execute(
            "SELECT table_name, constraint_column_names FROM duckdb_constraints() "
            "WHERE constraint_type = 'UNIQUE'"
        ).fetchall()
    assert self_refs == []
    pairs = [(t, list(c)) for t, c in uniques]
    assert ("document_locations", ["replaces_location_id"]) in pairs
    assert ("segment_assignments", ["replaces_assignment_id"]) in pairs


def test_append_only_tables_are_m3_tables() -> None:
    assert APPEND_ONLY <= M3_TABLES


# Constraints ----------------------------------------------------------------------------
BAD_ROWS: list[tuple[str, str, str]] = [
    (
        "period format",
        "claim_submissions",
        "INSERT INTO claim_submissions (submission_id, facility_id, period, claim_type, kind) "
        "VALUES (uuid(), $facility, '2026-13', 'RJ', 'initial')",
    ),
    (
        "claim_type",
        "claim_submissions",
        "INSERT INTO claim_submissions (submission_id, facility_id, period, claim_type, kind) "
        "VALUES (uuid(), $facility, '2026-11', 'XX', 'initial')",
    ),
    (
        "closed without closer",
        "claim_submissions",
        "INSERT INTO claim_submissions (submission_id, facility_id, period, claim_type, kind, "
        "status) VALUES (uuid(), $facility, '2026-11', 'RI', 'initial', 'closed')",
    ),
    (
        "open with closed_at",
        "claim_submissions",
        "INSERT INTO claim_submissions (submission_id, facility_id, period, claim_type, kind, "
        "closed_at, closed_by_profile_id) VALUES (uuid(), $facility, '2026-11', 'RI', 'initial', "
        "now(), $profile)",
    ),
    (
        "unknown facility",
        "claim_submissions",
        "INSERT INTO claim_submissions (submission_id, facility_id, period, claim_type, kind) "
        "VALUES (uuid(), uuid(), '2026-11', 'RJ', 'initial')",
    ),
    (
        "self link",
        "submission_links",
        "INSERT INTO submission_links (from_submission_id, to_submission_id, kind) "
        "VALUES ($submission, $submission, 'supplements')",
    ),
    (
        "duplicate facility code",
        "facilities",
        "INSERT INTO facilities (facility_id, code, name) SELECT uuid(), code, 'x' FROM facilities",
    ),
    (
        "bad sha256",
        "documents",
        "INSERT INTO documents (document_id, sha256, size_bytes) VALUES (uuid(), 'ABC', 1)",
    ),
    (
        "duplicate sha256",
        "documents",
        "INSERT INTO documents (document_id, sha256, size_bytes) VALUES (uuid(), $sha, 1)",
    ),
    (
        "read_error_code",
        "documents",
        "INSERT INTO documents (document_id, sha256, size_bytes, read_error_code) "
        "VALUES (uuid(), repeat('a', 64), 1, 'virus')",
    ),
    (
        "location without run",
        "document_locations",
        "INSERT INTO document_locations (location_id, document_id, source_id, relative_path, "
        "file_name, size_bytes) VALUES (uuid(), $document, $source, 'a.pdf', 'a.pdf', 1)",
    ),
    (
        "location unknown run",
        "document_locations",
        "INSERT INTO document_locations (location_id, document_id, source_id, relative_path, "
        "file_name, size_bytes, run_id) VALUES (uuid(), $document, $source, 'a.pdf', 'a.pdf', 1, "
        "uuid())",
    ),
    ("page 0", "pages", "INSERT INTO pages VALUES ($document, 0)"),
    (
        "segment range",
        "document_segments",
        "INSERT INTO document_segments (segment_id, document_id, page_from, page_to, origin, "
        "run_id) "
        "VALUES (uuid(), $document, 3, 2, 'm3_whole_file', $run)",
    ),
    (
        "segment run and decision",
        "document_segments",
        "INSERT INTO document_segments (segment_id, document_id, page_from, page_to, origin) "
        "VALUES (uuid(), $document, 1, 1, 'manual')",
    ),
    (
        "episode none with number",
        "episodes",
        "INSERT INTO episodes (episode_id, sep_number, sep_status) VALUES (uuid(), 'X1', 'none')",
    ),
    (
        "episode hint without number",
        "episodes",
        "INSERT INTO episodes (episode_id, sep_status, sep_origin) VALUES (uuid(), 'hint', "
        "'file_name')",
    ),
    (
        "sep_origin",
        "episodes",
        "INSERT INTO episodes (episode_id, sep_number, sep_status, sep_origin) "
        "VALUES (uuid(), 'X1', 'hint', 'guess')",
    ),
    (
        "assignment without submission",
        "segment_assignments",
        "INSERT INTO segment_assignments (assignment_id, segment_id, status, run_id) "
        "VALUES (uuid(), $segment, 'unassigned', $run)",
    ),
    (
        "assignment run and decision both null",
        "segment_assignments",
        "INSERT INTO segment_assignments (assignment_id, segment_id, submission_id, status) "
        "VALUES (uuid(), $segment, $submission, 'unassigned')",
    ),
    (
        "unassigned with claim",
        "segment_assignments",
        "INSERT INTO segment_assignments (assignment_id, segment_id, submission_id, claim_id, "
        "status, run_id) VALUES (uuid(), $segment, $submission, $claim, 'unassigned', $run)",
    ),
    (
        "proposed without claim",
        "segment_assignments",
        "INSERT INTO segment_assignments (assignment_id, segment_id, submission_id, status, "
        "run_id) "
        "VALUES (uuid(), $segment, $submission, 'proposed', $run)",
    ),
    (
        "claim of other submission",
        "segment_assignments",
        "INSERT INTO segment_assignments (assignment_id, segment_id, submission_id, claim_id, "
        "status, run_id) VALUES (uuid(), $segment, $other_submission, $claim, 'proposed', $run)",
    ),
    (
        "confidence > 1",
        "segment_assignments",
        "INSERT INTO segment_assignments (assignment_id, segment_id, submission_id, claim_id, "
        "status, confidence, run_id) VALUES (uuid(), $segment, $submission, $claim, 'proposed', "
        "1.5, $run)",
    ),
    (
        "scan status",
        "source_scans",
        "INSERT INTO source_scans (scan_id, source_id, submission_id, run_id, status) "
        "VALUES (uuid(), $source, $submission, $run, 'paused')",
    ),
    (
        "negative counter",
        "source_scans",
        "INSERT INTO source_scans (scan_id, source_id, submission_id, run_id, files_seen) "
        "VALUES (uuid(), $source, $submission, $run, -1)",
    ),
    (
        "scan of another submission's source",
        "source_scans",
        "INSERT INTO source_scans (scan_id, source_id, submission_id, run_id) "
        "VALUES (uuid(), $source, $other_submission, $run)",
    ),
    (
        "scan of unknown source",
        "source_scans",
        "INSERT INTO source_scans (scan_id, source_id, submission_id, run_id) "
        "VALUES (uuid(), uuid(), $submission, $run)",
    ),
    (
        "hmac without key version",
        "audit_events",
        "INSERT INTO audit_events (event_id, actor_type, actor_ref, action, value_hmac_after) "
        "VALUES (uuid(), 'system', 'x', 'a.b', 'ff')",
    ),
    (
        "free-text audit action",
        "audit_events",
        "INSERT INTO audit_events (event_id, actor_type, actor_ref, action) "
        "VALUES (uuid(), 'system', 'x', 'File A.pdf moved')",
    ),
    (
        "key version 0",
        "audit_key_versions",
        "INSERT INTO audit_key_versions (key_version, fingerprint) VALUES (0, repeat('a', 64))",
    ),
    (
        "key status",
        "audit_key_versions",
        "INSERT INTO audit_key_versions (key_version, fingerprint, status) "
        "VALUES (9, repeat('b', 64), 'deleted')",
    ),
    (
        "decision unknown profile",
        "review_decisions",
        "INSERT INTO review_decisions (decision_id, target_type, target_id, action, profile_id, "
        "profile_name_at_decision) VALUES (uuid(), 'segment', uuid(), 'assign', uuid(), 'x')",
    ),
    (
        "decision action",
        "review_decisions",
        "INSERT INTO review_decisions (decision_id, target_type, target_id, action, profile_id, "
        "profile_name_at_decision) VALUES (uuid(), 'segment', uuid(), 'approve_payment', "
        "$profile, 'x')",
    ),
    (
        "basis type",
        "decision_basis",
        "INSERT INTO decision_basis VALUES (uuid(), 'rumor', uuid(), NULL)",
    ),
    (
        "episode self link",
        "episode_links",
        "INSERT INTO episode_links (from_episode_id, to_episode_id, kind, decision_id) "
        "VALUES ($episode, $episode, 'merged_into', uuid())",
    ),
]


@pytest.mark.parametrize(("label", "table", "sql"), BAD_ROWS, ids=[b[0] for b in BAD_ROWS])
def test_constraint_rejects(tmp_path: Path, label: str, table: str, sql: str) -> None:
    assert table in M3_TABLES
    with migrated(tmp_path) as (db, writer):
        w = seed_world(writer)
        other = new_id()
        document, segment, claim, episode = new_id(), new_id(), new_id(), new_id()

        def setup(c: duckdb.DuckDBPyConnection) -> None:
            c.execute(
                "INSERT INTO claim_submissions (submission_id, facility_id, period, claim_type, "
                "kind) VALUES (?, ?, '2026-11', 'RJ', 'initial')",
                [other, w.facility_id],
            )
            c.execute(
                "INSERT INTO documents (document_id, sha256, size_bytes) VALUES (?, ?, 1)",
                [document, sha("doc")],
            )
            c.execute(
                "INSERT INTO document_segments (segment_id, document_id, page_from, page_to, "
                "origin, run_id) VALUES (?, ?, 1, 1, 'm3_whole_file', ?)",
                [segment, document, w.run_id],
            )
            c.execute("INSERT INTO episodes (episode_id, sep_status) VALUES (?, 'none')", [episode])
            c.execute(
                "INSERT INTO claims (claim_id, submission_id, episode_id) VALUES (?, ?, ?)",
                [claim, w.submission_id, episode],
            )

        writer.write(setup)
        values = {
            "$other_submission": other,
            "$facility": w.facility_id,
            "$submission": w.submission_id,
            "$profile": w.profile_id,
            "$source": w.source_id,
            "$run": w.run_id,
            "$document": document,
            "$segment": segment,
            "$claim": claim,
            "$episode": episode,
            "$sha": sha("doc"),
        }
        for key, value in values.items():
            sql = sql.replace(key, f"'{value}'")
        with db.reader() as cur:
            before = cur.execute(f"SELECT count(*) FROM {table}").fetchone()
        with pytest.raises(duckdb.ConstraintException):
            writer.write(lambda c: c.execute(sql))
        with db.reader() as cur:
            assert cur.execute(f"SELECT count(*) FROM {table}").fetchone() == before


def test_valid_rows_are_accepted(tmp_path: Path) -> None:
    """The positive counterpart: one valid row in every M3 table."""
    with migrated(tmp_path) as (db, writer):
        w = seed_world(writer)
        ids = {k: new_id() for k in ("doc", "seg", "ep", "ep2", "claim", "dec", "loc", "scan")}

        def tx(c: duckdb.DuckDBPyConnection) -> None:
            other = new_id()
            c.execute(
                "INSERT INTO claim_submissions (submission_id, facility_id, period, claim_type, "
                "kind) VALUES (?, ?, '2026-12', 'RI', 'supplement')",
                [other, w.facility_id],
            )
            c.execute(
                "INSERT INTO submission_links (from_submission_id, to_submission_id, kind) "
                "VALUES (?, ?, 'supplements')",
                [other, w.submission_id],
            )
            c.execute(
                "INSERT INTO source_scans (scan_id, source_id, submission_id, run_id) "
                "VALUES (?, ?, ?, ?)",
                [ids["scan"], w.source_id, w.submission_id, w.run_id],
            )
            c.execute(
                "INSERT INTO documents (document_id, sha256, size_bytes, page_count, "
                "read_error_code) VALUES (?, ?, 10, NULL, 'pdf_timeout')",
                [ids["doc"], sha("valid")],
            )
            c.execute(
                "INSERT INTO document_locations (location_id, document_id, source_id, "
                "relative_path, file_name, size_bytes, run_id, hints) "
                "VALUES (?, ?, ?, 'a/b.pdf', 'b.pdf', 10, ?, '{}')",
                [ids["loc"], ids["doc"], w.source_id, w.run_id],
            )
            c.execute("INSERT INTO pages VALUES (?, 1)", [ids["doc"]])
            c.execute(
                "INSERT INTO document_segments (segment_id, document_id, page_from, page_to, "
                "origin, run_id) VALUES (?, ?, 1, 1, 'm3_whole_file', ?)",
                [ids["seg"], ids["doc"], w.run_id],
            )
            c.execute(
                "INSERT INTO episodes (episode_id, sep_number, sep_status, sep_origin) "
                "VALUES (?, 'SYN-0001', 'hint', 'folder_name')",
                [ids["ep"]],
            )
            c.execute(
                "INSERT INTO episodes (episode_id, sep_status) VALUES (?, 'none')", [ids["ep2"]]
            )
            c.execute(
                "INSERT INTO claims (claim_id, submission_id, episode_id) VALUES (?, ?, ?)",
                [ids["claim"], w.submission_id, ids["ep"]],
            )
            c.execute(
                "INSERT INTO review_decisions (decision_id, target_type, target_id, action, "
                "profile_id, profile_name_at_decision, submission_id, reason) "
                "VALUES (?, 'episode', ?, 'merge', ?, 'Petugas A', ?, NULL)",
                [ids["dec"], ids["ep2"], w.profile_id, w.submission_id],
            )
            c.execute(
                "INSERT INTO decision_basis VALUES (?, 'episode', ?, NULL)",
                [ids["dec"], ids["ep2"]],
            )
            c.execute(
                "INSERT INTO episode_links (from_episode_id, to_episode_id, kind, decision_id) "
                "VALUES (?, ?, 'merged_into', ?)",
                [ids["ep2"], ids["ep"], ids["dec"]],
            )
            c.execute(
                "INSERT INTO segment_assignments (assignment_id, segment_id, submission_id, "
                "claim_id, status, origin, confidence, run_id) "
                "VALUES (uuid(), ?, ?, ?, 'proposed', 'file_name', 0.9, ?)",
                [ids["seg"], w.submission_id, ids["claim"], w.run_id],
            )
            c.execute(
                "INSERT INTO audit_events (event_id, actor_type, actor_ref, action, entity_type, "
                "entity_id, value_hmac_after, hmac_key_version) "
                "VALUES (uuid(), 'reviewer', ?, 'assignment.decided', 'segment_assignment', "
                "uuid(), repeat('c', 64), 1)",
                [w.profile_id],
            )
            c.execute(
                "INSERT INTO audit_key_versions (key_version, fingerprint) "
                "VALUES (7, repeat('d', 64))"
            )

        writer.write(tx)
        with db.reader() as cur:
            for table in M3_TABLES:
                n = cur.execute(f"SELECT count(*) FROM {table}").fetchone()
                assert n is not None and n[0] >= 1, table


def test_snapshots_work_with_every_m3_table_filled(tmp_path: Path) -> None:
    """Both snapshot formats (COPY FROM DATABASE, EXPORT DATABASE) with M3 rows, including
    replacement chains and a scan: the reason the chains have no self-referencing FK."""
    with migrated(tmp_path) as (db, writer):
        w = seed_world(writer)
        doc = new_id()
        first, second = new_id(), new_id()
        scan = new_id()

        def tx(c: duckdb.DuckDBPyConnection) -> None:
            c.execute(
                "INSERT INTO documents (document_id, sha256, size_bytes) VALUES (?, ?, 10)",
                [doc, sha("snap")],
            )
            c.execute(
                "INSERT INTO document_locations (location_id, document_id, source_id, "
                "relative_path, file_name, size_bytes, run_id, is_present) "
                "VALUES (?, ?, ?, 'a.pdf', 'a.pdf', 10, ?, false)",
                [first, doc, w.source_id, w.run_id],
            )
            c.execute(
                "INSERT INTO document_locations (location_id, document_id, source_id, "
                "relative_path, file_name, size_bytes, run_id, replaces_location_id) "
                "VALUES (?, ?, ?, 'a.pdf', 'a.pdf', 10, ?, ?)",
                [second, doc, w.source_id, w.run_id, first],
            )
            c.execute(
                "INSERT INTO source_scans (scan_id, source_id, submission_id, run_id, status) "
                "VALUES (?, ?, ?, ?, 'completed')",
                [scan, w.source_id, w.submission_id, w.run_id],
            )

        writer.write(tx)
        snaps = tmp_path / "snapshots"
        for fmt in ("duckdb", "parquet"):
            _, files = writer.write(
                lambda cur, fmt=fmt: create_snapshot(cur, snaps, fmt),  # type: ignore[misc]
                transactional=False,
            )
            assert "manifest.json" in files
        (duck_dir,) = [p for p in snaps.iterdir() if (p / SNAPSHOT_DB_NAME).exists()]
        snap = duckdb.connect(str(duck_dir / SNAPSHOT_DB_NAME), read_only=True)
        try:
            rows = snap.execute(
                "SELECT location_id, replaces_location_id FROM document_locations "
                "ORDER BY replaces_location_id NULLS FIRST"
            ).fetchall()
            assert [(str(a), b and str(b)) for a, b in rows] == [(first, None), (second, first)]
            n = snap.execute("SELECT count(*) FROM source_scans").fetchone()
            assert n is not None and n[0] == 1
        finally:
            snap.close()
