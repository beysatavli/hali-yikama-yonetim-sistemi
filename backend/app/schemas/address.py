from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StrictBool, model_validator

from app.schemas.user import PhoneNumber


DistrictId = Annotated[int, Field(gt=0, le=2**63 - 1)]
Title = Annotated[str, Field(min_length=1, max_length=50)]
RecipientName = Annotated[str, Field(min_length=2, max_length=100)]
Neighborhood = Annotated[str, Field(min_length=1, max_length=100)]
AddressLine = Annotated[str, Field(min_length=5)]
PostalCode = Annotated[str, Field(pattern=r"^[0-9]{5}$")]
Latitude = Annotated[Decimal, Field(ge=-90, le=90, max_digits=10, decimal_places=8)]
Longitude = Annotated[Decimal, Field(ge=-180, le=180, max_digits=11, decimal_places=8)]


class AddressCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    district_id: DistrictId
    title: Title
    recipient_name: RecipientName
    recipient_phone: PhoneNumber
    neighborhood: Neighborhood
    address_line: AddressLine
    postal_code: PostalCode | None = None
    directions: str | None = None
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    is_default: StrictBool = False

    @model_validator(mode="after")
    def coordinates_must_be_paired(self):
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Enlem ve boylam birlikte girilmelidir.")
        return self


class AddressUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    district_id: DistrictId | None = None
    title: Title | None = None
    recipient_name: RecipientName | None = None
    recipient_phone: PhoneNumber | None = None
    neighborhood: Neighborhood | None = None
    address_line: AddressLine | None = None
    postal_code: PostalCode | None = None
    directions: str | None = None
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    is_default: StrictBool | None = None

    @model_validator(mode="after")
    def required_fields_cannot_be_cleared(self):
        nullable = {"postal_code", "directions", "latitude", "longitude"}
        for field in self.model_fields_set - nullable:
            if getattr(self, field) is None:
                raise ValueError(f"{field} boş olamaz.")
        return self
