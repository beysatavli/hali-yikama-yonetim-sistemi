from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.appointment_access import APPOINTMENT_MANAGER_ROLES, require_active_user, require_approved_vendor
from app.auth.vendor_access import require_vendor_role
from app.models.appointment import Appointment
from app.models.vendor_time_slot import VendorTimeSlot


OCCUPYING_STATUSES = {"requested", "confirmed", "completed"}


def slot_occupancy():
    return select(
        Appointment.time_slot_id, func.count(Appointment.id).label("occupied")
    ).where(Appointment.status.in_(OCCUPYING_STATUSES)).group_by(Appointment.time_slot_id).subquery()


def occupied_capacity(session: Session, slot_id: int, *, exclude_id: int | None = None) -> int:
    query = select(func.count(Appointment.id)).where(
        Appointment.time_slot_id == slot_id, Appointment.status.in_(OCCUPYING_STATUSES)
    )
    if exclude_id is not None:
        query = query.where(Appointment.id != exclude_id)
    return session.scalar(query) or 0


def utc_datetime(value: datetime) -> datetime:
    # SQLite testleri saat dilimini saklamaz; PostgreSQL TIMESTAMPTZ UTC anını korur.
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


class TimeSlotService:
    @staticmethod
    def create_slot(session: Session, user_id: int, vendor_id: int, data: dict) -> VendorTimeSlot:
        require_vendor_role(session, user_id, vendor_id, APPOINTMENT_MANAGER_ROLES)
        if utc_datetime(data["starts_at"]) <= datetime.now(timezone.utc):
            raise ValueError("Yeni saat aralığı gelecekte başlamalıdır.")
        slot = VendorTimeSlot(vendor_id=vendor_id, **{
            **data, "starts_at": utc_datetime(data["starts_at"]), "ends_at": utc_datetime(data["ends_at"]),
        })
        session.add(slot)
        session.commit()
        session.refresh(slot)
        return slot

    @staticmethod
    def list_slots(session: Session, user_id: int, vendor_id: int, *, slot_type=None,
                   include_unavailable=False, offset=0, limit=100):
        require_active_user(session, user_id)
        require_approved_vendor(session, vendor_id)
        if include_unavailable:
            require_vendor_role(session, user_id, vendor_id, APPOINTMENT_MANAGER_ROLES)
        counts = slot_occupancy()
        occupied = func.coalesce(counts.c.occupied, 0)
        query = select(VendorTimeSlot, occupied).outerjoin(
            counts, counts.c.time_slot_id == VendorTimeSlot.id
        ).where(VendorTimeSlot.vendor_id == vendor_id)
        if slot_type is not None:
            query = query.where(VendorTimeSlot.slot_type == slot_type)
        if not include_unavailable:
            query = query.where(
                VendorTimeSlot.is_active.is_(True), VendorTimeSlot.starts_at > datetime.now(timezone.utc),
                occupied < VendorTimeSlot.max_appointments,
            )
        rows = session.execute(query.order_by(VendorTimeSlot.starts_at, VendorTimeSlot.id).offset(offset).limit(limit))
        return [{
            "id": slot.id, "vendor_id": slot.vendor_id, "slot_type": slot.slot_type,
            "starts_at": slot.starts_at, "ends_at": slot.ends_at,
            "max_appointments": slot.max_appointments, "is_active": slot.is_active,
            "remaining_capacity": max(0, slot.max_appointments - count),
        } for slot, count in rows]

    @staticmethod
    def update_slot(session: Session, user_id: int, slot_id: int, data: dict) -> VendorTimeSlot:
        slot = session.scalar(select(VendorTimeSlot).where(VendorTimeSlot.id == slot_id).with_for_update())
        if slot is None:
            raise LookupError("Saat aralığı bulunamadı.")
        require_vendor_role(session, user_id, slot.vendor_id, APPOINTMENT_MANAGER_ROLES)
        if "max_appointments" in data and data["max_appointments"] < occupied_capacity(session, slot.id):
            raise ValueError("Kapasite mevcut randevu sayısının altına indirilemez.")
        for key, value in data.items():
            setattr(slot, key, value)
        slot.updated_at = datetime.now(timezone.utc)
        session.commit()
        session.refresh(slot)
        return slot
