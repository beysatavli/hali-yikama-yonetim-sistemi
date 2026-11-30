from uuid import UUID

from sqlalchemy import String, func, or_, select
from sqlalchemy.orm import Session

from app.auth.effective_roles import active_membership_roles
from app.models.order import Order
from app.models.role import Role, user_roles
from app.models.user import User
from app.models.vendor_staff import VendorStaff, VendorStaffRole
from app.repositories.search import contains_turkish
from app.schemas.admin_user import AdminUserDetail, AdminUserPage, AdminUserRead, AdminUserRole, ManagedAccountRole
from app.services.admin_audit_service import record_admin_action


def _user_summaries():
    order_count = (
        select(func.count()).select_from(Order)
        .where(Order.customer_id == User.id).correlate(User).scalar_subquery()
    )
    return select(User.id, User.full_name, User.email, User.is_active, order_count.label("order_count")).where(
        User.deleted_at.is_(None),
    )


def _roles_by_user(session: Session, user_ids: list[int]) -> dict[int, list[str]]:
    roles: dict[int, list[str]] = {user_id: [] for user_id in user_ids}
    if not roles:
        return roles
    account_roles = (
        select(user_roles.c.user_id, Role.code).join(Role, Role.id == user_roles.c.role_id)
        .where(user_roles.c.user_id.in_(user_ids))
    )
    membership_roles = active_membership_roles().where(VendorStaff.user_id.in_(user_ids))
    for user_id, code in session.execute(account_roles.union(membership_roles).order_by("code")):
        roles[user_id].append(code)
    return roles


def list_admin_users(
    session: Session, *, q: str | None, role: str | None, is_active: bool | None, offset: int, limit: int,
) -> AdminUserPage:
    statement = _user_summaries()
    if q:
        statement = statement.where(or_(
            contains_turkish(User.full_name, q),
            func.lower(User.email, type_=String).contains(q.lower(), autoescape=True),
        ))
    if role:
        membership = active_membership_roles().where(
            VendorStaff.user_id == User.id, VendorStaffRole.role_code == role,
        ).correlate(User)
        statement = statement.where(or_(User.roles.any(Role.code == role), membership.exists()))
    if is_active is not None:
        statement = statement.where(User.is_active.is_(is_active))
    rows = session.execute(statement.order_by(User.id.desc()).offset(offset).limit(limit + 1)).mappings().all()
    page = rows[:limit]
    roles = _roles_by_user(session, [row["id"] for row in page])
    options = session.execute(select(Role.code, Role.name).order_by(Role.id)).mappings()
    return AdminUserPage(
        items=[AdminUserRead(**row, roles=roles[row["id"]]) for row in page],
        role_options=[AdminUserRole.model_validate(option) for option in options],
        offset=offset, limit=limit, has_more=len(rows) > limit,
    )


def get_admin_user(session: Session, user_id: int) -> AdminUserDetail | None:
    statement = _user_summaries().add_columns(User.phone_number, User.created_at).where(User.id == user_id)
    user = session.execute(statement).mappings().one_or_none()
    if user is None:
        return None
    return AdminUserDetail(**user, roles=_roles_by_user(session, [user_id])[user_id])


def change_account_role(
    session: Session, *, user_id: int, admin_id: int, role_code: ManagedAccountRole,
    assigned: bool, reason: str, request_id: UUID,
) -> None:
    if user_id == admin_id:
        raise ValueError("Kendi hesabınızın rolleri bu işlemle değiştirilemez.")
    target = session.scalar(select(User).where(User.id == user_id, User.deleted_at.is_(None)).with_for_update())
    if target is None:
        raise LookupError("Kullanıcı bulunamadı.")
    role = session.scalar(select(Role).where(Role.code == role_code))
    if role is None:
        raise LookupError("Rol bulunamadı.")
    had_role = role in target.roles
    if had_role == assigned:
        return
    if assigned:
        target.roles.append(role)
    else:
        target.roles.remove(role)
    record_admin_action(
        session, actor_id=admin_id, action_type="user_role_assigned" if assigned else "user_role_revoked",
        resource_type="user", resource_id=user_id, summary="Kullanıcı hesap rolü güncellendi.",
        details={"role": role_code, "reason": reason}, request_id=request_id,
    )
    session.commit()
