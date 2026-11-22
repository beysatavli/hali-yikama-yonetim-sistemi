from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.enums.order_status import OrderStatus


class AdminOrderRead(BaseModel):
    id: int
    order_number: str
    customer_name: str
    vendor_name: str
    carpet_count: int
    created_at: datetime
    status: OrderStatus
    quote_type: Literal["estimate", "final"] | None
    amount: Decimal | None
    currency: str | None
    payment_status: Literal["pending", "processing", "succeeded", "failed", "cancelled"] | None
    payment_verified: bool


class AdminOrderPage(BaseModel):
    items: list[AdminOrderRead]
    offset: int
    limit: int
    has_more: bool


class AdminOrderCarpet(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    declared_name: str
    declared_sqm: Decimal | None


class AdminOrderEvent(BaseModel):
    occurred_at: datetime
    kind: Literal["order", "quote", "decision", "payment", "transport"]
    status: str
    reference_id: int


class AdminOrderDetail(AdminOrderRead):
    updated_at: datetime
    carpets: list[AdminOrderCarpet]
    history: list[AdminOrderEvent]
    has_more_history: bool
