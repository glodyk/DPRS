import json
import sqlite3

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.ids import is_uuid7
from app.db.migrate import upgrade_to_head
from app.main import create_app


def test_health_ok_shape(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] in {"ok", "degraded"}
    assert body["service"] == "dprs"
    assert body["api_version"] == "v1"
    assert body["components"]["database"]["status"] == "ok"
    assert "tesseract" in body["components"]
    # No absolute paths leak through the API.
    assert "/" not in json.dumps(body["components"]["database"])


def test_health_degraded_without_tesseract(settings: Settings) -> None:
    settings = settings.model_copy(update={"tesseract_cmd": "no-such-tesseract"})
    with TestClient(create_app(settings)) as client:
        body = client.get("/api/v1/health").json()
    assert body["status"] == "degraded"
    assert body["components"]["tesseract"]["status"] == "degraded"


def test_system_info_and_stable_instance_id(settings: Settings) -> None:
    with TestClient(create_app(settings)) as client:
        first = client.get("/api/v1/system/info").json()
    assert first["service"] == "dprs"
    assert first["api_version"] == "v1"
    assert first["document_schema"] == "dprs.document/1"
    assert is_uuid7(first["instance_id"])
    assert "health" in first["capabilities"]

    # Restart the app against the same data dir: instance_id must not change.
    with TestClient(create_app(settings)) as client:
        second = client.get("/api/v1/system/info").json()
    assert second["instance_id"] == first["instance_id"]


def test_problem_json_for_404(client: TestClient) -> None:
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["status"] == 404
    assert body["code"] == "NOT_FOUND"
    assert body["title"]
    assert body["type"] == "urn:dprs:problem:not-found"


def test_problem_json_for_405(client: TestClient) -> None:
    response = client.post("/api/v1/health")
    assert response.status_code == 405
    assert response.json()["code"] == "METHOD_NOT_ALLOWED"


def test_sqlite_file_and_pragmas(client: TestClient, settings: Settings) -> None:
    assert settings.database_path.is_file()
    with sqlite3.connect(settings.database_path) as conn:
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"app_meta", "settings", "alembic_version"} <= tables


def test_migrations_are_idempotent(client: TestClient, settings: Settings) -> None:
    upgrade_to_head(settings.database_url)
    upgrade_to_head(settings.database_url)
    with sqlite3.connect(settings.database_path) as conn:
        count = conn.execute("SELECT COUNT(*) FROM app_meta WHERE key='instance_id'").fetchone()
    assert count[0] == 1


def test_cors_allows_frontend_origin(client: TestClient) -> None:
    response = client.get("/api/v1/health", headers={"Origin": "http://localhost:3000"})
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    other = client.get("/api/v1/health", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in other.headers
