from collections.abc import Collection

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.vendor import Vendor
from app.models.vendor_staff import VendorStaff, VendorStaffRole


def has_vendor_role(
    session: Session,
    user_id: int,
    vendor_id: int,
    allowed_roles: Collection[str],
) -> bool:
    """Check active platform user, approved vendor, and owner or active staff role."""
    allowed = set(allowed_roles)
    if not allowed:
        return False

    user = session.scalar(
        select(User.id).where(
            User.id == user_id,
            User.is_active.is_(True),
            User.deleted_at.is_(None),
        )
    )
    if user is None:
        return False

    vendor = session.scalar(
        select(Vendor).where(
            Vendor.id == vendor_id,
            Vendor.status == "approved",
            Vendor.deleted_at.is_(None),
        )
    )
    if vendor is None:
        return False

    if vendor.owner_user_id == user_id and "vendor_owner" in allowed:
        return True

    membership_id = session.scalar(
        select(VendorStaffRole.id)
        .join(VendorStaff, VendorStaffRole.staff_id == VendorStaff.id)
        .where(
            VendorStaff.vendor_id == vendor_id,
            VendorStaff.user_id == user_id,
            VendorStaff.is_active.is_(True),
            VendorStaff.joined_at <= func.now(),
            VendorStaff.left_at.is_(None),
            VendorStaffRole.role_code.in_(allowed),
            VendorStaffRole.revoked_at.is_(None),
        )
        .limit(1)
    )
    return membership_id is not None


def require_vendor_role(
    session: Session,
    user_id: int,
    vendor_id: int,
    allowed_roles: Collection[str],
) -> None:
    if not has_vendor_role(session, user_id, vendor_id, allowed_roles):
        raise PermissionError("Bu firma için aktif göreviniz bu işleme yetmiyor.")
