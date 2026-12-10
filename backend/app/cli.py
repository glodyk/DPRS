"""Maintenance commands that work while the DPRS backend is STOPPED.

    uv run python -m app.cli info                      # versions, schema, instance_id
    uv run python -m app.cli snapshot [--format parquet]
    uv run python -m app.cli backup                    # plain file copy into data/backups

While the backend runs, the database is locked; use the UI/API snapshot instead
(POST /api/v1/system/snapshots).
"""

from __future__ import annotations

import argparse
import sys

from app.core.config import get_settings
from app.core.storage import Storage
from app.db import migrations
from app.db.connection import DUCKDB_VERSION, DatabaseError, connect
from app.db.snapshot import create_snapshot
from app.repositories import app_meta


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.cli",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("info", help="Show database information")
    snap = sub.add_parser("snapshot", help="Create a consistent snapshot")
    snap.add_argument("--format", choices=["duckdb", "parquet"], default="duckdb")
    sub.add_parser("backup", help="Copy the database file into data/backups")
    args = parser.parse_args(argv)

    settings = get_settings()
    storage = Storage(settings.data_dir)
    if not storage.database_path.exists():
        print("Database belum ada. Jalankan backend sekali untuk membuatnya.", file=sys.stderr)
        return 1
    storage.ensure_layout()

    try:
        if args.command == "backup":
            # Opening read-only first proves no other process holds the file.
            connect(
                storage.database_path,
                memory_limit=settings.db_memory_limit,
                threads=settings.db_threads,
                read_only=True,
            ).close()
            target = migrations.backup_file(storage.database_path, storage.backups_dir, "manual")
            print(f"Backup: {target.relative_to(settings.data_dir).as_posix()}")
            return 0

        con = connect(
            storage.database_path,
            memory_limit=settings.db_memory_limit,
            threads=settings.db_threads,
            read_only=True,
        )
        try:
            if args.command == "info":
                print(f"duckdb_version : {DUCKDB_VERSION}")
                print(f"schema_version : {migrations.current_version(con)}")
                print(f"instance_id    : {app_meta.get(con, 'instance_id')}")
                return 0
            snapshot_id, files = create_snapshot(con, storage.snapshots_dir, args.format)
            print(f"Snapshot: snapshots/{snapshot_id}/ ({', '.join(files)})")
            return 0
        finally:
            con.close()
    except DatabaseError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
