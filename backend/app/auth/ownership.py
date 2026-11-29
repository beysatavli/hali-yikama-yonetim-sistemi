"""Sahiplik (ownership) yardımcıları.

Rol kontrolü (`require_role`) "kim olduğunu" doğrular; bu yardımcılar ise
"bu kaynak gerçekten bu kullanıcıya mı ait?" sorusunu cevaplar. Başka bir
kullanıcının firmasına/halısına erişim engellenir.
"""

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.vendor_access import has_vendor_role
from app.services.carpet_service import CarpetService
from app.models.vendor import Vendor
from app.models.vendor_staff import VendorStaff, VendorStaffRole
from app.models.user import User


def get_active_vendor_id_for_user(
    session: Session,
    user_id: int,
    vendor_id: int | None = None,
    allowed_roles: set[str] | None = None,
) -> int:
    """Return an approved vendor the user owns or actively serves in an allowed role."""
    roles = allowed_roles or {"vendor_owner", "vendor_manager"}
    if vendor_id is not None:
        if not has_vendor_role(session, user_id, vendor_id, roles):
            raise HTTPException(status_code=403, detail="Bu firma için aktif yetkiniz yok.")
        return vendor_id

    candidate_ids = list_active_vendor_ids_for_user(session, user_id, roles)
    if len(candidate_ids) == 1:
        return next(iter(candidate_ids))
    if len(candidate_ids) > 1:
        raise HTTPException(
            status_code=409,
            detail="İşlem yapılacak firma belirtilmelidir.",
        )
    raise HTTPException(status_code=403, detail="Aktif firma hesabı bulunamadı.")


def list_active_vendor_ids_for_user(session: Session, user_id: int, roles: set[str]) -> set[int]:
    active_user = session.scalar(
        select(User.id).where(
            User.id == user_id,
            User.is_active.is_(True),
            User.deleted_at.is_(None),
        )
    )
    if active_user is None:
        raise HTTPException(status_code=403, detail="Aktif kullanıcı hesabı bulunamadı.")

    candidate_ids = set(
        session.scalars(
            select(Vendor.id).where(
                Vendor.owner_user_id == user_id,
                Vendor.status == "approved",
                Vendor.deleted_at.is_(None),
            )
        ).all()
        if "vendor_owner" in roles
        else []
    )
    candidate_ids.update(
        session.scalars(
            select(VendorStaff.vendor_id)
            .join(VendorStaffRole, VendorStaffRole.staff_id == VendorStaff.id)
            .join(Vendor, Vendor.id == VendorStaff.vendor_id)
            .join(User, User.id == VendorStaff.user_id)
            .where(
                VendorStaff.user_id == user_id,
                VendorStaff.is_active.is_(True),
                VendorStaff.joined_at <= func.now(),
                VendorStaff.left_at.is_(None),
                VendorStaffRole.role_code.in_(roles),
                VendorStaffRole.revoked_at.is_(None),
                User.is_active.is_(True),
                User.deleted_at.is_(None),
                Vendor.status == "approved",
                Vendor.deleted_at.is_(None),
            )
        ).all()
    )
    return candidate_ids


def get_owned_carpet_or_404(session: Session, carpet_id: int, customer_id: int):
    """Halı müşteriye aitse döndürür; yoksa veya başkasınınsa 404 verir."""
    carpet = CarpetService.get_carpet_by_id(session, carpet_id, customer_id)

    if carpet is None:
        raise HTTPException(status_code=404, detail="Halı bulunamadı.")

    return carpet
