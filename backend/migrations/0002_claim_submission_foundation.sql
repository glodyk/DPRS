-- 0002_claim_submission_foundation: M3 foundation (DATABASE.md §2.3, M3_SPECIFICATION §6).
-- 19 tables: claim submissions, sources and scans, content-addressed documents with
-- per-path location chains, segments, episodes, claims, per-submission segment
-- assignments (ADR-50), reviewer profiles, decisions, audit and audit key versions.
--
-- Rules (DATABASE.md §2.5, M3_SPECIFICATION §6.2–6.4):
-- * M1 tables are not changed.
-- * No DELETE on these tables. Append-only tables get INSERT only; other tables allow
--   UPDATE only on the columns listed in app/repositories/m3_write_rules.py. DuckDB has no
--   triggers: this is enforced in the repositories and by tests/unit/test_write_rules.py.
-- * Columns that may be updated carry no index, no UNIQUE and no declared FK.
-- * "One active assignment per (segment_id, submission_id)" and "one current location
--   per (source_id, relative_path)" cannot be expressed as constraints in DuckDB (no
--   partial unique index): the writer guarantees them (DATABASE.md §2.7, §2.10).
--   UNIQUE(replaces_*) is only the last guard against branching.
-- * Verified with DuckDB 2.0.1 before being declared (tests/integration/test_duckdb_spikes.py,
--   DATABASE.md §2.15): composite FK (claim_id, submission_id) -> claims with a NULL
--   claim_id; composite FK (source_id, submission_id) -> sources on source_scans while its
--   status/counters change. Self-referencing FKs on replaces_location_id /
--   replaces_assignment_id work for inserts but break both snapshot formats (COPY FROM
--   DATABASE fails on the FK, EXPORT DATABASE refuses self-references), so they are NOT
--   declared; the repositories reject invalid references instead.
--
-- Never edit after release (the migration runner verifies a checksum).

CREATE TABLE facilities (
    facility_id UUID PRIMARY KEY,
    code        VARCHAR NOT NULL UNIQUE CHECK (length(trim(code)) > 0),
    name        VARCHAR NOT NULL CHECK (length(trim(name)) > 0),
    profile_id  VARCHAR NOT NULL DEFAULT 'default',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE reviewer_profiles (
    profile_id   UUID PRIMARY KEY,
    display_name VARCHAR NOT NULL CHECK (length(trim(display_name)) > 0),
    is_active    BOOLEAN NOT NULL DEFAULT true,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE claim_submissions (
    submission_id        UUID PRIMARY KEY,
    facility_id          UUID NOT NULL REFERENCES facilities (facility_id),
    period               VARCHAR NOT NULL CHECK (regexp_full_match(period, '\d{4}-(0[1-9]|1[0-2])')),
    claim_type           VARCHAR NOT NULL CHECK (claim_type IN ('RI', 'RJ')),
    kind                 VARCHAR NOT NULL
                         CHECK (kind IN ('initial', 'supplement', 'correction', 'resubmission')),
    status               VARCHAR NOT NULL DEFAULT 'open'
                         CHECK (status IN ('draft', 'open', 'in_review', 'closed')),
    created_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- Updatable (closure): no index, no declared FK.
    closed_at            TIMESTAMPTZ,
    closed_by_profile_id UUID,
    note                 VARCHAR,
    CHECK ((status = 'closed') = (closed_at IS NOT NULL AND closed_by_profile_id IS NOT NULL))
);
CREATE INDEX claim_submissions_facility_period ON claim_submissions (facility_id, period);

CREATE TABLE submission_links (
    from_submission_id UUID NOT NULL REFERENCES claim_submissions (submission_id),
    to_submission_id   UUID NOT NULL REFERENCES claim_submissions (submission_id),
    kind               VARCHAR NOT NULL CHECK (kind IN ('supplements', 'corrects', 'resubmits')),
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    decision_id        UUID,
    PRIMARY KEY (from_submission_id, to_submission_id, kind),
    CHECK (from_submission_id <> to_submission_id)
);
CREATE INDEX submission_links_to ON submission_links (to_submission_id);

CREATE TABLE sources (
    source_id     UUID PRIMARY KEY,
    submission_id UUID NOT NULL REFERENCES claim_submissions (submission_id),
    -- Absolute local path. Never returned by the API, never logged (ARCHITECTURE §6.2).
    root_path     VARCHAR NOT NULL CHECK (length(root_path) > 0),
    label         VARCHAR,
    registered_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (source_id, submission_id)  -- target of the source_scans composite FK
);
CREATE INDEX sources_submission ON sources (submission_id);

CREATE TABLE processing_runs (
    run_id            UUID PRIMARY KEY,
    component         VARCHAR NOT NULL,
    component_version VARCHAR NOT NULL,
    rule_set_ids      JSON,
    settings          JSON,
    started_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at       TIMESTAMPTZ  -- updatable
);

CREATE TABLE source_scans (
    scan_id             UUID PRIMARY KEY,
    source_id           UUID NOT NULL,
    submission_id       UUID NOT NULL,
    run_id              UUID NOT NULL REFERENCES processing_runs (run_id),
    full_rehash         BOOLEAN NOT NULL DEFAULT false,
    requested_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- Updatable: status, times, counters, error_code (DATABASE.md §2.13).
    status              VARCHAR NOT NULL DEFAULT 'queued'
                        CHECK (status IN ('queued', 'running', 'cancel_requested', 'completed',
                                          'completed_with_errors', 'failed', 'cancelled',
                                          'interrupted')),
    started_at          TIMESTAMPTZ,
    finished_at         TIMESTAMPTZ,
    cancel_requested_at TIMESTAMPTZ,
    files_seen          INTEGER NOT NULL DEFAULT 0 CHECK (files_seen >= 0),
    documents_new       INTEGER NOT NULL DEFAULT 0 CHECK (documents_new >= 0),
    documents_reused    INTEGER NOT NULL DEFAULT 0 CHECK (documents_reused >= 0),
    locations_new       INTEGER NOT NULL DEFAULT 0 CHECK (locations_new >= 0),
    locations_changed   INTEGER NOT NULL DEFAULT 0 CHECK (locations_changed >= 0),
    locations_missing   INTEGER NOT NULL DEFAULT 0 CHECK (locations_missing >= 0),
    files_unreadable    INTEGER NOT NULL DEFAULT 0 CHECK (files_unreadable >= 0),
    files_skipped       INTEGER NOT NULL DEFAULT 0 CHECK (files_skipped >= 0),
    error_code          VARCHAR,
    -- The scan's submission is the source's submission (no mismatched pair possible).
    FOREIGN KEY (source_id, submission_id) REFERENCES sources (source_id, submission_id)
);
CREATE INDEX source_scans_source ON source_scans (source_id);

CREATE TABLE documents (
    document_id     UUID PRIMARY KEY,
    sha256          VARCHAR NOT NULL UNIQUE CHECK (regexp_full_match(sha256, '[0-9a-f]{64}')),
    size_bytes      BIGINT NOT NULL CHECK (size_bytes >= 0),
    page_count      INTEGER CHECK (page_count IS NULL OR page_count >= 0),
    read_status     VARCHAR NOT NULL DEFAULT 'pending'
                    CHECK (read_status IN ('pending', 'ok', 'partial', 'failed')),
    read_error_code VARCHAR
                    CHECK (read_error_code IS NULL OR read_error_code IN
                           ('not_pdf', 'pdf_encrypted', 'pdf_corrupt', 'pdf_timeout',
                            'pdf_not_inspected')),
    is_small_file   BOOLEAN NOT NULL DEFAULT false,
    revision        INTEGER NOT NULL DEFAULT 1 CHECK (revision >= 1),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE document_locations (
    location_id          UUID PRIMARY KEY,
    document_id          UUID NOT NULL REFERENCES documents (document_id),
    source_id            UUID NOT NULL REFERENCES sources (source_id),
    relative_path        VARCHAR NOT NULL CHECK (length(relative_path) > 0),
    file_name            VARCHAR NOT NULL CHECK (length(file_name) > 0),
    size_bytes           BIGINT NOT NULL CHECK (size_bytes >= 0),
    first_seen_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    hints                JSON,
    -- No self-referencing FK: DuckDB 2.0.1 snapshots (COPY FROM DATABASE / EXPORT
    -- DATABASE) fail on it (DATABASE.md §2.15). Validity is enforced by the repository.
    replaces_location_id UUID UNIQUE,
    run_id               UUID NOT NULL REFERENCES processing_runs (run_id),
    -- Updatable: last_seen_at, is_present, mtime_ns only (DATABASE.md §2.5, §2.7).
    mtime_ns             BIGINT,
    last_seen_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    is_present           BOOLEAN NOT NULL DEFAULT true,
    CHECK (replaces_location_id IS NULL OR replaces_location_id <> location_id)
);
CREATE INDEX document_locations_path ON document_locations (source_id, relative_path);
CREATE INDEX document_locations_document ON document_locations (document_id);

CREATE TABLE pages (
    document_id UUID NOT NULL REFERENCES documents (document_id),
    page_no     INTEGER NOT NULL CHECK (page_no >= 1),
    PRIMARY KEY (document_id, page_no)
);

CREATE TABLE document_segments (
    segment_id  UUID PRIMARY KEY,
    document_id UUID NOT NULL REFERENCES documents (document_id),
    page_from   INTEGER NOT NULL,
    page_to     INTEGER NOT NULL,
    doc_type    VARCHAR,
    origin      VARCHAR NOT NULL CHECK (origin IN ('m3_whole_file', 'classifier', 'manual')),
    run_id      UUID,
    decision_id UUID,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    is_current  BOOLEAN NOT NULL DEFAULT true,  -- updatable (M6)
    CHECK (1 <= page_from AND page_from <= page_to),
    CHECK ((run_id IS NULL) <> (decision_id IS NULL))
);
CREATE INDEX document_segments_document ON document_segments (document_id);

CREATE TABLE episodes (
    episode_id UUID PRIMARY KEY,
    sep_number VARCHAR,
    sep_status VARCHAR NOT NULL CHECK (sep_status IN ('none', 'hint', 'confirmed')),
    sep_origin VARCHAR
               CHECK (sep_origin IS NULL OR sep_origin IN
                      ('file_name', 'folder_name', 'content', 'recap', 'manual')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK ((sep_status = 'none') = (sep_number IS NULL))
);
CREATE INDEX episodes_sep_number ON episodes (sep_number);

CREATE TABLE claims (
    claim_id      UUID PRIMARY KEY,
    submission_id UUID NOT NULL REFERENCES claim_submissions (submission_id),
    episode_id    UUID NOT NULL REFERENCES episodes (episode_id),
    recap_row_id  UUID,  -- filled in M4
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (submission_id, episode_id),
    UNIQUE (claim_id, submission_id)  -- target of the composite FK (ADR-50)
);

CREATE TABLE review_decisions (
    decision_id              UUID PRIMARY KEY,
    target_type              VARCHAR NOT NULL CHECK (length(target_type) > 0),
    target_id                UUID NOT NULL,
    action                   VARCHAR NOT NULL
                             CHECK (action IN ('confirm', 'override', 'mark_na', 'assign',
                                               'split', 'merge')),
    system_value             JSON,
    decided_value            JSON,
    basis_run_id             UUID,
    reason                   VARCHAR,
    profile_id               UUID NOT NULL REFERENCES reviewer_profiles (profile_id),
    profile_name_at_decision VARCHAR NOT NULL,
    submission_id            UUID REFERENCES claim_submissions (submission_id),
    decided_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
    supersedes               UUID,
    bulk_action_id           UUID
);
CREATE INDEX review_decisions_target ON review_decisions (target_type, target_id);

CREATE TABLE decision_basis (
    decision_id UUID NOT NULL REFERENCES review_decisions (decision_id),
    basis_type  VARCHAR NOT NULL
                CHECK (basis_type IN ('finding', 'assignment', 'segment', 'field', 'episode')),
    basis_id    UUID NOT NULL,
    run_id      UUID,
    PRIMARY KEY (decision_id, basis_type, basis_id)
);

CREATE TABLE episode_links (
    from_episode_id UUID NOT NULL REFERENCES episodes (episode_id),
    to_episode_id   UUID NOT NULL REFERENCES episodes (episode_id),
    kind            VARCHAR NOT NULL CHECK (kind IN ('merged_into', 'merge_reverted')),
    decision_id     UUID NOT NULL REFERENCES review_decisions (decision_id),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (from_episode_id, to_episode_id, decision_id),
    CHECK (from_episode_id <> to_episode_id)
);

CREATE TABLE segment_assignments (
    assignment_id          UUID PRIMARY KEY,
    segment_id             UUID NOT NULL REFERENCES document_segments (segment_id),
    submission_id          UUID NOT NULL REFERENCES claim_submissions (submission_id),
    claim_id               UUID,
    status                 VARCHAR NOT NULL CHECK (status IN ('proposed', 'confirmed', 'unassigned')),
    origin                 VARCHAR
                           CHECK (origin IS NULL OR origin IN
                                  ('file_name', 'content_identifier', 'inherited', 'manual')),
    confidence             DOUBLE CHECK (confidence IS NULL OR (confidence >= 0 AND confidence <= 1)),
    run_id                 UUID REFERENCES processing_runs (run_id),
    decision_id            UUID REFERENCES review_decisions (decision_id),
    replaces_assignment_id UUID UNIQUE,  -- no self-referencing FK, see document_locations
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
    FOREIGN KEY (claim_id, submission_id) REFERENCES claims (claim_id, submission_id),
    CHECK ((run_id IS NULL) <> (decision_id IS NULL)),
    CHECK ((status = 'unassigned') = (claim_id IS NULL)),
    CHECK (replaces_assignment_id IS NULL OR replaces_assignment_id <> assignment_id)
);
CREATE INDEX segment_assignments_pair ON segment_assignments (segment_id, submission_id);

CREATE TABLE audit_events (
    event_id          UUID PRIMARY KEY,
    occurred_at       TIMESTAMPTZ NOT NULL DEFAULT now(),  -- "at" is reserved in DuckDB
    actor_type        VARCHAR NOT NULL CHECK (actor_type IN ('reviewer', 'system')),
    actor_ref         VARCHAR NOT NULL,
    action            VARCHAR NOT NULL CHECK (regexp_full_match(action, '[a-z_]+(\.[a-z_]+)+')),
    entity_type       VARCHAR,
    entity_id         UUID,
    submission_id     UUID,
    status_before     VARCHAR,
    status_after      VARCHAR,
    field_key         VARCHAR,
    value_hmac_before VARCHAR,
    value_hmac_after  VARCHAR,
    hmac_key_version  INTEGER,
    decision_id       UUID,
    run_id            UUID,
    bulk_action_id    UUID,
    -- No FKs on purpose: auditing must never fail because of write order.
    CHECK (hmac_key_version IS NOT NULL
           OR (value_hmac_before IS NULL AND value_hmac_after IS NULL))
);
CREATE INDEX audit_events_entity ON audit_events (entity_type, entity_id);
CREATE INDEX audit_events_submission ON audit_events (submission_id);

CREATE TABLE audit_key_versions (
    key_version INTEGER PRIMARY KEY CHECK (key_version >= 1),
    -- HMAC-SHA256(key, fixed constant), hex. Never the key itself (ARCHITECTURE §6.1).
    fingerprint VARCHAR NOT NULL UNIQUE CHECK (regexp_full_match(fingerprint, '[0-9a-f]{64}')),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- Updatable: status, retired_at.
    status      VARCHAR NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'retired', 'lost')),
    retired_at  TIMESTAMPTZ
);
