import json
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, StrictBool, StringConstraints, field_validator, model_validator

from app.schemas.vendor_discovery import Money


PARAMETER_KEY_PATTERN = r"^[a-z][a-z0-9_.]{1,99}$"
ParameterCategory = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{1,59}$")]
ParameterType = Literal["string", "number", "boolean", "json"]
Description = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000, pattern=r"^[^\x00]*$")]


def contains_null_character(value: JsonValue) -> bool:
    if isinstance(value, str):
        return "\x00" in value
    if isinstance(value, list):
        return any(contains_null_character(item) for item in value)
    if isinstance(value, dict):
        return any("\x00" in key or contains_null_character(item) for key, item in value.items())
    return False


class SystemParameterWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    parameter_value: JsonValue
    value_type: ParameterType
    category: ParameterCategory = "general"
    description: Description | None = None
    is_active: bool = Field(default=True, strict=True)

    @field_validator("parameter_value")
    @classmethod
    def valid_json(cls, value: JsonValue) -> JsonValue:
        try:
            encoded = json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")
        except ValueError as error:
            raise ValueError("Parametre değeri geçerli UTF-8 JSON olmalıdır.") from error
        if len(encoded) > 16 * 1024:
            raise ValueError("Parametre değeri en fazla 16 KiB olabilir.")
        if contains_null_character(value):
            raise ValueError("Parametre değeri NUL karakteri içeremez.")
        return value

    @model_validator(mode="after")
    def matching_value_type(self):
        expected = {"string": (str,), "number": (int, float), "boolean": (bool,)}.get(self.value_type)
        if expected is not None and type(self.parameter_value) not in expected:
            raise ValueError("Parametre değeri belirtilen türle eşleşmiyor.")
        return self


class SystemParameterRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    parameter_key: str
    parameter_value: JsonValue
    value_type: ParameterType
    category: str
    description: str | None
    is_active: bool
    updated_by: int
    created_at: datetime
    updated_at: datetime


class SystemParameterQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: ParameterCategory | None = None
    is_active: bool | None = None
    offset: int = Field(default=0, ge=0, le=2**63 - 1)
    limit: int = Field(default=25, ge=1, le=100)


class SystemParameterPage(BaseModel):
    items: list[SystemParameterRead]
    has_more: bool


class PlatformSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    platform_name: str = Field(default="Halı Yıkama", min_length=2, max_length=100, pattern=r"^[^\x00-\x1f\x7f]+$")
    support_email: str = Field(default="", max_length=254, pattern=r"^([^\s@\x00]+@[^\s@\x00]+\.[^\s@\x00]+)?$")
    support_phone: str = Field(default="", max_length=24, pattern=r"^\+?[0-9 ()-]*$")
    maintenance_mode: StrictBool = False
    minimum_order_amount: Money = Decimal("0")

    @field_validator("support_phone")
    @classmethod
    def valid_support_phone(cls, value: str) -> str:
        if value and not 7 <= sum(character.isdigit() for character in value) <= 15:
            raise ValueError("Destek telefonu 7–15 rakam içermelidir.")
        return value
