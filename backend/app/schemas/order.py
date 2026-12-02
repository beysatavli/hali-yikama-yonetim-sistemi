from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class OrderAddressCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    recipient_name: str = Field(min_length=2, max_length=100)
    recipient_phone: str = Field(min_length=1, max_length=20)
    city_name: str = Field(min_length=2, max_length=100)
    district_name: str = Field(min_length=2, max_length=100)
    neighborhood: str = Field(min_length=1, max_length=100)
    address_line: str = Field(min_length=5)
    postal_code: str | None = Field(default=None, pattern=r"^[0-9]{5}$")
    directions: str | None = None
    latitude: Decimal | None = Field(default=None, ge=-90, le=90, max_digits=10, decimal_places=8)
    longitude: Decimal | None = Field(default=None, ge=-180, le=180, max_digits=11, decimal_places=8)

    @model_validator(mode="after")
    def coordinates_must_be_paired(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Enlem ve boylam birlikte girilmelidir.")
        return self


class OrderItemCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    carpet_id: int = Field(gt=0)
    declared_name: str | None = Field(default=None, min_length=1, max_length=100)
    declared_carpet_type_id: int | None = Field(default=None, gt=0)
    declared_color: str | None = Field(default=None, max_length=100)
    declared_length_m: Decimal | None = Field(default=None, gt=0, max_digits=8, decimal_places=3)
    declared_width_m: Decimal | None = Field(default=None, gt=0, max_digits=8, decimal_places=3)
    declared_has_stains: bool | None = None
    declared_condition_description: str | None = None
    customer_note: str | None = None

    @model_validator(mode="after")
    def dimensions_must_be_paired(self):
        if (self.declared_length_m is None) != (self.declared_width_m is None):
            raise ValueError("Beyan edilen uzunluk ve genişlik birlikte girilmelidir.")
        return self


class OrderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vendor_id: int = Field(gt=0)
    customer_note: str | None = None
    pickup_address: OrderAddressCreate
    delivery_address: OrderAddressCreate
    items: list[OrderItemCreate] = Field(min_length=1)
