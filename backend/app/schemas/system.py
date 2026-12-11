from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

HealthState = Literal["ok", "degraded", "error"]


class ComponentHealth(BaseModel):
    status: HealthState
    detail: str | None = None


class DatabaseHealth(ComponentHealth):
    engine: str = "duckdb"
    version: str | None = Field(default=None, description="DuckDB library version")
    schema_version: int | None = None
    memory_limit: str | None = None
    threads: int | None = None
    writer_running: bool = False


class TesseractHealth(ComponentHealth):
    version: str | None = None
    languages: list[str] = Field(default_factory=list)
    required_languages: list[str] = Field(default_factory=list)
    missing_languages: list[str] = Field(default_factory=list)


class AuditKeyHealth(ComponentHealth):
    code: Literal["AUDIT_KEY_MISSING", "AUDIT_KEY_MISMATCH", "AUDIT_KEY_PERMISSIONS"] | None = (
        Field(default=None, description="Why the audit HMAC key is not ok; null when ok")
    )
    active_version: int | None = Field(
        default=None, description="Version of the active audit key (never the key itself)"
    )


class HealthComponents(BaseModel):
    database: DatabaseHealth
    tesseract: TesseractHealth
    audit_key: AuditKeyHealth


class HealthResponse(BaseModel):
    status: HealthState = Field(description="ok | degraded (works with limits) | error")
    service: str
    version: str
    api_version: str
    time: str = Field(description="Server time, ISO 8601 with offset")
    components: HealthComponents


class SystemInfo(BaseModel):
    service: str
    version: str
    api_version: str
    document_schema: str
    instance_id: str = Field(description="UUIDv7 of this installation; stable across restarts")
    capabilities: list[str]


class SnapshotRequest(BaseModel):
    format: Literal["duckdb", "parquet"] = Field(
        default="duckdb",
        description="duckdb: one .duckdb file (DuckDB 2.0.x); parquet: EXPORT DATABASE folder",
    )


class SnapshotResponse(BaseModel):
    snapshot_id: str
    format: Literal["duckdb", "parquet"]
    location: str = Field(description="Relative to the DPRS data directory")
    files: list[str]
