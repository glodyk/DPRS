"""Repository for ``audit_events`` and ``audit_key_versions`` (DATABASE.md §2.12).

``audit_events`` is append-only and never holds identity values, file names, paths or
free text: only IDs, fixed action/status codes, field keys and HMACs with their key
version. ``audit_key_versions`` holds fingerprints, never key material.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime

import duckdb

from app.db.writer import writer_only

# Fixed action codes such as "submission.created" or "audit_key.registered".
_ACTION_RE = re.compile(r"[a-z_]+(\.[a-z_]+)+")
_CODE_RE = re.compile(r"[a-z0-9_.@-]{1,64}")


@dataclass(frozen=True)
class KeyVersion:
    key_version: int
    fingerprint: str
    status: str
    created_at: datetime
    retired_at: datetime | None


def list_key_versions(con: duckdb.DuckDBPyConnection) -> list[KeyVersion]:
    rows = con.execute(
        "SELECT key_version, fingerprint, status, created_at, retired_at "
        "FROM audit_key_versions ORDER BY key_version"
    ).fetchall()
    return [KeyVersion(int(r[0]), str(r[1]), str(r[2]), r[3], r[4]) for r in rows]


@writer_only
def insert_key_version(con: duckdb.DuckDBPyConnection, key_version: int, fingerprint: str) -> None:
    con.execute(
        "INSERT INTO audit_key_versions (key_version, fingerprint, status) VALUES (?, ?, 'active')",
        [key_version, fingerprint],
    )


@writer_only
def insert_audit_event(
    con: duckdb.DuckDBPyConnection,
    *,
    event_id: str,
    actor_type: str,
    actor_ref: str,
    action: str,
    entity_type: str | None = None,
    entity_id: str | None = None,
    submission_id: str | None = None,
    status_before: str | None = None,
    status_after: str | None = None,
    field_key: str | None = None,
    value_hmac_before: str | None = None,
    value_hmac_after: str | None = None,
    hmac_key_version: int | None = None,
    decision_id: str | None = None,
    run_id: str | None = None,
    bulk_action_id: str | None = None,
) -> None:
    """Append one audit event. Free-text values are refused: codes only (§2.12)."""
    if not _ACTION_RE.fullmatch(action):
        raise ValueError("audit action must be a fixed code such as 'submission.created'")
    for value in (actor_ref, entity_type, status_before, status_after, field_key):
        if value is not None and not _CODE_RE.fullmatch(value):
            raise ValueError("audit code fields accept short fixed codes only")
    con.execute(
        "INSERT INTO audit_events (event_id, actor_type, actor_ref, action, entity_type, "
        "entity_id, submission_id, status_before, status_after, field_key, "
        "value_hmac_before, value_hmac_after, hmac_key_version, decision_id, run_id, "
        "bulk_action_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            event_id,
            actor_type,
            actor_ref,
            action,
            entity_type,
            entity_id,
            submission_id,
            status_before,
            status_after,
            field_key,
            value_hmac_before,
            value_hmac_after,
            hmac_key_version,
            decision_id,
            run_id,
            bulk_action_id,
        ],
    )
