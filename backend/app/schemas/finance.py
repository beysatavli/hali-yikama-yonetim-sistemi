from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


PayoutStatus = Literal["pending", "processing", "succeeded", "failed", "cancelled"]


class VendorCommissionWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    commission_rate: Decimal = Field(ge=0, le=100, max_digits=5, decimal_places=2, allow_inf_nan=False)


class VendorCommissionRateRead(BaseModel):
    vendor_id: int
    commission_rate: Decimal


class CommissionRead(BaseModel):
    id: int
    payment_id: int
    order_id: int
    vendor_id: int
    vendor_name: str
    gross_amount: Decimal
    commission_rate: Decimal
    commission_amount: Decimal
    vendor_net_amount: Decimal
    currency: str
    created_at: datetime


class PayoutRead(BaseModel):
    id: int
    vendor_id: int
    vendor_name: str
    amount: Decimal
    currency: str
    status: PayoutStatus
    provider: str
    requested_at: datetime
    paid_at: datetime | None
