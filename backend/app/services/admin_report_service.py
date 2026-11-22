from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import Date, cast, func, select
from sqlalchemy.orm import Session

from app.enums.order_status import OrderStatus
from app.models.order import Order
from app.models.payment import Payment
from app.models.vendor import Vendor
from app.schemas.admin_report import AdminReport, AdminReportBucket, ReportPeriod
from app.services.payment_service import PaymentService


REPORT_TIMEZONE = ZoneInfo("Europe/Istanbul")
VENDOR_LIMIT = 10


def _next_month(day: date) -> date:
    return (day.replace(day=28) + timedelta(days=4)).replace(day=1)


def _bucket_edges(today: date, period: ReportPeriod) -> list[date]:
    if period == "yearly":
        return [date(today.year, month, 1) for month in range(1, 13)] + [date(today.year + 1, 1, 1)]
    if period == "weekly":
        monday = today - timedelta(days=today.weekday())
        return [monday + timedelta(days=day) for day in range(8)]

    start = today.replace(day=1)
    end = _next_month(start)
    return [start + timedelta(days=day) for day in range(0, (end - start).days, 7)] + [end]


def get_admin_report(session: Session, *, today: date, period: ReportPeriod) -> AdminReport:
    edges = _bucket_edges(today, period)
    start = datetime.combine(edges[0], time.min, REPORT_TIMEZONE)
    end = datetime.combine(edges[-1], time.min, REPORT_TIMEZONE)
    report_orders = (
        select(
            cast(func.timezone(REPORT_TIMEZONE.key, Order.created_at), Date).label("local_day"),
            Order.vendor_id, Order.status,
        )
        .where(Order.created_at >= start, Order.created_at < end)
        .cte("report_orders")
    )
    delivered = report_orders.c.status == OrderStatus.DELIVERED.value
    daily = (
        select(
            report_orders.c.local_day, func.count().label("order_count"),
            func.count().filter(delivered).label("delivered_order_count"),
        )
        .group_by(report_orders.c.local_day)
        .subquery()
    )
    by_vendor = (
        select(
            Vendor.id.label("vendor_id"), Vendor.company_name.label("vendor_name"),
            func.count().label("order_count"), func.count().filter(delivered).label("delivered_order_count"),
        )
        .select_from(report_orders)
        .join(Vendor, Vendor.id == report_orders.c.vendor_id)
        .group_by(Vendor.id, Vendor.company_name)
        .order_by(func.count().desc(), Vendor.id)
        .limit(VENDOR_LIMIT)
        .subquery()
    )
    # Payment belongs to the period of capture, regardless of the order's creation date.
    captured = (
        select(func.coalesce(func.sum(Payment.amount), 0))
        .select_from(Payment)
        .join(Order, Order.id == Payment.order_id)
        .where(
            Payment.status == "succeeded", Payment.paid_at >= start, Payment.paid_at < end,
            PaymentService.payment_attempt_is_verified(),
        )
        .scalar_subquery()
    )
    report = session.execute(select(
        select(func.json_agg(daily.table_valued())).scalar_subquery().label("daily"),
        select(func.json_agg(by_vendor.table_valued())).scalar_subquery().label("vendors"),
        captured.label("gross"),
    )).mappings().one()

    counts_by_day = {date.fromisoformat(row["local_day"]): row for row in report["daily"] or []}
    buckets = [
        AdminReportBucket(
            start_date=lower, end_date_exclusive=upper,
            order_count=sum(
                counts_by_day[day]["order_count"] for day in counts_by_day if lower <= day < upper
            ),
        )
        for lower, upper in zip(edges, edges[1:])
    ]
    vendors = sorted(report["vendors"] or [], key=lambda row: (-row["order_count"], row["vendor_id"]))
    return AdminReport(
        period=period, start_date=edges[0], end_date_exclusive=edges[-1],
        order_count=sum(row["order_count"] for row in counts_by_day.values()),
        delivered_order_count=sum(row["delivered_order_count"] for row in counts_by_day.values()),
        verified_gross_collected=report["gross"], buckets=buckets, vendors=vendors,
    )
