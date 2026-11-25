from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel


PayoutStatus = Literal["pending", "processing", "succeeded", "failed", "cancelled"]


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
