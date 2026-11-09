from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ExtraServicePriceCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vendor_id: int = Field(gt=0)
    extra_service_id: int = Field(gt=0)
    pricing_unit: Literal["per_carpet", "per_sqm", "per_stain", "fixed"]
    unit_price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
