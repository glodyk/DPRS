-- 0001_initial: installation facts and user-editable settings.
-- Applied by app/db/migrations.py inside one transaction; never edit after release
-- (the runner verifies a checksum). The instance_id row is seeded by a Python hook.

CREATE TABLE app_meta (
    key        VARCHAR PRIMARY KEY,
    value      VARCHAR NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE settings (
    key        VARCHAR PRIMARY KEY,
    value      JSON NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
