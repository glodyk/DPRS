"""M3 error classes: RFC 9457 shape, URN format, fixed templates, no raw text (§7.5)."""

from __future__ import annotations

import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core import errors
from app.core.errors import M3_ERRORS, DPRSError, register_error_handlers

ID = "01900000-0000-7000-8000-000000000001"

EXPECTED = {
    "FACILITY_CODE_EXISTS": (409, {"facility_id": ID}),
    "INVALID_SUBMISSION_LINK": (422, {}),
    "SUBMISSION_CLOSED": (409, {"submission_id": ID}),
    "PROFILE_REQUIRED": (409, {}),
    "PROFILE_INACTIVE": (409, {"profile_id": ID}),
    "STALE_BASIS": (409, {"current_assignment_id": ID}),
    "DECISION_INVALID": (422, {}),
    "SOURCE_PATH_INVALID": (422, {"reason": "overlaps_existing"}),
    "SOURCE_UNAVAILABLE": (409, {"source_id": ID}),
    "SCAN_NOT_CANCELLABLE": (409, {"scan_id": ID, "scan_status": "completed"}),
    "SOURCE_MISSING": (410, {"document_id": ID}),
    "SOURCE_CHANGED": (409, {"location_id": ID}),
    "RANGE_NOT_SATISFIABLE": (416, {}),
    "AUDIT_KEY_UNAVAILABLE": (503, {"reason": "missing"}),
}


def build(cls: type[DPRSError]) -> DPRSError:
    status, extra = EXPECTED[cls.code]
    if cls is errors.ScanNotCancellableError:
        return cls(ID, "completed")
    if cls is errors.SourcePathInvalidError:
        return cls("overlaps_existing")
    if cls is errors.AuditKeyUnavailableError:
        return cls("missing")
    if extra:
        return cls(ID)
    return cls()


def test_every_m3_code_has_a_class() -> None:
    assert {c.code for c in M3_ERRORS} == set(EXPECTED)


@pytest.mark.parametrize("cls", M3_ERRORS, ids=[c.code for c in M3_ERRORS])
def test_problem_json(cls: type[DPRSError]) -> None:
    app = FastAPI()
    register_error_handlers(app)

    @app.get("/boom")
    def boom() -> None:
        raise build(cls)

    response = TestClient(app).get("/boom")
    status, extra = EXPECTED[cls.code]
    body = response.json()
    assert response.status_code == status
    assert response.headers["content-type"] == "application/problem+json"
    assert body["type"] == "urn:dprs:problem:" + cls.code.lower().replace("_", "-")
    assert body["code"] == cls.code and body["status"] == status
    assert isinstance(body["detail"], str) and body["detail"]
    for key, value in extra.items():
        assert body[key] == value


def test_reason_codes_are_closed_lists() -> None:
    with pytest.raises(ValueError):
        errors.SourcePathInvalidError("C:/Users/someone/klaim")
    with pytest.raises(ValueError):
        errors.AuditKeyUnavailableError("deleted")


def test_extras_cannot_overwrite_problem_members() -> None:
    with pytest.raises(ValueError):
        DPRSError("x", status="done")


def test_unhandled_error_hides_os_and_duckdb_text() -> None:
    marker = "SYNTHETIC-MARKER-7c1e/rahasia.pdf"
    app = FastAPI()
    register_error_handlers(app)

    @app.get("/os")
    def os_error() -> None:
        raise FileNotFoundError(2, "No such file", marker)

    response = TestClient(app, raise_server_exceptions=False).get("/os")
    assert response.status_code == 500
    assert marker not in json.dumps(response.json())
    assert response.json()["code"] == "INTERNAL_ERROR"
