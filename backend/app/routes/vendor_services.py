from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.dependencies import require_role
from app.auth.ownership import get_active_vendor_id_for_user
from app.database import engine, get_db
from app.schemas.vendor_service import VendorServiceCreate
from app.services.vendor_service_price import VendorServicePrice


router = APIRouter(
    prefix="/api/vendor-services",
    tags=["Vendor Services"]
)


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

    service = VendorServicePrice.create_service(
        session,
        own_vendor_id,
        service_data.carpet_type_id,
        service_data.price_per_sqm,
    )

    return {
        "id": service.id,
        "vendor_id": service.vendor_id,
        "carpet_type_id": service.carpet_type_id,
        "price_per_sqm": float(service.price_per_sqm),
    }
