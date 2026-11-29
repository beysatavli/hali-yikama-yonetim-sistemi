from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel


AdminRefundStatus = Literal["pending", "processing", "succeeded", "failed", "cancelled"]


class AdminRefundRead(BaseModel):
    id: int
    payment_id: int
    order_id: int
    order_number: str
    customer_name: str
    vendor_name: str
    status: AdminRefundStatus
    amount: Decimal
    currency: Literal["TRY"]
    created_at: datetime
    refunded_at: datetime | None


class AdminRefundDetail(AdminRefundRead):
    reason: str
    provider: str
    payment_amount: Decimal
    updated_at: datetime


class AdminRefundPage(BaseModel):
    items: list[AdminRefundRead]
    offset: int
    limit: int
    has_more: bool
