from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from sqlalchemy import select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.auth.admin import active_admin
from app.database import get_db
from app.models.system_parameter import SystemParameter
from app.routes.private_uploads import PRIVATE_HEADERS
from app.schemas.system_parameter import (
    PARAMETER_KEY_PATTERN, SystemParameterPage, SystemParameterQuery, SystemParameterRead, SystemParameterWrite,
)


router = APIRouter(
    prefix="/api/admin/system-parameters", tags=["Sistem Parametreleri"], dependencies=[Depends(active_admin)],
)
Db = Annotated[Session, Depends(get_db)]
ParameterKey = Annotated[str, Path(pattern=PARAMETER_KEY_PATTERN)]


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
                  admin: Annotated[int, Depends(active_admin)]):
    values = body.model_dump()
    statement = insert(SystemParameter).values(parameter_key=parameter_key, updated_by=admin, **values)
    columns = SystemParameter.__table__.c
    # An identical retry leaves the last editor, timestamp and SQL audit history untouched.
    statement = statement.on_conflict_do_update(
        index_elements=[columns.parameter_key],
        set_={name: statement.excluded[name] for name in (*values, "updated_by")},
        where=tuple_(*(columns[name] for name in values)).is_distinct_from(
            tuple_(*(statement.excluded[name] for name in values)),
        ),
    ).returning(SystemParameter)
    row = db.scalar(statement)
    if row is None:
        row = db.scalar(select(SystemParameter).where(SystemParameter.parameter_key == parameter_key))
    db.commit()
    response.headers.update(PRIVATE_HEADERS)
    return row
