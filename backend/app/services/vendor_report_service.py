from datetime import date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import BigInteger, Date, DateTime, Numeric, String, cast, column, func, literal, select, table, union_all
from sqlalchemy.orm import Session

from app.enums.order_status import OrderStatus
from app.models.order import Order
from app.models.payment import Payment, Refund
from app.schemas.vendor_report import VendorReport, VendorReportBucket, VendorReportQuery
from app.services.payment_service import PaymentService
from app.services.report_calendar import REPORT_TIMEZONE, bucket_edges


commissions = table("vendor_commissions", column("payment_id", BigInteger), column("vendor_id", BigInteger),
                    column("commission_amount", Numeric(20, 2)))
payouts = table("vendor_payouts", column("vendor_id", BigInteger), column("amount", Numeric(20, 2)),
                column("status", String), column("paid_at", DateTime(timezone=True)),
                column("verified_at", DateTime(timezone=True)))


def _edges(today: date, query: VendorReportQuery) -> list[date]:
    if query.period != "custom":
        return bucket_edges(today, query.period)
    assert query.start_date is not None and query.end_date is not None
    count = (query.end_date - query.start_date).days + 1
    step = 1 if count <= 14 else 7 if count <= 62 else 30
    return [query.start_date + timedelta(days=day) for day in range(0, count, step)] + [query.end_date + timedelta(days=1)]


def _local_day(stamp):
    return cast(func.timezone(REPORT_TIMEZONE.key, stamp), Date).label("day")


def get_vendor_report(session: Session, *, vendor_id: int, today: date, query: VendorReportQuery) -> VendorReport:
    edges = _edges(today, query)
    start, end = (datetime.combine(day, time.min, REPORT_TIMEZONE) for day in (edges[0], edges[-1]))
    zero = literal(0)
    orders = (
        select(
            _local_day(Order.created_at), func.count().label("orders"),
            func.count().filter(Order.status == OrderStatus.DELIVERED).label("delivered"),
            zero.label("gross"), zero.label("commission"), zero.label("refunded"), zero.label("paid_out"),
        )
        .where(Order.vendor_id == vendor_id, Order.created_at >= start, Order.created_at < end)
        .group_by("day")
    )
    if query.status is not None:
        orders = orders.where(Order.status == query.status)
    captured = (
        select(
            _local_day(Payment.paid_at), zero, zero, func.sum(Payment.amount),
            func.coalesce(func.sum(commissions.c.commission_amount), 0), zero, zero,
        )
        .select_from(Payment).join(Order, Order.id == Payment.order_id)
        .outerjoin(commissions, (commissions.c.payment_id == Payment.id) & (commissions.c.vendor_id == Order.vendor_id))
        .where(Order.vendor_id == vendor_id, Payment.paid_at >= start, Payment.paid_at < end,
               PaymentService.payment_attempt_is_verified())
        .group_by("day")
    )
    refunded = (
        select(_local_day(Refund.refunded_at), zero, zero, zero, zero, func.sum(Refund.amount), zero)
        .select_from(Refund).join(Payment, Payment.id == Refund.payment_id).join(Order, Order.id == Payment.order_id)
        .where(Order.vendor_id == vendor_id, Refund.status == "succeeded", Refund.verified_at.is_not(None),
               Refund.refunded_at >= start, Refund.refunded_at < end, PaymentService.payment_attempt_is_verified())
        .group_by("day")
    )
    paid_out = (
        select(_local_day(payouts.c.paid_at), zero, zero, zero, zero, zero, func.sum(payouts.c.amount))
        .where(payouts.c.vendor_id == vendor_id, payouts.c.status == "succeeded", payouts.c.verified_at.is_not(None),
               payouts.c.paid_at >= start, payouts.c.paid_at < end)
        .group_by("day")
    )
    rows = session.execute(union_all(orders, captured, refunded, paid_out)).mappings().all()
    buckets = []
    for lower, upper in zip(edges, edges[1:]):
        relevant = [row for row in rows if lower <= row["day"] < upper]
        buckets.append(VendorReportBucket(
            start_date=lower, end_date_exclusive=upper,
            order_count=sum(row["orders"] for row in relevant),
            delivered_order_count=sum(row["delivered"] for row in relevant),
            verified_gross_collected=sum((row["gross"] for row in relevant), Decimal(0)),
        ))
    return VendorReport(
        period=query.period, start_date=edges[0], end_date_exclusive=edges[-1],
        order_count=sum(bucket.order_count for bucket in buckets),
        delivered_order_count=sum(bucket.delivered_order_count for bucket in buckets),
        verified_gross_collected=sum((bucket.verified_gross_collected for bucket in buckets), Decimal(0)),
        commission_amount=sum((row["commission"] for row in rows), Decimal(0)),
        refunded_amount=sum((row["refunded"] for row in rows), Decimal(0)),
        paid_out_amount=sum((row["paid_out"] for row in rows), Decimal(0)),
        buckets=buckets,
    )
