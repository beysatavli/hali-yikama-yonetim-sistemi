from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.order import Order
from app.models.payment import Payment, Refund
from app.models.user import User
from app.models.vendor import Vendor
from app.repositories.search import matches_order
from app.schemas.admin_refund import AdminRefundDetail, AdminRefundPage, AdminRefundRead, AdminRefundStatus


def _refunds_query():
    return (
        select(
            Refund.id, Refund.payment_id, Payment.order_id, Order.order_number,
            User.full_name.label("customer_name"), Vendor.company_name.label("vendor_name"), Refund.status,
            Refund.amount, Refund.currency, Refund.created_at, Refund.refunded_at,
        )
        .select_from(Refund)
        .join(Payment, Payment.id == Refund.payment_id)
        .join(Order, Order.id == Payment.order_id)
        .join(User, User.id == Order.customer_id)
        .join(Vendor, Vendor.id == Order.vendor_id)
    )


def list_refunds(
    session: Session, *, q: str | None, status: AdminRefundStatus | None, offset: int, limit: int,
    vendor_id: int | None = None,
) -> AdminRefundPage:
    statement = _refunds_query()
    if vendor_id is not None:
        statement = statement.where(Order.vendor_id == vendor_id)
    if q:
        statement = statement.where(matches_order(q))
    if status:
        statement = statement.where(Refund.status == status)
    rows = session.execute(
        statement.order_by(Refund.created_at.desc(), Refund.id.desc()).offset(offset).limit(limit + 1)
    ).mappings().all()
    return AdminRefundPage(
        items=[AdminRefundRead.model_validate(row) for row in rows[:limit]],
        offset=offset, limit=limit, has_more=len(rows) > limit,
    )


def get_admin_refund(session: Session, refund_id: int) -> AdminRefundDetail | None:
    statement = _refunds_query().add_columns(
        Refund.reason, Refund.provider, Payment.amount.label("payment_amount"), Refund.updated_at,
    ).where(Refund.id == refund_id)
    row = session.execute(statement).mappings().one_or_none()
    return AdminRefundDetail.model_validate(row) if row is not None else None
