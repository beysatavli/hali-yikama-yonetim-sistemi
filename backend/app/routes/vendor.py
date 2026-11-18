
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select
from app.models.vendor import Vendor
from app.auth.vendor_access import has_vendor_role

from app.auth.dependencies import get_current_user_id, require_role
from app.auth.ownership import get_active_vendor_id_for_user
from app.database import engine, get_db
from app.schemas.vendor_pricing import MinimumOrderUpdate
from app.schemas.vendor import VendorCreate, VendorReview, VendorUpdate
from app.services.vendor_service import VendorService
from app.repositories.vendor_repository import VendorRepository

router = APIRouter(
    prefix="/api/vendors",
    tags=["Vendors"]
)


def serialize_vendor(vendor):
    return {
        "id": vendor.id,
        "owner_user_id": vendor.owner_user_id,
        "company_name": vendor.company_name,
        "description": vendor.description,
        "phone_number": vendor.phone_number,
        "email": vendor.email,
        "logo_url": vendor.logo_url,
        "minimum_order_amount": float(vendor.minimum_order_amount),
        "estimated_service_days": vendor.estimated_service_days,
        "commission_rate": float(vendor.commission_rate),
        "status": vendor.status,
    }


@router.get("/")
def get_vendors():
    with Session(engine) as session:
        vendors = [
            vendor for vendor in VendorService.get_all_vendors(session)
            if vendor.status == "approved" and vendor.deleted_at is None
        ]
        return [serialize_vendor(vendor) for vendor in vendors]


# Not: "/me" yolu, "/{vendor_id}" yolundan ÖNCE tanımlanmalı; aksi halde
# "me" bir vendor_id olarak yorumlanıp 422 döner.
@router.get("/me")
def get_my_vendor(
    user: dict = Depends(require_role("vendor")),
    session: Session = Depends(get_db),
):
    owned_vendor = VendorService.get_vendor_by_user_id(session, user["user_id"])
    if owned_vendor is not None and owned_vendor.deleted_at is None:
        return serialize_vendor(owned_vendor)

    try:
        vendor_id = get_active_vendor_id_for_user(session, user["user_id"])
    except HTTPException as error:
        if error.status_code == 409:
            raise
        raise HTTPException(status_code=404, detail="Firma profili bulunamadı.") from error
    vendor = VendorService.get_vendor_by_id(session, vendor_id)

    return serialize_vendor(vendor)


@router.get("/accessible")
def get_accessible_vendors(
    user: dict = Depends(require_role("vendor_staff")),
    session: Session = Depends(get_db),
):
    roles = {"vendor_owner", "vendor_manager", "operations_staff", "courier", "quality_control"}
    vendors = session.scalars(select(Vendor).where(
        Vendor.status == "approved", Vendor.deleted_at.is_(None)
    ).order_by(Vendor.id)).all()
    return [serialize_vendor(vendor) for vendor in vendors
            if has_vendor_role(session, user["user_id"], vendor.id, roles)]


def require_active_admin(session: Session, user: dict):
    from app.models.user import User
    admin = session.get(User, user["user_id"])
    if (admin is None or not admin.is_active or admin.deleted_at is not None
            or not any(role.code in {"admin", "super_admin"} for role in admin.roles)):
        raise HTTPException(403, "Aktif yönetici yetkisi gereklidir.")


@router.get("/admin")
def get_admin_vendors(
    user: dict = Depends(require_role("admin")),
    session: Session = Depends(get_db),
):
    require_active_admin(session, user)
    return [serialize_vendor(vendor) for vendor in VendorService.get_all_vendors(session)
            if vendor.deleted_at is None]


@router.get("/{vendor_id}")
def get_vendor(vendor_id: int):
    with Session(engine) as session:
        vendor = VendorService.get_vendor_by_id(session, vendor_id)

        if not vendor or vendor.status != "approved" or vendor.deleted_at is not None:
            raise HTTPException(
                status_code=404,
                detail="Firma bulunamadı."
            )

        return serialize_vendor(vendor)


@router.post("/", status_code=201)
def create_vendor(
    vendor_data: VendorCreate,
    user: dict = Depends(require_role("vendor_owner")),
):
    with Session(engine) as session:
        vendor = VendorService.create_vendor(
            session,
            user["user_id"],
            vendor_data.company_name,
            vendor_data.description,
            vendor_data.phone_number,
            vendor_data.email,
            vendor_data.logo_url,
        )

        return serialize_vendor(vendor)


@router.post("/me/submit")
def submit_vendor_application(
    user: dict = Depends(require_role("vendor_owner")),
    session: Session = Depends(get_db),
):
    try:
        return serialize_vendor(
            VendorService.submit_application(session, user["user_id"])
        )
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error))


@router.patch("/{vendor_id}/review")
def review_vendor_application(
    vendor_id: int,
    review: VendorReview,
    reviewer_id: int = Depends(get_current_user_id),
    admin: dict = Depends(require_role("admin")),
    session: Session = Depends(get_db),
):
    require_active_admin(session, admin)
    try:
        return serialize_vendor(
            VendorService.review_application(
                session, vendor_id, reviewer_id, review.status, review.review_note
            )
        )
    except ValueError as error:
        status_code = 404 if str(error) == "Firma bulunamadı." else 409
        raise HTTPException(status_code=status_code, detail=str(error))
@router.patch("/me")
def update_my_vendor(
    changes: VendorUpdate,
    user: dict = Depends(require_role("vendor")),
    session: Session = Depends(get_db),
):
    vendor = VendorService.get_vendor_by_user_id(
        session, user["user_id"]
    )

    if vendor is None or vendor.deleted_at is not None:
        raise HTTPException(
            status_code=404,
            detail="Firma bulunamadı."
        )

    if vendor.status != "approved":
        raise HTTPException(
            status_code=403,
            detail="Yalnızca onaylı firmalar bilgilerini güncelleyebilir."
        )

    update_data = changes.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(vendor, field, value)

    updated_vendor = VendorRepository.update(session, vendor)
    return serialize_vendor(updated_vendor)

@router.patch("/{vendor_id}/minimum-order")
def update_minimum_order(
    vendor_id: int,
    changes: MinimumOrderUpdate,
    user: dict = Depends(require_role("vendor")),
    session: Session = Depends(get_db),
):
    get_active_vendor_id_for_user(session, user["user_id"], vendor_id=vendor_id)
    vendor = VendorService.get_vendor_by_id(session, vendor_id)
    if vendor is None:
        raise HTTPException(404, "Firma bulunamadı.")
    vendor.minimum_order_amount = changes.minimum_order_amount
    return serialize_vendor(VendorRepository.update(session, vendor))


@router.patch("/{vendor_id}/profile")
def update_vendor_profile(
    vendor_id: int,
    changes: VendorUpdate,
    user: dict = Depends(require_role("vendor")),
    session: Session = Depends(get_db),
):
    get_active_vendor_id_for_user(session, user["user_id"], vendor_id=vendor_id)
    vendor = VendorService.get_vendor_by_id(session, vendor_id)
    for field, value in changes.model_dump(exclude_unset=True).items():
        setattr(vendor, field, value)
    return serialize_vendor(VendorRepository.update(session, vendor))
