from pydantic import BaseModel


class VendorServiceCreate(BaseModel):
    vendor_id: int
    fabric_type: str
    price_per_sqm: float