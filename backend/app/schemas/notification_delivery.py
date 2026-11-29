from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StringConstraints


ExternalChannel = Literal["email", "sms", "push"]
DeliveryStatus = Literal["pending", "submitted", "delivered", "failed", "cancelled"]
PushToken = Annotated[str, StringConstraints(min_length=1, max_length=2048, pattern=r"^[!-~]+$")]


class NotificationChannelWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: StrictBool
    device_token: PushToken | None = None


class NotificationChannelRead(BaseModel):
    channel: ExternalChannel
    enabled: bool


class DeliveryQuery(BaseModel):
    notification_id: int | None = Field(default=None, ge=1, le=2**63 - 1)
    channel: ExternalChannel | None = None
    status: DeliveryStatus | None = None
    offset: int = Field(default=0, ge=0, le=2**63 - 1)
    limit: int = Field(default=25, ge=1, le=100)


class DeliveryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    notification_id: int
    channel: ExternalChannel
    status: DeliveryStatus
    delivery_key: UUID
    send_attempts: int
    receipt_attempts: int
    submitted_at: datetime | None
    delivered_at: datetime | None
    error_code: str | None
    created_at: datetime


class DeliveryPage(BaseModel):
    items: list[DeliveryRead]
    has_more: bool
