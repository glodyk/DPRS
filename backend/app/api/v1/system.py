from __future__ import annotations

from fastapi import APIRouter, status

from app import __version__
from app.api.deps import DatabaseDep, StorageDep, WriterDep
from app.core.config import API_VERSION, DOCUMENT_SCHEMA, SERVICE_NAME
from app.db.snapshot import create_snapshot
from app.schemas.system import SnapshotRequest, SnapshotResponse, SystemInfo
from app.services.system import CAPABILITIES, get_instance_id

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/info", response_model=SystemInfo, summary="Service identity and capabilities")
def system_info(db: DatabaseDep) -> SystemInfo:
    return SystemInfo(
        service=SERVICE_NAME,
        version=__version__,
        api_version=API_VERSION,
        document_schema=DOCUMENT_SCHEMA,
        instance_id=get_instance_id(db),
        capabilities=CAPABILITIES,
    )


@router.post(
    "/snapshots",
    response_model=SnapshotResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a consistent database snapshot for analysis outside DPRS",
)
def create_db_snapshot(
    writer: WriterDep, storage: StorageDep, body: SnapshotRequest | None = None
) -> SnapshotResponse:
    fmt = (body or SnapshotRequest()).format
    # Runs on the writer thread so it is serialized with all writes.
    snapshot_id, files = writer.write(
        lambda cur: create_snapshot(cur, storage.snapshots_dir, fmt),
        transactional=False,
        timeout=600,
    )
    return SnapshotResponse(
        snapshot_id=snapshot_id,
        format=fmt,
        location=f"snapshots/{snapshot_id}",
        files=files,
    )
