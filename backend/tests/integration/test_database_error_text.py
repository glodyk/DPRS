"""Database errors shown on the console (CLI, ``python -m app``) and at startup never carry a
path or DuckDB's raw message (ARCHITECTURE §6.2): DuckDB/OS text names the file and folder,
which can contain a user name or a patient-related folder name."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from pathlib import Path

import pytest
import uvicorn
from fastapi.testclient import TestClient

from app import __main__ as app_main
from app.cli import main as cli_main
from app.core.config import Settings, get_settings
from app.core.logging import redact_exception
from app.db.connection import DatabaseOpenError
from app.main import create_app

MARKER = "SYNTHMARK-path-7731"


@pytest.fixture
def corrupt_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    data_dir = tmp_path / f"{MARKER}-folder" / "data"
    data_dir.mkdir(parents=True)
    (data_dir / "dprs.duckdb").write_bytes(b"not a duckdb file " * 512)
    monkeypatch.setenv("DPRS_DATA_DIR", str(data_dir))
    get_settings.cache_clear()
    yield data_dir
    get_settings.cache_clear()


def _assert_clean(text: str, data_dir: Path) -> None:
    assert MARKER not in text
    assert str(data_dir) not in text
    assert "dprs.duckdb" not in text
    assert "IO Error" not in text and "Serialization Error" not in text


@pytest.mark.parametrize("command", [["info"], ["backup"], ["snapshot"]])
def test_cli_database_error_has_no_path(
    corrupt_db: Path, command: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli_main(command) == 2
    out = capsys.readouterr()
    assert "Database tidak dapat dibuka" in out.err
    _assert_clean(out.out + out.err, corrupt_db)


def test_run_entrypoint_reports_unreadable_database_without_path(
    corrupt_db: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    started: list[object] = []
    monkeypatch.setattr(uvicorn, "run", lambda *a, **k: started.append(a))
    assert app_main.main() == 2
    assert started == []  # the server is not started
    out = capsys.readouterr()
    assert "Database tidak dapat dibuka" in out.err
    _assert_clean(out.out + out.err, corrupt_db)


def test_startup_error_and_its_logged_traceback_have_no_path(
    corrupt_db: Path, caplog: pytest.LogCaptureFixture
) -> None:
    settings = Settings(_env_file=None, data_dir=corrupt_db)
    with pytest.raises(DatabaseOpenError) as info, TestClient(create_app(settings)):
        pass
    _assert_clean(str(info.value), corrupt_db)
    # What the log formatter writes for this traceback: the chained DuckDB message is
    # replaced, only DPRS's fixed text remains.
    text = redact_exception((info.type, info.value, info.tb), class_only=False)
    assert "<message redacted>" in text
    _assert_clean(text, corrupt_db)
    for record in caplog.records:
        if record.levelno >= logging.ERROR:
            _assert_clean(record.getMessage(), corrupt_db)
