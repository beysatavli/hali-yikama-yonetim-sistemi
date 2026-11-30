from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.dependencies import require_role
from app.database import get_db
from app.models.user import User


def active_admin(
    user: dict = Depends(require_role("admin")),
    session: Session = Depends(get_db),
) -> int:
    admin = session.get(User, user["user_id"])
    if (admin is None or not admin.is_active or admin.deleted_at is not None
            or not any(role.code in {"admin", "super_admin"} for role in admin.roles)):
        raise HTTPException(403, detail="Aktif yönetici yetkisi gereklidir.")
    return admin.id


def active_super_admin(admin_id: int = Depends(active_admin), session: Session = Depends(get_db)) -> int:
    if not any(role.code == "super_admin" for role in session.get(User, admin_id).roles):
        raise HTTPException(403, detail="Bu işlem için üst yönetici yetkisi gereklidir.")
    return admin_id
