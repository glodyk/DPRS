from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Response, status

from app import __version__
from app.api.deps import AuditKeyDep, DatabaseDep, SettingsDep, WriterDep
from app.core.config import API_VERSION, SERVICE_NAME
from app.schemas.system import HealthComponents, HealthResponse, HealthState
from app.services.system import check_audit_key, check_database, detect_tesseract

router = APIRouter(tags=["system"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Service health",
    responses={503: {"model": HealthResponse, "description": "A required component failed"}},
)
def health(
    db: DatabaseDep,
    writer: WriterDep,
    settings: SettingsDep,
    audit_key_service: AuditKeyDep,
    response: Response,
) -> HealthResponse:
    database = check_database(db, writer)
    tesseract = detect_tesseract(settings.tesseract_cmd, settings.ocr_lang)
    audit_key = check_audit_key(audit_key_service)

    overall: HealthState = "ok"
    if database.status == "error":
        overall = "error"
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    elif tesseract.status != "ok" or audit_key.status != "ok":
        overall = "degraded"

    return HealthResponse(
        status=overall,
        service=SERVICE_NAME,
        version=__version__,
        api_version=API_VERSION,
        time=datetime.now().astimezone().isoformat(timespec="seconds"),
        components=HealthComponents(database=database, tesseract=tesseract, audit_key=audit_key),
    )
