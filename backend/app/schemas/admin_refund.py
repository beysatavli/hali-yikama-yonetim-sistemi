from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


AdminRefundStatus = Literal["pending", "processing", "succeeded", "failed", "cancelled"]


class AdminRefundRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    payment_id: Annotated[int, Field(gt=0, le=2**63 - 1, strict=True)]
    amount: Annotated[Decimal, Field(gt=0, max_digits=20, decimal_places=2, allow_inf_nan=False)]
    reason: str = Field(min_length=1, max_length=500)
    idempotency_key: UUID


class DemoRefundResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    outcome: Literal["succeeded", "failed"]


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
