from calendar import monthrange
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, case, or_, select
from sqlalchemy.orm import Session

from app.auth.vendor_resources import STAFF_MANAGERS, resource_vendor
from app.models.subscription import VendorSubscription
from app.schemas.subscription import (
    BillingInterval, SubscriptionCreate, SubscriptionPage, SubscriptionRead, SubscriptionStatus,
)
from app.services.subscription_plan_service import get_plan


OPEN_STATUSES = ("trialing", "active", "past_due")


def require_subscription_owner(session: Session, user_id: int, vendor_id: int):
    vendor = resource_vendor(session, user_id, vendor_id, STAFF_MANAGERS, lock=True)
    if vendor.owner_user_id != user_id:
        raise PermissionError("Abonelik değişikliği için firma sahibi olmanız gerekiyor.")


def subscriptions_with_status(now: datetime):
    locally_managed = and_(
        VendorSubscription.provider_subscription_reference.is_(None),
        or_(
            VendorSubscription.status == "trialing",
            and_(VendorSubscription.status == "active", VendorSubscription.amount_per_period == 0),
        ),
    )
    local_period_ended = and_(locally_managed, VendorSubscription.current_period_ends_at <= now)
    effective_status = case(
        (and_(local_period_ended, VendorSubscription.cancel_at_period_end.is_(True)), "cancelled"),
        (local_period_ended, "expired"),
        else_=VendorSubscription.status,
    )
    statement = select(VendorSubscription, effective_status.label("effective_status"), locally_managed)
    return statement, effective_status


def read_subscription(row: VendorSubscription, status: SubscriptionStatus) -> SubscriptionRead:
    result = SubscriptionRead.model_validate(row)
    if status == row.status:
        return result
    return result.model_copy(update={
        "status": status,
        "cancelled_at": row.current_period_ends_at if status == "cancelled" else None,
    })


def list_subscriptions(
    session: Session, *, vendor_id: int | None, plan_id: int | None,
    status: SubscriptionStatus | None, offset: int, limit: int,
) -> SubscriptionPage:
    statement, effective_status = subscriptions_with_status(datetime.now(timezone.utc))
    if vendor_id is not None:
        statement = statement.where(VendorSubscription.vendor_id == vendor_id)
    if plan_id is not None:
        statement = statement.where(VendorSubscription.plan_id == plan_id)
    if status is not None:
        statement = statement.where(effective_status == status)
    rows = session.execute(statement.order_by(
        VendorSubscription.starts_at.desc(), VendorSubscription.id.desc(),
    ).offset(offset).limit(limit + 1)).all()
    return SubscriptionPage(
        items=[read_subscription(row, effective) for row, effective, _ in rows[:limit]],
        has_more=len(rows) > limit,
    )


def billing_period_end(start: datetime, interval: BillingInterval) -> datetime:
    year_delta, month_index = divmod(start.month - 1 + (1 if interval == "monthly" else 12), 12)
    year, month = start.year + year_delta, month_index + 1
    return start.replace(year=year, month=month, day=min(start.day, monthrange(year, month)[1]))


def start_subscription(
    session: Session, user_id: int, vendor_id: int, data: SubscriptionCreate,
) -> tuple[SubscriptionRead, bool]:
    require_subscription_owner(session, user_id, vendor_id)
    now = datetime.now(timezone.utc)
    statement, _ = subscriptions_with_status(now)
    current = session.execute(statement.where(
        VendorSubscription.vendor_id == vendor_id, VendorSubscription.status.in_(OPEN_STATUSES),
    ).with_for_update()).one_or_none()
    if current is not None:
        row, effective_status, _ = current
        if effective_status == row.status:
            if (row.plan_id, row.billing_interval) == (data.plan_id, data.billing_interval):
                return read_subscription(row, effective_status), False
            raise ValueError("Firmanın zaten açık bir aboneliği var.")
        row.status = effective_status
        if effective_status == "cancelled":
            row.cancelled_at = row.current_period_ends_at
        session.flush()

    plan = get_plan(session, data.plan_id, lock=True)
    if not plan.is_active:
        raise LookupError("Etkin abonelik paketi bulunamadı.")
    price = plan.monthly_price if data.billing_interval == "monthly" else plan.annual_price
    if price is None:
        raise ValueError("Bu pakette seçilen faturalama dönemi sunulmuyor.")

    trial_end = None
    if price > 0:
        already_trialed = session.scalar(select(VendorSubscription.id).where(
            VendorSubscription.vendor_id == vendor_id, VendorSubscription.plan_id == plan.id,
            VendorSubscription.trial_ends_at.is_not(None),
        ).limit(1))
        if plan.trial_days == 0 or already_trialed is not None:
            raise ValueError("Bu paket için ücretli abonelik kurulumu gerekiyor.")
        trial_end = now + timedelta(days=plan.trial_days)

    row = VendorSubscription(
        vendor_id=vendor_id, plan_id=plan.id, plan_code_snapshot=plan.plan_code, plan_name_snapshot=plan.name,
        billing_interval=data.billing_interval, amount_per_period=price,
        status="trialing" if trial_end else "active", starts_at=now, current_period_starts_at=now,
        current_period_ends_at=trial_end or billing_period_end(now, data.billing_interval), trial_ends_at=trial_end,
    )
    session.add(row)
    session.flush()
    session.refresh(row)
    result = SubscriptionRead.model_validate(row)
    session.commit()
    return result, True


def cancel_subscription(
    session: Session, user_id: int, vendor_id: int, subscription_id: int, *, at_period_end: bool,
) -> SubscriptionRead:
    require_subscription_owner(session, user_id, vendor_id)
    now = datetime.now(timezone.utc)
    statement, _ = subscriptions_with_status(now)
    selected = session.execute(statement.where(
        VendorSubscription.id == subscription_id, VendorSubscription.vendor_id == vendor_id,
    ).with_for_update()).one_or_none()
    if selected is None:
        raise LookupError("Firma aboneliği bulunamadı.")
    row, effective_status, locally_managed = selected
    if effective_status == "cancelled":
        return read_subscription(row, effective_status)
    if effective_status != row.status or not locally_managed:
        raise ValueError("Bu aboneliğin iptali bu uçtan yapılamıyor.")

    if at_period_end:
        if row.cancel_at_period_end:
            return read_subscription(row, effective_status)
        row.cancel_at_period_end = True
    else:
        row.cancel_at_period_end = False
        row.status = "cancelled"
        row.cancelled_at = now
    session.flush()
    session.refresh(row)
    result = SubscriptionRead.model_validate(row)
    session.commit()
    return result
