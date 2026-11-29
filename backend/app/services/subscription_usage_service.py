from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.order import Order
from app.models.subscription import SubscriptionPlan, VendorSubscription
from app.models.vendor import Vendor
from app.models.vendor_staff import VendorStaff
from app.schemas.subscription import SubscriptionUsage
from app.services.report_calendar import REPORT_TIMEZONE, add_calendar_months


class SubscriptionLimitReached(ValueError):
    pass


def active_plan_conditions(now: datetime):
    return (
        VendorSubscription.status.in_(("trialing", "active")),
        VendorSubscription.current_period_starts_at <= now,
        VendorSubscription.current_period_ends_at > now,
    )


def sponsored_subscription_exists():
    return (
        select(VendorSubscription.id)
        .join(SubscriptionPlan, SubscriptionPlan.id == VendorSubscription.plan_id)
        .where(
            VendorSubscription.vendor_id == Vendor.id, SubscriptionPlan.sponsored_listing.is_(True),
            *active_plan_conditions(datetime.now(timezone.utc)),
        ).correlate(Vendor).exists()
    )


def _current_plan(session: Session, vendor_id: int, now: datetime, *, lock: bool = False):
    statement = (
        select(SubscriptionPlan, VendorSubscription.plan_name_snapshot)
        .join(VendorSubscription, VendorSubscription.plan_id == SubscriptionPlan.id)
        .where(VendorSubscription.vendor_id == vendor_id, *active_plan_conditions(now))
    )
    if lock:
        statement = statement.with_for_update(of=SubscriptionPlan, read=True)
    return session.execute(statement).one_or_none()


def _month_window(now: datetime) -> tuple[datetime, datetime]:
    start = now.astimezone(REPORT_TIMEZONE).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return start, add_calendar_months(start, 1)


def _monthly_orders(session: Session, vendor_id: int, window: tuple[datetime, datetime]) -> int:
    start, end = window
    return session.scalar(select(func.count(Order.id)).where(
        Order.vendor_id == vendor_id, Order.created_at >= start, Order.created_at < end,
    ))


def _active_staff(session: Session, vendor_id: int, now: datetime) -> int:
    return session.scalar(select(func.count(VendorStaff.id)).where(
        VendorStaff.vendor_id == vendor_id, VendorStaff.is_active.is_(True),
        VendorStaff.joined_at <= now, VendorStaff.left_at.is_(None),
    ))


def read_subscription_usage(session: Session, vendor_id: int) -> SubscriptionUsage:
    now = datetime.now(timezone.utc)
    selected = _current_plan(session, vendor_id, now)
    plan, plan_name = selected if selected is not None else (None, None)
    window = _month_window(now)
    return SubscriptionUsage(
        plan_name=plan_name, active_staff_count=_active_staff(session, vendor_id, now),
        max_staff_count=plan.max_staff_count if plan is not None else None,
        monthly_order_count=_monthly_orders(session, vendor_id, window),
        max_monthly_orders=plan.max_monthly_orders if plan is not None else None,
        order_window_ends_at=window[1], sponsored_listing=bool(plan and plan.sponsored_listing),
    )


def require_order_capacity(session: Session, vendor_id: int) -> None:
    # The caller locks the vendor before counting and creating an order.
    now = datetime.now(timezone.utc)
    selected = _current_plan(session, vendor_id, now, lock=True)
    limit = selected[0].max_monthly_orders if selected is not None else None
    if limit is not None:
        # Order.created_at uses the database transaction timestamp.
        created_at = session.scalar(select(func.now()))
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        if _monthly_orders(session, vendor_id, _month_window(created_at)) >= limit:
            raise SubscriptionLimitReached("Firma aylık sipariş limitine ulaştı.")


def require_staff_capacity(session: Session, vendor_id: int) -> None:
    # The caller locks the vendor before counting and activating a membership.
    now = datetime.now(timezone.utc)
    selected = _current_plan(session, vendor_id, now, lock=True)
    limit = selected[0].max_staff_count if selected is not None else None
    if limit is not None and _active_staff(session, vendor_id, now) >= limit:
        raise SubscriptionLimitReached("Firma aktif personel limitine ulaştı.")
