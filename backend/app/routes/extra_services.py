
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.extra_service import ExtraServiceCreate
from app.services.extra_service_service import ExtraServiceService

router = APIRouter(
    prefix="/api/extra-services",
    tags=["Extra Services"]
)

class ExtraServiceCalculateRequest(BaseModel):
    carpet_count: int = Field(default=0, ge=0)
    total_sqm: float = Field(default=0, ge=0)
    stain_count: int = Field(default=0, ge=0)



@router.post("/{service_id}/calculate-price")
def calculate_extra_service_price(
    service_id: int,
    request: ExtraServiceCalculateRequest,
    session: Session = Depends(get_db)
):
    try:
        service = ExtraServiceService.get_service_by_id(
            session,
            service_id
        )

        amount = ExtraServiceService.calculate_price(
            service=service,
            carpet_count=request.carpet_count,
            total_sqm=request.total_sqm,
            stain_count=request.stain_count
        )

        return {
            "service_id": service.id,
            "service_name": service.name,
            "pricing_type": service.pricing_type,
            "unit_price": float(service.price),
            "calculated_price": amount
        }

    except ValueError as error:
        raise HTTPException(
            status_code=404 if str(error) == "Ek hizmet bulunamadı." else 422,
            detail=str(error)
        )



@router.get("/vendor/{vendor_id}")
def get_vendor_extra_services(
    vendor_id: int,
    session: Session = Depends(get_db)
):
    return ExtraServiceService.get_vendor_services(
        session,
        vendor_id
    )


@router.get("/{service_id}")
def get_extra_service(
    service_id: int,
    session: Session = Depends(get_db)
):
    try:
        return ExtraServiceService.get_service_by_id(
            session,
            service_id
        )
    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        )


@router.post("/", status_code=201)
def create_extra_service(
    service_data: ExtraServiceCreate,
    session: Session = Depends(get_db)
):
    try:
        return ExtraServiceService.create_service(
            session,
            service_data.model_dump()
        )
    except Exception:
        session.rollback()
        raise HTTPException(
            status_code=500,
            detail="Ek hizmet oluşturulurken bir hata oluştu."
        )

    
@router.patch("/{service_id}/active")
def update_extra_service_status(
    service_id: int,
    is_active: bool,
    session: Session = Depends(get_db)
):
    try:
        return ExtraServiceService.set_active_status(
            session,
            service_id,
            is_active
        )
    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        )

