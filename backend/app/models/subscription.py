from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, Numeric, SmallInteger, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class SubscriptionPlan(Base):
    __tablename__ = "subscription_plans"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    plan_code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)
    monthly_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    annual_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    trial_days: Mapped[int] = mapped_column(SmallInteger, server_default=text("0"))
    max_staff_count: Mapped[int | None] = mapped_column(Integer)
    max_monthly_orders: Mapped[int | None] = mapped_column(Integer)
    sponsored_listing: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class VendorSubscription(Base):
    __tablename__ = "vendor_subscriptions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    vendor_id: Mapped[int] = mapped_column(ForeignKey("vendors.id", ondelete="RESTRICT"))
    plan_id: Mapped[int] = mapped_column(ForeignKey("subscription_plans.id", ondelete="RESTRICT"))
    plan_code_snapshot: Mapped[str] = mapped_column(String(40))
    plan_name_snapshot: Mapped[str] = mapped_column(String(100))
    billing_interval: Mapped[str] = mapped_column(String(10))
    amount_per_period: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(String(3), server_default=text("'TRY'"))
    status: Mapped[str] = mapped_column(String(20), server_default=text("'trialing'"))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    current_period_starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    current_period_ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    trial_ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancel_at_period_end: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    provider_subscription_reference: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
