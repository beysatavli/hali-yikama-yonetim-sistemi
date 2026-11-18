from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.auth.dependencies import require_role
from app.auth.ownership import get_active_vendor_id_for_user
from app.database import engine, get_db
from app.schemas.vendor_service import VendorServiceCreate, VendorServiceStatusUpdate
from app.services.vendor_service_price import VendorServicePrice
from app.services.vendor_pricing_service import PricingConflict, VendorPricingService


router = APIRouter(
    prefix="/api/vendor-services",
    tags=["Vendor Services"]
)


# Yönetim listesi pasif kayıtları da içerir; yalnızca yetkili firma erişebilir.
@router.get("/manage/{vendor_id}")
def get_managed_vendor_services(
    vendor_id: int,
    user: dict = Depends(require_role("vendor")),
    session: Session = Depends(get_db),
):
    own_vendor_id = get_active_vendor_id_for_user(
        session, user["user_id"], vendor_id=vendor_id
    )
    services = VendorServicePrice.get_services_by_vendor(
        session, own_vendor_id, include_inactive=True
    )
    return [
        {
            "id": service.id,
            "vendor_id": service.vendor_id,
            "carpet_type_id": service.carpet_type_id,
            "price_per_sqm": float(service.price_per_sqm),
            "is_active": service.is_active,
        }
        for service in services
    ]


# Fiyat listesi müşteriler tarafından görülebilmeli: GET herkese açık.
@router.get("/{vendor_id}")
def get_vendor_services(vendor_id: int):
    with Session(engine) as session:
        services = VendorServicePrice.get_services_by_vendor(
            session,
            vendor_id
        )

        return [
            {
                "id": service.id,
                "vendor_id": service.vendor_id,
                "carpet_type_id": service.carpet_type_id,
                "price_per_sqm": float(service.price_per_sqm),
            }
            for service in services
        ]


# Fiyat ekleme yalnızca firmanın kendisi tarafından, kendi firması için yapılabilir.
@router.post("/")
def create_vendor_service(
    service_data: VendorServiceCreate,
    user: dict = Depends(require_role("vendor")),
    session: Session = Depends(get_db),
):
    own_vendor_id = get_active_vendor_id_for_user(
        session, user["user_id"], vendor_id=service_data.vendor_id
    )

    if service_data.vendor_id != own_vendor_id:
        raise HTTPException(
            status_code=403,
            detail="Bu firma için işlem yapma yetkiniz yok.",
        )

    try:
        service = VendorServicePrice.create_service(
            session,
            own_vendor_id,
            service_data.carpet_type_id,
            service_data.price_per_sqm,
        )
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(409, "Bu halı türü için fiyat zaten var veya tür geçersiz. Mevcut kaydı düzenleyin/aktifleştirin.") from error


    return {
        "id": service.id,
        "vendor_id": service.vendor_id,
        "carpet_type_id": service.carpet_type_id,
        "price_per_sqm": float(service.price_per_sqm),
    }
@router.patch("/{service_id}")
def update_vendor_service(
    service_id: int,
    price_per_sqm: float,
    user: dict = Depends(require_role("vendor")),
    session: Session = Depends(get_db),
):
    if price_per_sqm <= 0:
        raise HTTPException(
            status_code=422,
            detail="Fiyat sıfırdan büyük olmalı."
        )

    service = VendorServicePrice.get_service_by_id(
        session, service_id
    )

    if service is None:
        raise HTTPException(
            status_code=404,
            detail="Fiyat kaydı bulunamadı."
        )

    own_vendor_id = get_active_vendor_id_for_user(
        session,
        user["user_id"],
        vendor_id=service.vendor_id
    )

    if service.vendor_id != own_vendor_id:
        raise HTTPException(
            status_code=403,
            detail="Bu fiyatı güncelleme yetkiniz yok."
        )

    updated_service = VendorServicePrice.update_service(
        session,
        service_id,
        own_vendor_id,
        price_per_sqm
    )

    return {
        "id": updated_service.id,
        "vendor_id": updated_service.vendor_id,
        "carpet_type_id": updated_service.carpet_type_id,
        "price_per_sqm": float(updated_service.price_per_sqm),
    }

@router.patch("/{service_id}/status")
def update_vendor_service_status(
    service_id: int,
    status_data: VendorServiceStatusUpdate,
    user: dict = Depends(require_role("vendor")),
    session: Session = Depends(get_db),
):
    service = VendorServicePrice.get_service_by_id(session, service_id)
    if service is None:
        raise HTTPException(status_code=404, detail="Fiyat kaydı bulunamadı.")

    own_vendor_id = get_active_vendor_id_for_user(
        session, user["user_id"], vendor_id=service.vendor_id
    )
    updated_service = VendorServicePrice.update_status(
        session, service_id, own_vendor_id, status_data.is_active
    )
    if updated_service is None:
        raise HTTPException(status_code=404, detail="Fiyat kaydı bulunamadı.")
    return {
        "id": updated_service.id,
        "vendor_id": updated_service.vendor_id,
        "carpet_type_id": updated_service.carpet_type_id,
        "price_per_sqm": float(updated_service.price_per_sqm),
        "is_active": updated_service.is_active,
    }


@router.delete("/{service_id}", status_code=204)
def delete_vendor_service(
    service_id: int,
    user: dict = Depends(require_role("vendor")),
    session: Session = Depends(get_db),
):
    service = VendorServicePrice.get_service_by_id(session, service_id)
    if service is None:
        raise HTTPException(404, "Fiyat kaydı bulunamadı.")
    get_active_vendor_id_for_user(session, user["user_id"], vendor_id=service.vendor_id)
    try:
        VendorPricingService.delete(session, service)
    except PricingConflict as error:
        raise HTTPException(409, str(error)) from error
    return Response(status_code=204)
