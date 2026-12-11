"""System checks: database, Tesseract, installation identity."""

from __future__ import annotations

import logging
import shutil
import subprocess
import time
from dataclasses import dataclass

from app.db import migrations
from app.db.connection import DUCKDB_VERSION, Database
from app.db.writer import DatabaseWriter
from app.repositories import app_meta
from app.schemas.system import AuditKeyHealth, DatabaseHealth, TesseractHealth
from app.services.audit_key import AuditKeyService

logger = logging.getLogger(__name__)

# Capabilities advertised to API clients. Grows with each milestone.
CAPABILITIES: list[str] = ["health", "system_info", "snapshots"]

_TESSERACT_TIMEOUT_S = 10
_TESSERACT_CACHE_TTL_S = 60.0


def check_database(db: Database, writer: DatabaseWriter) -> DatabaseHealth:
    try:
        with db.reader() as cur:
            cur.execute("SELECT 1").fetchone()
            schema_version = migrations.current_version(cur)
            row = cur.execute(
                "SELECT current_setting('memory_limit'), current_setting('threads')"
            ).fetchone()
        memory_limit, threads = (str(row[0]), int(row[1])) if row else (None, None)
    except Exception as exc:  # health must report, not raise
        logger.error("Database check failed: %s", type(exc).__name__)
        return DatabaseHealth(
            status="error",
            detail="Database is not reachable",
            version=DUCKDB_VERSION,
            writer_running=writer.running,
        )
    status = "ok" if writer.running else "error"
    return DatabaseHealth(
        status=status,
        detail=None if writer.running else "Database writer is not running",
        version=DUCKDB_VERSION,
        schema_version=schema_version,
        memory_limit=memory_limit,
        threads=threads,
        writer_running=writer.running,
    )


def check_audit_key(service: AuditKeyService | None) -> AuditKeyHealth:
    """``degraded`` when the key is missing, does not match, or is readable by others.

    The application keeps working (scans, reading); only actions that write HMACs are
    refused while the key is unavailable (ARCHITECTURE §6.1, OQ-13).
    """
    if service is None:
        return AuditKeyHealth(status="degraded", detail="Audit key not initialised")
    try:
        result = service.status()
    except Exception as exc:  # health must report, not raise
        logger.error("Audit key check failed: %s", type(exc).__name__)
        return AuditKeyHealth(status="degraded", detail="Audit key could not be checked")
    if result.state == "ok":
        return AuditKeyHealth(status="ok", active_version=result.active_version)
    return AuditKeyHealth(
        status="degraded",
        detail=result.detail,
        code=result.health_code,
        active_version=result.active_version,
    )


def get_instance_id(db: Database) -> str:
    with db.reader() as cur:
        value = app_meta.get(cur, "instance_id")
    if value is None:  # pragma: no cover - created by migration 0001
        raise RuntimeError("instance_id missing; database migrations have not run")
    return value


@dataclass
class _Cached:
    key: tuple[str, str] | None = None
    at: float = 0.0
    value: TesseractHealth | None = None


_cache = _Cached()


def _run(cmd: list[str]) -> str:
    result = subprocess.run(  # noqa: S603 - fixed argv, no shell
        cmd, capture_output=True, text=True, timeout=_TESSERACT_TIMEOUT_S, check=True
    )
    # Tesseract prints to stdout or stderr depending on version/platform.
    return (result.stdout or "") + (result.stderr or "")


def detect_tesseract(cmd: str, required_lang: str) -> TesseractHealth:
    """Check that Tesseract runs and the configured languages are installed (read-only).

    Missing Tesseract is ``degraded`` (not ``error``): the app still works for PDFs that
    have a text layer. Results are cached briefly so frequent health polling does not
    spawn a process every time.
    """
    key = (cmd, required_lang)
    now = time.monotonic()
    if _cache.value is not None and _cache.key == key and now - _cache.at < _TESSERACT_CACHE_TTL_S:
        return _cache.value

    required = [lang for lang in required_lang.split("+") if lang]
    exe = shutil.which(cmd)
    if exe is None:
        result = TesseractHealth(
            status="degraded",
            detail=f"Tesseract not found ({cmd!r}). Set DPRS_TESSERACT_CMD in .env.",
            required_languages=required,
            missing_languages=required,
        )
    else:
        try:
            version_out = _run([exe, "--version"])
            first = version_out.strip().splitlines()[0] if version_out.strip() else ""
            version = first.removeprefix("tesseract").strip() or None
            langs_out = _run([exe, "--list-langs"])
            languages = sorted(
                line.strip()
                for line in langs_out.splitlines()
                if line.strip() and not line.lower().startswith("list of available")
            )
            missing = [lang for lang in required if lang not in languages]
            result = TesseractHealth(
                status="degraded" if missing else "ok",
                detail=f"Missing OCR language data: {', '.join(missing)}" if missing else None,
                version=version,
                languages=languages,
                required_languages=required,
                missing_languages=missing,
            )
        except (subprocess.SubprocessError, OSError) as exc:
            logger.warning("Tesseract check failed: %s", type(exc).__name__)
            result = TesseractHealth(
                status="degraded",
                detail="Tesseract was found but could not be executed",
                required_languages=required,
                missing_languages=required,
            )

    _cache.key, _cache.at, _cache.value = key, now, result
    return result


def reset_tesseract_cache() -> None:
    _cache.key, _cache.at, _cache.value = None, 0.0, None
