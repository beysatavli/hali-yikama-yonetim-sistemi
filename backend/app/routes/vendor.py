
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.dependencies import require_role
from app.database import engine, get_db
from app.schemas.vendor import VendorCreate
from app.services.vendor_service import VendorService


router = APIRouter(
    prefix="/api/vendors",
    tags=["Vendors"]
)


def serialize_vendor(vendor):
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


@router.get("/")
def get_vendors():
    with Session(engine) as session:
        vendors = VendorService.get_all_vendors(session)
        return [serialize_vendor(vendor) for vendor in vendors]


# Not: "/me" yolu, "/{vendor_id}" yolundan ÖNCE tanımlanmalı; aksi halde
# "me" bir vendor_id olarak yorumlanıp 422 döner.
@router.get("/me")
def get_my_vendor(
    user: dict = Depends(require_role("vendor")),
    session: Session = Depends(get_db),
):
    vendor = VendorService.get_vendor_by_user_id(session, user["user_id"])

    if not vendor:
        raise HTTPException(
            status_code=404,
            detail="Firma profili bulunamadı."
        )

    return serialize_vendor(vendor)


@router.get("/{vendor_id}")
def get_vendor(vendor_id: int):
    with Session(engine) as session:
        vendor = VendorService.get_vendor_by_id(session, vendor_id)

        if not vendor:
            raise HTTPException(
                status_code=404,
                detail="Firma bulunamadı."
            )

        return serialize_vendor(vendor)


@router.post("/", status_code=201)
def create_vendor(
    vendor_data: VendorCreate,
    user: dict = Depends(require_role("vendor")),
):
    with Session(engine) as session:
        existing_vendor = VendorService.get_vendor_by_user_id(
            session,
            user["user_id"],
        )

        if existing_vendor:
            raise HTTPException(
                status_code=409,
                detail="Bu kullanıcıya ait bir firma zaten mevcut.",
            )

        vendor = VendorService.create_vendor(
            session,
            user["user_id"],
            vendor_data.company_name,
            vendor_data.address,
            vendor_data.latitude,
            vendor_data.longitude,
        )

        return serialize_vendor(vendor)
