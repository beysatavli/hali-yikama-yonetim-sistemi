from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.campaign import CampaignAcceptance


class QuoteCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: int = Field(gt=0)
    quote_type: Literal["estimate", "final"]
    previous_quote_id: int | None = Field(default=None, gt=0)
    revision_reason: str | None = None
    note: str | None = None
    expires_at: datetime | None = None

    @model_validator(mode="after")
    def revision_requires_reason(self):
        if self.previous_quote_id is not None and not (self.revision_reason or "").strip():
            raise ValueError("Revize teklif için revizyon nedeni gereklidir.")
        return self


class QuoteItemCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    line_type: Literal[
        "washing", "stain_treatment", "extra_service",
        "pickup_fee", "delivery_fee", "return_fee", "minimum_adjustment",
    ]
    description: str = Field(min_length=1)
    pricing_unit: Literal["per_sqm", "per_carpet", "per_stain", "fixed"]
    quantity: Decimal = Field(gt=0, max_digits=12, decimal_places=6)
    unit_price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    order_item_id: int | None = Field(default=None, gt=0)
    inspection_id: int | None = Field(default=None, gt=0)
    extra_service_id: int | None = Field(default=None, gt=0)

    @field_validator("description")
    @classmethod
    def description_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Teklif kalemi açıklaması boş olamaz.")
        return value

    @model_validator(mode="after")
    def validate_line_shape(self):
        item_line = self.line_type in {"washing", "stain_treatment", "extra_service"}
        if item_line != (self.order_item_id is not None):
            raise ValueError("Halı kalemleri için order_item_id zorunludur; sabit ücretlerde gönderilmemelidir.")
        if (self.line_type == "extra_service") != (self.extra_service_id is not None):
            raise ValueError("extra_service_id yalnızca ek hizmet kalemlerinde kullanılmalıdır.")
        if not item_line and (self.inspection_id is not None or self.pricing_unit != "fixed" or self.quantity != 1):
            raise ValueError("Sipariş ücretleri fixed birim ve 1 miktar ile girilmelidir.")
        if self.line_type == "washing" and self.pricing_unit != "per_sqm":
            raise ValueError("Yıkama kalemi per_sqm biriminde olmalıdır.")
        return self


class QuoteSend(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expires_at: datetime | None = None


class QuoteStainItemsCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    inspection_id: int = Field(gt=0, le=2**63 - 1)


class QuoteDecisionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["accepted", "rejected"]
    reason: str | None = None
    terms_version: str | None = Field(default=None, min_length=1, max_length=30)
    campaign: CampaignAcceptance | None = None

    @model_validator(mode="after")
    def terms_require_acceptance(self):
        if self.terms_version is not None and self.decision != "accepted":
            raise ValueError("Hizmet koşulları yalnızca teklif kabulünde gönderilebilir.")
        if self.campaign is not None and self.decision != "accepted":
            raise ValueError("Kampanya yalnızca teklif kabulünde uygulanabilir.")
        return self

    @field_validator("reason")
    @classmethod
    def reason_must_not_be_blank(cls, value: str | None) -> str | None:
        if value is not None:
            value = value.strip()
            if not value:
                raise ValueError("Karar nedeni boş bırakılamaz.")
        return value
