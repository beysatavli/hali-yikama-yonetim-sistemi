from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StrictBool, StringConstraints, model_validator

from app.schemas.vendor_discovery import Money


BillingInterval = Literal["monthly", "annual"]
SubscriptionStatus = Literal["trialing", "active", "past_due", "cancelled", "expired"]
ResourceId = Annotated[int, Field(gt=0, le=2**63 - 1)]
Quota = Annotated[int, Field(gt=0, le=2**31 - 1, strict=True)]


def normalize_plan_code(value):
    return value.strip().lower() if isinstance(value, str) else value


PlanCode = Annotated[
    str, StringConstraints(min_length=2, max_length=40, pattern=r"^[^\x00]+$"),
    BeforeValidator(normalize_plan_code),
]


class PlanWrite(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    plan_code: PlanCode
    name: str = Field(min_length=1, max_length=100, pattern=r"^[^\x00]+$")
    description: str | None = Field(default=None, min_length=1, max_length=2000, pattern=r"^[^\x00]+$")
    monthly_price: Money | None = None
    annual_price: Money | None = None
    trial_days: int = Field(default=0, ge=0, le=32767, strict=True)
    max_staff_count: Quota | None = None
    max_monthly_orders: Quota | None = None
    sponsored_listing: StrictBool = False

    @model_validator(mode="after")
    def require_price(self):
        if self.monthly_price is None and self.annual_price is None:
            raise ValueError("Aylık veya yıllık paket fiyatı girilmelidir.")
        return self


class PlanCreate(PlanWrite):
    is_active: StrictBool = True


class PlanStatus(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_active: StrictBool


class PlanRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    plan_code: str
    name: str
    description: str | None
    monthly_price: Decimal | None
    annual_price: Decimal | None
    trial_days: int
    max_staff_count: int | None
    max_monthly_orders: int | None
    sponsored_listing: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime


class PlanPage(BaseModel):
    items: list[PlanRead]
    has_more: bool


class SubscriptionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    plan_id: ResourceId
    billing_interval: BillingInterval


class SubscriptionCancel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    at_period_end: StrictBool = True


class SubscriptionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    vendor_id: int
    plan_id: int
    plan_code_snapshot: str
    plan_name_snapshot: str
    billing_interval: BillingInterval
    amount_per_period: Decimal
    currency: str
    status: SubscriptionStatus
    starts_at: datetime
    current_period_starts_at: datetime
    current_period_ends_at: datetime
    trial_ends_at: datetime | None
    cancel_at_period_end: bool
    cancelled_at: datetime | None
    created_at: datetime
    updated_at: datetime


class SubscriptionPage(BaseModel):
    items: list[SubscriptionRead]
    has_more: bool


class SubscriptionUsage(BaseModel):
    plan_name: str | None
    active_staff_count: int
    max_staff_count: int | None
    monthly_order_count: int
    max_monthly_orders: int | None
    order_window_ends_at: datetime
    sponsored_listing: bool
