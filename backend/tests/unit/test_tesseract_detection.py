import shutil

import pytest

from app.services.system import detect_tesseract, reset_tesseract_cache


@pytest.fixture(autouse=True)
def _no_cache() -> None:
    reset_tesseract_cache()


def test_missing_binary_is_degraded() -> None:
    result = detect_tesseract("definitely-not-tesseract-xyz", "ind+eng")
    assert result.status == "degraded"
    assert result.missing_languages == ["ind", "eng"]
    assert result.detail and "not found" in result.detail


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="Tesseract not installed")
def test_installed_binary_reports_version_and_langs() -> None:
    result = detect_tesseract("tesseract", "eng")
    assert result.version
    assert "eng" in result.languages


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="Tesseract not installed")
def test_missing_language_is_degraded() -> None:
    result = detect_tesseract("tesseract", "eng+zzz")
    assert result.status == "degraded"
    assert result.missing_languages == ["zzz"]
