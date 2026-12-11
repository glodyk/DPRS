"""Write rules for the M3 tables (DATABASE.md §2.5, M3_SPECIFICATION §6.2).

DuckDB has no triggers, so these rules are enforced in the repositories and checked by
``tests/unit/test_write_rules.py``, which scans every SQL string in ``app/``:

* No ``DELETE`` on any M3 table.
* No ``UPDATE`` on an append-only table.
* ``UPDATE`` on another M3 table may only ``SET`` the columns listed in ``UPDATABLE``.
* ``INSERT``/``UPDATE`` SQL for an M3 table appears only in its owning repository module,
  inside a function decorated with ``@writer_only`` (runs only in a DatabaseWriter task).
* Table names in SQL are literals, never formatted in, so the scan cannot be bypassed.

Changing this file changes the data contract: update DATABASE.md §2.5 in the same PR.
"""

from __future__ import annotations

from typing import Final

M3_TABLES: Final = frozenset(
    {
        "facilities",
        "claim_submissions",
        "submission_links",
        "sources",
        "documents",
        "document_locations",
        "pages",
        "document_segments",
        "episodes",
        "episode_links",
        "claims",
        "segment_assignments",
        "reviewer_profiles",
        "review_decisions",
        "decision_basis",
        "audit_events",
        "audit_key_versions",
        "processing_runs",
        "source_scans",
    }
)

APPEND_ONLY: Final = frozenset(
    {
        "review_decisions",
        "decision_basis",
        "audit_events",
        "segment_assignments",
        "submission_links",
        "episode_links",
    }
)

# The only columns an UPDATE may set. Every one of them is unindexed and carries no
# declared FK (migration 0002). Tables not listed here (and not append-only) are
# insert-only in M3: facilities, sources, documents, pages, episodes, claims.
UPDATABLE: Final[dict[str, frozenset[str]]] = {
    "claim_submissions": frozenset({"status", "closed_at", "closed_by_profile_id", "note"}),
    "reviewer_profiles": frozenset({"display_name", "is_active"}),
    "audit_key_versions": frozenset({"status", "retired_at"}),
    "processing_runs": frozenset({"finished_at"}),
    "source_scans": frozenset(
        {
            "status",
            "started_at",
            "finished_at",
            "cancel_requested_at",
            "files_seen",
            "documents_new",
            "documents_reused",
            "locations_new",
            "locations_changed",
            "locations_missing",
            "files_unreadable",
            "files_skipped",
            "error_code",
        }
    ),
    "document_locations": frozenset({"last_seen_at", "is_present", "mtime_ns"}),
    "document_segments": frozenset({"is_current"}),
}

# Repository module that owns the INSERT/UPDATE SQL of each table. Tables whose
# repository arrives with a later slice (M3.3–M3.6) have no owner yet: any INSERT or
# UPDATE for them is rejected by the static test until the owner is registered here.
OWNERS: Final[dict[str, str]] = {
    "audit_events": "app/repositories/audit.py",
    "audit_key_versions": "app/repositories/audit.py",
    "document_locations": "app/repositories/locations.py",
    "segment_assignments": "app/repositories/assignments.py",
}

assert APPEND_ONLY <= M3_TABLES
assert set(UPDATABLE) <= M3_TABLES - APPEND_ONLY
assert set(OWNERS) <= M3_TABLES
