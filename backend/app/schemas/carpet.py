from pydantic import BaseModel, ConfigDict, Field


class CarpetCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    photo_url: str | None = None
    fabric_type: str | None = None
    length_m: float | None = Field(default=None, gt=0)
    width_m: float | None = Field(default=None, gt=0)
    sqm: float | None = Field(default=None, gt=0)
    quantity: int = Field(default=1, ge=1)
    color: str | None = None
    stain_description: str | None = None
    condition_description: str | None = None
    description: str | None = None
