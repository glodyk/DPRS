from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request

from app.core.config import Settings
from app.core.storage import Storage
from app.db.connection import Database
from app.db.writer import DatabaseWriter


def get_app_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_database(request: Request) -> Database:
    db: Database = request.app.state.db
    return db


def get_writer(request: Request) -> DatabaseWriter:
    writer: DatabaseWriter = request.app.state.writer
    return writer


def get_storage(request: Request) -> Storage:
    storage: Storage = request.app.state.storage
    return storage


SettingsDep = Annotated[Settings, Depends(get_app_settings)]
DatabaseDep = Annotated[Database, Depends(get_database)]
WriterDep = Annotated[DatabaseWriter, Depends(get_writer)]
StorageDep = Annotated[Storage, Depends(get_storage)]
