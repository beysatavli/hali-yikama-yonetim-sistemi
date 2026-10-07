from fastapi import APIRouter
from sqlalchemy.orm import Session

from app.database import engine
from app.schemas.vendor_service import VendorServiceCreate
from app.services.vendor_service_price import VendorServicePrice


router = APIRouter(
    prefix="/api/vendor-services",
    tags=["Vendor Services"]
)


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
                "fabric_type": service.fabric_type,
                "price_per_sqm": float(service.price_per_sqm),
            }
            for service in services
        ]


@router.post("/")
def create_vendor_service(
    service_data: VendorServiceCreate
):
    with Session(engine) as session:
        service = VendorServicePrice.create_service(
            session,
            service_data.vendor_id,
            service_data.fabric_type,
            service_data.price_per_sqm,
        )

        return {
            "id": service.id,
            "vendor_id": service.vendor_id,
            "fabric_type": service.fabric_type,
            "price_per_sqm": float(service.price_per_sqm),
        }