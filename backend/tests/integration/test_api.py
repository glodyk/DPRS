import json

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.ids import is_uuid7
from app.db import migrations
from app.main import create_app

LATEST = len(migrations.discover())


def test_health_ok_shape(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] in {"ok", "degraded"}
    assert body["service"] == "dprs"
    assert body["api_version"] == "v1"
    database = body["components"]["database"]
    assert database["status"] == "ok"
    assert database["engine"] == "duckdb"
    assert database["version"] == "2.0.1"
    assert database["schema_version"] == LATEST
    assert database["threads"] == 2
    assert database["writer_running"] is True
    assert "tesseract" in body["components"]
    assert body["components"]["audit_key"] == {
        "status": "ok",
        "detail": None,
        "code": None,
        "active_version": 1,
    }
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


def test_cors_allows_frontend_origin(client: TestClient) -> None:
    response = client.get("/api/v1/health", headers={"Origin": "http://localhost:3000"})
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    other = client.get("/api/v1/health", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in other.headers


def test_snapshot_endpoint_while_running(client: TestClient, settings: Settings) -> None:
    import duckdb

    response = client.post("/api/v1/system/snapshots", json={"format": "duckdb"})
    assert response.status_code == 201
    body = response.json()
    assert body["location"] == f"snapshots/{body['snapshot_id']}"
    snap = settings.data_dir / body["location"] / "dprs-snapshot.duckdb"
    # The live database is locked by the app, but the snapshot opens independently.
    con = duckdb.connect(str(snap), read_only=True)
    try:
        row = con.execute("SELECT value FROM app_meta WHERE key='instance_id'").fetchone()
    finally:
        con.close()
    info = client.get("/api/v1/system/info").json()
    assert row is not None and row[0] == info["instance_id"]


def test_snapshot_endpoint_parquet(client: TestClient, settings: Settings) -> None:
    response = client.post("/api/v1/system/snapshots", json={"format": "parquet"})
    assert response.status_code == 201
    files = response.json()["files"]
    assert "parquet/schema.sql" in files and "manifest.json" in files
    manifest = json.loads(
        (settings.data_dir / response.json()["location"] / "manifest.json").read_text()
    )
    assert manifest["duckdb_version"] == "2.0.1" and manifest["schema_version"] == LATEST
