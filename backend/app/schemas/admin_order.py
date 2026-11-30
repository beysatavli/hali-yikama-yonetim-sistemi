from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.enums.order_status import OrderStatus
from app.schemas.carpet_analysis import FindingResult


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


class AdminTimelineEvent(BaseModel):
    event_id: int
    occurred_at: datetime
    kind: Literal[
        "order", "order_status", "inspection", "photo", "stain", "damage", "quote", "decision",
        "payment", "payment_status", "refund_status", "transport", "quality", "delivery_proof", "complaint",
        "complaint_status", "ai_analysis", "customer_declaration",
    ]
    status: str
    previous_status: str | None
    reference_id: int
    order_item_id: int | None
    details: dict[str, str | int | bool | FindingResult | None] | None


class AdminTimelinePage(BaseModel):
    items: list[AdminTimelineEvent]
    offset: int
    limit: int
    has_more: bool


class AdminOrderCancellation(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    reason: str = Field(min_length=1, max_length=500)
