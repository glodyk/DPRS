"""``app.cli keys-backup <folder>``: copies every key version, validates the destination,
never prints key material, does not touch database backups/snapshots, and restoring the
copied file makes the audit key usable again.

Verification states (key_backup module docstring): ``verified`` exit 0 when the database
can be opened and matches; ``unverified`` exit 4 while DPRS (or another tool) holds the
database; ``incomplete`` exit 3 on a missing, mismatching or unregistered version; a key
file with the wrong size is never copied (exit 1)."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from _pytest.capture import CaptureResult
from fastapi.testclient import TestClient

from app.cli import main as cli_main
from app.core import key_permissions
from app.core.config import Settings, get_settings
from app.core.storage import Storage
from app.main import create_app
from app.services import key_backup
from app.services.audit_key import fingerprint


@pytest.fixture
def started(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> Iterator[Storage]:
    with TestClient(create_app(settings)):
        pass  # first start: database + key v1
    monkeypatch.setenv("DPRS_DATA_DIR", str(settings.data_dir))
    get_settings.cache_clear()
    yield Storage(settings.data_dir)
    get_settings.cache_clear()


def test_backup_copies_all_versions_with_manifest(
    started: Storage, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    dest = tmp_path / "usb"
    dest.mkdir()
    key = started.audit_key_path(1).read_bytes()
    backups_before = sorted(p.name for p in started.backups_dir.iterdir())
    assert cli_main(["keys-backup", str(dest)]) == 0
    out = capsys.readouterr()
    (folder,) = list(dest.iterdir())
    assert folder.name.startswith("dprs-audit-keys-")
    assert (folder / "audit-hmac-v1.key").read_bytes() == key
    manifest = json.loads((folder / "manifest.json").read_text())
    assert manifest["versions"] == [
        {
            "key_version": 1,
            "file": "audit-hmac-v1.key",
            "fingerprint": fingerprint(key),
            "database_check": "match",
        }
    ]
    assert manifest["verification"] == "verified"
    assert manifest["verified_against_database"] is True
    assert manifest["missing_versions"] == []
    assert manifest["access_restricted_to_user"] is True
    assert "TERVERIFIKASI (semua versi cocok" in out.out
    assert "TIDAK" not in out.out + out.err
    assert key.hex() not in (folder / "manifest.json").read_text()
    for text in (out.out, out.err):
        assert key.hex() not in text
    # Database backups and snapshots are untouched.
    assert sorted(p.name for p in started.backups_dir.iterdir()) == backups_before
    assert not any(started.snapshots_dir.iterdir())
    if os.name != "nt":
        assert oct((folder / "audit-hmac-v1.key").stat().st_mode & 0o777) == "0o600"


@pytest.mark.parametrize("where", ["relative", "missing", "file", "inside_data_dir", "keys_dir"])
def test_invalid_destinations_are_refused(
    started: Storage, tmp_path: Path, where: str, capsys: pytest.CaptureFixture[str]
) -> None:
    targets = {
        "relative": "some/relative/folder",
        "missing": str(tmp_path / "does-not-exist"),
        "file": str(tmp_path / "a-file.txt"),
        "inside_data_dir": str(started.data_dir / "exports"),
        "keys_dir": str(started.keys_dir),
    }
    (tmp_path / "a-file.txt").write_text("x")
    assert cli_main(["keys-backup", targets[where]]) == 1
    assert "ERROR" in capsys.readouterr().err
    assert sorted(p.name for p in started.keys_dir.iterdir()) == ["audit-hmac-v1.key"]


def _only_backup(dest: Path) -> tuple[Path, dict[str, Any]]:
    (folder,) = list(dest.iterdir())
    assert not folder.name.endswith(".partial")
    return folder, json.loads((folder / "manifest.json").read_text())


def test_missing_key_referenced_by_database_is_incomplete(
    started: Storage, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    started.audit_key_path(1).unlink()
    started.audit_key_path(2).write_bytes(os.urandom(32))  # an unregistered extra file
    dest = tmp_path / "dest"
    dest.mkdir()
    assert cli_main(["keys-backup", str(dest)]) == key_backup.EXIT_INCOMPLETE == 3
    out = capsys.readouterr()
    assert "versi 1 dirujuk database" in out.err
    assert "versi 2 ada di keys/ tetapi tidak terdaftar" in out.err
    assert "TIDAK LENGKAP" in out.err
    assert "TERVERIFIKASI (" not in out.out
    _, manifest = _only_backup(dest)
    assert manifest["verification"] == "incomplete"
    assert manifest["verified_against_database"] is False
    assert manifest["missing_versions"] == [1]
    assert [v["database_check"] for v in manifest["versions"]] == ["not_registered"]


def test_fingerprint_mismatch_is_incomplete_never_verified(
    started: Storage, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A key file of the right size whose fingerprint differs from the database's."""
    started.audit_key_path(1).write_bytes(os.urandom(32))
    dest = tmp_path / "dest"
    dest.mkdir()
    assert cli_main(["keys-backup", str(dest)]) == 3
    out = capsys.readouterr()
    assert "versi 1 tidak cocok dengan sidik di database" in out.err
    assert "TERVERIFIKASI (" not in out.out
    _, manifest = _only_backup(dest)
    assert manifest["verification"] == "incomplete"
    assert manifest["verified_against_database"] is False
    assert [v["database_check"] for v in manifest["versions"]] == ["mismatch"]


@pytest.mark.parametrize("size", [0, 31, 33])
def test_corrupt_key_file_is_never_copied(
    started: Storage, tmp_path: Path, size: int, capsys: pytest.CaptureFixture[str]
) -> None:
    started.audit_key_path(1).write_bytes(b"\x00" * size)
    dest = tmp_path / "dest"
    dest.mkdir()
    assert cli_main(["keys-backup", str(dest)]) == key_backup.EXIT_INVALID == 1
    assert "rusak" in capsys.readouterr().err
    assert list(dest.iterdir()) == []


def _assert_unverified(dest: Path, key: bytes, out: CaptureResult[str]) -> None:
    assert "TIDAK TERVERIFIKASI" in out.err
    assert "TERVERIFIKASI (" not in out.out
    for text in (out.out, out.err):
        assert key.hex() not in text
    folder, manifest = _only_backup(dest)
    assert (folder / "audit-hmac-v1.key").read_bytes() == key
    assert manifest["verification"] == "unverified"
    assert manifest["verified_against_database"] is False
    assert manifest["instance_id"] is None
    assert [v["database_check"] for v in manifest["versions"]] == ["not_checked"]


def test_database_locked_by_another_tool_is_unverified(
    started: Storage, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Another process (DuckDB CLI, DBeaver, a second DPRS) holds the file read-write."""
    key = started.audit_key_path(1).read_bytes()
    holder = subprocess.Popen(
        [
            sys.executable,
            "-c",
            "import sys, duckdb; c = duckdb.connect(sys.argv[1]); "
            "print('READY', flush=True); sys.stdin.read()",
            str(started.database_path),
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    dest = tmp_path / "dest"
    dest.mkdir()
    try:
        assert holder.stdout is not None and holder.stdout.readline().strip() == "READY"
        assert cli_main(["keys-backup", str(dest)]) == key_backup.EXIT_UNVERIFIED == 4
    finally:
        holder.communicate("", timeout=60)
    _assert_unverified(dest, key, capsys.readouterr())


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port: int = sock.getsockname()[1]
        return port


def test_backup_while_backend_is_running_is_unverified(
    started: Storage, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The real situation: DPRS itself (uvicorn, separate process) is running."""
    key = started.audit_key_path(1).read_bytes()
    port = _free_port()
    env = {**os.environ, "DPRS_DATA_DIR": str(started.data_dir), "DPRS_PORT": str(port)}
    backend = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1"]
        + ["--port", str(port), "--log-level", "warning"],
        cwd=Path(__file__).resolve().parents[2],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    dest = tmp_path / "dest"
    dest.mkdir()
    try:
        deadline = time.monotonic() + 60
        while True:
            try:
                url = f"http://127.0.0.1:{port}/api/v1/health"
                with urllib.request.urlopen(url, timeout=2) as response:  # noqa: S310
                    if response.status == 200:
                        break
            except OSError:
                pass
            assert backend.poll() is None, "backend exited"
            assert time.monotonic() < deadline, "backend did not start"
            time.sleep(0.25)
        assert cli_main(["keys-backup", str(dest)]) == 4
    finally:
        backend.terminate()
        backend.wait(timeout=60)
    _assert_unverified(dest, key, capsys.readouterr())
    # Once DPRS is stopped, the same command gives a verified backup.
    dest2 = tmp_path / "dest2"
    dest2.mkdir()
    assert cli_main(["keys-backup", str(dest2)]) == 0
    assert _only_backup(dest2)[1]["verification"] == "verified"


def test_unreadable_database_creates_no_backup_and_shows_no_path(
    started: Storage, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    started.database_path.write_bytes(b"not a duckdb file " * 512)
    dest = tmp_path / "dest"
    dest.mkdir()
    assert cli_main(["keys-backup", str(dest)]) == key_backup.EXIT_ERROR == 2
    err = capsys.readouterr().err
    assert "Database tidak dapat dibuka" in err
    assert str(started.data_dir) not in err and "dprs.duckdb" not in err
    assert list(dest.iterdir()) == []


def test_copy_failure_leaves_no_partial_backup(
    started: Storage, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A write error after the folder was created: the half-made folder is removed."""
    real = key_permissions.restrict

    def flaky(path: Path, *, directory: bool) -> bool:
        if not directory:
            raise PermissionError("synthetic")
        result: bool = real(path, directory=directory)
        return result

    monkeypatch.setattr(key_permissions, "restrict", flaky)
    dest = tmp_path / "dest"
    dest.mkdir()
    assert cli_main(["keys-backup", str(dest)]) == 2
    assert list(dest.iterdir()) == []


def test_restore_from_backup(started: Storage, tmp_path: Path, settings: Settings) -> None:
    dest = tmp_path / "dest"
    dest.mkdir()
    assert cli_main(["keys-backup", str(dest)]) == 0
    (folder,) = list(dest.iterdir())
    started.audit_key_path(1).unlink()
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/v1/health").json()["components"]["audit_key"]["code"] == (
            "AUDIT_KEY_MISSING"
        )
    # Documented restore: stop DPRS, copy the file back into keys/, start DPRS.
    started.audit_key_path(1).write_bytes((folder / "audit-hmac-v1.key").read_bytes())
    with TestClient(create_app(settings)) as client:
        component = client.get("/api/v1/health").json()["components"]["audit_key"]
    assert component == {"status": "ok", "detail": None, "code": None, "active_version": 1}
