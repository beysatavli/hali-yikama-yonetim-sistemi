from pydantic import BaseModel


class CarpetCreate(BaseModel):
    customer_id: int
    photo_url: str | None = None
    fabric_type: str | None = None
    length_m: float | None = None
    width_m: float | None = None
    sqm: float | None = None
    quantity: int = 1
    color: str | None = None
    stain_description: str | None = None
    condition_description: str | None = None
    description: str | None = None