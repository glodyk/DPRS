from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.system import reset_tesseract_cache


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    # _env_file=None: tests never read the developer's .env
    return Settings(_env_file=None, data_dir=tmp_path / "data")


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    reset_tesseract_cache()
    with TestClient(create_app(settings)) as test_client:
        yield test_client
    reset_tesseract_cache()
