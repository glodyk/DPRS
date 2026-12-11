"""Audit HMAC key (ARCHITECTURE §6.1): creation, restart, missing, mismatch, permissions,
recovery at every failure point, health, and that the key never reaches DB, logs,
snapshots or backups. AC-02, AC-03 (health part), AC-36 (Windows CI part)."""

from __future__ import annotations

import os
import stat
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import duckdb
import pytest
from fastapi.testclient import TestClient

from app.core import key_permissions
from app.core.config import Settings
from app.core.errors import AuditKeyUnavailableError
from app.core.storage import Storage
from app.main import create_app
from app.services import audit_key as ak
from app.services.audit_key import KEY_BYTES, AuditKeyService, fingerprint
from tests.integration.m3_fixtures import migrated

POSIX = os.name != "nt"


@pytest.fixture
def storage(tmp_path: Path) -> Storage:
    return Storage(tmp_path)


@pytest.fixture
def service(tmp_path: Path, storage: Storage) -> Iterator[AuditKeyService]:
    with migrated(tmp_path) as (db, writer):
        yield AuditKeyService(storage, db, writer)


def key_rows(service: AuditKeyService) -> list[tuple[object, ...]]:
    with service._db.reader() as cur:  # noqa: SLF001 - test access
        return cur.execute(
            "SELECT key_version, fingerprint, status FROM audit_key_versions"
        ).fetchall()


def all_bytes_under(root: Path) -> bytes:
    return b"".join(p.read_bytes() for p in root.rglob("*") if p.is_file())


# Creation and restart ----------------------------------------------------------------------
def test_first_start_creates_one_32_byte_key(service: AuditKeyService, storage: Storage) -> None:
    status = service.ensure()
    assert status.state == "ok" and status.active_version == 1
    files = sorted(p.name for p in storage.keys_dir.iterdir())
    assert files == ["audit-hmac-v1.key"]
    key = storage.audit_key_path(1).read_bytes()
    assert len(key) == KEY_BYTES
    assert key_rows(service) == [(1, fingerprint(key), "active")]
    with service._db.reader() as cur:  # noqa: SLF001
        events = cur.execute("SELECT actor_type, action, status_after FROM audit_events").fetchall()
    assert events == [("system", "audit_key.registered", "active")]


def test_restart_keeps_the_same_key(service: AuditKeyService, storage: Storage) -> None:
    service.ensure()
    key = storage.audit_key_path(1).read_bytes()
    assert service.ensure().state == "ok"
    assert storage.audit_key_path(1).read_bytes() == key
    assert len(key_rows(service)) == 1


def test_fingerprint_is_hmac_of_fixed_constant() -> None:
    import hashlib
    import hmac

    key = bytes(range(32))
    assert (
        fingerprint(key)
        == hmac.new(key, b"dprs.audit-key.fingerprint/1", hashlib.sha256).hexdigest()
    )
    assert fingerprint(key) != hashlib.sha256(key).hexdigest()


# Missing / mismatch: never regenerated -----------------------------------------------------
def test_missing_key_after_registration_is_not_recreated(
    service: AuditKeyService, storage: Storage
) -> None:
    service.ensure()
    storage.audit_key_path(1).unlink()
    status = service.ensure()  # restart
    assert status.state == "missing" and status.health_code == "AUDIT_KEY_MISSING"
    assert not storage.audit_key_path(1).exists()
    assert list(storage.keys_dir.iterdir()) == []
    assert len(key_rows(service)) == 1
    with pytest.raises(AuditKeyUnavailableError) as err:
        service.require_key()
    assert err.value.extra == {"reason": "missing"}


def test_different_key_is_a_mismatch_and_is_not_overwritten(
    service: AuditKeyService, storage: Storage
) -> None:
    service.ensure()
    other = os.urandom(KEY_BYTES)
    storage.audit_key_path(1).write_bytes(other)
    status = service.ensure()
    assert status.state == "mismatch" and status.health_code == "AUDIT_KEY_MISMATCH"
    assert storage.audit_key_path(1).read_bytes() == other
    with pytest.raises(AuditKeyUnavailableError) as err:
        service.require_key()
    assert err.value.extra == {"reason": "mismatch"}


def test_restored_key_is_accepted_again(service: AuditKeyService, storage: Storage) -> None:
    service.ensure()
    saved = storage.audit_key_path(1).read_bytes()
    storage.audit_key_path(1).unlink()
    assert service.ensure().state == "missing"
    storage.audit_key_path(1).write_bytes(saved)  # restore = copy the file back
    assert service.ensure().state == "ok"
    assert service.require_key() == (1, saved)


# Recovery at each failure point of the first creation ---------------------------------------
def test_crash_before_rename_leaves_only_a_temp_file(
    service: AuditKeyService, storage: Storage
) -> None:
    storage.keys_dir.mkdir()
    (storage.keys_dir / ".audit-hmac-v1.abc.tmp").write_bytes(b"partial")
    assert service.ensure().state == "ok"
    assert sorted(p.name for p in storage.keys_dir.iterdir()) == ["audit-hmac-v1.key"]


def test_crash_between_file_and_registration_registers_that_file(
    service: AuditKeyService, storage: Storage, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_: object) -> None:
        raise RuntimeError("simulated crash during registration")

    monkeypatch.setattr(ak, "tx_register_first_key", broken)
    status = service.ensure()
    assert status.state == "unregistered" and status.health_code == "AUDIT_KEY_MISSING"
    key = storage.audit_key_path(1).read_bytes()
    assert key_rows(service) == []
    monkeypatch.undo()
    assert service.ensure().state == "ok"  # next start
    assert storage.audit_key_path(1).read_bytes() == key  # the same key, not a new one
    assert key_rows(service) == [(1, fingerprint(key), "active")]


def test_registration_rollback_leaves_no_row(
    service: AuditKeyService, storage: Storage, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.repositories import audit

    def fail_event(*_: object, **__: object) -> None:
        raise RuntimeError("simulated failure after the key row")

    monkeypatch.setattr(audit, "insert_audit_event", fail_event)
    assert service.ensure().state == "unregistered"
    assert key_rows(service) == []  # key row rolled back together with the event
    monkeypatch.undo()
    assert service.ensure().state == "ok"
    assert len(key_rows(service)) == 1


def test_invalid_key_file_without_registration_is_not_replaced(
    service: AuditKeyService, storage: Storage
) -> None:
    storage.keys_dir.mkdir()
    storage.audit_key_path(1).write_bytes(b"short")
    assert service.ensure().state == "unregistered"
    assert storage.audit_key_path(1).read_bytes() == b"short"
    assert key_rows(service) == []


def test_write_never_overwrites_an_existing_key(tmp_path: Path) -> None:
    path = tmp_path / "audit-hmac-v1.key"
    path.write_bytes(b"x" * 32)
    with pytest.raises(FileExistsError):
        ak._write_key_atomically(path, b"y" * 32)  # noqa: SLF001
    assert path.read_bytes() == b"x" * 32
    assert [p.name for p in tmp_path.iterdir()] == ["audit-hmac-v1.key"]


# Permissions -------------------------------------------------------------------------------
@pytest.mark.skipif(not POSIX, reason="POSIX modes")
def test_posix_modes(service: AuditKeyService, storage: Storage) -> None:
    service.ensure()
    assert stat.S_IMODE(storage.keys_dir.stat().st_mode) == 0o700
    assert stat.S_IMODE(storage.audit_key_path(1).stat().st_mode) == 0o600


@pytest.mark.skipif(not POSIX, reason="POSIX modes")
def test_loose_permissions_degrade_and_are_repaired_on_restart(
    service: AuditKeyService, storage: Storage
) -> None:
    service.ensure()
    os.chmod(storage.audit_key_path(1), 0o644)
    status = service.status()
    assert status.state == "permissions" and status.health_code == "AUDIT_KEY_PERMISSIONS"
    assert status.usable  # the key still works; only health is degraded
    assert service.ensure().state == "ok"  # restart re-applies the restriction


def test_permission_failure_is_reported(
    service: AuditKeyService, monkeypatch: pytest.MonkeyPatch
) -> None:
    service.ensure()
    monkeypatch.setattr(key_permissions, "is_restricted", lambda _p: False)
    assert service.status().state == "permissions"


@pytest.mark.skipif(sys.platform != "win32", reason="Windows ACL (windows-latest CI, AC-36)")
def test_windows_acl_only_current_user(service: AuditKeyService, storage: Storage) -> None:
    service.ensure()
    user = key_permissions.current_user_sid()  # type: ignore[attr-defined,unused-ignore]
    for path in (storage.keys_dir, storage.audit_key_path(1)):
        assert key_permissions.allowed_sids(path) == [user]  # type: ignore[attr-defined,unused-ignore]
        assert key_permissions.is_restricted(path)
    assert service.status().state == "ok"


@pytest.mark.skipif(sys.platform != "win32", reason="Windows ACL (windows-latest CI, AC-36)")
def test_windows_inherited_acl_is_detected_and_repaired(
    service: AuditKeyService, storage: Storage
) -> None:
    import subprocess

    service.ensure()
    key = storage.audit_key_path(1)
    # Grant Everyone (S-1-1-0) read: a typical "too open" ACL.
    subprocess.run(["icacls", str(key), "/grant", "*S-1-1-0:(R)"], check=True, capture_output=True)
    assert service.status().state == "permissions"
    assert service.ensure().state == "ok"


# Health ------------------------------------------------------------------------------------
def test_health_reports_missing_key_without_recreating(settings: Settings) -> None:
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/v1/health").json()["components"]["audit_key"]["status"] == "ok"
    key = Storage(settings.data_dir).audit_key_path(1)
    key.unlink()
    with TestClient(create_app(settings)) as client:  # restart
        body = client.get("/api/v1/health").json()
    assert response_is_degraded(body, "AUDIT_KEY_MISSING")
    assert body["components"]["database"]["status"] == "ok"
    assert not key.exists()


def test_health_reports_mismatch(settings: Settings) -> None:
    with TestClient(create_app(settings)) as client:
        Storage(settings.data_dir).audit_key_path(1).write_bytes(os.urandom(KEY_BYTES))
        body = client.get("/api/v1/health").json()
    assert response_is_degraded(body, "AUDIT_KEY_MISMATCH")


def response_is_degraded(body: dict[str, Any], code: str) -> bool:
    component = body["components"]["audit_key"]
    return bool(
        body["status"] == "degraded"
        and component["status"] == "degraded"
        and component["code"] == code
    )


# The key never leaves keys/ ----------------------------------------------------------------
def test_key_not_in_db_logs_snapshots_backups_or_api(settings: Settings) -> None:
    storage = Storage(settings.data_dir)
    with TestClient(create_app(settings)) as client:
        key = storage.audit_key_path(1).read_bytes()
        responses = [
            client.get("/api/v1/health").content,
            client.get("/api/v1/system/info").content,
            client.post("/api/v1/system/snapshots", json={"format": "duckdb"}).content,
            client.post("/api/v1/system/snapshots", json={"format": "parquet"}).content,
        ]
    from app.cli import main as cli_main

    os.environ["DPRS_DATA_DIR"] = str(settings.data_dir)
    try:
        from app.core.config import get_settings

        get_settings.cache_clear()
        assert cli_main(["backup"]) == 0
    finally:
        del os.environ["DPRS_DATA_DIR"]
        get_settings.cache_clear()
    hex_key = key.hex().encode()
    for blob in responses:
        assert key not in blob and hex_key not in blob
    for folder in ("snapshots", "backups", "logs"):
        data = all_bytes_under(settings.data_dir / folder)
        assert data, folder
        assert key not in data and hex_key not in data, folder
    db_bytes = storage.database_path.read_bytes()
    assert key not in db_bytes and hex_key not in db_bytes
    con = duckdb.connect(str(storage.database_path), read_only=True)
    try:
        for (table,) in con.execute("SELECT table_name FROM information_schema.tables").fetchall():
            dump = str(con.execute(f'SELECT * FROM "{table}"').fetchall())
            assert key.hex() not in dump, table
    finally:
        con.close()
    assert not (settings.data_dir / ".env").exists()
