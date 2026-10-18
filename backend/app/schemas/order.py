from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class OrderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vendor_id: int = Field(gt=0)
    pickup_address: str = Field(min_length=5, max_length=500)
    estimated_total: Decimal | None = Field(default=None, ge=0)
