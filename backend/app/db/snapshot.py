"""Consistent snapshots of the DPRS database for analysis outside DPRS.

While DPRS runs, DuckDB locks the database file, so other tools cannot open it. A
snapshot is a separate, self-contained copy taken inside one transaction (consistent):

- ``duckdb``  : ``data/snapshots/<id>/dprs-snapshot.duckdb`` (open with DuckDB 2.0.x)
- ``parquet`` : ``data/snapshots/<id>/parquet/`` (``EXPORT DATABASE``; readable by any
  DuckDB version, pandas, Power BI, ...)

Each snapshot has a ``manifest.json``. Snapshots are never modified by DPRS afterwards.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Literal

import duckdb

from app.core.storage import atomic_write_text
from app.db.connection import DUCKDB_VERSION

SnapshotFormat = Literal["duckdb", "parquet"]
SNAPSHOT_DB_NAME = "dprs-snapshot.duckdb"


def _sql_path(path: Path) -> str:
    # DuckDB accepts forward slashes on Windows too; escape single quotes for SQL literals.
    return path.as_posix().replace("'", "''")


def create_snapshot(
    con: duckdb.DuckDBPyConnection, snapshots_dir: Path, fmt: SnapshotFormat = "duckdb"
) -> tuple[str, list[str]]:
    """Write a snapshot; return ``(snapshot_id, relative file names)``.

    Must run outside an explicit transaction (ATTACH/EXPORT cannot run inside one).
    """
    snapshot_id = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    target = snapshots_dir / snapshot_id
    target.mkdir(parents=True, exist_ok=False)
    source_db = con.execute("SELECT current_database()").fetchone()
    assert source_db is not None
    schema_row = con.execute("SELECT max(version) FROM schema_migrations").fetchone()
    schema_version = int(schema_row[0]) if schema_row and schema_row[0] is not None else 0

    if fmt == "duckdb":
        db_file = target / SNAPSHOT_DB_NAME
        con.execute(f"ATTACH '{_sql_path(db_file)}' AS dprs_snapshot (READ_WRITE)")
        try:
            con.execute(f'COPY FROM DATABASE "{source_db[0]}" TO dprs_snapshot')
        finally:
            con.execute("DETACH dprs_snapshot")
        files = [SNAPSHOT_DB_NAME]
    else:
        out = target / "parquet"
        con.execute(f"EXPORT DATABASE '{_sql_path(out)}' (FORMAT parquet)")
        files = sorted(f"parquet/{p.name}" for p in out.iterdir())

    manifest = {
        "snapshot_id": snapshot_id,
        "format": fmt,
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "duckdb_version": DUCKDB_VERSION,
        "schema_version": schema_version,
        "files": files,
    }
    atomic_write_text(target / "manifest.json", json.dumps(manifest, indent=2) + "\n")
    return snapshot_id, [*files, "manifest.json"]
