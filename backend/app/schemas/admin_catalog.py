from typing import Annotated

from pydantic import BaseModel, ConfigDict, StrictBool, StringConstraints


CatalogCode = Annotated[str, StringConstraints(max_length=50, pattern=r"^[a-z][a-z0-9_]*$")]
CatalogName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100, pattern=r"^[^\x00]+$")]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000, pattern=r"^[^\x00]*$")]
PlateCode = Annotated[str, StringConstraints(pattern=r"^(0[1-9]|[1-7][0-9]|8[01])$")]


class CatalogEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: CatalogName
    description: Description | None = None
    is_active: StrictBool
    requires_description: StrictBool | None = None


class CatalogCreate(CatalogEdit):
    code: CatalogCode
    is_active: StrictBool = True


class CatalogRead(CatalogEdit):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    description: str | None = None


class CatalogPage(BaseModel):
    items: list[CatalogRead]
    has_more: bool


class LocationName(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: CatalogName


class CityCreate(LocationName):
    plate_code: PlateCode


class CityRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    plate_code: str


class DistrictRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    city_id: int
