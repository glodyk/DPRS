from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import REPO_ROOT, Settings


def make(**kwargs: object) -> Settings:
    return Settings(_env_file=None, **kwargs)  # type: ignore[arg-type]


def test_defaults_are_relative_to_repo_root() -> None:
    settings = make()
    assert settings.data_dir == (REPO_ROOT / "data").resolve()
    assert settings.host == "127.0.0.1"
    assert settings.database_path == settings.data_dir / "dprs.duckdb"
    assert settings.db_memory_limit == "1GB"
    assert settings.db_threads == 2


def test_relative_data_dir_resolves_against_repo_root() -> None:
    assert make(data_dir=Path("custom/dir")).data_dir == (REPO_ROOT / "custom" / "dir").resolve()


def test_env_override(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("DPRS_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("DPRS_PORT", "8123")
    monkeypatch.setenv("DPRS_OCR_LANG", "ind")
    settings = make()
    assert settings.data_dir == tmp_path.resolve()
    assert settings.port == 8123
    assert settings.ocr_lang == "ind"


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost", "::1"])
def test_loopback_hosts_allowed(host: str) -> None:
    assert make(host=host).host == host


@pytest.mark.parametrize("host", ["0.0.0.0", "192.168.1.10", "example.com"])
def test_non_loopback_hosts_rejected(host: str) -> None:
    with pytest.raises(ValidationError):
        make(host=host)


def test_db_resource_limits_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DPRS_DB_MEMORY_LIMIT", "512 MB")
    monkeypatch.setenv("DPRS_DB_THREADS", "1")
    settings = make()
    assert settings.db_memory_limit == "512MB"
    assert settings.db_threads == 1


@pytest.mark.parametrize("value", ["lots", "1", "-1GB", "1 PB"])
def test_db_memory_limit_rejects_bad_values(value: str) -> None:
    with pytest.raises(ValidationError):
        make(db_memory_limit=value)


@pytest.mark.parametrize("threads", [0, 65])
def test_db_threads_bounds(threads: int) -> None:
    with pytest.raises(ValidationError):
        make(db_threads=threads)
