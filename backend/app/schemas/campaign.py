from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints, model_validator

from app.schemas.vendor_discovery import Money


CampaignType = Literal["discount", "featured_vendor"]
DiscountType = Literal["percentage", "fixed_amount"]
CampaignStatus = Literal["draft", "active", "paused", "ended"]
PositiveMoney = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2, allow_inf_nan=False)]
ResourceId = Annotated[int, Field(gt=0, le=2**63 - 1)]


def normalize_code(value):
    return value.strip().upper() if isinstance(value, str) else value


CampaignCode = Annotated[
    str, StringConstraints(min_length=3, max_length=40, pattern=r"^[^\x00]*$"),
    BeforeValidator(normalize_code),
]


class CampaignWrite(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    campaign_type: CampaignType
    name: str = Field(min_length=1, max_length=120, pattern=r"^[^\x00]*$")
    description: str | None = Field(default=None, min_length=1, max_length=2000, pattern=r"^[^\x00]*$")
    campaign_code: CampaignCode | None = None
    discount_type: DiscountType | None = None
    discount_value: PositiveMoney | None = None
    minimum_order_amount: Money = Decimal("0")
    maximum_discount_amount: PositiveMoney | None = None
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    maximum_redemptions: int | None = Field(default=None, gt=0, le=2**31 - 1, strict=True)

    @model_validator(mode="after")
    def validate_terms(self):
        if self.ends_at <= self.starts_at:
            raise ValueError("Kampanya bitişi başlangıcından sonra olmalıdır.")
        if self.campaign_type == "featured_vendor":
            if any(value is not None for value in (self.discount_type, self.discount_value, self.maximum_discount_amount)):
                raise ValueError("Firma öne çıkarma kampanyasında indirim alanları kullanılamaz.")
            return self
        if self.discount_type is None or self.discount_value is None:
            raise ValueError("İndirim türü ve değeri gereklidir.")
        if self.discount_type == "percentage" and self.discount_value > 100:
            raise ValueError("Yüzde indirimi 100 değerini aşamaz.")
        if self.discount_type == "fixed_amount" and self.maximum_discount_amount is not None:
            raise ValueError("İndirim üst sınırı yalnızca yüzde kampanyasında kullanılabilir.")
        return self


class AdminCampaignCreate(CampaignWrite):
    vendor_id: ResourceId | None = None


class CampaignStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["active", "paused", "ended"]


class PublicCampaignRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    vendor_id: int | None
    campaign_type: CampaignType
    name: str
    description: str | None
    discount_type: DiscountType | None
    discount_value: Decimal | None
    minimum_order_amount: Decimal
    maximum_discount_amount: Decimal | None
    starts_at: datetime
    ends_at: datetime


class CampaignRead(PublicCampaignRead):
    campaign_code: str | None
    maximum_redemptions: int | None
    status: CampaignStatus
    created_by: int
    created_at: datetime
    updated_at: datetime


class CampaignPreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    campaign_id: ResourceId | None = None
    campaign_code: CampaignCode | None = None

    @model_validator(mode="after")
    def exactly_one_selector(self):
        if (self.campaign_id is None) == (self.campaign_code is None):
            raise ValueError("Bir kampanya kimliği veya kampanya kodu gönderin.")
        return self


class CampaignPreviewRead(BaseModel):
    order_id: int
    campaign_id: int
    quote_id: int
    quote_type: Literal["estimate", "final"]
    currency: str
    base_amount: Decimal
    discount_amount: Decimal
    projected_total_amount: Decimal
    mode: Literal["preview"] = "preview"


class CampaignAcceptance(CampaignPreviewRequest):
    expected_total_amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)


class CampaignRedemptionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    campaign_id: int
    order_id: int
    discount_amount: Decimal
    status: Literal["reserved", "applied", "released"]
    reserved_at: datetime
    applied_at: datetime | None
    released_at: datetime | None
