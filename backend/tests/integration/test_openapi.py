import subprocess
import sys

from app.core.config import BACKEND_DIR, REPO_ROOT


def test_openapi_served(client) -> None:  # type: ignore[no-untyped-def]
    spec = client.get("/api/v1/openapi.json").json()
    assert "/api/v1/health" in spec["paths"]
    assert "/api/v1/system/info" in spec["paths"]


def test_docs_openapi_json_is_up_to_date() -> None:
    assert (REPO_ROOT / "docs" / "openapi.json").is_file()
    result = subprocess.run(
        [sys.executable, "scripts/export_openapi.py", "--check"],
        cwd=BACKEND_DIR,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
