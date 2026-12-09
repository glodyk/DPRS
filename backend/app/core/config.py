"""Application configuration.

Precedence: defaults in this file < environment variables (prefix ``DPRS_``) < ``.env`` file
at the repository root. Runtime-editable settings (from the Settings UI) will live in the
``settings`` table from a later milestone.

Relative paths are resolved against the repository root, so no absolute path is hardcoded.
"""

from __future__ import annotations

import ipaddress
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/core/config.py -> repository root is three levels above "app".
REPO_ROOT = Path(__file__).resolve().parents[3]
BACKEND_DIR = REPO_ROOT / "backend"

API_VERSION = "v1"
DOCUMENT_SCHEMA = "dprs.document/1"
SERVICE_NAME = "dprs"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="DPRS_",
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    data_dir: Path = Field(default=Path("data"), description="Runtime data directory.")
    host: str = Field(default="127.0.0.1", description="Bind address (loopback only in M1).")
    port: int = Field(default=8000, ge=1, le=65535)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    cors_origins: list[str] = Field(
        default=["http://localhost:3000", "http://127.0.0.1:3000"],
        description="Frontend origins allowed to call the API.",
    )
    tesseract_cmd: str = Field(default="tesseract", description="Tesseract executable or path.")
    ocr_lang: str = Field(default="ind+eng", description="Tesseract language(s), '+' separated.")

    @field_validator("data_dir")
    @classmethod
    def _resolve_data_dir(cls, value: Path) -> Path:
        path = value.expanduser()
        if not path.is_absolute():
            path = REPO_ROOT / path
        return path.resolve()

    @field_validator("host")
    @classmethod
    def _loopback_only(cls, value: str) -> str:
        # Patient data must never be exposed to the network (ADR-01). Opening the API to
        # other hosts is an explicit future decision (see docs/INTEGRATION.md).
        if value == "localhost":
            return value
        try:
            is_loopback = ipaddress.ip_address(value).is_loopback
        except ValueError as exc:
            raise ValueError(f"DPRS_HOST must be a loopback address, got {value!r}") from exc
        if not is_loopback:
            raise ValueError(f"DPRS_HOST must be a loopback address, got {value!r}")
        return value

    @property
    def database_path(self) -> Path:
        return self.data_dir / "dprs.sqlite3"

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.database_path.as_posix()}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
