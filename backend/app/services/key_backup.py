"""``app.cli keys-backup <folder>``: copy every audit HMAC key version (ARCHITECTURE §6.1).

Separate from ``app.cli backup`` and snapshots, which never contain keys. The keys are
copied into a new sub-folder ``dprs-audit-keys-<timestamp>/`` of the chosen folder,
restricted to the running user, with a ``manifest.json`` (versions and fingerprints, never
key material). The folder is written as ``<name>.partial`` and renamed only once every copy
has been read back and the manifest written, so a cut-off run never looks like a backup.
Key contents are never printed or logged.

The result is one of three verification states, written to the manifest (``verification``)
and printed on the console, each with its own exit code:

* ``verified`` (exit 0): the database was opened, every version it registers is present
  and matches its fingerprint, and no unregistered file was copied.
* ``incomplete`` (exit 3): the database was opened, and a registered version is missing or
  does not match its fingerprint, or a key file is not registered. What exists is copied,
  each version marked in the manifest; the backup must not be relied on.
* ``unverified`` (exit 4): the database could not be read because DPRS is running (it
  holds the file), so the copies were only checked for size and read back. Stop DPRS and
  run the command again to get a verified backup.

Other exit codes: 1 invalid folder, no keys, or a key file has the wrong size (nothing is
copied); 2 database error or a copy could not be verified (no backup is left behind).
"""

from __future__ import annotations

import json
import os
import re
import shutil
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


EXIT_VERIFIED = 0
EXIT_INVALID = 1
EXIT_ERROR = 2
EXIT_INCOMPLETE = 3
EXIT_UNVERIFIED = 4

VERIFIED = "verified"
INCOMPLETE = "incomplete"
UNVERIFIED = "unverified"

# Per-version result of the database cross-check, written to the manifest.
MATCH = "match"
MISMATCH = "mismatch"
NOT_REGISTERED = "not_registered"
NOT_CHECKED = "not_checked"


def _read_expected(
    settings: Settings, storage: Storage
) -> tuple[dict[int, str] | None, str | None, str | None]:
    """(registered fingerprints, instance_id, error). ``None`` fingerprints: DB is locked."""
    try:
        con = connect(
            storage.database_path,
            memory_limit=settings.db_memory_limit,
            threads=settings.db_threads,
            read_only=True,
        )
    except DatabaseLockedError:
        return None, None, None
    except DatabaseError as exc:  # fixed text without paths (connection.py)
        return None, None, str(exc)
    try:
        expected = {v.key_version: v.fingerprint for v in audit.list_key_versions(con)}
        return expected, app_meta.get(con, "instance_id"), None
    finally:
        con.close()


def run(settings: Settings, storage: Storage, folder: str) -> int:
    destination = validate_destination(folder, settings.data_dir)
    if isinstance(destination, str):
        return _fail(destination)

    keys = _keys_on_disk(storage)
    if not keys:
        return _fail("Tidak ada file kunci audit di folder keys/.")
    bad_length = sorted(v for v, k in keys.items() if len(k) != KEY_BYTES)
    if bad_length:
        return _fail(f"File kunci versi {bad_length} rusak (ukuran salah); tidak ada yang disalin.")

    expected, instance_id, db_error = _read_expected(settings, storage)
    if db_error is not None:
        return _fail(db_error, EXIT_ERROR)

    checks: dict[int, str] = {}
    problems: list[str] = []
    if expected is None:
        checks = dict.fromkeys(keys, NOT_CHECKED)
        verification = UNVERIFIED
    else:
        for version in sorted(set(keys) | set(expected)):
            if version not in expected:
                checks[version] = NOT_REGISTERED
                problems.append(f"versi {version} ada di keys/ tetapi tidak terdaftar di database")
            elif version not in keys:
                problems.append(f"versi {version} dirujuk database tetapi filenya tidak ada")
            elif fingerprint(keys[version]) != expected[version]:
                checks[version] = MISMATCH
                problems.append(f"versi {version} tidak cocok dengan sidik di database")
            else:
                checks[version] = MATCH
        if not expected:
            problems.append("database belum mendaftarkan versi kunci apa pun")
        verification = INCOMPLETE if problems else VERIFIED

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    final = destination / f"dprs-audit-keys-{stamp}"
    partial = destination / f"{final.name}.partial"
    if final.exists() or partial.exists():
        return _fail("Folder backup dengan cap waktu yang sama sudah ada; ulangi sebentar lagi.")
    partial.mkdir(mode=0o700)
    try:
        restricted = key_permissions.restrict(partial, directory=True)
        manifest_versions = []
        for version, key in sorted(keys.items()):
            out = partial / storage.audit_key_path(version).name
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
            fd = os.open(out, flags, 0o600)
            with os.fdopen(fd, "wb") as fh:
                fh.write(key)
                fh.flush()
                os.fsync(fh.fileno())
            restricted = key_permissions.restrict(out, directory=False) and restricted
            if fingerprint(out.read_bytes()) != fingerprint(key):
                raise _CopyError(version)
            manifest_versions.append(
                {
                    "key_version": version,
                    "file": out.name,
                    "fingerprint": fingerprint(key),
                    "database_check": checks[version],
                }
            )
        manifest = {
            "kind": "dprs.audit-keys-backup/2",
            "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "instance_id": instance_id,
            "verification": verification,
            "verified_against_database": verification == VERIFIED,
            "missing_versions": sorted(set(expected or {}) - set(keys)),
            "access_restricted_to_user": restricted,
            "versions": manifest_versions,
        }
        atomic_write_text(partial / "manifest.json", json.dumps(manifest, indent=2) + "\n")
        partial.rename(final)
    except (OSError, _CopyError) as exc:
        shutil.rmtree(partial, ignore_errors=True)  # only the folder this run created
        detail = f"versi {exc.version}" if isinstance(exc, _CopyError) else type(exc).__name__
        return _fail(f"Backup kunci gagal ({detail}); tidak ada backup yang dibuat.", EXIT_ERROR)

    versions = ", ".join(str(v["key_version"]) for v in manifest_versions)
    print(f"Folder backup kunci audit: {final} (versi: {versions})")
    print("Simpan folder ini terpisah dari backup database. Isi kunci tidak ditampilkan.")
    if not restricted:
        print(
            "PERINGATAN: akses folder backup tidak dapat dibatasi ke pengguna ini (misalnya "
            "flashdisk FAT/exFAT). Simpan media tersebut di tempat aman.",
            file=sys.stderr,
        )
    if verification == VERIFIED:
        print("Status: TERVERIFIKASI (semua versi cocok dengan database).")
        return EXIT_VERIFIED
    if verification == UNVERIFIED:
        print(
            "Status: TIDAK TERVERIFIKASI. DPRS sedang berjalan sehingga database tidak dapat "
            "dibaca; kunci hanya diperiksa ukurannya dan dibaca ulang. Hentikan DPRS lalu "
            "jalankan perintah ini lagi untuk backup terverifikasi.",
            file=sys.stderr,
        )
        return EXIT_UNVERIFIED
    for problem in problems:
        print(f"PERINGATAN: {problem}", file=sys.stderr)
    print(
        "Status: TIDAK LENGKAP. Backup ini tidak boleh diandalkan; periksa folder keys/ "
        "(docs/ARCHITECTURE.md §6.1).",
        file=sys.stderr,
    )
    return EXIT_INCOMPLETE


class _CopyError(Exception):
    def __init__(self, version: int) -> None:
        super().__init__(f"copy of version {version} did not verify")
        self.version = version
