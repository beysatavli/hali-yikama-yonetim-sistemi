from sqlalchemy import case, func, select, true
from sqlalchemy.orm import Session

from app.models.order import Order
from app.models.payment import Payment
from app.models.user import User
from app.models.vendor import Vendor
from app.repositories.search import matches_order
from app.schemas.admin_payment import AdminPaymentPage, AdminPaymentRead, AdminPaymentStatus, AdminPaymentSummary
from app.services.payment_service import PaymentService


def list_payments(
    session: Session, *, q: str | None, status: AdminPaymentStatus | None, offset: int, limit: int,
    vendor_id: int | None = None,
) -> AdminPaymentPage:
    verified = PaymentService.payment_attempt_is_verified()
    attempt_status = case(
        (Payment.status != "succeeded", Payment.status),
        (verified, "verified"),
        else_="unverified",
    )
    statement = (
        select(
            Payment.id, Payment.order_id, Order.order_number, User.full_name.label("customer_name"),
            Vendor.company_name.label("vendor_name"), attempt_status.label("status"), Payment.amount,
            Payment.currency, Payment.provider, Payment.created_at, Payment.paid_at,
        )
        .select_from(Payment)
        .join(Order, Order.id == Payment.order_id)
        .join(User, User.id == Order.customer_id)
        .join(Vendor, Vendor.id == Order.vendor_id)
    )
    if vendor_id is not None:
        statement = statement.where(Order.vendor_id == vendor_id)
    if q:
        statement = statement.where(matches_order(q))
    matches = statement.subquery()
    filtered = select(matches)
    if status:
        filtered = filtered.where(matches.c.status == status)
    attempts = filtered.cte("filtered_payments")
    is_verified = attempts.c.status == "verified"
    summary = select(
        func.count().label("attempt_count"),
        func.count().filter(is_verified).label("verified_count"),
        func.coalesce(func.sum(attempts.c.amount).filter(is_verified), 0).label("gross_collected"),
    ).subquery()
    ordering = (attempts.c.created_at.desc(), attempts.c.id.desc())
    page = select(attempts).order_by(*ordering).offset(offset).limit(limit + 1).subquery()
    rows = session.execute(
        select(summary, page).outerjoin_from(summary, page, true())
        .order_by(page.c.created_at.desc(), page.c.id.desc())
    ).mappings().all()
    # The summary survives an empty page, and both use the same database snapshot.
    items = [row for row in rows if row["id"] is not None]
    totals = rows[0]
    return AdminPaymentPage(
        items=[AdminPaymentRead.model_validate({
            **row, "paid_at": row["paid_at"] if row["status"] == "verified" else None,
        }) for row in items[:limit]],
        summary=AdminPaymentSummary(
            attempt_count=totals["attempt_count"], verified_count=totals["verified_count"],
            gross_collected=totals["gross_collected"],
        ),
        offset=offset, limit=limit, has_more=len(items) > limit,
    )
