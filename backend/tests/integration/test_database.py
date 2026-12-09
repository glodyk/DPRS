"""DuckDB layer: settings, migrations, backup, lock, single writer, crash recovery, CLI."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
from collections.abc import Iterator
from pathlib import Path

import duckdb
import pytest

from app.core.config import BACKEND_DIR, Settings
from app.core.ids import is_uuid7
from app.db import migrations
from app.db.connection import Database, DatabaseLockedError, connect
from app.db.migrations import Migration, MigrationError
from app.db.writer import DatabaseWriter, WriterStoppedError

MEM, THREADS = "256MB", 1


def open_db(path: Path) -> Database:
    db = Database(path, memory_limit=MEM, threads=THREADS)
    db.open()
    return db


@pytest.fixture
def db(tmp_path: Path) -> Iterator[Database]:
    database = open_db(tmp_path / "dprs.duckdb")
    migrations.migrate(database, tmp_path / "backups")
    yield database
    database.close()


def run_py(code: str, env_path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", code, str(env_path)],
        cwd=BACKEND_DIR,
        capture_output=True,
        text=True,
        timeout=120,
    )


# Settings -------------------------------------------------------------------------------
def test_connection_settings_applied(db: Database) -> None:
    with db.reader() as cur:
        mem, threads, autoinstall, autoload = cur.execute(
            "SELECT current_setting('memory_limit'), current_setting('threads'), "
            "current_setting('autoinstall_known_extensions'), "
            "current_setting('autoload_known_extensions')"
        ).fetchone()  # type: ignore[misc]
    assert "MiB" in mem and float(mem.split()[0]) < 260
    assert int(threads) == THREADS
    assert autoinstall is False and autoload is False


# Migrations -----------------------------------------------------------------------------
def test_fresh_migration_and_instance_id(db: Database) -> None:
    with db.reader() as cur:
        assert migrations.current_version(cur) == 1
        tables = {
            r[0] for r in cur.execute("SELECT table_name FROM information_schema.tables").fetchall()
        }
        instance = cur.execute("SELECT value FROM app_meta WHERE key='instance_id'").fetchone()
    assert {"app_meta", "settings", "schema_migrations"} <= tables
    assert instance is not None and is_uuid7(instance[0])


def test_migrate_is_idempotent(db: Database, tmp_path: Path) -> None:
    assert migrations.migrate(db, tmp_path / "backups") == []
    with db.reader() as cur:
        n = cur.execute("SELECT count(*) FROM app_meta WHERE key='instance_id'").fetchone()
    assert n == (1,)
    assert not (tmp_path / "backups").exists() or not any((tmp_path / "backups").iterdir())


def _with_extra(sql: str) -> list[Migration]:
    return [*migrations.discover(), Migration(2, "extra", sql)]


def test_backup_taken_before_migrating_existing_data(db: Database, tmp_path: Path) -> None:
    applied = migrations.migrate(
        db, tmp_path / "backups", _with_extra("CREATE TABLE extra (id INTEGER);")
    )
    assert applied == [2]
    backups = list((tmp_path / "backups").glob("dprs-*-before-0002.duckdb"))
    assert len(backups) == 1
    old = duckdb.connect(str(backups[0]), read_only=True)
    try:  # the backup is the database exactly as it was before 0002
        assert migrations.current_version(old) == 1
    finally:
        old.close()


def test_failed_migration_rolls_back(db: Database, tmp_path: Path) -> None:
    bad = _with_extra("CREATE TABLE half (id INTEGER); SELECT * FROM no_such_table;")
    with pytest.raises(duckdb.Error):
        migrations.migrate(db, tmp_path / "backups", bad)
    with db.reader() as cur:
        assert migrations.current_version(cur) == 1
        names = {
            r[0] for r in cur.execute("SELECT table_name FROM information_schema.tables").fetchall()
        }
    assert "half" not in names


def test_modified_migration_is_rejected(db: Database) -> None:
    changed = [Migration(1, "initial", "-- edited\n" + migrations.discover()[0].sql)]
    with db.reader() as cur, pytest.raises(MigrationError, match="checksum"):
        migrations.pending(cur, changed)


def test_database_newer_than_code_is_rejected(db: Database, tmp_path: Path) -> None:
    migrations.migrate(db, tmp_path / "backups", _with_extra("SELECT 1;"))
    with db.reader() as cur, pytest.raises(MigrationError, match="newer"):
        migrations.pending(cur, migrations.discover())


def test_discover_rejects_gaps(tmp_path: Path) -> None:
    shutil.copy(migrations.MIGRATIONS_DIR / "0001_initial.sql", tmp_path)
    (tmp_path / "0003_skip.sql").write_text("SELECT 1;")
    with pytest.raises(MigrationError, match="contiguous"):
        migrations.discover(tmp_path)


# Lock -----------------------------------------------------------------------------------
LOCK_PROBE = (
    "import sys; from app.db.connection import connect, DatabaseLockedError\n"
    "try:\n"
    "    connect(__import__('pathlib').Path(sys.argv[1]), memory_limit='64MB', threads=1,"
    " read_only=True).close(); print('OPENED')\n"
    "except DatabaseLockedError: print('LOCKED')\n"
)


def test_other_process_cannot_open_while_open_and_can_after_close(db: Database) -> None:
    assert run_py(LOCK_PROBE, db.path).stdout.strip() == "LOCKED"
    db.close()
    assert run_py(LOCK_PROBE, db.path).stdout.strip() == "OPENED"
    db.open()  # for fixture teardown


def test_second_open_in_same_process_reports_lock_from_other_process(db: Database) -> None:
    result = run_py(
        "import sys; from pathlib import Path; from app.db.connection import Database\n"
        "d = Database(Path(sys.argv[1]), memory_limit='64MB', threads=1)\n"
        "try:\n    d.open()\nexcept Exception as e:\n    print(type(e).__name__)\n",
        db.path,
    )
    assert result.stdout.strip() == DatabaseLockedError.__name__


# Single writer ------------------------------------------------------------------------------
@pytest.fixture
def counter_db(db: Database) -> Database:
    with db.cursor() as cur:
        cur.execute("CREATE TABLE counter (id INTEGER PRIMARY KEY, n INTEGER)")
        cur.execute("INSERT INTO counter VALUES (1, 0)")
    return db


def test_parallel_producers_no_conflicts(counter_db: Database) -> None:
    """8 threads (like OCR results arriving in parallel) x 100 writes to the SAME row."""
    writer = DatabaseWriter(counter_db)
    writer.start()
    errors: list[BaseException] = []

    def produce() -> None:
        futures = [
            writer.submit(lambda c: c.execute("UPDATE counter SET n = n + 1 WHERE id = 1"))
            for _ in range(100)
        ]
        for f in futures:
            try:
                f.result(30)
            except BaseException as exc:  # pragma: no cover - would fail the test
                errors.append(exc)

    threads = [threading.Thread(target=produce) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    writer.stop()
    assert errors == []
    with counter_db.reader() as cur:
        assert cur.execute("SELECT n FROM counter").fetchone() == (800,)
    assert writer.committed_groups < 800  # writes were committed in groups


def test_failing_task_does_not_discard_others(counter_db: Database) -> None:
    writer = DatabaseWriter(counter_db, max_delay_s=0.2)
    writer.start()
    ok1 = writer.submit(lambda c: c.execute("UPDATE counter SET n = n + 1"))
    bad = writer.submit(lambda c: c.execute("INSERT INTO counter VALUES (1, 0)"))  # dup PK
    ok2 = writer.submit(lambda c: c.execute("UPDATE counter SET n = n + 1"))
    ok1.result(10)
    ok2.result(10)
    with pytest.raises(duckdb.ConstraintException):
        bad.result(10)
    writer.stop()
    with counter_db.reader() as cur:
        assert cur.execute("SELECT n FROM counter").fetchone() == (2,)


def test_stop_drains_queue_and_rejects_new_work(counter_db: Database) -> None:
    writer = DatabaseWriter(counter_db)
    writer.start()
    futures = [
        writer.submit(lambda c: c.execute("UPDATE counter SET n = n + 1")) for _ in range(50)
    ]
    writer.stop()
    assert all(f.done() and f.exception() is None for f in futures)
    with pytest.raises(WriterStoppedError):
        writer.submit(lambda c: None)
    with counter_db.reader() as cur:
        assert cur.execute("SELECT n FROM counter").fetchone() == (50,)


# Crash recovery -------------------------------------------------------------------------
def test_committed_data_survives_hard_crash(tmp_path: Path) -> None:
    path = tmp_path / "crash.duckdb"
    result = run_py(
        "import os, sys; from pathlib import Path\n"
        "from app.db.connection import Database\n"
        "d = Database(Path(sys.argv[1]), memory_limit='64MB', threads=1); d.open()\n"
        "c = d.connection\n"
        "c.execute('CREATE TABLE t (v INTEGER)')\n"
        "c.execute('INSERT INTO t VALUES (1)')\n"  # committed (autocommit)
        "c.execute('BEGIN'); c.execute('INSERT INTO t VALUES (2)')\n"  # never committed
        "os._exit(1)\n",  # simulated crash: no CHECKPOINT, no close
        path,
    )
    assert result.returncode == 1
    db = open_db(path)  # DuckDB replays its WAL on open
    try:
        with db.reader() as cur:
            assert cur.execute("SELECT list(v ORDER BY v) FROM t").fetchone() == ([1],)
    finally:
        db.close()


# CLI ------------------------------------------------------------------------------------
def _cli(data_dir: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "DPRS_DATA_DIR": str(data_dir)}
    return subprocess.run(
        [sys.executable, "-m", "app.cli", *args],
        cwd=BACKEND_DIR,
        capture_output=True,
        text=True,
        timeout=120,
        env=env,
    )


def test_cli_when_stopped_and_when_running(tmp_path: Path, settings: Settings) -> None:
    data_dir = tmp_path / "cli-data"
    data_dir.mkdir()
    db = open_db(data_dir / "dprs.duckdb")
    migrations.migrate(db, data_dir / "backups")

    running = _cli(data_dir, "info")
    assert running.returncode == 2 and "dipakai proses lain" in running.stderr

    db.close()
    info = _cli(data_dir, "info")
    assert info.returncode == 0 and "schema_version : 1" in info.stdout
    snap = _cli(data_dir, "snapshot")
    assert snap.returncode == 0, snap.stderr
    assert list((data_dir / "snapshots").glob("*/dprs-snapshot.duckdb"))
    backup = _cli(data_dir, "backup")
    assert backup.returncode == 0 and "backups/dprs-" in backup.stdout
    # The stopped database can be opened directly by external tools.
    con = connect(data_dir / "dprs.duckdb", memory_limit="64MB", threads=1, read_only=True)
    con.close()
