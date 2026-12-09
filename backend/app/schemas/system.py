from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

HealthState = Literal["ok", "degraded", "error"]


class ComponentHealth(BaseModel):
    status: HealthState
    detail: str | None = None


class TesseractHealth(ComponentHealth):
    version: str | None = None
    languages: list[str] = Field(default_factory=list)
    required_languages: list[str] = Field(default_factory=list)
    missing_languages: list[str] = Field(default_factory=list)


class HealthComponents(BaseModel):
    database: ComponentHealth
    tesseract: TesseractHealth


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
