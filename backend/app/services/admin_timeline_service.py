from pydantic import ValidationError
from sqlalchemy import BigInteger, JSON, String, cast, func, literal, null, select, union_all
from sqlalchemy.orm import Session

from app.models.admin_audit_log import AdminAuditLog
from app.models.appointment import Appointment
from app.models.carpet_analysis import CarpetAnalysis
from app.models.carpet_inspection import CarpetInspection
from app.models.carpet_stain import CarpetStain
from app.models.customer_feedback import CustomerComplaint
from app.models.delivery_confirmation import DeliveryConfirmation
from app.models.evidence import CarpetDamage, CarpetPhoto, MediaFile
from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.payment import Payment, Refund
from app.models.quality_control import QualityControlRecord
from app.models.quote import Quote
from app.models.quote_decision import QuoteDecision
from app.models.transport_task import TransportTask, TransportTaskStatusHistory
from app.schemas.carpet_analysis import FindingResult
from app.services.payment_service import PaymentService
from app.services.status_history_service import order_status_history, payment_status_history, refund_status_history


def _event(source, kind, event_id, occurred_at, status, *, reference=None, previous=None, item=None, details=None):
    return select(
        event_id.label("event_id"), occurred_at.label("occurred_at"), literal(kind).label("kind"),
        status.label("status"), (literal(None, type_=String) if previous is None else previous).label("previous_status"),
        (event_id if reference is None else reference).label("reference_id"),
        (literal(None, type_=BigInteger) if item is None else item).label("order_item_id"),
        (cast(null(), JSON) if details is None else details).label("details"),
    ).select_from(source)


def _carpet_event(order_id, model, kind, occurred_at, status, *, details=None):
    return _event(model, kind, model.id, occurred_at, status, item=model.order_item_id, details=details).join(
        OrderItem, OrderItem.id == model.order_item_id,
    ).where(OrderItem.order_id == order_id)


def get_admin_timeline(session: Session, order_id: int, *, offset: int, limit: int):
    order = order_status_history.c
    payment = payment_status_history.c
    refund = refund_status_history.c
    transport = TransportTaskStatusHistory
    stream = union_all(
        _event(Order, "order", Order.id, Order.created_at, literal("created")).where(Order.id == order_id),
        _event(OrderItem, "customer_declaration", OrderItem.id, OrderItem.created_at, literal("recorded"),
               item=OrderItem.id, details=func.json_build_object(
                   "name", OrderItem.declared_name, "carpet_type_id", OrderItem.declared_carpet_type_id,
                   "color", OrderItem.declared_color, "length_m", cast(OrderItem.declared_length_m, String),
                   "width_m", cast(OrderItem.declared_width_m, String), "sqm", cast(OrderItem.declared_sqm, String),
                   "has_stains", OrderItem.declared_has_stains, "condition", OrderItem.declared_condition_description,
                   "customer_note", OrderItem.customer_note,
               )).where(OrderItem.order_id == order_id),
        _event(order_status_history, "order_status", order.id, order.changed_at, order.new_status,
               previous=order.old_status, reference=order.order_id).where(order.order_id == order_id),
        _carpet_event(order_id, CarpetInspection, "inspection", CarpetInspection.inspected_at, literal("recorded"),
                      details=func.json_build_object(
                          "version", CarpetInspection.version_number, "length_m", cast(CarpetInspection.length_m, String),
                          "width_m", cast(CarpetInspection.width_m, String), "sqm", cast(CarpetInspection.sqm, String),
                          "has_stains", CarpetInspection.has_stains, "condition", CarpetInspection.condition_description,
                      )),
        _carpet_event(order_id, CarpetPhoto, "photo", CarpetPhoto.created_at, CarpetPhoto.phase),
        _event(CarpetAnalysis, "ai_analysis", CarpetAnalysis.id, CarpetAnalysis.analysed_at, CarpetAnalysis.status,
               reference=CarpetAnalysis.photo_id, item=CarpetAnalysis.order_item_id,
               details=func.json_build_object(
                   "model_name", CarpetAnalysis.model_name, "model_version", CarpetAnalysis.model_version,
                   "result", CarpetAnalysis.raw_result,
               ))
        .join(OrderItem, OrderItem.id == CarpetAnalysis.order_item_id).where(OrderItem.order_id == order_id),
        _carpet_event(order_id, CarpetStain, "stain", CarpetStain.created_at, CarpetStain.source),
        _carpet_event(order_id, CarpetDamage, "damage", CarpetDamage.created_at, CarpetDamage.source),
        _carpet_event(order_id, QualityControlRecord, "quality", QualityControlRecord.checked_at, QualityControlRecord.overall_result),
        _carpet_event(order_id, DeliveryConfirmation, "delivery_proof", DeliveryConfirmation.confirmed_at,
                      DeliveryConfirmation.delivery_type),
        _event(Quote, "quote", Quote.id, Quote.sent_at, Quote.quote_type)
        .where(Quote.order_id == order_id, Quote.sent_at.is_not(None)),
        _event(QuoteDecision, "decision", QuoteDecision.id, QuoteDecision.decided_at, QuoteDecision.decision,
               reference=QuoteDecision.quote_id).where(QuoteDecision.order_id == order_id),
        _event(Payment, "payment", Payment.id, Payment.paid_at, literal("verified"))
        .join(Order, Order.id == Payment.order_id).where(Order.id == order_id, PaymentService.payment_attempt_is_verified()),
        _event(payment_status_history, "payment_status", payment.id, payment.changed_at, payment.new_status,
               previous=payment.old_status, reference=payment.payment_id)
        .join(Payment, Payment.id == payment.payment_id).where(Payment.order_id == order_id),
        _event(refund_status_history, "refund_status", refund.id, refund.changed_at, refund.new_status,
               previous=refund.old_status, reference=refund.refund_id)
        .join(Refund, Refund.id == refund.refund_id).join(Payment, Payment.id == Refund.payment_id)
        .where(Payment.order_id == order_id),
        _event(transport, "transport", transport.id, transport.changed_at, transport.new_status,
               previous=transport.old_status, reference=transport.task_id)
        .join(TransportTask, TransportTask.id == transport.task_id)
        .join(Appointment, Appointment.id == TransportTask.appointment_id).where(Appointment.order_id == order_id),
        _event(CustomerComplaint, "complaint", CustomerComplaint.id, CustomerComplaint.created_at, literal("opened"))
        .where(CustomerComplaint.order_id == order_id),
        _event(AdminAuditLog, "complaint_status", AdminAuditLog.id, AdminAuditLog.occurred_at,
               AdminAuditLog.details["status"].as_string(), reference=CustomerComplaint.id,
               previous=AdminAuditLog.details["previous_status"].as_string())
        .join(CustomerComplaint, CustomerComplaint.id == AdminAuditLog.resource_id)
        .where(AdminAuditLog.resource_type == "customer_complaint",
               AdminAuditLog.action_type == "complaint_status_changed",
               AdminAuditLog.details["status"].as_string().is_not(None), CustomerComplaint.order_id == order_id),
    ).subquery()
    rows = session.execute(
        select(stream).order_by(stream.c.occurred_at.desc(), stream.c.kind, stream.c.event_id.desc())
        .offset(offset).limit(limit + 1)
    ).mappings().all()
    items = rows[:limit]
    for event in items:
        if event["kind"] == "ai_analysis":
            details = event["details"]
            try:
                details["result"] = FindingResult.model_validate(details["result"]) if event["status"] == "succeeded" else None
            except ValidationError:
                details["result"] = None
    return {"items": items, "offset": offset, "limit": limit, "has_more": len(rows) > limit}


def get_admin_order_photo(session: Session, order_id: int, photo_id: int):
    return session.execute(
        select(CarpetPhoto, MediaFile)
        .join(OrderItem, OrderItem.id == CarpetPhoto.order_item_id)
        .join(MediaFile, MediaFile.id == CarpetPhoto.media_file_id)
        .where(OrderItem.order_id == order_id, CarpetPhoto.id == photo_id)
    ).one_or_none()
