from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator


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

    @field_validator("company_name", "phone_number")
    @classmethod
    def validate_required_fields(cls, value: str | None, info: ValidationInfo):
        # Atlanan PATCH alanları değişmez; açıkça null/boş gönderilen zorunlu
        # alanlar veritabanının NOT NULL/CHECK kısıtına ulaşmadan reddedilir.
        if value is None:
            raise ValueError("Bu alan null olamaz.")
        value = value.strip()
        minimum = 2 if info.field_name == "company_name" else 1
        if len(value) < minimum:
            raise ValueError(f"Bu alan en az {minimum} karakter olmalıdır.")
        return value

    @field_validator("email")
    @classmethod
    def validate_optional_email(cls, value: str | None):
        if value is not None and not value.strip():
            raise ValueError("E-posta boş olamaz; temizlemek için null gönderin.")
        return value.strip() if value is not None else None
