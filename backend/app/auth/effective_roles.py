from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.vendor import Vendor
from app.models.vendor_staff import VendorStaff, VendorStaffRole


def effective_user_roles(session: Session, user: User) -> list[str]:
    """Firma görevlerini user_roles'a yazmadan giriş/profil rol görünümüne ekle."""
    roles = list(dict.fromkeys(role.code for role in user.roles))
    membership_roles = session.scalars(
        select(VendorStaffRole.role_code)
        .join(VendorStaff, VendorStaffRole.staff_id == VendorStaff.id)
        .join(Vendor, VendorStaff.vendor_id == Vendor.id)
        .where(
            VendorStaff.user_id == user.id, VendorStaff.is_active.is_(True),
            VendorStaff.joined_at <= func.now(), VendorStaff.left_at.is_(None),
            VendorStaffRole.revoked_at.is_(None), Vendor.status == "approved", Vendor.deleted_at.is_(None),
        ).distinct().order_by(VendorStaffRole.role_code)
    ).all()
    return roles + [code for code in membership_roles if code not in roles]
