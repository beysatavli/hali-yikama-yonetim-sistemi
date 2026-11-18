from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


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
class VendorUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company_name: str | None = Field(default=None, min_length=2, max_length=150)
    phone_number: str | None = Field(default=None, min_length=1, max_length=20)
    email: str | None = Field(default=None, max_length=254)
    description: str | None = None