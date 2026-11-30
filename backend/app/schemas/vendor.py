from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator

from app.schemas.vendor_discovery import Money


class VendorCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company_name: str = Field(min_length=2, max_length=150)
    description: str | None = None
    phone_number: str = Field(min_length=1, max_length=20)
    email: str | None = Field(default=None, max_length=254)
    logo_url: str | None = None


class VendorReview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["approved", "rejected"]
    review_note: str | None = None


class VendorStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    status: Literal["approved", "suspended"]
    reason: str = Field(min_length=1, max_length=500)


class VendorMinimumOrderUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    minimum_order_amount: Money


class VendorUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    company_name: str | None = Field(default=None, min_length=2, max_length=150)
    phone_number: str | None = Field(default=None, min_length=1, max_length=20)
    email: str | None = Field(default=None, min_length=1, max_length=254)
    description: str | None = None

    @field_validator("company_name", "phone_number")
    @classmethod
    def require_value_when_provided(cls, value: str | None, info: ValidationInfo) -> str:
        if value is None:
            raise ValueError(f"{info.field_name} boş bırakılamaz.")
        return value
