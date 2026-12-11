"""Logging and error privacy (ARCHITECTURE §6.2, M3_SPECIFICATION §9, D-2, D-8).

Unique synthetic markers are placed in file names, paths, query strings and exception
messages. None of them may appear in ``dprs.log``, ``audit_events`` or error bodies.
"""

from __future__ import annotations

import json
import logging
import secrets
from pathlib import Path

import duckdb
import pytest
from fastapi import APIRouter
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.logging import RedactingFormatter, redact_exception
from app.core.storage import Storage
from app.main import create_app


def marker() -> str:
    return f"SYNMARK{secrets.token_hex(6)}"


def read_log(settings: Settings) -> str:
    for handler in logging.getLogger().handlers:
        handler.flush()
    return (Storage(settings.data_dir).logs_dir / "dprs.log").read_text(encoding="utf-8")


def make_app(settings: Settings, mark: str) -> TestClient:
    app = create_app(settings)
    router = APIRouter()

    @router.get("/api/v1/test-only/documents/{document_id}")
    def doc(document_id: str, q: str | None = None) -> dict[str, str]:
        return {"ok": "yes"}

    @router.get("/api/v1/test-only/os-error")
    def os_error() -> None:
        # What a scanner sees when a source file vanishes: the OS text holds the path.
        raise FileNotFoundError(2, "No such file or directory", f"/src/{mark}/SEP-{mark}.pdf")

    @router.get("/api/v1/test-only/duckdb-error")
    def duckdb_error() -> None:
        con = duckdb.connect()
        con.execute("CREATE TABLE t (name VARCHAR PRIMARY KEY)")
        con.execute("INSERT INTO t VALUES (?)", [f"{mark}.pdf"])
        con.execute("INSERT INTO t VALUES (?)", [f"{mark}.pdf"])  # duplicate key text

    app.include_router(router)
    return TestClient(app, raise_server_exceptions=False)


def test_access_log_uses_route_template_without_query(settings: Settings) -> None:
    mark = marker()
    with make_app(settings, mark) as client:
        r = client.get(f"/api/v1/test-only/documents/{mark}?q={mark}-nama-pasien")
        assert r.status_code == 200
        client.get(f"/api/v1/no-such-route/{mark}.pdf?q={mark}")
        client.get("/api/v1/health")
        log = read_log(settings)
    assert mark not in log
    assert "app.access: GET /api/v1/test-only/documents/{document_id} 200" in log
    assert "app.access: GET <unmatched> 404" in log
    assert "app.access: GET /api/v1/health 200" in log


@pytest.mark.parametrize("route", ["os-error", "duckdb-error"])
def test_exception_text_never_reaches_log_or_response(settings: Settings, route: str) -> None:
    mark = marker()
    with make_app(settings, mark) as client:
        r = client.get(f"/api/v1/test-only/{route}")
        log = read_log(settings)
    assert r.status_code == 500
    assert r.json()["code"] == "INTERNAL_ERROR"
    assert mark not in json.dumps(r.json())
    assert mark not in log
    assert "app.access: GET /api/v1/test-only/" + route + " 500" in log
    # The class is still logged, so the failure stays diagnosable.
    expected = "FileNotFoundError" if route == "os-error" else "ConstraintException"
    assert expected in log and "<message redacted>" in log


def test_audit_events_hold_no_marker_after_startup(settings: Settings) -> None:
    mark = marker()
    with make_app(settings, mark) as client:
        client.get(f"/api/v1/test-only/documents/{mark}?q={mark}")
    con = duckdb.connect(str(Storage(settings.data_dir).database_path), read_only=True)
    try:
        rows = con.execute("SELECT * FROM audit_events").fetchall()
    finally:
        con.close()
    assert rows and mark not in str(rows)


def test_class_only_modules_lose_frames_too() -> None:
    mark = marker()
    try:
        raise PermissionError(13, "Permission denied", f"/{mark}/a.pdf")
    except PermissionError as exc:
        full = redact_exception((type(exc), exc, exc.__traceback__), class_only=False)
        short = redact_exception((type(exc), exc, exc.__traceback__), class_only=True)
    assert mark not in full and mark not in short
    assert "File " in full and "File " not in short
    assert short == "builtins.PermissionError: <message redacted>"


def test_safe_dprs_messages_are_kept_and_chains_are_redacted() -> None:
    from app.core.errors import SourceUnavailableError

    mark = marker()
    try:
        try:
            raise OSError(f"cannot list {mark}")
        except OSError as inner:
            raise SourceUnavailableError("01900000-0000-7000-8000-000000000001") from inner
    except SourceUnavailableError as exc:
        text = redact_exception((type(exc), exc, exc.__traceback__), class_only=False)
    assert mark not in text
    assert "The source folder cannot be accessed" in text
    assert "builtins.OSError: <message redacted>" in text


def test_scanner_logger_gets_class_only(settings: Settings, tmp_path: Path) -> None:
    from app.core.logging import setup_logging

    setup_logging("INFO", tmp_path / "logs")
    mark = marker()
    try:
        raise FileNotFoundError(2, "No such file", f"/{mark}.pdf")
    except FileNotFoundError:
        logging.getLogger("app.services.scan.worker").exception("Scan batch failed")
        logging.getLogger("app.services.system").exception("Other failure")
    for handler in logging.getLogger().handlers:
        handler.flush()
    log = (tmp_path / "logs" / "dprs.log").read_text(encoding="utf-8")
    assert mark not in log
    scan_part = log.split("Scan batch failed", 1)[1].split("Other failure", 1)[0]
    assert "builtins.FileNotFoundError: <message redacted>" in scan_part
    assert "Traceback" not in scan_part
    assert "Traceback" in log.split("Other failure", 1)[1]


def test_formatter_does_not_reuse_unredacted_cache() -> None:
    mark = marker()
    try:
        raise ValueError(mark)
    except ValueError:
        record = logging.LogRecord("x", logging.ERROR, __file__, 1, "m", None, None)
        import sys

        record.exc_info = sys.exc_info()
    record.exc_text = f"Traceback ... ValueError: {mark}"  # cached by some other formatter
    assert mark not in RedactingFormatter("%(message)s").format(record)


def test_template_with_parameters_in_router_prefix_and_path_convertor(
    settings: Settings,
) -> None:
    mark = marker()
    app = create_app(settings)
    inner = APIRouter(prefix="/api/v1/test-only/submissions/{submission_id}")

    @inner.get("/sources/{source_id}")
    def source(submission_id: str, source_id: str) -> dict[str, str]:
        return {}

    @inner.get("/files/{rel:path}")
    def files(submission_id: str, rel: str) -> dict[str, str]:
        return {}

    app.include_router(inner)
    with TestClient(app) as client:
        client.get(f"/api/v1/test-only/submissions/{mark}a/sources/{mark}b")
        client.get(f"/api/v1/test-only/submissions/{mark}c/files/dir/{mark}.pdf")
        log = read_log(settings)
    assert mark not in log
    assert "GET /api/v1/test-only/submissions/{submission_id}/sources/{source_id} 200" in log
    assert "GET /api/v1/test-only/submissions/{submission_id}/files/{rel} 200" in log
