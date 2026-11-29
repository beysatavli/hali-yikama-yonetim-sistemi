from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.admin import active_admin
from app.database import get_db
from app.models.system_parameter import SystemParameter
from app.routes.private_uploads import PRIVATE_HEADERS
from app.schemas.system_parameter import (
    PARAMETER_KEY_PATTERN, PlatformSettings, SystemParameterPage, SystemParameterQuery, SystemParameterRead,
    SystemParameterWrite,
)
from app.services.system_parameter_service import get_platform_settings, put_system_parameter, save_platform_settings


router = APIRouter(
    prefix="/api/admin/system-parameters", tags=["Sistem Parametreleri"], dependencies=[Depends(active_admin)],
)
public_router = APIRouter(prefix="/api/platform", tags=["Platform Ayarları"])
Db = Annotated[Session, Depends(get_db)]
ParameterKey = Annotated[str, Path(pattern=PARAMETER_KEY_PATTERN)]
AdminId = Annotated[int, Depends(active_admin)]


@public_router.get("/settings", response_model=PlatformSettings)
def read_platform_settings(response: Response, db: Db):
    response.headers["Cache-Control"] = "no-store"
    return get_platform_settings(db)


@router.patch("/effective/platform", response_model=PlatformSettings)
def patch_platform_settings(body: PlatformSettings, response: Response, db: Db, admin: AdminId):
    if not body.model_fields_set:
        raise HTTPException(422, detail="En az bir ayar gönderin.", headers=PRIVATE_HEADERS)
    save_platform_settings(db, admin, body)
    db.commit()
    response.headers.update(PRIVATE_HEADERS)
    return get_platform_settings(db)


@router.get("", response_model=SystemParameterPage)
def list_parameters(response: Response, db: Db, query: Annotated[SystemParameterQuery, Query()]):
    statement = select(SystemParameter)
    if query.category is not None:
        statement = statement.where(SystemParameter.category == query.category)
    if query.is_active is not None:
        statement = statement.where(SystemParameter.is_active == query.is_active)
    rows = db.scalars(statement.order_by(SystemParameter.parameter_key).offset(query.offset).limit(query.limit + 1)).all()
    response.headers.update(PRIVATE_HEADERS)
    return {"items": rows[:query.limit], "has_more": len(rows) > query.limit}


@router.get("/{parameter_key}", response_model=SystemParameterRead)
def get_parameter(parameter_key: ParameterKey, response: Response, db: Db):
    row = db.scalar(select(SystemParameter).where(SystemParameter.parameter_key == parameter_key))
    if row is None:
        raise HTTPException(404, detail="Sistem parametresi bulunamadı.", headers=PRIVATE_HEADERS)
    response.headers.update(PRIVATE_HEADERS)
    return row


@router.put("/{parameter_key}", response_model=SystemParameterRead)
def put_parameter(parameter_key: ParameterKey, body: SystemParameterWrite, response: Response, db: Db,
                  admin: AdminId):
    try:
        row = put_system_parameter(db, admin, parameter_key, body)
    except ValueError as error:
        raise HTTPException(422, detail=str(error), headers=PRIVATE_HEADERS) from error
    db.commit()
    response.headers.update(PRIVATE_HEADERS)
    return row
