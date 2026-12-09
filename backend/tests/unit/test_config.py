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
    assert settings.database_path == settings.data_dir / "dprs.sqlite3"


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
