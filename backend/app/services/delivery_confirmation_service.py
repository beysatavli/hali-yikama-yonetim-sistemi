from hashlib import sha256

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.appointment_access import require_active_customer
from app.auth.delivery_qr import DeliveryQRClaims, create_delivery_qr, read_delivery_qr
from app.auth.vendor_access import require_vendor_role
from app.models.appointment import Appointment
from app.models.delivery_confirmation import DeliveryConfirmation
from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.transport_task import TransportTask
from app.models.vendor_staff import VendorStaff
from app.schemas.delivery_confirmation import DeliveryConfirmationRead, DeliveryQRRead
from app.services.appointment_service import AppointmentService
from app.services.transport_task_service import HANDOFF_ORDER_STAGES, TransportTaskService


def _find_confirmation(session: Session, task_id: int, item_id: int) -> DeliveryConfirmation | None:
    return session.scalar(select(DeliveryConfirmation).where(
        DeliveryConfirmation.transport_task_id == task_id,
        DeliveryConfirmation.order_item_id == item_id,
    ))


def _active_handoff(appointment: Appointment, order: Order, task: TransportTask) -> bool:
    stages = HANDOFF_ORDER_STAGES.get(appointment.appointment_type)
    return (
        stages is not None and order.status == stages[1]
        and appointment.status == "confirmed" and task.status == "in_progress"
    )


def issue_delivery_qr(session: Session, customer_id: int, item_id: int) -> DeliveryQRRead:
    require_active_customer(session, customer_id)
    order = session.scalar(
        select(Order).join(OrderItem, OrderItem.order_id == Order.id)
        .where(OrderItem.id == item_id, Order.customer_id == customer_id)
    )
    if order is None:
        raise LookupError("Sipariş halısı bulunamadı.")
    task_rows = session.execute(
        select(TransportTask, Appointment)
        .join(Appointment, (Appointment.id == TransportTask.appointment_id)
              & (Appointment.vendor_id == TransportTask.vendor_id))
        .where(Appointment.order_id == order.id, Appointment.appointment_type.in_(HANDOFF_ORDER_STAGES),
               TransportTask.status == "in_progress")
    )
    active = [task for task, appointment in task_rows if _active_handoff(appointment, order, task)]
    if len(active) != 1:
        raise ValueError("Teslim QR kodu için tek bir aktif kurye görevi bulunmalıdır.")
    task = active[0]
    if _find_confirmation(session, task.id, item_id) is not None:
        raise ValueError("Bu halının teslim kanıtı zaten kaydedildi.")
    qr_payload, expires_at = create_delivery_qr(DeliveryQRClaims(task.id, item_id, customer_id, task.staff_id))
    return DeliveryQRRead(
        transport_task_id=task.id, order_item_id=item_id, qr_payload=qr_payload, expires_at=expires_at,
    )


def confirm_delivery(session: Session, courier_id: int, task_id: int,
                     qr_payload: str) -> tuple[DeliveryConfirmationRead, bool]:
    proof = read_delivery_qr(qr_payload)
    if proof.task_id != task_id:
        raise ValueError("Teslim QR kodu bu görev için oluşturulmadı.")
    task = TransportTaskService.get_task(session, courier_id, task_id)

    # Physical inspection and evidence also acquire the item lock before the order.
    item_order_id = session.scalar(
        select(OrderItem.order_id).where(OrderItem.id == proof.order_item_id)
        .with_for_update(key_share=True, read=True)
    )
    order, appointment = AppointmentService.lock_appointment(session, task.appointment_id)
    task = TransportTaskService.get_task(session, courier_id, task_id, lock=True)
    staff = session.get(VendorStaff, task.staff_id)
    if staff is None or courier_id != staff.user_id:
        raise PermissionError("Teslim kanıtını yalnızca atanmış kurye kaydedebilir.")
    require_vendor_role(session, courier_id, task.vendor_id, {"courier"})
    if (proof.staff_id != task.staff_id or proof.customer_id != order.customer_id
            or item_order_id != order.id):
        raise ValueError("Teslim QR kodu güncel göreve, müşteriye veya halıya uymuyor.")

    reference = "sha256:" + sha256(qr_payload.encode()).hexdigest()
    existing = _find_confirmation(session, task_id, proof.order_item_id)
    if existing is not None:
        if existing.confirmation_method == "qr" and existing.proof_reference == reference:
            return DeliveryConfirmationRead.model_validate(existing), False
        raise ValueError("Bu halının teslim kanıtı zaten kaydedildi.")
    if not _active_handoff(appointment, order, task):
        raise ValueError("Teslim kanıtı için kurye görevinin devam ediyor olması gerekir.")
    customer = require_active_customer(session, order.customer_id)
    record = DeliveryConfirmation(
        transport_task_id=task_id, order_item_id=proof.order_item_id,
        delivery_type=appointment.appointment_type, confirmation_method="qr",
        recipient_name=customer.full_name, recipient_user_id=customer.id, proof_reference=reference,
    )
    session.add(record)
    session.flush()
    result = DeliveryConfirmationRead.model_validate(record)
    session.commit()
    return result, True


def list_delivery_confirmations(session: Session, user_id: int, task_id: int) -> list[DeliveryConfirmation]:
    customer_id = session.scalar(
        select(Order.customer_id)
        .join(Appointment, Appointment.order_id == Order.id)
        .join(TransportTask, TransportTask.appointment_id == Appointment.id)
        .where(TransportTask.id == task_id)
    )
    if customer_id is None:
        raise LookupError("Taşıma görevi bulunamadı.")
    if user_id == customer_id:
        require_active_customer(session, user_id)
    else:
        TransportTaskService.get_task(session, user_id, task_id)
    return list(session.scalars(
        select(DeliveryConfirmation).where(DeliveryConfirmation.transport_task_id == task_id)
        .order_by(DeliveryConfirmation.order_item_id, DeliveryConfirmation.id)
    ))
