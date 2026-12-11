"""``app.cli keys-backup <folder>``: copy every audit HMAC key version (ARCHITECTURE §6.1).

Separate from ``app.cli backup`` and snapshots, which never contain keys. The keys are
copied into a new sub-folder ``dprs-audit-keys-<timestamp>/`` of the chosen folder,
restricted to the running user, with a ``manifest.json`` (versions and fingerprints, never
key material). Each copy is read back and its fingerprint compared before success is
reported. Key contents are never printed or logged.

Exit codes: 0 ok; 1 invalid folder or no keys; 2 database error; 3 copied, but a version
the database refers to is missing or does not match (the backup is incomplete).
"""

from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

from app.core import key_permissions
from app.core.config import Settings
from app.core.storage import Storage, atomic_write_text
from app.db.connection import DatabaseError, DatabaseLockedError, connect
from app.repositories import app_meta, audit
from app.services.audit_key import KEY_BYTES, fingerprint

_KEY_FILE_RE = re.compile(r"audit-hmac-v(\d+)\.key")


def _fail(message: str, code: int = 1) -> int:
    print(f"ERROR: {message}", file=sys.stderr)
    return code


def validate_destination(folder: str, data_dir: Path) -> Path | str:
    """Return the resolved folder, or a reason (Indonesian, for the console)."""
    path = Path(folder).expanduser()
    if not path.is_absolute():
        return "Folder tujuan harus berupa path absolut."
    if not path.is_dir():
        return "Folder tujuan tidak ada atau bukan folder."
    resolved = path.resolve()
    data = data_dir.resolve()
    if resolved == data or resolved.is_relative_to(data):
        return (
            "Folder tujuan berada di dalam folder data DPRS. Simpan kunci terpisah dari "
            "database dan backup database."
        )
    if not os.access(resolved, os.W_OK):
        return "Folder tujuan tidak dapat ditulisi."
    return resolved


def _keys_on_disk(storage: Storage) -> dict[int, bytes]:
    found: dict[int, bytes] = {}
    if storage.keys_dir.is_dir():
        for path in storage.keys_dir.iterdir():
            match = _KEY_FILE_RE.fullmatch(path.name)
            if match and path.is_file():
                found[int(match.group(1))] = path.read_bytes()
    return found


def run(settings: Settings, storage: Storage, folder: str) -> int:
    destination = validate_destination(folder, settings.data_dir)
    if isinstance(destination, str):
        return _fail(destination)

    keys = _keys_on_disk(storage)
    if not keys:
        return _fail("Tidak ada file kunci audit di folder keys/.")
    bad_length = sorted(v for v, k in keys.items() if len(k) != KEY_BYTES)
    if bad_length:
        return _fail(f"File kunci versi {bad_length} rusak (ukuran salah); tidak disalin.")

    # Cross-check with the database when it can be opened (not while the backend runs).
    expected: dict[int, str] | None = None
    instance_id: str | None = None
    try:
        con = connect(
            storage.database_path,
            memory_limit=settings.db_memory_limit,
            threads=settings.db_threads,
            read_only=True,
        )
    except DatabaseLockedError:
        print("Catatan: backend sedang berjalan; kunci tidak dicocokkan dengan database.")
    except DatabaseError as exc:
        return _fail(str(exc), 2)
    else:
        try:
            expected = {v.key_version: v.fingerprint for v in audit.list_key_versions(con)}
            instance_id = app_meta.get(con, "instance_id")
        finally:
            con.close()

    problems: list[str] = []
    if expected is not None:
        for version, fp in sorted(expected.items()):
            if version not in keys:
                problems.append(f"versi {version} dirujuk database tetapi filenya tidak ada")
            elif fingerprint(keys[version]) != fp:
                problems.append(f"versi {version} tidak cocok dengan sidik di database")

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    target = destination / f"dprs-audit-keys-{stamp}"
    try:
        target.mkdir(mode=0o700)
    except FileExistsError:
        return _fail("Folder backup dengan cap waktu yang sama sudah ada; ulangi sebentar lagi.")
    key_permissions.restrict(target, directory=True)

    manifest_versions = []
    for version, key in sorted(keys.items()):
        out = target / storage.audit_key_path(version).name
        fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
        with os.fdopen(fd, "wb") as fh:
            fh.write(key)
            fh.flush()
            os.fsync(fh.fileno())
        key_permissions.restrict(out, directory=False)
        if fingerprint(out.read_bytes()) != fingerprint(key):
            return _fail(f"Verifikasi salinan versi {version} gagal.", 2)
        manifest_versions.append(
            {"key_version": version, "file": out.name, "fingerprint": fingerprint(key)}
        )

    manifest = {
        "kind": "dprs.audit-keys-backup/1",
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "instance_id": instance_id,
        "versions": manifest_versions,
        "verified_against_database": expected is not None,
    }
    atomic_write_text(target / "manifest.json", json.dumps(manifest, indent=2) + "\n")

    versions = ", ".join(str(v["key_version"]) for v in manifest_versions)
    print(f"Backup kunci audit: {target} (versi: {versions})")
    print("Simpan folder ini terpisah dari backup database. Isi kunci tidak ditampilkan.")
    if problems:
        for problem in problems:
            print(f"PERINGATAN: {problem}", file=sys.stderr)
        return 3
    return 0
