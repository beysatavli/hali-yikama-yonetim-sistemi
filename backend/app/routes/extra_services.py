from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.dependencies import require_role
from app.auth.ownership import get_active_vendor_id_for_user
from app.database import get_db
from app.schemas.extra_service import ExtraServicePriceCreate
from app.services.extra_service_service import ExtraServiceService


router = APIRouter(prefix="/api/extra-services", tags=["Extra Services"])


class ExtraServiceCalculateRequest(BaseModel):
    carpet_count: int = Field(default=0, ge=0)
    total_sqm: float = Field(default=0, ge=0, allow_inf_nan=False)
    stain_count: int = Field(default=0, ge=0)


def serialize_price(price, service):
    return {
        "price_id": price.id,
        "vendor_id": price.vendor_id,
        "extra_service_id": service.id,
        "code": service.code,
        "name": service.name,
        "pricing_unit": price.pricing_unit,
        "unit_price": float(price.unit_price),
        "is_active": price.is_active,
    }


@router.get("/")
def get_extra_service_catalog(session: Session = Depends(get_db)):
    return [
        {"id": service.id, "code": service.code, "name": service.name, "description": service.description}
        for service in ExtraServiceService.get_catalog(session)
    ]


@router.get("/vendor/{vendor_id}")
def get_vendor_extra_services(vendor_id: int, session: Session = Depends(get_db)):
    return [
        serialize_price(price, service)
        for price, service in ExtraServiceService.get_vendor_services(session, vendor_id)
    ]


@router.get("/{service_id}")
def get_extra_service(service_id: int, session: Session = Depends(get_db)):
    services = ExtraServiceService.get_catalog(session)
    service = next((item for item in services if item.id == service_id), None)
    if service is None:
        raise HTTPException(status_code=404, detail="Ek hizmet bulunamadı.")
    return {"id": service.id, "code": service.code, "name": service.name, "description": service.description}


@router.post("/", status_code=201)
def create_vendor_extra_service_price(
    service_data: ExtraServicePriceCreate,
    user: dict = Depends(require_role("vendor")),
    session: Session = Depends(get_db),
):
    own_vendor_id = get_active_vendor_id_for_user(
        session, user["user_id"], vendor_id=service_data.vendor_id
    )
    if service_data.vendor_id != own_vendor_id:
        raise HTTPException(status_code=403, detail="Bu firma için işlem yapma yetkiniz yok.")
    try:
        price = ExtraServiceService.create_price(session, service_data.model_dump())
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except Exception:
        session.rollback()
        raise HTTPException(status_code=409, detail="Ek hizmet fiyatı kaydedilemedi.")
    service = next(item for item in ExtraServiceService.get_catalog(session) if item.id == price.extra_service_id)
    return serialize_price(price, service)


@router.post("/{price_id}/calculate-price")
def calculate_extra_service_price(
    price_id: int,
    request: ExtraServiceCalculateRequest,
    session: Session = Depends(get_db),
):
    try:
        price = ExtraServiceService.get_price_by_id(session, price_id)
        amount = ExtraServiceService.calculate_price(
            price, request.carpet_count, request.total_sqm, request.stain_count
        )
        return {
            "price_id": price.id,
            "pricing_unit": price.pricing_unit,
            "unit_price": float(price.unit_price),
            "calculated_price": amount,
        }
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))


@router.patch("/{price_id}/active")
def update_extra_service_price_status(
    price_id: int,
    is_active: bool,
    user: dict = Depends(require_role("vendor")),
    session: Session = Depends(get_db),
):
    try:
        price = ExtraServiceService.get_price_by_id(session, price_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))
    try:
        own_vendor_id = get_active_vendor_id_for_user(
            session, user["user_id"], vendor_id=price.vendor_id
        )
    except HTTPException as error:
        if error.status_code == 403:
            raise HTTPException(status_code=404, detail="Ek hizmet tarifesi bulunamadı.") from error
        raise
    if price.vendor_id != own_vendor_id:
        raise HTTPException(status_code=404, detail="Ek hizmet tarifesi bulunamadı.")
    price = ExtraServiceService.set_active_status(session, price_id, is_active)
    service = next(item for item in ExtraServiceService.get_catalog(session) if item.id == price.extra_service_id)
    return serialize_price(price, service)
