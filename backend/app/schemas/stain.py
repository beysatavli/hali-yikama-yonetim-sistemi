from pydantic import BaseModel, Field


class StainCreate(BaseModel):
    carpet_id: int
    stain_type: str = Field(min_length=1, max_length=100)
    region: str | None = None
    quantity: int = Field(default=1, ge=1)
    photo_url: str | None = None
    description: str | None = None