from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.vendor_resources import STAFF_MANAGERS, resource_vendor
from app.models.transport_task import TransportTask
from app.models.user import User
from app.models.vendor_staff import VendorStaff, VendorStaffRole
from app.services.subscription_usage_service import require_staff_capacity


class VendorStaffService:
    @staticmethod
    def _active_user(session: Session, user_id: int) -> User:
        user = session.scalar(select(User).where(
            User.id == user_id, User.is_active.is_(True), User.deleted_at.is_(None)
        ))
        if user is None:
            raise ValueError("Aktif kullanıcı bulunamadı.")
        return user

    @staticmethod
    def _read_rows(session: Session, members: list[VendorStaff]):
        if not members:
            return []
        names = dict(session.execute(select(User.id, User.full_name).where(User.id.in_({s.user_id for s in members}))).all())
        roles = session.scalars(select(VendorStaffRole).where(
            VendorStaffRole.staff_id.in_({s.id for s in members})
        ).order_by(VendorStaffRole.id).execution_options(populate_existing=True)).all()
        grouped = {}
        for role in roles:
            grouped.setdefault(role.staff_id, []).append(role)
        return [{
            "id": staff.id, "vendor_id": staff.vendor_id, "user_id": staff.user_id,
            "full_name": names[staff.user_id], "is_active": staff.is_active,
            "joined_at": staff.joined_at, "left_at": staff.left_at, "roles": grouped.get(staff.id, []),
        } for staff in members]

    @staticmethod
    def _editable(session: Session, user_id: int, staff_id: int):
        vendor_id = session.scalar(select(VendorStaff.vendor_id).where(VendorStaff.id == staff_id))
        if vendor_id is None:
            raise LookupError("Personel üyeliği bulunamadı.")
        # Yönetici rolünün eşzamanlı kaldırılması da aynı firma kilidinde sıraya girer.
        vendor = resource_vendor(session, user_id, vendor_id, STAFF_MANAGERS, lock=True)
        staff = session.scalar(select(VendorStaff).where(VendorStaff.id == staff_id)
                               .execution_options(populate_existing=True).with_for_update())
        if staff.user_id == vendor.owner_user_id:
            raise PermissionError("Firma sahibinin yetkisi personel API'sinden değiştirilemez.")
        is_owner = user_id == vendor.owner_user_id
        if not is_owner:
            manager = session.scalar(select(VendorStaffRole.id).where(
                VendorStaffRole.staff_id == staff.id, VendorStaffRole.role_code == "vendor_manager",
                VendorStaffRole.revoked_at.is_(None),
            ).limit(1))
            if staff.user_id == user_id or manager is not None:
                raise PermissionError("Yönetici kendi üyeliğine veya başka yöneticiye müdahale edemez.")
        return staff, is_owner

    @staticmethod
    def _require_free(session: Session, staff_id: int):
        # Görev satırı kilitlenmez: atama/başlatma personel kilidini beklerken
        # ters kilit sırası oluşmasın. Personel kilidinden sonra güncel durum okunur.
        busy = session.scalar(select(TransportTask.id).where(
            TransportTask.staff_id == staff_id, TransportTask.status.in_({"assigned", "in_progress"})
        ).limit(1))
        if busy is not None:
            raise ValueError("Personelin açık taşıma görevi var; önce görevi tamamlayın veya yeniden atayın.")

    @staticmethod
    def _require_active(session: Session, staff: VendorStaff):
        joined = staff.joined_at
        if joined.tzinfo is None:
            joined = joined.replace(tzinfo=timezone.utc)
        if not staff.is_active or staff.left_at is not None or joined > datetime.now(timezone.utc):
            raise ValueError("Görev atamak için personel üyeliği aktif olmalıdır.")
        VendorStaffService._active_user(session, staff.user_id)

    @staticmethod
    def add_member(session: Session, user_id: int, vendor_id: int, data: dict):
        vendor = resource_vendor(session, user_id, vendor_id, STAFF_MANAGERS, lock=True)
        if data["user_id"] == vendor.owner_user_id:
            raise PermissionError("Firma sahibi zaten yetkilidir; sahiplik personel API'sinden atanamaz.")
        if "vendor_manager" in data["roles"] and user_id != vendor.owner_user_id:
            raise PermissionError("Yönetici görevini yalnızca firma sahibi atayabilir.")
        VendorStaffService._active_user(session, data["user_id"])
        if session.scalar(select(VendorStaff.id).where(
            VendorStaff.vendor_id == vendor_id, VendorStaff.user_id == data["user_id"]
        )) is not None:
            raise ValueError("Bu kullanıcının firmada üyelik kaydı zaten var.")
        require_staff_capacity(session, vendor_id)
        staff = VendorStaff(vendor_id=vendor_id, user_id=data["user_id"])
        session.add(staff)
        session.flush()
        session.add_all([VendorStaffRole(staff_id=staff.id, role_code=code, assigned_by=user_id) for code in data["roles"]])
        session.commit()
        session.refresh(staff)
        return VendorStaffService._read_rows(session, [staff])[0]

    @staticmethod
    def list_members(session: Session, user_id: int, vendor_id: int, *, active_only=False, offset=0, limit=100):
        resource_vendor(session, user_id, vendor_id, STAFF_MANAGERS)
        query = select(VendorStaff).where(VendorStaff.vendor_id == vendor_id)
        if active_only:
            query = query.where(VendorStaff.is_active.is_(True), VendorStaff.left_at.is_(None), VendorStaff.joined_at <= func.now())
        members = session.scalars(query.order_by(VendorStaff.id).offset(offset).limit(limit)).all()
        return VendorStaffService._read_rows(session, members)

    @staticmethod
    def own_memberships(session: Session, user_id: int, *, offset=0, limit=100):
        try:
            VendorStaffService._active_user(session, user_id)
        except ValueError as error:
            raise PermissionError("Aktif kullanıcı hesabı bulunamadı.") from error
        members = session.scalars(select(VendorStaff).where(VendorStaff.user_id == user_id)
                                  .order_by(VendorStaff.id).offset(offset).limit(limit)).all()
        return VendorStaffService._read_rows(session, members)

    @staticmethod
    def get_member(session: Session, user_id: int, staff_id: int):
        staff = session.get(VendorStaff, staff_id)
        if staff is None:
            raise LookupError("Personel üyeliği bulunamadı.")
        resource_vendor(session, user_id, staff.vendor_id, STAFF_MANAGERS)
        return VendorStaffService._read_rows(session, [staff])[0]

    @staticmethod
    def update_status(session: Session, user_id: int, staff_id: int, status: str):
        staff, _ = VendorStaffService._editable(session, user_id, staff_id)
        if staff.left_at is not None:
            raise ValueError("Ayrılmış üyelik geçmişi değiştirilemez; yeniden işe alma ayrı kapsamdır.")
        if status == "active":
            VendorStaffService._active_user(session, staff.user_id)
            if not staff.is_active:
                require_staff_capacity(session, staff.vendor_id)
            staff.is_active = True
        else:
            VendorStaffService._require_free(session, staff.id)
            staff.is_active = False
            if status == "left":
                staff.left_at = datetime.now(timezone.utc)
                roles = session.scalars(select(VendorStaffRole).where(
                    VendorStaffRole.staff_id == staff.id, VendorStaffRole.revoked_at.is_(None)
                )).all()
                for role in roles:
                    role.revoked_by = user_id
                    role.revoked_at = datetime.now(timezone.utc)
        staff.updated_at = datetime.now(timezone.utc)
        session.commit()
        session.refresh(staff)
        return VendorStaffService._read_rows(session, [staff])[0]

    @staticmethod
    def assign_role(session: Session, user_id: int, staff_id: int, code: str):
        staff, is_owner = VendorStaffService._editable(session, user_id, staff_id)
        if code == "vendor_manager" and not is_owner:
            raise PermissionError("Yönetici görevini yalnızca firma sahibi atayabilir.")
        VendorStaffService._require_active(session, staff)
        if session.scalar(select(VendorStaffRole.id).where(
            VendorStaffRole.staff_id == staff.id, VendorStaffRole.role_code == code,
            VendorStaffRole.revoked_at.is_(None),
        )) is not None:
            raise ValueError("Personelde bu görev zaten aktif.")
        role = VendorStaffRole(staff_id=staff.id, role_code=code, assigned_by=user_id)
        session.add(role)
        session.commit()
        session.refresh(role)
        return role

    @staticmethod
    def revoke_role(session: Session, user_id: int, staff_id: int, role_id: int):
        staff, _ = VendorStaffService._editable(session, user_id, staff_id)
        role = session.scalar(select(VendorStaffRole).where(
            VendorStaffRole.id == role_id, VendorStaffRole.staff_id == staff.id
        ).execution_options(populate_existing=True))
        if role is None:
            raise LookupError("Personel görevi bulunamadı.")
        if role.revoked_at is not None:
            raise ValueError("Bu görev daha önce kaldırılmış.")
        if role.role_code == "courier":
            VendorStaffService._require_free(session, staff.id)
        role.revoked_by = user_id
        role.revoked_at = datetime.now(timezone.utc)
        session.commit()
        session.refresh(role)
        return role
