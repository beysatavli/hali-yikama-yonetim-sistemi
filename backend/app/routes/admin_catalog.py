from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.admin import active_admin
from app.database import get_db
from app.models.carpet_type import CarpetType
from app.models.extra_service import ExtraService
from app.models.location import City, District
from app.models.stain_type import StainType
from app.repositories.search import MAX_ORDER_ID, contains_turkish
from app.routes.audit_request import AuditRequestId
from app.schemas.admin_catalog import CatalogCreate, CatalogEdit, CatalogPage, CatalogRead, CityCreate, CityRead, DistrictRead, LocationName
from app.schemas.vendor_pricing import PricingKind
from app.services.admin_audit_service import record_admin_action


router = APIRouter(prefix="/api/admin", tags=["Admin Catalog"])
Db = Annotated[Session, Depends(get_db)]
Admin = Annotated[int, Depends(active_admin)]
ResourceId = Annotated[int, Path(gt=0, le=MAX_ORDER_ID)]
CATALOGS = {"carpets": CarpetType, "stains": StainType, "extras": ExtraService}


def _catalog_fields(kind: PricingKind, data: CatalogEdit):
    fields = data.model_dump()
    if fields["requires_description"] is None:
        fields.pop("requires_description")
    elif kind != "stains":
        raise HTTPException(422, detail="Açıklama zorunluluğu yalnızca leke türlerinde ayarlanabilir.")
    return fields


def _get_for_update(session: Session, model, resource_id: int):
    row = session.get(model, resource_id, with_for_update=True)
    if row is None:
        raise HTTPException(404, detail="Katalog kaydı bulunamadı.")
    return row


def _save_catalog(session: Session, actor: int, request_id: AuditRequestId, row, fields=None):
    if fields is None:
        session.add(row)
        action = "catalog_record_created"
        changes = []
    else:
        changes = sorted(name for name, value in fields.items() if getattr(row, name) != value)
        for name in changes:
            setattr(row, name, fields[name])
        action = "catalog_record_updated"
    try:
        session.flush()
        if fields is None or changes:
            record_admin_action(
                session, actor_id=actor, action_type=action, resource_type=row.__tablename__, resource_id=row.id,
                summary="Yönetici katalog kaydını kaydetti.", details={"changed_fields": changes}, request_id=request_id,
            )
        session.commit()
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(409, detail="Katalog kaydı mevcut bir kayıtla çakışıyor.") from error
    return row


@router.get("/catalog/{kind}", response_model=CatalogPage)
def list_catalog(
    kind: PricingKind, response: Response, _: Admin, session: Db,
    q: Annotated[str | None, Query(max_length=100, pattern=r"^[^\x00]*$")] = None,
    is_active: bool | None = None,
    offset: Annotated[int, Query(ge=0, le=MAX_ORDER_ID)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
):
    model = CATALOGS[kind]
    statement = select(model)
    if q and (query := q.strip()):
        statement = statement.where(or_(contains_turkish(model.name, query), contains_turkish(model.code, query)))
    if is_active is not None:
        statement = statement.where(model.is_active == is_active)
    rows = session.scalars(statement.order_by(model.name, model.id).offset(offset).limit(limit + 1)).all()
    response.headers["Cache-Control"] = "private, no-store"
    return CatalogPage(items=rows[:limit], has_more=len(rows) > limit)


@router.post("/catalog/{kind}", response_model=CatalogRead, status_code=201)
def create_catalog_record(kind: PricingKind, data: CatalogCreate, actor: Admin, session: Db, request_id: AuditRequestId):
    row = CATALOGS[kind](**_catalog_fields(kind, data))
    return _save_catalog(session, actor, request_id, row)


@router.put("/catalog/{kind}/{record_id}", response_model=CatalogRead)
def update_catalog_record(
    kind: PricingKind, record_id: ResourceId, data: CatalogEdit, actor: Admin, session: Db, request_id: AuditRequestId,
):
    fields = _catalog_fields(kind, data)
    row = _get_for_update(session, CATALOGS[kind], record_id)
    return _save_catalog(session, actor, request_id, row, fields)


@router.post("/locations/cities", response_model=CityRead, status_code=201)
def create_city(data: CityCreate, actor: Admin, session: Db, request_id: AuditRequestId):
    return _save_catalog(session, actor, request_id, City(**data.model_dump()))


@router.put("/locations/cities/{city_id}", response_model=CityRead)
def rename_city(city_id: ResourceId, data: LocationName, actor: Admin, session: Db, request_id: AuditRequestId):
    return _save_catalog(session, actor, request_id, _get_for_update(session, City, city_id), data.model_dump())


@router.post("/locations/cities/{city_id}/districts", response_model=DistrictRead, status_code=201)
def create_district(city_id: ResourceId, data: LocationName, actor: Admin, session: Db, request_id: AuditRequestId):
    if session.get(City, city_id) is None:
        raise HTTPException(404, detail="İl bulunamadı.")
    return _save_catalog(session, actor, request_id, District(city_id=city_id, name=data.name))


@router.put("/locations/districts/{district_id}", response_model=DistrictRead)
def rename_district(district_id: ResourceId, data: LocationName, actor: Admin, session: Db, request_id: AuditRequestId):
    return _save_catalog(session, actor, request_id, _get_for_update(session, District, district_id), data.model_dump())
