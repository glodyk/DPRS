"""Plain-SQL schema migrations for DuckDB.

Files ``backend/migrations/NNNN_name.sql`` are applied in order, each inside one
transaction together with its optional Python hook, and recorded in
``schema_migrations`` with a checksum. Before applying migrations to a database that
already has a schema, the file is copied to ``data/backups`` first.
"""

from __future__ import annotations

import hashlib
import logging
import re
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import duckdb

from app.core.config import BACKEND_DIR
from app.core.ids import new_id
from app.db.connection import DUCKDB_VERSION, Database

logger = logging.getLogger(__name__)

MIGRATIONS_DIR = BACKEND_DIR / "migrations"
_FILE_RE = re.compile(r"^(\d{4})_([a-z0-9_]+)\.sql$")

Hook = Callable[[duckdb.DuckDBPyConnection], None]


class MigrationError(Exception):
    pass


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    sql: str

    @property
    def checksum(self) -> str:
        return hashlib.sha256(self.sql.encode("utf-8")).hexdigest()


def _seed_instance_id(con: duckdb.DuckDBPyConnection) -> None:
    # ADR-21: created exactly once, with the rest of migration 0001.
    con.execute("INSERT INTO app_meta (key, value) VALUES ('instance_id', ?)", [new_id()])


HOOKS: dict[int, Hook] = {1: _seed_instance_id}


def discover(directory: Path = MIGRATIONS_DIR) -> list[Migration]:
    migrations: list[Migration] = []
    for path in sorted(directory.glob("*.sql")):
        match = _FILE_RE.match(path.name)
        if not match:
            raise MigrationError(f"Invalid migration file name: {path.name}")
        migrations.append(
            Migration(int(match.group(1)), match.group(2), path.read_text(encoding="utf-8"))
        )
    for expected, migration in enumerate(migrations, start=1):
        if migration.version != expected:
            raise MigrationError(f"Migration versions must be contiguous; missing {expected:04d}")
    return migrations


def _ensure_table(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version        INTEGER PRIMARY KEY,
            name           VARCHAR NOT NULL,
            checksum       VARCHAR NOT NULL,
            duckdb_version VARCHAR NOT NULL,
            applied_at     TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )


def _table_exists(con: duckdb.DuckDBPyConnection) -> bool:
    row = con.execute(
        "SELECT count(*) FROM information_schema.tables WHERE table_name = 'schema_migrations'"
    ).fetchone()
    return bool(row and row[0])


def applied_versions(con: duckdb.DuckDBPyConnection) -> dict[int, str]:
    """Read-only: works on read-only connections and snapshots."""
    if not _table_exists(con):
        return {}
    rows = con.execute("SELECT version, checksum FROM schema_migrations").fetchall()
    return {int(v): str(c) for v, c in rows}


def current_version(con: duckdb.DuckDBPyConnection) -> int:
    applied = applied_versions(con)
    return max(applied, default=0)


def pending(con: duckdb.DuckDBPyConnection, migrations: list[Migration]) -> list[Migration]:
    applied = applied_versions(con)
    known = {m.version: m for m in migrations}
    newer = sorted(v for v in applied if v not in known)
    if newer:
        raise MigrationError(
            f"Database schema version {max(newer)} is newer than this DPRS "
            f"(knows up to {len(migrations)}). Use a newer DPRS or restore a backup."
        )
    for version, checksum in applied.items():
        if known[version].checksum != checksum:
            raise MigrationError(
                f"Migration {version:04d} was modified after it was applied (checksum mismatch)."
            )
    return [m for m in migrations if m.version not in applied]


def backup_file(db_path: Path, backups_dir: Path, label: str) -> Path:
    """Copy a CLOSED database file into ``backups_dir``."""
    backups_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    target = backups_dir / f"dprs-{stamp}-{label}.duckdb"
    shutil.copy2(db_path, target)
    wal = db_path.with_name(db_path.name + ".wal")
    if wal.exists():  # should not happen after CHECKPOINT, but keep the pair consistent
        shutil.copy2(wal, target.with_name(target.name + ".wal"))
    return target


def apply(con: duckdb.DuckDBPyConnection, migration: Migration) -> None:
    con.execute("BEGIN TRANSACTION")
    try:
        con.execute(migration.sql)
        hook = HOOKS.get(migration.version)
        if hook:
            hook(con)
        con.execute(
            "INSERT INTO schema_migrations (version, name, checksum, duckdb_version) "
            "VALUES (?, ?, ?, ?)",
            [migration.version, migration.name, migration.checksum, DUCKDB_VERSION],
        )
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise


def migrate(
    db: Database, backups_dir: Path, migrations: list[Migration] | None = None
) -> list[int]:
    """Bring ``db`` (already open) to the latest schema. Returns applied versions."""
    migrations = discover() if migrations is None else migrations
    con = db.connection
    _ensure_table(con)
    todo = pending(con, migrations)
    if not todo:
        return []

    if current_version(con) > 0:
        # Existing data: take a backup of the closed file before changing the schema.
        db.close()
        target = backup_file(db.path, backups_dir, f"before-{todo[0].version:04d}")
        logger.info("Backup before migration: %s", target.name)
        db.open()
        con = db.connection

    for migration in todo:
        logger.info("Applying migration %04d_%s", migration.version, migration.name)
        apply(con, migration)
    con.execute("CHECKPOINT")
    return [m.version for m in todo]
