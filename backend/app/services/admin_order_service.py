from sqlalchemy import and_, func, literal, select, union_all
from sqlalchemy.orm import Session

from app.enums.order_status import OrderStatus
from app.models.appointment import Appointment
from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.payment import Payment
from app.models.quote import Quote
from app.models.quote_decision import QuoteDecision
from app.models.quote_item import QuoteItem
from app.models.transport_task import TransportTask, TransportTaskStatusHistory
from app.models.user import User
from app.models.vendor import Vendor
from app.repositories.search import matches_order
from app.schemas.admin_order import AdminOrderCarpet, AdminOrderDetail, AdminOrderEvent, AdminOrderPage, AdminOrderRead
from app.services.payment_service import PaymentService


HISTORY_LIMIT = 100


def _summary_query():
    selected_quote = (
        select(Quote.id)
        .where(Quote.order_id == Order.id, Quote.status == "sent")
        .order_by((Quote.quote_type == "final").desc(), Quote.version_number.desc())
        .limit(1).correlate(Order).scalar_subquery()
    )
    selected_payment = (
        select(Payment.id)
        .where(Payment.order_id == Order.id)
        .order_by((Payment.status == "succeeded").desc(), Payment.id.desc())
        .limit(1).correlate(Order).scalar_subquery()
    )
    quoted_total = (
        select(func.sum(QuoteItem.line_total))
        .where(QuoteItem.quote_id == Quote.id)
        .correlate(Quote).scalar_subquery()
    )
    carpet_count = (
        select(func.count()).select_from(OrderItem).where(OrderItem.order_id == Order.id)
        .correlate(Order).scalar_subquery()
    )
    return (
        select(
            Order.id, Order.order_number, User.full_name.label("customer_name"),
            Vendor.company_name.label("vendor_name"), carpet_count.label("carpet_count"),
            Order.created_at, Order.updated_at, Order.status, Quote.quote_type,
            func.coalesce(QuoteDecision.total_amount, quoted_total).label("amount"),
            func.coalesce(QuoteDecision.currency, Quote.currency).label("currency"),
            Payment.status.label("payment_status"), PaymentService.verified_payment_exists().label("payment_verified"),
        )
        .select_from(Order)
        .join(User, User.id == Order.customer_id)
        .join(Vendor, Vendor.id == Order.vendor_id)
        .outerjoin(Quote, Quote.id == selected_quote)
        .outerjoin(QuoteDecision, and_(QuoteDecision.quote_id == Quote.id, QuoteDecision.decision == "accepted"))
        .outerjoin(Payment, Payment.id == selected_payment)
    )


def list_admin_orders(
    session: Session, *, q: str | None, status: OrderStatus | None, offset: int, limit: int,
) -> AdminOrderPage:
    statement = _summary_query()
    if status is not None:
        statement = statement.where(Order.status == status.value)
    if q:
        statement = statement.where(matches_order(q))
    rows = session.execute(
        statement.order_by(Order.created_at.desc(), Order.id.desc()).offset(offset).limit(limit + 1)
    ).mappings().all()
    return AdminOrderPage(
        items=[AdminOrderRead.model_validate(row) for row in rows[:limit]],
        offset=offset, limit=limit, has_more=len(rows) > limit,
    )


def get_admin_order(session: Session, order_id: int) -> AdminOrderDetail | None:
    order = session.execute(_summary_query().where(Order.id == order_id)).mappings().one_or_none()
    if order is None:
        return None
    carpets = session.scalars(select(OrderItem).where(OrderItem.order_id == order_id).order_by(OrderItem.id)).all()
    history = _order_history(session, order_id)
    return AdminOrderDetail(
        **order,
        carpets=[AdminOrderCarpet.model_validate(item) for item in carpets],
        history=[AdminOrderEvent.model_validate(event) for event in history[:HISTORY_LIMIT]],
        has_more_history=len(history) > HISTORY_LIMIT,
    )


def _order_history(session: Session, order_id: int):
    history = union_all(
        select(
            Order.created_at.label("occurred_at"), literal("order").label("kind"),
            literal("created").label("status"), Order.id.label("reference_id"), Order.id.label("sequence"),
        ).where(Order.id == order_id),
        select(Quote.sent_at, literal("quote"), Quote.quote_type, Quote.id, Quote.id)
        .where(Quote.order_id == order_id, Quote.sent_at.is_not(None)),
        select(QuoteDecision.decided_at, literal("decision"), QuoteDecision.decision, QuoteDecision.quote_id, QuoteDecision.id)
        .where(QuoteDecision.order_id == order_id),
        select(Payment.paid_at, literal("payment"), literal("verified"), Payment.id, Payment.id)
        .join(Order, Order.id == Payment.order_id)
        .where(Order.id == order_id, Payment.status == "succeeded", PaymentService.verified_payment_exists()),
        select(TransportTaskStatusHistory.changed_at, literal("transport"), TransportTaskStatusHistory.new_status,
               TransportTask.id, TransportTaskStatusHistory.id)
        .join(TransportTask, TransportTask.id == TransportTaskStatusHistory.task_id)
        .join(Appointment, Appointment.id == TransportTask.appointment_id)
        .where(Appointment.order_id == order_id),
    ).subquery()
    return session.execute(
        select(history.c.occurred_at, history.c.kind, history.c.status, history.c.reference_id)
        .order_by(history.c.occurred_at.desc(), history.c.kind, history.c.sequence.desc()).limit(HISTORY_LIMIT + 1)
    ).mappings().all()
