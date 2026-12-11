"""Audit HMAC key: creation, verification and health (ARCHITECTURE §6.1, ADR-45).

The key is 32 bytes from ``secrets.token_bytes`` in ``<data_dir>/keys/audit-hmac-v1.key``.
The database stores only ``audit_key_versions`` (version, status and a fingerprint =
HMAC-SHA256(key, FINGERPRINT_MESSAGE)). Key material never goes to the database, ``.env``,
logs, API responses, snapshots or database backups.

First creation is coordinated with the database so that a failure at any point never
leads to a second key or to a fingerprint that does not match the file:

  1. leftover ``.audit-hmac-*.tmp`` files (crash before step 2) are removed;
  2. the key is written to a temp file and atomically renamed to ``audit-hmac-v1.key``;
  3. its fingerprint is registered through the DatabaseWriter (one transaction, together
     with an ``audit_key.registered`` event).

Recovery: crash in 1-2 -> no key file, no DB row: a new key is generated (no audit has
ever used one). Crash between 2 and 3, or 3 fails -> the file exists without a DB row: the
next start registers THAT file instead of generating a new one. Once ``audit_key_versions``
has a row, DPRS never generates a key again: a missing or different file is reported
(``AUDIT_KEY_MISSING`` / ``AUDIT_KEY_MISMATCH``) and actions that need the key are refused
with ``AUDIT_KEY_UNAVAILABLE`` until the user restores it. Rotation and declaring a key
lost are not implemented in M3.2.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import os
import secrets
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import duckdb

from app.core import key_permissions
from app.core.errors import AuditKeyUnavailableError
from app.core.ids import new_id
from app.core.storage import Storage
from app.db.connection import Database
from app.db.writer import DatabaseWriter
from app.repositories import audit

logger = logging.getLogger(__name__)

KEY_BYTES = 32
FIRST_VERSION = 1
FINGERPRINT_MESSAGE = b"dprs.audit-key.fingerprint/1"
ACTOR_REF = "audit_key_service"

AuditKeyState = Literal["ok", "missing", "mismatch", "permissions", "unregistered"]
HEALTH_CODES: dict[str, str] = {
    "missing": "AUDIT_KEY_MISSING",
    "mismatch": "AUDIT_KEY_MISMATCH",
    "permissions": "AUDIT_KEY_PERMISSIONS",
    "unregistered": "AUDIT_KEY_MISSING",
}


def fingerprint(key: bytes) -> str:
    return hmac.new(key, FINGERPRINT_MESSAGE, hashlib.sha256).hexdigest()


@dataclass(frozen=True)
class AuditKeyStatus:
    state: AuditKeyState
    active_version: int | None
    detail: str | None = None

    @property
    def usable(self) -> bool:
        """The key can be used for HMACs. Loose permissions degrade health only."""
        return self.state in ("ok", "permissions")

    @property
    def health_code(self) -> str | None:
        return HEALTH_CODES.get(self.state)


def _read_key(path: Path) -> bytes | None:
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        return None
    return data


def _write_key_atomically(path: Path, key: bytes) -> None:
    """Temp file in the same folder (0600 from mkstemp, ACL inherited from the restricted
    folder on Windows), fsync, then an atomic rename that never replaces an existing key."""
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.stem}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(key)
            fh.flush()
            os.fsync(fh.fileno())
        if path.exists():  # never overwrite a key that appeared meanwhile
            raise FileExistsError("audit key file already exists")
        os.replace(tmp_name, path)
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise


class AuditKeyService:
    def __init__(self, storage: Storage, db: Database, writer: DatabaseWriter) -> None:
        self._storage = storage
        self._db = db
        self._writer = writer

    # Startup -----------------------------------------------------------------------------
    def ensure(self) -> AuditKeyStatus:
        """Run once at startup, after migrations and with the writer running."""
        keys_dir = self._storage.keys_dir
        keys_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        key_permissions.restrict(keys_dir, directory=True)
        for leftover in keys_dir.glob(".audit-hmac-*.tmp"):
            leftover.unlink(missing_ok=True)

        with self._db.reader() as cur:
            versions = audit.list_key_versions(cur)

        if not versions:
            path = self._storage.audit_key_path(FIRST_VERSION)
            key = _read_key(path)
            if key is None:
                _write_key_atomically(path, secrets.token_bytes(KEY_BYTES))
                logger.info("Audit key version %d created", FIRST_VERSION)
                key = _read_key(path)
            else:
                logger.info("Audit key version %d found without registration", FIRST_VERSION)
            assert key is not None
            if len(key) != KEY_BYTES:
                # A damaged file is never replaced automatically: the user decides.
                logger.error("Audit key version %d has an invalid length", FIRST_VERSION)
                return self.status()
            fp, event_id = fingerprint(key), new_id()
            try:
                self._writer.write(lambda c: tx_register_first_key(c, fp, event_id))
            except Exception as exc:  # the file stays; the next start registers it
                logger.error("Audit key registration failed: %s", type(exc).__name__)
                return self.status()
            logger.info("Audit key version %d registered", FIRST_VERSION)

        for version in self._versions_on_disk():
            key_permissions.restrict(self._storage.audit_key_path(version), directory=False)
        result = self.status()
        if result.state != "ok":
            logger.warning("Audit key state: %s", result.state)
        return result

    def _versions_on_disk(self) -> list[int]:
        with self._db.reader() as cur:
            return [
                v.key_version
                for v in audit.list_key_versions(cur)
                if self._storage.audit_key_path(v.key_version).exists()
            ]

    # Checks ------------------------------------------------------------------------------
    def status(self) -> AuditKeyStatus:
        """Verify the active key against its fingerprint. Cheap; called by /health."""
        with self._db.reader() as cur:
            versions = audit.list_key_versions(cur)
        active = [v for v in versions if v.status == "active"]
        if not active:
            return AuditKeyStatus("unregistered", None, "No audit key is registered")
        version = max(active, key=lambda v: v.key_version)
        path = self._storage.audit_key_path(version.key_version)
        key = _read_key(path)
        if key is None:
            return AuditKeyStatus("missing", version.key_version, "Audit key file is missing")
        if len(key) != KEY_BYTES or not hmac.compare_digest(fingerprint(key), version.fingerprint):
            return AuditKeyStatus(
                "mismatch", version.key_version, "Audit key file does not match the database"
            )
        if not (
            key_permissions.is_restricted(path)
            and key_permissions.is_restricted(self._storage.keys_dir)
        ):
            return AuditKeyStatus(
                "permissions",
                version.key_version,
                "Audit key file is accessible to other accounts",
            )
        return AuditKeyStatus("ok", version.key_version)

    def require_key(self) -> tuple[int, bytes]:
        """The active key for computing HMACs, or ``AuditKeyUnavailableError`` (503)."""
        result = self.status()
        if not result.usable or result.active_version is None:
            raise AuditKeyUnavailableError("mismatch" if result.state == "mismatch" else "missing")
        key = _read_key(self._storage.audit_key_path(result.active_version))
        if key is None:  # removed between the check and the read
            raise AuditKeyUnavailableError("missing")
        return result.active_version, key


def tx_register_first_key(cur: duckdb.DuckDBPyConnection, fp: str, event_id: str) -> None:
    """Writer task: register version 1 once. Idempotent for the same fingerprint."""
    existing = audit.list_key_versions(cur)
    if existing:
        if any(v.fingerprint == fp for v in existing):
            return
        raise RuntimeError("an audit key is already registered")
    audit.insert_key_version(cur, FIRST_VERSION, fp)
    audit.insert_audit_event(
        cur,
        event_id=event_id,
        actor_type="system",
        actor_ref=ACTOR_REF,
        action="audit_key.registered",
        entity_type="audit_key_version",
        status_after="active",
    )


def compute_hmac(key: bytes, value: str) -> str:
    """HMAC-SHA256 of a field value for ``audit_events`` (used from M3.6/M7)."""
    return hmac.new(key, value.encode("utf-8"), hashlib.sha256).hexdigest()
