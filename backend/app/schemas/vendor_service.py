from pydantic import BaseModel, Field


class VendorServiceCreate(BaseModel):
    vendor_id: int = Field(gt=0)
    carpet_type_id: int = Field(gt=0)
    price_per_sqm: float = Field(ge=0)


class VendorServiceStatusUpdate(BaseModel):
    is_active: bool = Field(strict=True)
