"""Error model: RFC 9457 ``application/problem+json`` responses with stable ``code`` values."""

from __future__ import annotations

import logging
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)

PROBLEM_JSON = "application/problem+json"
_PROBLEM_MEMBERS = frozenset({"type", "title", "status", "code", "detail"})


class DPRSError(Exception):
    """Base class for errors that are safe to show to API clients."""

    status: int = 500
    code: str = "INTERNAL_ERROR"
    title: str = "Internal error"

    def __init__(self, detail: str | None = None, **extra: Any) -> None:
        clash = _PROBLEM_MEMBERS & extra.keys()
        if clash:  # would silently overwrite the RFC 9457 members of the response
            raise ValueError(f"extra fields clash with problem members: {sorted(clash)}")
        super().__init__(detail or self.title)
        self.detail = detail
        self.extra = extra


class NotFoundError(DPRSError):
    status = 404
    code = "NOT_FOUND"
    title = "Resource not found"


class PathOutsideRootError(DPRSError):
    status = 400
    code = "PATH_OUTSIDE_ROOT"
    title = "Path is outside the allowed directory"


class InvalidIdError(DPRSError):
    status = 400
    code = "INVALID_ID"
    title = "Invalid identifier"


# M3 domain errors (M3_SPECIFICATION §7.5) ------------------------------------------------
# Every ``detail`` is a fixed template and every extra field is an ID or a fixed code, so
# no file name, path, patient identifier or raw OS/DuckDB message can reach a client
# (ARCHITECTURE §6.2). Never pass ``str(exc)`` into these classes.

SOURCE_PATH_REASONS = frozenset(
    {"not_found", "not_directory", "not_readable", "not_absolute", "overlaps_existing"}
)
AUDIT_KEY_REASONS = frozenset({"missing", "mismatch"})


class FacilityCodeExistsError(DPRSError):
    status = 409
    code = "FACILITY_CODE_EXISTS"
    title = "Facility code already exists"

    def __init__(self, facility_id: str) -> None:
        super().__init__("A facility with this code already exists", facility_id=facility_id)


class InvalidSubmissionLinkError(DPRSError):
    status = 422
    code = "INVALID_SUBMISSION_LINK"
    title = "Invalid submission link"

    def __init__(self) -> None:
        super().__init__("The submission kind does not match the linked submissions")


class SubmissionClosedError(DPRSError):
    status = 409
    code = "SUBMISSION_CLOSED"
    title = "Submission is closed"

    def __init__(self, submission_id: str) -> None:
        super().__init__(
            "The submission is closed and cannot be changed", submission_id=submission_id
        )


class ProfileRequiredError(DPRSError):
    status = 409
    code = "PROFILE_REQUIRED"
    title = "Reviewer profile required"

    def __init__(self) -> None:
        super().__init__("Select an active reviewer profile first")


class ProfileInactiveError(DPRSError):
    status = 409
    code = "PROFILE_INACTIVE"
    title = "Reviewer profile is inactive"

    def __init__(self, profile_id: str) -> None:
        super().__init__("The reviewer profile is inactive", profile_id=profile_id)


class StaleBasisError(DPRSError):
    status = 409
    code = "STALE_BASIS"
    title = "Decision basis is out of date"

    def __init__(self, current_assignment_id: str | None = None) -> None:
        extra = {"current_assignment_id": current_assignment_id} if current_assignment_id else {}
        super().__init__("The state this action is based on has changed", **extra)


class DecisionInvalidError(DPRSError):
    status = 422
    code = "DECISION_INVALID"
    title = "Invalid decision"

    def __init__(self) -> None:
        super().__init__("The action, target or value is not valid for this target")


class SourcePathInvalidError(DPRSError):
    status = 422
    code = "SOURCE_PATH_INVALID"
    title = "Source folder cannot be used"

    def __init__(self, reason: str) -> None:
        if reason not in SOURCE_PATH_REASONS:
            raise ValueError(f"unknown SOURCE_PATH_INVALID reason {reason!r}")
        super().__init__("Folder cannot be used", reason=reason)


class SourceUnavailableError(DPRSError):
    status = 409
    code = "SOURCE_UNAVAILABLE"
    title = "Source folder is not available"

    def __init__(self, source_id: str) -> None:
        super().__init__("The source folder cannot be accessed", source_id=source_id)


class ScanNotCancellableError(DPRSError):
    status = 409
    code = "SCAN_NOT_CANCELLABLE"
    title = "Scan cannot be cancelled"

    def __init__(self, scan_id: str, scan_status: str) -> None:
        super().__init__("The scan has already finished", scan_id=scan_id, scan_status=scan_status)


class SourceMissingError(DPRSError):
    status = 410
    code = "SOURCE_MISSING"
    title = "Source file is missing"

    def __init__(self, document_id: str) -> None:
        super().__init__("No present location holds this document", document_id=document_id)


class SourceChangedError(DPRSError):
    status = 409
    code = "SOURCE_CHANGED"
    title = "Source file has changed"

    def __init__(self, location_id: str) -> None:
        super().__init__(
            "The file no longer matches the registered content", location_id=location_id
        )


class RangeNotSatisfiableError(DPRSError):
    status = 416
    code = "RANGE_NOT_SATISFIABLE"
    title = "Range not satisfiable"

    def __init__(self) -> None:
        super().__init__("The requested range is outside the file")


class AuditKeyUnavailableError(DPRSError):
    status = 503
    code = "AUDIT_KEY_UNAVAILABLE"
    title = "Audit key is not available"

    def __init__(self, reason: str) -> None:
        if reason not in AUDIT_KEY_REASONS:
            raise ValueError(f"unknown AUDIT_KEY_UNAVAILABLE reason {reason!r}")
        super().__init__("Restore the audit key before making this change", reason=reason)


M3_ERRORS: tuple[type[DPRSError], ...] = (
    FacilityCodeExistsError,
    InvalidSubmissionLinkError,
    SubmissionClosedError,
    ProfileRequiredError,
    ProfileInactiveError,
    StaleBasisError,
    DecisionInvalidError,
    SourcePathInvalidError,
    SourceUnavailableError,
    ScanNotCancellableError,
    SourceMissingError,
    SourceChangedError,
    RangeNotSatisfiableError,
    AuditKeyUnavailableError,
)


def problem(
    status: int, code: str, title: str, detail: str | None = None, **extra: Any
) -> JSONResponse:
    body: dict[str, Any] = {
        "type": f"urn:dprs:problem:{code.lower().replace('_', '-')}",
        "title": title,
        "status": status,
        "code": code,
    }
    if detail:
        body["detail"] = detail
    body.update(extra)
    return JSONResponse(status_code=status, content=body, media_type=PROBLEM_JSON)


_HTTP_CODES = {
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(DPRSError)
    async def _dprs_error(_: Request, exc: DPRSError) -> JSONResponse:
        return problem(exc.status, exc.code, exc.title, exc.detail, **exc.extra)

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = _HTTP_CODES.get(exc.status_code, f"HTTP_{exc.status_code}")
        title = HTTPStatus(exc.status_code).phrase
        detail = exc.detail if isinstance(exc.detail, str) and exc.detail != title else None
        return problem(exc.status_code, code, title, detail)

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [
            {"loc": list(e.get("loc", ())), "msg": e.get("msg", ""), "type": e.get("type", "")}
            for e in exc.errors()
        ]
        return problem(422, "VALIDATION_ERROR", "Request validation failed", errors=errors)

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception) -> JSONResponse:
        # Never leak internals (or document content) to clients; details go to the log.
        logger.exception("Unhandled error: %s", type(exc).__name__)
        return problem(500, "INTERNAL_ERROR", "Internal error")
