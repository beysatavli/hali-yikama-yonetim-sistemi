from pydantic import BaseModel, Field


class VendorServiceCreate(BaseModel):
    vendor_id: int
    fabric_type: str = Field(min_length=1, max_length=100)
    price_per_sqm: float = Field(gt=0)
