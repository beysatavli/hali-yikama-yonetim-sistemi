from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from app.schemas.carpet_analysis import Texture


class CarpetCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)
    carpet_type_id: int | None = Field(default=None, gt=0)
    color: str | None = Field(default=None, max_length=100)
    texture: Texture | None = None
    description: str | None = None
    has_stains: bool | None = Field(default=None, strict=True)
    length_m: Decimal | None = Field(default=None, gt=0, max_digits=8, decimal_places=3)
    width_m: Decimal | None = Field(default=None, gt=0, max_digits=8, decimal_places=3)

    @model_validator(mode="after")
    def dimensions_must_be_paired(self):
        if (self.length_m is None) != (self.width_m is None):
            raise ValueError("Uzunluk ve genişlik birlikte girilmelidir.")
        return self


class CarpetStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_active: bool = Field(strict=True)
