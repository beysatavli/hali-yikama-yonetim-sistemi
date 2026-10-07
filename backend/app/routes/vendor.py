from fastapi import APIRouter
from sqlalchemy.orm import Session

from app.database import engine
from app.schemas.vendor import VendorCreate
from app.services.vendor_service import VendorService


router = APIRouter(
    prefix="/api/vendors",
    tags=["Vendors"]
)


@router.get("/")
def get_vendors():
    with Session(engine) as session:
        vendors = VendorService.get_all_vendors(session)

        return [
            {
                "id": vendor.id,
                "user_id": vendor.user_id,
                "company_name": vendor.company_name,
                "address": vendor.address,
                "latitude": float(vendor.latitude),
                "longitude": float(vendor.longitude),
                "rating": float(vendor.rating),
                "is_active": vendor.is_active,
            }
            for vendor in vendors
        ]


@router.get("/{vendor_id}")
def get_vendor(vendor_id: int):
    with Session(engine) as session:
        vendor = VendorService.get_vendor_by_id(
            session,
            vendor_id
        )

        if not vendor:
            return {
                "message": "Firma bulunamadı."
            }

        return {
            "id": vendor.id,
            "user_id": vendor.user_id,
            "company_name": vendor.company_name,
            "address": vendor.address,
            "latitude": float(vendor.latitude),
            "longitude": float(vendor.longitude),
            "rating": float(vendor.rating),
            "is_active": vendor.is_active,
        }


@router.post("/")
def create_vendor(vendor_data: VendorCreate):
    with Session(engine) as session:
        vendor = VendorService.create_vendor(
            session,
            vendor_data.user_id,
            vendor_data.company_name,
            vendor_data.address,
            vendor_data.latitude,
            vendor_data.longitude,
        )

        return {
            "id": vendor.id,
            "user_id": vendor.user_id,
            "company_name": vendor.company_name,
            "address": vendor.address,
            "latitude": float(vendor.latitude),
            "longitude": float(vendor.longitude),
            "rating": float(vendor.rating),
            "is_active": vendor.is_active,
        }