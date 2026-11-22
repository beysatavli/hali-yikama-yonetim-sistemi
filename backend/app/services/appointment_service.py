from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.appointment_access import APPOINTMENT_MANAGER_ROLES, order_actor, require_approved_vendor
from app.auth.vendor_access import require_vendor_role
from app.models.appointment import Appointment
from app.models.order import Order
from app.models.order_address import OrderAddress
from app.models.transport_task import TransportTask
from app.models.vendor_time_slot import VendorTimeSlot
from app.services.time_slot_service import OCCUPYING_STATUSES, occupied_capacity, utc_datetime


BOOKABLE_ORDER_STAGES = {
    "pickup": {"pending", "pickup_scheduled"},
    "delivery": {"ready_for_delivery"},
    "return": {"price_rejected", "return_scheduled"},
}
ADDRESS_FIELDS = (
    "recipient_name", "recipient_phone", "city_name", "district_name", "neighborhood",
    "address_line", "postal_code", "directions", "latitude", "longitude",
)


class AppointmentService:
    @staticmethod
    def _order(session: Session, order_id: int, *, lock=False) -> Order:
        query = select(Order).where(Order.id == order_id).execution_options(populate_existing=True)
        order = session.scalar(query.with_for_update() if lock else query)
        if order is None:
            raise LookupError("Sipariş bulunamadı.")
        return order

    @staticmethod
    def lock_appointment(session: Session, appointment_id: int):
        order_id = session.scalar(select(Appointment.order_id).where(Appointment.id == appointment_id))
        if order_id is None:
            raise LookupError("Randevu bulunamadı.")
        # Ortak sıra: sipariş → randevu → saat aralıkları (id sıralı) → görev.
        order = AppointmentService._order(session, order_id, lock=True)
        appointment = session.scalar(select(Appointment).where(
            Appointment.id == appointment_id
        ).execution_options(populate_existing=True).with_for_update())
        if appointment is None:
            raise LookupError("Randevu bulunamadı.")
        return order, appointment

    @staticmethod
    def _slots(session: Session, *slot_ids: int) -> dict[int, VendorTimeSlot]:
        slots = session.scalars(select(VendorTimeSlot).where(
            VendorTimeSlot.id.in_(set(slot_ids))
        ).order_by(VendorTimeSlot.id).execution_options(populate_existing=True).with_for_update()).all()
        if len(slots) != len(set(slot_ids)):
            raise LookupError("Saat aralığı bulunamadı.")
        return {slot.id: slot for slot in slots}

    @staticmethod
    def _require_stage(order: Order, appointment_type: str):
        if order.status not in BOOKABLE_ORDER_STAGES[appointment_type]:
            raise ValueError("Sipariş bu randevu türü için uygun aşamada değil.")

    @staticmethod
    def _validate_slot(session: Session, slot: VendorTimeSlot, order: Order, appointment_type: str,
                       *, exclude_id: int | None = None):
        if slot.vendor_id != order.vendor_id or slot.slot_type != appointment_type:
            raise ValueError("Saat aralığı siparişin firması ve randevu türüyle eşleşmiyor.")
        if not slot.is_active or utc_datetime(slot.starts_at) <= datetime.now(timezone.utc):
            raise ValueError("Aktif ve gelecekteki bir saat aralığı seçin.")
        if occupied_capacity(session, slot.id, exclude_id=exclude_id) >= slot.max_appointments:
            raise ValueError("Bu saat aralığının randevu kapasitesi dolu.")

    @staticmethod
    def _address(session: Session, order: Order, appointment_type: str, address_id: int | None) -> OrderAddress:
        query = select(OrderAddress).where(
            OrderAddress.order_id == order.id, OrderAddress.address_type == appointment_type
        )
        if address_id is not None:
            query = query.where(OrderAddress.id == address_id)
        address = session.scalar(query)
        if address is None and appointment_type == "return" and address_id is None:
            # Geri teslimat için müşteri siparişinin mevcut teslimat adresinin
            # bağımsız kopyası; asıl adres veya geçmiş randevu değiştirilmez.
            original = session.scalar(select(OrderAddress).where(
                OrderAddress.order_id == order.id, OrderAddress.address_type == "delivery"
            ))
            if original is not None:
                address = OrderAddress(order_id=order.id, address_type="return", **{
                    field: getattr(original, field) for field in ADDRESS_FIELDS
                })
                session.add(address)
                session.flush()
        if address is None:
            raise ValueError("Adres bu siparişe ve randevu türüne ait değil.")
        return address

    @staticmethod
    def _insert(session: Session, user_id: int, actor: str, order: Order,
                slot: VendorTimeSlot, data: dict) -> Appointment:
        require_approved_vendor(session, order.vendor_id)
        AppointmentService._require_stage(order, data["appointment_type"])
        AppointmentService._validate_slot(session, slot, order, data["appointment_type"])
        existing = session.scalar(select(Appointment.id).where(
            Appointment.order_id == order.id, Appointment.appointment_type == data["appointment_type"],
            Appointment.status.in_(OCCUPYING_STATUSES),
        ).limit(1))
        if existing is not None:
            raise ValueError("Bu sipariş ve tür için açık veya tamamlanmış bir randevu zaten var.")
        address = AppointmentService._address(session, order, data["appointment_type"], data.get("address_id"))
        appointment = Appointment(
            order_id=order.id, vendor_id=order.vendor_id, time_slot_id=slot.id, address_id=address.id,
            appointment_type=data["appointment_type"], proposal_source=actor,
            requested_by=user_id, status="requested", notes=data.get("notes"),
        )
        session.add(appointment)
        session.flush()
        return appointment

    @staticmethod
    def create_appointment(session: Session, user_id: int, data: dict) -> Appointment:
        order = AppointmentService._order(session, data["order_id"], lock=True)
        actor = order_actor(session, user_id, order)
        slot = AppointmentService._slots(session, data["time_slot_id"])[data["time_slot_id"]]
        appointment = AppointmentService._insert(session, user_id, actor, order, slot, data)
        session.commit()
        session.refresh(appointment)
        return appointment

    @staticmethod
    def get_appointment(session: Session, user_id: int, appointment_id: int) -> Appointment:
        appointment = session.get(Appointment, appointment_id)
        if appointment is None:
            raise LookupError("Randevu bulunamadı.")
        order_actor(session, user_id, AppointmentService._order(session, appointment.order_id))
        return appointment

    @staticmethod
    def list_order_appointments(session: Session, user_id: int, order_id: int, *, offset=0, limit=100):
        order_actor(session, user_id, AppointmentService._order(session, order_id))
        return session.scalars(select(Appointment).where(
            Appointment.order_id == order_id
        ).order_by(Appointment.id.desc()).offset(offset).limit(limit)).all()

    @staticmethod
    def list_vendor_appointments(session: Session, user_id: int, vendor_id: int, *, status=None, offset=0, limit=100):
        require_vendor_role(session, user_id, vendor_id, APPOINTMENT_MANAGER_ROLES)
        query = select(Appointment).where(Appointment.vendor_id == vendor_id)
        if status is not None:
            query = query.where(Appointment.status == status)
        return session.scalars(query.order_by(Appointment.id.desc()).offset(offset).limit(limit)).all()

    @staticmethod
    def _cancel_assigned_tasks(session: Session, appointment_id: int):
        tasks = session.scalars(select(TransportTask).where(
            TransportTask.appointment_id == appointment_id, TransportTask.status != "cancelled"
        ).execution_options(populate_existing=True).with_for_update()).all()
        if any(task.status != "assigned" for task in tasks):
            raise ValueError("Başlamış veya tamamlanmış taşımanın randevusu iptal edilemez/taşınamaz.")
        for task in tasks:
            task.status = "cancelled"
        session.flush()

    @staticmethod
    def cancel_order_pickup(session: Session, order: Order):
        # The caller holds the order lock. Match the lock order used by booking and courier updates.
        appointment = session.scalar(select(Appointment).where(
            Appointment.order_id == order.id,
            Appointment.appointment_type == "pickup",
            Appointment.status.in_(OCCUPYING_STATUSES),
        ).with_for_update())
        if appointment is None:
            return
        if appointment.status == "completed":
            raise ValueError("Tamamlanmış alımı olan sipariş iptal edilemez.")
        AppointmentService._slots(session, appointment.time_slot_id)
        AppointmentService._cancel_assigned_tasks(session, appointment.id)
        appointment.status = "cancelled"
        appointment.updated_at = datetime.now(timezone.utc)

    @staticmethod
    def update_status(session: Session, user_id: int, appointment_id: int, status: str) -> Appointment:
        order, appointment = AppointmentService.lock_appointment(session, appointment_id)
        actor = order_actor(session, user_id, order)
        if appointment.status not in {"requested", "confirmed"}:
            raise ValueError("Sonuçlanmış randevu değiştirilemez.")
        slot = AppointmentService._slots(session, appointment.time_slot_id)[appointment.time_slot_id]
        if status == "cancelled":
            AppointmentService._cancel_assigned_tasks(session, appointment.id)
            if appointment.appointment_type == "return" and order.status == "return_scheduled":
                order.status = "price_rejected"
        else:
            if appointment.status != "requested":
                raise ValueError("Yalnızca bekleyen randevu talebi onaylanabilir/reddedilebilir.")
            if actor == appointment.proposal_source or user_id == appointment.requested_by:
                raise PermissionError("Talebi yalnızca karşı taraf onaylayabilir veya reddedebilir.")
            if status == "confirmed":
                require_approved_vendor(session, order.vendor_id)
                AppointmentService._require_stage(order, appointment.appointment_type)
                AppointmentService._validate_slot(session, slot, order, appointment.appointment_type, exclude_id=appointment.id)
                appointment.confirmed_by = user_id
                appointment.confirmed_at = datetime.now(timezone.utc)
                if appointment.appointment_type == "return":
                    order.status = "return_scheduled"
        appointment.status = status
        appointment.updated_at = datetime.now(timezone.utc)
        session.commit()
        session.refresh(appointment)
        return appointment

    @staticmethod
    def reschedule(session: Session, user_id: int, appointment_id: int, data: dict) -> Appointment:
        order, previous = AppointmentService.lock_appointment(session, appointment_id)
        actor = order_actor(session, user_id, order)
        if previous.status not in {"requested", "confirmed"}:
            raise ValueError("Sonuçlanmış randevu için alternatif önerilemez.")
        if previous.time_slot_id == data["time_slot_id"]:
            raise ValueError("Alternatif için farklı bir saat aralığı seçin.")
        slots = AppointmentService._slots(session, previous.time_slot_id, data["time_slot_id"])
        AppointmentService._cancel_assigned_tasks(session, previous.id)
        if previous.appointment_type == "return" and order.status == "return_scheduled":
            order.status = "price_rejected"
        previous.status = "cancelled"
        previous.updated_at = datetime.now(timezone.utc)
        session.flush()
        replacement = AppointmentService._insert(session, user_id, actor, order, slots[data["time_slot_id"]], {
            "appointment_type": previous.appointment_type, "address_id": previous.address_id,
            "notes": data["notes"] if "notes" in data else previous.notes,
        })
        session.commit()
        session.refresh(replacement)
        return replacement
