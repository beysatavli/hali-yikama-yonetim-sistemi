from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StrictBool, model_validator

from app.schemas.address import Latitude, Longitude


Money = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2, allow_inf_nan=False)]
PositiveId = Annotated[int, Field(gt=0, le=2**63 - 1)]


class ServiceAreaPut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pickup_fee: Money = Decimal("0")
    delivery_fee: Money = Decimal("0")
    return_fee: Money = Decimal("0")
    is_active: StrictBool = True


class ServiceAreaPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pickup_fee: Money | None = None
    delivery_fee: Money | None = None
    return_fee: Money | None = None
    is_active: StrictBool | None = None

    @model_validator(mode="after")
    def require_changes(self):
        if not self.model_fields_set or any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("En az bir alan gönderin; alanlar null olamaz.")
        return self


class VendorDiscoveryFilters(BaseModel):
    model_config = ConfigDict(extra="forbid")

    q: str | None = Field(None, max_length=150)
    city_id: PositiveId | None = None
    district_id: PositiveId | None = None
    carpet_type_id: PositiveId | None = None
    max_price_per_sqm: Money | None = None
    max_minimum_order_amount: Money | None = None
    max_service_days: int | None = Field(None, gt=0)
    min_average_rating: Annotated[Decimal, Field(ge=1, le=5, allow_inf_nan=False)] | None = None
    available_pickup: bool = False
    pickup_from: AwareDatetime | None = None
    pickup_until: AwareDatetime | None = None
    offset: int = Field(0, ge=0, le=2**63 - 1)
    limit: int = Field(20, ge=1, le=100)

    @model_validator(mode="after")
    def validate_filters(self):
        if self.max_price_per_sqm is not None and self.carpet_type_id is None:
            raise ValueError("Fiyat filtresi/sıralaması için carpet_type_id gereklidir.")
        if (self.pickup_from is None) != (self.pickup_until is None):
            raise ValueError("pickup_from ve pickup_until birlikte gönderilmelidir.")
        if self.pickup_from is not None and self.pickup_from >= self.pickup_until:
            raise ValueError("Alım aralığının bitişi başlangıcından sonra olmalıdır.")
        return self


class VendorSearch(VendorDiscoveryFilters):
    sort_by: Literal[
        "company_name", "minimum_order_amount", "estimated_service_days", "price_per_sqm",
        "next_available_pickup", "average_rating",
    ] = "company_name"
    sort_order: Literal["asc", "desc"] = "asc"

    @model_validator(mode="after")
    def validate_price_sort(self):
        if self.sort_by == "price_per_sqm" and self.carpet_type_id is None:
            raise ValueError("Fiyat sıralaması için carpet_type_id gereklidir.")
        return self


class VendorRecommendations(VendorDiscoveryFilters):
    district_id: PositiveId
    limit: int = Field(10, ge=1, le=100)


class AddressVendorRecommendations(VendorRecommendations):
    district_id: PositiveId | None = None
    address_id: PositiveId


class FacilityLocation(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    latitude: Latitude | None
    longitude: Longitude | None

    @model_validator(mode="after")
    def validate_coordinates(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Enlem ve boylam birlikte girilmelidir.")
        return self
