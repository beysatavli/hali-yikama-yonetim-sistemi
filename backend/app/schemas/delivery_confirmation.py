from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class DeliveryQRRead(BaseModel):
    transport_task_id: int
    order_item_id: int
    qr_payload: str
    expires_at: datetime


class DeliveryConfirmationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    qr_payload: str = Field(min_length=1, max_length=2048)


class DeliveryConfirmationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    confirmation_code: UUID
    transport_task_id: int
    order_item_id: int
    delivery_type: Literal["delivery", "return"]
    confirmation_method: Literal["qr", "otp", "digital_signature"]
    recipient_name: str
    confirmed_at: datetime
