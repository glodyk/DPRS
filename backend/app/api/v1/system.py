from __future__ import annotations

from fastapi import APIRouter

from app import __version__
from app.api.deps import SessionDep
from app.core.config import API_VERSION, DOCUMENT_SCHEMA, SERVICE_NAME
from app.schemas.system import SystemInfo
from app.services.system import CAPABILITIES, get_instance_id

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/info", response_model=SystemInfo, summary="Service identity and capabilities")
def system_info(session: SessionDep) -> SystemInfo:
    return SystemInfo(
        service=SERVICE_NAME,
        version=__version__,
        api_version=API_VERSION,
        document_schema=DOCUMENT_SCHEMA,
        instance_id=get_instance_id(session),
        capabilities=CAPABILITIES,
    )
