from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.campaign import PublicCampaignRead


ComparisonId = Annotated[int, Field(gt=0, le=2**63 - 1)]
ComparisonArea = Annotated[Decimal, Field(
    gt=0, le=Decimal("999999.999999"), decimal_places=6, allow_inf_nan=False,
)]


class VendorComparisonQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vendor_ids: list[ComparisonId] = Field(min_length=2, max_length=6)
    district_id: ComparisonId
    carpet_type_id: ComparisonId
    area_sqm: ComparisonArea

    @field_validator("vendor_ids")
    @classmethod
    def distinct_vendors(cls, vendor_ids: list[int]) -> list[int]:
        if len(set(vendor_ids)) != len(vendor_ids):
            raise ValueError("Karşılaştırma için farklı firmalar seçin.")
        return vendor_ids


class VendorComparisonItem(BaseModel):
    vendor_id: int
    company_name: str
    average_rating: float | None
    review_count: int
    estimated_service_days: int | None
    next_available_pickup: datetime | None
    price_per_sqm: str
    pickup_fee: str
    delivery_fee: str
    minimum_order_amount: str
    estimated_total_amount: str
    below_minimum: bool
    campaigns: list[PublicCampaignRead]


class VendorComparison(BaseModel):
    district_id: int
    carpet_type_id: int
    area_sqm: Decimal
    currency: Literal["TRY"] = "TRY"
    items: list[VendorComparisonItem]
    unavailable_vendor_ids: list[int]
