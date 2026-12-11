"""Run the backend: ``python -m app`` (from the backend directory)."""

import sys

import uvicorn

from app.core.config import get_settings
from app.db.connection import DatabaseError, connect


def main() -> int:
    settings = get_settings()
    db_path = settings.data_dir / "dprs.duckdb"
    if db_path.exists():
        # Fail fast with a clear message if DPRS (or another tool) already holds the DB.
        try:
            connect(db_path, memory_limit="64MB", threads=1, read_only=True).close()
        except DatabaseError as exc:  # locked or unreadable; fixed text, no path (§6.2)
            print(f"ERROR: {exc}", file=sys.stderr)
            return 2
    uvicorn.run("app.main:app", host=settings.host, port=settings.port, log_config=None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
