from collections import defaultdict
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.appointment_access import require_active_user
from app.auth.evidence_access import EVIDENCE_ROLES
from app.auth.vendor_access import has_vendor_role
from app.models.appointment import Appointment
from app.models.carpet_inspection import CarpetInspection
from app.models.carpet_type import CarpetType
from app.models.extra_service import ExtraService
from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.order_item_extra_service import OrderItemExtraService
from app.models.payment import Payment
from app.models.quote import Quote
from app.models.quote_decision import QuoteDecision
from app.models.quote_item import QuoteItem
from app.models.transport_task import TransportTask, TransportTaskStatusHistory
from app.models.user import User
from app.models.vendor import Vendor
from app.models.vendor_staff import VendorStaff
from app.services.carpet_service import CarpetService
from app.services.evidence_service import EvidenceService
from app.services.payment_service import PaymentService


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
            return item, order, "customer"
        if has_vendor_role(session, user_id, order.vendor_id, EVIDENCE_ROLES):
            return item, order, "facility"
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
                return item, order, "courier"
        raise LookupError("Sipariş halısı bulunamadı.")

    @staticmethod
    def facility_details(session: Session, user_id: int, item: OrderItem, order: Order):
        evidence = EvidenceService.list_evidence(session, user_id, item.id)
        customer_name = session.scalar(select(User.full_name).where(User.id == order.customer_id))
        inspection = session.scalar(
            select(CarpetInspection)
            .where(CarpetInspection.order_item_id == item.id)
            .order_by(CarpetInspection.version_number.desc())
            .limit(1)
        )
        type_id = inspection.carpet_type_id if inspection is not None else item.declared_carpet_type_id
        type_name = session.scalar(select(CarpetType.name).where(CarpetType.id == type_id))
        requested_extras = session.execute(
            select(ExtraService.id.label("extra_service_id"), ExtraService.name, OrderItemExtraService.customer_note)
            .join(OrderItemExtraService, OrderItemExtraService.extra_service_id == ExtraService.id)
            .where(OrderItemExtraService.order_item_id == item.id)
            .order_by(OrderItemExtraService.id)
        ).mappings().all()
        accepted_quote_id = session.scalar(
            select(QuoteDecision.quote_id).join(Quote, Quote.id == QuoteDecision.quote_id)
            .where(QuoteDecision.order_id == order.id, QuoteDecision.decision == "accepted", Quote.quote_type == "final")
        )
        accepted_extras = session.execute(
            select(QuoteItem.id.label("quote_item_id"), QuoteItem.extra_service_id, QuoteItem.description,
                   QuoteItem.quantity, QuoteItem.pricing_unit)
            .where(QuoteItem.quote_id == accepted_quote_id, QuoteItem.order_item_id == item.id,
                   QuoteItem.line_type == "extra_service")
            .order_by(QuoteItem.id)
        ).mappings().all() if accepted_quote_id is not None else []
        return {
            "customer_name": customer_name,
            "carpet_type_name": type_name,
            "inspection": inspection,
            "requested_extra_services": [dict(row) for row in requested_extras],
            "accepted_quote_id": accepted_quote_id,
            "accepted_extra_services": [dict(row) for row in accepted_extras],
            "evidence": evidence,
        }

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
        page = rows[:limit]
        payments_by_order: dict[int, list[Payment]] = defaultdict(list)
        if page:
            order_ids = [order.id for _, order, _ in page]
            payments = session.scalars(
                select(Payment)
                .join(Order, Order.id == Payment.order_id)
                .where(Order.id.in_(order_ids), Order.customer_id == user_id,
                       PaymentService.payment_attempt_is_verified())
                .order_by(Payment.paid_at.desc(), Payment.id.desc())
            )
            for payment in payments:
                payments_by_order[payment.order_id].append(payment)
        history = []
        for item, order, company_name in page:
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
                "inspections": inspections, "quotes": quotes, "payments": payments_by_order[order.id],
                "photos": photos, "stains": stains, "damages": damages, "links": links,
                "appointments": appointments, "tasks": tasks, "task_history": task_history,
            })
        return carpet, history, len(rows) > limit
