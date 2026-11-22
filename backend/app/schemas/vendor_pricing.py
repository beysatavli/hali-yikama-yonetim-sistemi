from typing import Literal

from pydantic import BaseModel, ConfigDict, StrictBool, model_validator

from app.schemas.vendor_discovery import Money, PositiveId


PricingKind = Literal["carpets", "stains", "extras"]
PricingUnit = Literal["per_sqm", "per_carpet", "per_stain", "fixed"]


class PriceCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    catalog_id: PositiveId
    unit_price: Money
    pricing_unit: PricingUnit


class PriceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    unit_price: Money | None = None
    pricing_unit: PricingUnit | None = None
    is_active: StrictBool | None = None

    @model_validator(mode="after")
    def require_changes(self):
        if not self.model_fields_set or any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("En az bir alan gönderin; alanlar null olamaz.")
        return self
