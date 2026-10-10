from typing import Literal

from pydantic import BaseModel, Field


class ExtraServiceCreate(BaseModel):
    vendor_id: int
    name: str = Field(min_length=1, max_length=150)
    description: str | None = None
    pricing_type: Literal[
        "per_carpet",
        "per_sqm",
        "per_stain",
        "fixed",
    ]
    price: float = Field(ge=0)