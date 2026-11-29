from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel


AdminPaymentStatus = Literal["pending", "processing", "failed", "cancelled", "verified", "unverified"]


class AdminPaymentRead(BaseModel):
    id: int
    order_id: int
    order_number: str
    customer_name: str
    vendor_name: str
    status: AdminPaymentStatus
    provider: str
    amount: Decimal
    currency: Literal["TRY"]
    created_at: datetime
    paid_at: datetime | None


class AdminPaymentSummary(BaseModel):
    attempt_count: int
    verified_count: int
    gross_collected: Decimal
    currency: Literal["TRY"] = "TRY"


class AdminPaymentPage(BaseModel):
    items: list[AdminPaymentRead]
    summary: AdminPaymentSummary
    offset: int
    limit: int
    has_more: bool
