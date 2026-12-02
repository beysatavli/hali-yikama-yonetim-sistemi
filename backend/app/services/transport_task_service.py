from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.auth.vendor_access import has_vendor_role, require_vendor_role
from app.models.appointment import Appointment
from app.models.order import Order
from app.models.order_address import OrderAddress
from app.models.order_item import OrderItem
from app.models.transport_task import PickupItemCount, TransportTask, TransportTaskStatusHistory
from app.models.user import User
from app.models.vehicle import Vehicle
from app.models.vendor_staff import VendorStaff, VendorStaffRole
from app.models.vendor_time_slot import VendorTimeSlot
from app.schemas.transport_task import PickupCountRead
from app.services.appointment_service import AppointmentService


DISPATCH_ROLES = {"vendor_owner", "vendor_manager", "operations_staff"}
HANDOFF_ORDER_STAGES = {
    "delivery": ("ready_for_delivery", "out_for_delivery", "delivered"),
    "return": ("return_scheduled", "returning", "returned"),
}
TASK_TRANSITIONS = {
    "assigned": {"in_progress", "cancelled"},
    "in_progress": {"completed", "cancelled"},
    "completed": set(),
    "cancelled": set(),
}


def order_item_count(session: Session, order_id: int) -> int:
    return session.scalar(select(func.count()).select_from(OrderItem).where(OrderItem.order_id == order_id))


class TransportTaskService:
    @staticmethod
    def task_context(session: Session, user_id: int, task_id: int):
        task = TransportTaskService.get_task(session, user_id, task_id)
        appointment = session.get(Appointment, task.appointment_id)
        order = session.get(Order, appointment.order_id)
        address = session.get(OrderAddress, appointment.address_id)
        slot = session.get(VendorTimeSlot, appointment.time_slot_id)
        handoff = appointment.appointment_type
        staff = session.get(VendorStaff, task.staff_id) if handoff in HANDOFF_ORDER_STAGES else None
        assigned_courier = (
            staff is not None
            and staff.user_id == user_id
            and has_vendor_role(session, user_id, task.vendor_id, {"courier"})
        )
        pickup_count = session.get(PickupItemCount, task.id) if handoff == "pickup" and task.status == "completed" else None
        return {
            "task_id": task.id, "order_id": order.id, "order_number": order.order_number,
            "order_status": order.status, "appointment_type": appointment.appointment_type,
            "order_item_count": order_item_count(session, order.id),
            "pickup_count": PickupCountRead.model_validate(pickup_count) if pickup_count is not None else None,
            "can_record_return": handoff == "return" and assigned_courier,
            "can_record_delivery": handoff == "delivery" and assigned_courier,
            "starts_at": slot.starts_at, "ends_at": slot.ends_at,
            "address": {key: getattr(address, key) for key in (
                "recipient_name", "recipient_phone", "city_name", "district_name", "neighborhood", "address_line",
            )},
        }

    @staticmethod
    def complete_pickup(
        session: Session, user_id: int, task_id: int, picked_up_count: int | None = None,
    ) -> TransportTask:
        task = TransportTaskService.get_task(session, user_id, task_id)
        order, appointment = AppointmentService.lock_appointment(session, task.appointment_id)
        task = TransportTaskService.get_task(session, user_id, task_id, lock=True)
        require_vendor_role(session, user_id, task.vendor_id, {"vendor_owner", "vendor_manager", "courier"})
        if picked_up_count is not None and appointment.appointment_type == "pickup" and task.status == "completed":
            recorded = session.get(PickupItemCount, task.id)
            if recorded is not None and recorded.picked_up_count == picked_up_count:
                return task
            raise ValueError("Tamamlanmış görevin alım adedi değiştirilemez.")
        if appointment.appointment_type != "pickup" or appointment.status != "confirmed":
            raise ValueError("Bu işlem onaylı alım randevusu içindir.")
        if task.status != "in_progress" or order.status != "pickup_scheduled":
            raise ValueError("Alım görevi başlamış ve sipariş alıma planlanmış olmalıdır.")
        TransportTaskService._require_courier(session, task.staff_id, task.vendor_id)
        TransportTaskService._require_vehicle(session, task.vehicle_id, task.vendor_id)
        if picked_up_count is not None:
            expected_count = order_item_count(session, order.id)
            if picked_up_count != expected_count or expected_count == 0:
                raise ValueError(f"Alım için siparişteki halı adedi doğrulanmalıdır. Beklenen adet: {expected_count}.")
            session.add(PickupItemCount(task_id=task.id, picked_up_count=picked_up_count, recorded_by=user_id))
        # Fiziksel alım bildirimi: görev, randevu ve sipariş birlikte kaydedilir.
        # Kesin fiyat, ödeme veya yıkama aşamalarına geçiş sağlamaz.
        task.status = "completed"
        order.status = "picked_up"
        # SQL 41 randevuyu görev güncellemesinde tamamlar. ORM'yi yenile;
        # tetikleyicisiz test şemasında da aynı atomik sonucu sağla.
        session.flush()
        session.refresh(appointment)
        appointment.status = "completed"
        session.commit()
        session.refresh(task)
        return task

    @staticmethod
    def _require_courier(session: Session, staff_id: int, vendor_id: int) -> VendorStaff:
        staff = session.scalar(
            select(VendorStaff)
            .where(VendorStaff.id == staff_id, VendorStaff.vendor_id == vendor_id)
            .with_for_update()
        )
        if staff is None or not has_vendor_role(session, staff.user_id, vendor_id, {"courier"}):
            raise ValueError("Personel bu firmada aktif kurye olmalıdır.")
        return staff

    @staticmethod
    def _require_vehicle(session: Session, vehicle_id: int, vendor_id: int) -> Vehicle:
        vehicle = session.scalar(
            select(Vehicle).where(Vehicle.id == vehicle_id, Vehicle.vendor_id == vendor_id).with_for_update()
        )
        if vehicle is None or vehicle.status != "active" or vehicle.deleted_at is not None:
            raise ValueError("Araç bu firmaya ait ve aktif olmalıdır.")
        return vehicle

    @staticmethod
    def _validate_appointment(session: Session, appointment: Appointment, *, completing=False):
        if appointment.status != "confirmed":
            raise ValueError("Taşıma için karşılıklı onaylanmış bir randevu gerekir.")
        order = session.get(Order, appointment.order_id)
        allowed = {
            "pickup": {"pending", "pickup_scheduled"},
            "delivery": {"ready_for_delivery", "out_for_delivery"},
            "return": {"price_rejected", "return_scheduled", "returning"},
        }
        if completing:
            allowed["pickup"].update({"picked_up", "at_facility"})
            allowed["delivery"].add("delivered")
            allowed["return"].add("returned")
        if order is None or order.status not in allowed.get(appointment.appointment_type, set()):
            raise ValueError("Sipariş bu alım/teslimat/geri teslimat aşamasına uygun değil.")

    @staticmethod
    def _check_overlap(session: Session, appointment: Appointment, staff_id: int, vehicle_id: int):
        slot = session.get(VendorTimeSlot, appointment.time_slot_id)
        if slot is None:
            raise ValueError("Randevunun saat aralığı bulunamadı.")
        # Personel ve araç satırları bu sorgudan önce kilitlenir. Böylece farklı
        # randevulara eşzamanlı atamalar aynı kaynağı iki kez ayıramaz.
        conflict = session.scalar(
            select(TransportTask.id)
            .join(Appointment, TransportTask.appointment_id == Appointment.id)
            .join(VendorTimeSlot, Appointment.time_slot_id == VendorTimeSlot.id)
            .where(
                TransportTask.vendor_id == appointment.vendor_id,
                TransportTask.status.in_({"assigned", "in_progress"}),
                or_(TransportTask.staff_id == staff_id, TransportTask.vehicle_id == vehicle_id),
                VendorTimeSlot.starts_at < slot.ends_at,
                VendorTimeSlot.ends_at > slot.starts_at,
            )
            .limit(1)
        )
        if conflict is not None:
            raise ValueError("Personel veya araç bu saat aralığında başka bir taşıma görevinde.")

    @staticmethod
    def create_task(session: Session, user_id: int, data: dict) -> TransportTask:
        appointment = session.scalar(
            select(Appointment).where(Appointment.id == data["appointment_id"]).with_for_update()
        )
        if appointment is None:
            raise LookupError("Randevu bulunamadı.")
        require_vendor_role(session, user_id, appointment.vendor_id, DISPATCH_ROLES)
        TransportTaskService._validate_appointment(session, appointment)
        existing = session.scalar(
            select(TransportTask.id).where(
                TransportTask.appointment_id == appointment.id,
                TransportTask.status != "cancelled",
            ).limit(1)
        )
        if existing is not None:
            raise ValueError("Bu randevu için iptal edilmemiş bir taşıma görevi zaten var.")
        TransportTaskService._require_courier(session, data["staff_id"], appointment.vendor_id)
        TransportTaskService._require_vehicle(session, data["vehicle_id"], appointment.vendor_id)
        TransportTaskService._check_overlap(session, appointment, data["staff_id"], data["vehicle_id"])
        task = TransportTask(vendor_id=appointment.vendor_id, assigned_by=user_id, **data)
        session.add(task)
        session.commit()
        session.refresh(task)
        return task

    @staticmethod
    def get_task(session: Session, user_id: int, task_id: int, *, lock=False) -> TransportTask:
        query = select(TransportTask).where(TransportTask.id == task_id)
        task = session.scalar(query.execution_options(populate_existing=True).with_for_update() if lock else query)
        if task is None:
            raise LookupError("Taşıma görevi bulunamadı.")
        if has_vendor_role(session, user_id, task.vendor_id, DISPATCH_ROLES):
            return task
        staff = session.get(VendorStaff, task.staff_id)
        if (
            staff is None or staff.user_id != user_id
            or not has_vendor_role(session, user_id, task.vendor_id, {"courier"})
        ):
            raise LookupError("Taşıma görevi bulunamadı.")
        return task

    @staticmethod
    def list_tasks(session: Session, user_id: int, vendor_id: int, *, offset=0, limit=100):
        query = select(TransportTask).where(TransportTask.vendor_id == vendor_id)
        if not has_vendor_role(session, user_id, vendor_id, DISPATCH_ROLES):
            require_vendor_role(session, user_id, vendor_id, {"courier"})
            query = query.join(VendorStaff, TransportTask.staff_id == VendorStaff.id).where(
                VendorStaff.user_id == user_id
            )
        return session.scalars(query.order_by(TransportTask.id.desc()).offset(offset).limit(limit)).all()

    @staticmethod
    def update_status(session: Session, user_id: int, task_id: int, status: str) -> TransportTask:
        task = TransportTaskService.get_task(session, user_id, task_id)
        # Sipariş, randevu ve görev, randevu iptaliyle aynı sırada kilitlenir.
        order, appointment = AppointmentService.lock_appointment(session, task.appointment_id)
        task = TransportTaskService.get_task(session, user_id, task_id, lock=True)
        if status not in TASK_TRANSITIONS[task.status]:
            raise ValueError(f"{task.status} durumundan {status} durumuna geçiş yapılamaz.")
        handoff_stages = HANDOFF_ORDER_STAGES.get(appointment.appointment_type)
        if status == "cancelled":
            require_vendor_role(session, user_id, task.vendor_id, DISPATCH_ROLES)
        else:
            TransportTaskService._validate_appointment(session, appointment, completing=status == "completed")
            courier = TransportTaskService._require_courier(session, task.staff_id, task.vendor_id)
            TransportTaskService._require_vehicle(session, task.vehicle_id, task.vendor_id)
            if handoff_stages and courier.user_id != user_id:
                raise PermissionError("Teslim görevini yalnızca atanmış kurye ilerletebilir.")
        if handoff_stages:
            scheduled, in_transit, received = handoff_stages
            if status == "cancelled":
                if task.status == "in_progress" and order.status == in_transit:
                    order.status = scheduled
            elif order.status != received:
                # Eski görevler sipariş aşaması güncellenmeden başlamış olabilir.
                order.status = in_transit
        task.status = status
        if status == "completed":
            # Kurye bildirimi randevuyu kapatır. Teslim siparişinin kapanışı
            # kalıcı müşteri teslim onayı adımına aittir.
            # Önce görevi yaz: PostgreSQL SQL 41 randevuyu aynı transaction'da
            # tamamlar. Yenileme, ORM'nin eski confirmed değerini taşımasını önler.
            session.flush()
            session.refresh(appointment)
            appointment.status = "completed"
        session.commit()
        session.refresh(task)
        return task

    @staticmethod
    def task_history(session: Session, user_id: int, task_id: int, *, offset=0, limit=100):
        TransportTaskService.get_task(session, user_id, task_id)
        return session.scalars(
            select(TransportTaskStatusHistory)
            .where(TransportTaskStatusHistory.task_id == task_id)
            .order_by(TransportTaskStatusHistory.id)
            .offset(offset).limit(limit)
        ).all()

    @staticmethod
    def assignment_options(session: Session, user_id: int, vendor_id: int):
        require_vendor_role(session, user_id, vendor_id, DISPATCH_ROLES)
        staff = session.execute(
            select(VendorStaff.id, User.full_name)
            .join(User, VendorStaff.user_id == User.id)
            .join(VendorStaffRole, VendorStaffRole.staff_id == VendorStaff.id)
            .where(
                VendorStaff.vendor_id == vendor_id,
                VendorStaff.is_active.is_(True),
                VendorStaff.left_at.is_(None),
                VendorStaff.joined_at <= func.now(),
                User.is_active.is_(True), User.deleted_at.is_(None),
                VendorStaffRole.role_code == "courier", VendorStaffRole.revoked_at.is_(None),
            )
            .order_by(VendorStaff.id)
        ).all()
        vehicles = session.scalars(
            select(Vehicle).where(
                Vehicle.vendor_id == vendor_id, Vehicle.status == "active", Vehicle.deleted_at.is_(None)
            ).order_by(Vehicle.id)
        ).all()
        return {
            "staff": [{"staff_id": row.id, "full_name": row.full_name} for row in staff],
            "vehicles": [{"vehicle_id": vehicle.id, "license_plate": vehicle.license_plate} for vehicle in vehicles],
        }
