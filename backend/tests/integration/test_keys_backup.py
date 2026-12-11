"""``app.cli keys-backup <folder>``: copies every key version, validates the destination,
never prints key material, does not touch database backups/snapshots, and restoring the
copied file makes the audit key usable again."""

from __future__ import annotations

import json
import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.cli import main as cli_main
from app.core.config import Settings, get_settings
from app.core.storage import Storage
from app.main import create_app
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
        {"key_version": 1, "file": "audit-hmac-v1.key", "fingerprint": fingerprint(key)}
    ]
    assert manifest["verified_against_database"] is True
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


def test_missing_key_referenced_by_database_is_reported(
    started: Storage, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    started.audit_key_path(1).unlink()
    started.audit_key_path(2).write_bytes(os.urandom(32))  # an unregistered extra file
    dest = tmp_path / "dest"
    dest.mkdir()
    assert cli_main(["keys-backup", str(dest)]) == 3  # copied what exists, but incomplete
    assert "versi 1 dirujuk database" in capsys.readouterr().err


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
