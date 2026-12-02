from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.appointment_access import require_active_user
from app.auth.evidence_access import EVIDENCE_ROLES
from app.auth.vendor_access import has_vendor_role
from app.models.appointment import Appointment
from app.models.carpet_inspection import CarpetInspection
from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.quote import Quote
from app.models.transport_task import TransportTask, TransportTaskStatusHistory
from app.models.vendor import Vendor
from app.models.vendor_staff import VendorStaff
from app.services.carpet_service import CarpetService
from app.services.evidence_service import EvidenceService


class TrackingService:
    @staticmethod
    def get_item(session: Session, user_id: int, *, item_id: int | None = None, tracking_code: UUID | None = None):
        user = require_active_user(session, user_id)
        query = select(OrderItem).where(OrderItem.id == item_id)
        if tracking_code is not None:
            query = select(OrderItem).where(OrderItem.tracking_code == tracking_code)
        item = session.scalar(query)
        if item is None:
            raise LookupError("Sipariş halısı bulunamadı.")
        order = session.get(Order, item.order_id)
        if order is None:
            raise LookupError("Sipariş bulunamadı.")
        if order.customer_id == user.id and any(role.code == "customer" for role in user.roles):
            return item, order
        if has_vendor_role(session, user_id, order.vendor_id, EVIDENCE_ROLES):
            return item, order
        if has_vendor_role(session, user_id, order.vendor_id, {"courier"}):
            assigned = session.scalar(
                select(TransportTask.id)
                .join(Appointment, TransportTask.appointment_id == Appointment.id)
                .join(VendorStaff, TransportTask.staff_id == VendorStaff.id)
                .where(
                    Appointment.order_id == order.id,
                    VendorStaff.user_id == user_id,
                    TransportTask.status.in_({"assigned", "in_progress", "completed"}),
                ).limit(1)
            )
            if assigned is not None:
                return item, order
        raise LookupError("Sipariş halısı bulunamadı.")

    @staticmethod
    def passport(session: Session, user_id: int, carpet_id: int, *, offset=0, limit=20):
        carpet = CarpetService.get_carpet_by_id(session, carpet_id, user_id)
        if carpet is None:
            raise LookupError("Halı bulunamadı.")
        rows = session.execute(
            select(OrderItem, Order, Vendor.company_name)
            .join(Order, OrderItem.order_id == Order.id)
            .join(Vendor, Order.vendor_id == Vendor.id)
            .where(OrderItem.carpet_id == carpet.id, OrderItem.customer_id == user_id)
            .order_by(Order.created_at.desc(), Order.id.desc(), OrderItem.id.desc())
            .offset(offset).limit(limit + 1)
        ).all()
        history = []
        for item, order, company_name in rows[:limit]:
            photos, stains, damages, links = EvidenceService.list_evidence(session, user_id, item.id)
            inspections = session.scalars(
                select(CarpetInspection).where(CarpetInspection.order_item_id == item.id)
                .order_by(CarpetInspection.version_number)
            ).all()
            quotes = session.scalars(
                select(Quote).where(Quote.order_id == order.id, Quote.sent_at.is_not(None))
                .order_by(Quote.version_number.desc())
            ).all()
            appointments = session.scalars(
                select(Appointment).where(Appointment.order_id == order.id)
                .order_by(Appointment.created_at, Appointment.id)
            ).all()
            tasks = session.scalars(
                select(TransportTask).join(Appointment, TransportTask.appointment_id == Appointment.id)
                .where(Appointment.order_id == order.id).order_by(TransportTask.id)
            ).all()
            task_history = session.scalars(
                select(TransportTaskStatusHistory)
                .where(TransportTaskStatusHistory.task_id.in_([task.id for task in tasks]))
                .order_by(TransportTaskStatusHistory.id)
            ).all()
            history.append({
                "item": item, "order": order, "company_name": company_name,
                "inspections": inspections, "quotes": quotes,
                "photos": photos, "stains": stains, "damages": damages, "links": links,
                "appointments": appointments, "tasks": tasks, "task_history": task_history,
            })
        return carpet, history, len(rows) > limit
