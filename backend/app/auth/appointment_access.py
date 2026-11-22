from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.vendor_access import has_vendor_role
from app.models.order import Order
from app.models.user import User
from app.models.vendor import Vendor


APPOINTMENT_MANAGER_ROLES = {"vendor_owner", "vendor_manager", "operations_staff"}


def require_active_user(session: Session, user_id: int, *, lock: bool = False) -> User:
    query = select(User).where(
        User.id == user_id, User.is_active.is_(True), User.deleted_at.is_(None)
    )
    user = session.scalar(query.with_for_update() if lock else query)
    if user is None:
        raise PermissionError("Aktif kullanıcı hesabı bulunamadı.")
    return user


def require_active_customer(session: Session, user_id: int, *, lock: bool = False) -> User:
    user = require_active_user(session, user_id, lock=lock)
    if not any(role.code == "customer" for role in user.roles):
        raise PermissionError("Bu işlem için müşteri hesabı gereklidir.")
    return user


def require_approved_vendor(session: Session, vendor_id: int) -> Vendor:
    vendor = session.scalar(select(Vendor).where(
        Vendor.id == vendor_id, Vendor.status == "approved", Vendor.deleted_at.is_(None)
    ))
    if vendor is None:
        raise LookupError("Firma bulunamadı veya onaylı değil.")
    return vendor


def order_actor(session: Session, user_id: int, order: Order) -> str:
    """Kimlikten farklı olarak tarafı da doğrula: başka firma çalışanı onaylayamaz."""
    user = require_active_user(session, user_id)
    if order.customer_id == user_id and any(role.code == "customer" for role in user.roles):
        return "customer"
    if has_vendor_role(session, user_id, order.vendor_id, APPOINTMENT_MANAGER_ROLES):
        return "vendor"
    raise LookupError("Sipariş veya randevu bulunamadı.")
