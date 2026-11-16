from contextlib import contextmanager

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user_id
from app.database import get_db
from app.routes.vendor_resource_errors import vendor_resource_errors
from app.schemas.vendor_discovery import ServiceAreaPatch, ServiceAreaPut
from app.services.vendor_discovery_service import ServiceAreaService


router = APIRouter(prefix="/api/vendor-service-areas", tags=["Vendor Service Areas"])


@contextmanager
def service_area_errors(session):
    # Alan/ücret çakışmaları için bu kaynağa özgü hata ver.
    with vendor_resource_errors(session):
        try:
            yield
        except IntegrityError as error:
            session.rollback()
            raise HTTPException(status_code=409, detail="Hizmet bölgesi mevcut kayıtlarla çakışıyor.") from error


@router.get("/vendor/{vendor_id}")
def list_service_areas(vendor_id: int, offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=200),
                       user_id: int = Depends(get_current_user_id), session: Session = Depends(get_db)):
    with service_area_errors(session):
        return ServiceAreaService.list_areas(session, vendor_id, user_id=user_id, offset=offset, limit=limit)


@router.put("/vendor/{vendor_id}/district/{district_id}")
def put_service_area(vendor_id: int, district_id: int, data: ServiceAreaPut,
                     user_id: int = Depends(get_current_user_id), session: Session = Depends(get_db)):
    with service_area_errors(session):
        return ServiceAreaService.put_area(session, user_id, vendor_id, district_id, data.model_dump())


@router.patch("/{area_id}")
def patch_service_area(area_id: int, data: ServiceAreaPatch,
                       user_id: int = Depends(get_current_user_id), session: Session = Depends(get_db)):
    with service_area_errors(session):
        return ServiceAreaService.patch_area(session, user_id, area_id, data.model_dump(exclude_unset=True))
